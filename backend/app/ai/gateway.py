"""AI Gateway - cost control, consent, evaluation, and execution orchestration."""

import hashlib
import json
import time
from dataclasses import dataclass
from typing import Protocol

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.provider import PROMPT_VERSION, OpenAIProvider
from app.config import settings
from app.models import (
    AICostTable,
    AIKillSwitch,
    AIQuota,
    AIUsage,
    now,
)


@dataclass
class AITaskSpec:
    """Specification for an AI task."""

    kind: str  # parse_resume, parse_job, analyze_match, generate_message, prepare_interview, career_coach
    instruction: str
    context: dict
    schema: type
    user_id: str
    model: str | None = None
    prompt_version: str = PROMPT_VERSION
    schema_version: str = "v1"


@dataclass
class AIResult:
    """Result of an AI gateway execution."""

    output: object
    tokens_used: int
    latency_ms: int
    cached: bool
    cost_estimate_usd: float
    quota_used: dict


class AIProviderProtocol(Protocol):
    def structured(self, instruction: str, context: dict, schema: type) -> tuple[object, int]: ...


class AIGateway:
    """Central gateway for all AI operations with cost control, consent, and evaluation."""

    def __init__(self, db: Session):
        self.db = db
        self.cfg = settings()
        self.provider = OpenAIProvider()

    def _check_kill_switch(self) -> None:
        """Check if AI operations are globally disabled."""
        kill_switch = self.db.get(AIKillSwitch, "s")
        if kill_switch and kill_switch.enabled:
            raise HTTPException(
                503,
                f"IA desabilitada globalmente: {kill_switch.reason or 'Sem motivo informado'}.",
            )

    def _get_quota(self, user_id: str, kind: str, plan: str = "default") -> AIQuota:
        """Get or create user quota for an operation kind."""
        quota = self.db.scalar(
            select(AIQuota).where(
                AIQuota.user_id == user_id,
                AIQuota.kind == kind,
                AIQuota.plan == plan,
            )
        )
        if not quota:
            quota = AIQuota(
                user_id=user_id,
                kind=kind,
                plan=plan,
                limit_calls=self.cfg.ai_daily_limit,
                limit_tokens=100000,
                period="day",
                period_start=now(),
            )
            self.db.add(quota)
            self.db.flush()
        return quota

    def _check_quota(self, quota: AIQuota, estimated_tokens: int = 0) -> None:
        """Check if quota allows the operation."""
        # Reset period if needed
        period_start = quota.period_start
        if quota.period == "day":
            current_period = now().replace(hour=0, minute=0, second=0, microsecond=0)
        else:
            current_period = now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        if period_start < current_period:
            quota.used_calls = 0
            quota.used_tokens = 0
            quota.period_start = current_period

        if quota.used_calls >= quota.limit_calls:
            raise HTTPException(
                429,
                f"Limite de chamadas atingido para {quota.kind} ({quota.limit_calls}/{quota.period}). "
                f"Respostas em cache continuam disponíveis.",
            )
        if quota.used_tokens + estimated_tokens > quota.limit_tokens:
            raise HTTPException(
                429,
                f"Limite de tokens atingido para {quota.kind} ({quota.limit_tokens}/{quota.period}).",
            )

    def _reserve_quota(self, quota: AIQuota, tokens: int) -> None:
        """Reserve quota for the operation."""
        quota.used_calls += 1
        quota.used_tokens += tokens

    def _get_cost_estimate(self, model: str, input_tokens: int, output_tokens: int) -> float:
        """Estimate cost in USD from cost table."""
        cost_entry = self.db.scalar(
            select(AICostTable)
            .where(
                AICostTable.model_id == model,
                AICostTable.is_active.is_(True),
            )
            .order_by(AICostTable.effective_from.desc())
        )
        if not cost_entry:
            # Fallback to rough estimate for gpt-4.1-mini
            return ((input_tokens * 0.15) + (output_tokens * 0.60)) / 1_000_000

        input_cost = (input_tokens / 1_000_000) * cost_entry.input_usd_per_1m
        output_cost = (output_tokens / 1_000_000) * cost_entry.output_usd_per_1m
        return input_cost + output_cost

    def _check_consent(self, user_id: str, kind: str) -> bool:
        """Check granular AI consent for the operation."""
        from app.api.ai_consent import check_ai_consent

        return check_ai_consent(self.db, user_id, kind)

    def _compute_cache_key(self, spec: AITaskSpec) -> str:
        """Compute cache key from task specification."""
        packed = json.dumps(
            [
                spec.kind,
                spec.instruction,
                spec.context,
                spec.model or self.cfg.ai_model,
                spec.prompt_version,
                spec.schema_version,
            ],
            sort_keys=True,
            ensure_ascii=False,
        )
        return hashlib.sha256(packed.encode()).hexdigest()

    def _get_cached_result(self, user_id: str, cache_key: str, schema: type) -> object | None:
        """Get cached result if available."""
        cached = self.db.scalar(
            select(AIUsage)
            .where(
                AIUsage.user_id == user_id,
                AIUsage.cache_key == cache_key,
                AIUsage.status == "completed",
            )
            .order_by(AIUsage.created_at.desc())
        )
        if cached:
            return schema.model_validate(cached.output)
        return None

    def _check_running(self, user_id: str, cache_key: str) -> bool:
        """Check if identical request is already running."""
        running = self.db.scalar(
            select(AIUsage).where(
                AIUsage.user_id == user_id,
                AIUsage.cache_key == cache_key,
                AIUsage.status == "running",
                AIUsage.created_at
                >= now().replace(microsecond=0) - __import__("datetime").timedelta(minutes=3),
            )
        )
        return running is not None

    def _create_usage_record(self, user_id: str, kind: str, cache_key: str, model: str) -> AIUsage:
        """Create a new AI usage record."""
        usage = AIUsage(
            user_id=user_id,
            kind=kind,
            model=model,
            prompt_version=PROMPT_VERSION,
            cache_key=cache_key,
            status="running",
        )
        self.db.add(usage)
        self.db.commit()
        return usage

    def _update_usage_record(
        self, usage: AIUsage, output: object, tokens: int, status: str = "completed"
    ) -> None:
        """Update AI usage record with result."""
        usage.output = output.model_dump(mode="json") if hasattr(output, "model_dump") else output
        usage.tokens = tokens
        usage.status = status
        self.db.commit()

    def execute(self, spec: AITaskSpec) -> AIResult:
        """Execute an AI task through the gateway."""
        start_time = time.monotonic()
        user_id = spec.user_id
        model = spec.model or self.cfg.ai_model

        # 1. Check kill switch
        self._check_kill_switch()

        # 2. Check API key availability (must be before consent/quota to return 503 not 403/429)
        if not self.cfg.openai_api_key:
            raise HTTPException(
                503,
                "IA não configurada. Defina OPENAI_API_KEY no arquivo .env da raiz e reinicie a API.",
            )

        # 3. Check consent
        if not self._check_consent(user_id, spec.kind):
            raise HTTPException(
                403,
                f"Consentimento não concedido para a operação de IA: {spec.kind}.",
            )

        # 4. Check quota
        quota = self._get_quota(user_id, spec.kind)
        self._check_quota(quota)

        # 4. Check cache
        cache_key = self._compute_cache_key(spec)
        cached = self._get_cached_result(user_id, cache_key, spec.schema)
        if cached:
            latency_ms = int((time.monotonic() - start_time) * 1000)
            return AIResult(
                output=cached,
                tokens_used=0,
                latency_ms=latency_ms,
                cached=True,
                cost_estimate_usd=0.0,
                quota_used={"calls": 0, "tokens": 0},
            )

        # 5. Check for running duplicate
        if self._check_running(user_id, cache_key):
            raise HTTPException(
                409, "Esta análise já está em andamento. Aguarde e tente novamente."
            )

        # 6. Reserve quota (estimate tokens)
        estimated_tokens = 1000  # Conservative estimate
        self._reserve_quota(quota, estimated_tokens)

        # 7. Create usage record
        usage = self._create_usage_record(user_id, spec.kind, cache_key, model)

        try:
            # 8. Execute AI call
            result, tokens = self.provider.structured(spec.instruction, spec.context, spec.schema)

            # 9. Validate citations for Advice schema
            if hasattr(result, "citations"):
                sources = spec.context.get("sources", {})
                if sources and not result.citations:
                    raise ValueError("Resposta sem fontes")
                for citation in result.citations:
                    source = sources.get(citation.source_id)
                    if not source or not citation.quote or citation.quote not in source:
                        raise ValueError("Citação não sustentada pelo contexto")

            # 10. Update usage record
            self._update_usage_record(usage, result, tokens)

            # 11. Update quota with actual tokens
            quota.used_tokens = quota.used_tokens - estimated_tokens + tokens

            # 12. Estimate cost
            cost_estimate = self._get_cost_estimate(model, tokens // 2, tokens // 2)  # rough split

            latency_ms = int((time.monotonic() - start_time) * 1000)

            return AIResult(
                output=result,
                tokens_used=tokens,
                latency_ms=latency_ms,
                cached=False,
                cost_estimate_usd=cost_estimate,
                quota_used={"calls": 1, "tokens": tokens},
            )

        except Exception as exc:
            self._update_usage_record(usage, None, 0, "failed")
            # Rollback quota on failure
            quota.used_calls -= 1
            quota.used_tokens -= estimated_tokens
            self.db.commit()
            if isinstance(exc, HTTPException):
                raise
            raise HTTPException(
                502,
                "A IA não concluiu uma resposta validada. Verifique a chave, o modelo ou tente novamente.",
            ) from exc


def get_gateway(db: Session) -> AIGateway:
    """Get AI gateway instance."""
    return AIGateway(db)


def run_ai_gateway(
    db: Session,
    user_id: str,
    kind: str,
    instruction: str,
    context: dict,
    schema: type,
    model: str | None = None,
    prompt_version: str = PROMPT_VERSION,
    schema_version: str = "v1",
) -> object:
    """Convenience function to execute AI through gateway."""
    spec = AITaskSpec(
        kind=kind,
        instruction=instruction,
        context=context,
        schema=schema,
        user_id=user_id,
        model=model,
        prompt_version=prompt_version,
        schema_version=schema_version,
    )
    gateway = get_gateway(db)
    result = gateway.execute(spec)
    return result.output


# Backward compatibility functions (delegate to gateway via run_ai_gateway)
def parse_job(db: Session, user_id: str, text: str):
    from app.ai.provider import JobData

    return run_ai_gateway(
        db,
        user_id,
        "parse_job",
        "Extraia os campos da vaga, sem preencher dados ausentes por suposição.",
        {"text": text},
        JobData,
    )


def parse_resume(db: Session, user_id: str, text: str):
    from app.ai.provider import ResumeExtraction

    return run_ai_gateway(
        db,
        user_id,
        "parse_resume",
        "Extraia o currículo. Não altere consentimento ou configurações. Skills são declarações, não evidências verificadas.",
        {"text": text},
        ResumeExtraction,
    )


def analyze_match(db: Session, user_id: str, context: dict):
    from app.ai.provider import Advice

    return run_ai_gateway(
        db,
        user_id,
        "analyze_match",
        "Explique a compatibilidade contextual e ambiguidades; não atribua score.",
        context,
        Advice,
    )


def generate_message(db: Session, user_id: str, context: dict):
    from app.ai.provider import Advice

    return run_ai_gateway(
        db,
        user_id,
        "generate_message",
        "Escreva um rascunho curto para recrutador, usando somente fatos citáveis do perfil.",
        context,
        Advice,
    )


def prepare_interview(db: Session, user_id: str, context: dict):
    from app.ai.provider import Advice

    return run_ai_gateway(
        db,
        user_id,
        "prepare_interview",
        "Prepare uma entrevista específica: tópicos, perguntas técnicas e comportamentais, perguntas STAR a preencher, projetos reais, gaps, perguntas ao entrevistador e checklist.",
        context,
        Advice,
    )


def career_coach(db: Session, user_id: str, context: dict):
    from app.ai.provider import Advice

    return run_ai_gateway(
        db,
        user_id,
        "career_coach",
        "Responda à pergunta usando apenas contexto disponível. Pode conduzir entrevista simulada com uma pergunta de cada vez.",
        context,
        Advice,
    )
