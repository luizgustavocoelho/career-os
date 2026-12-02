"""AI Gateway API - cost control, quotas, kill switch, evaluation."""

from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.gateway import AIGateway, AITaskSpec
from app.db import get_db
from app.models import (
    AICostTable,
    AIEvaluation,
    AIKillSwitch,
    AIQuota,
    AIUsage,
    now,
)
from app.security import api_rate_limit, current_admin, current_user
from app.serializers import serialize

router = APIRouter(
    prefix="/ai/gateway", tags=["ai-gateway"], dependencies=[Depends(api_rate_limit)]
)


# ---- Schemas ----


class QuotaResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: str
    plan: str
    limit_calls: int
    limit_tokens: int
    period: str
    used_calls: int
    used_tokens: int
    period_start: str
    remaining_calls: int
    remaining_tokens: int
    reset_at: str


class QuotaUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    limit_calls: int | None = Field(default=None, ge=1, le=1000)
    limit_tokens: int | None = Field(default=None, ge=1000, le=1000000)
    period: Literal["day", "month"] | None = None


class CostTableResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model_id: str
    version: str
    input_usd_per_1m: float
    output_usd_per_1m: float
    effective_from: str
    is_active: bool


class CostTableCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model_id: str = Field(min_length=1, max_length=80)
    version: str = Field(min_length=1, max_length=30)
    input_usd_per_1m: float = Field(ge=0)
    output_usd_per_1m: float = Field(ge=0)
    effective_from: datetime | None = None


class KillSwitchResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool
    reason: str | None
    updated_at: str
    updated_by: str | None


class KillSwitchUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool
    reason: str | None = Field(default=None, max_length=1000)


class EvaluationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: str = Field(min_length=1, max_length=60)
    model_id: str = Field(min_length=1, max_length=80)
    prompt_version: str = Field(min_length=1, max_length=30)
    schema_version: str = Field(min_length=1, max_length=30)
    test_case_id: str = Field(min_length=1, max_length=100)
    input_data: dict
    expected_output: dict | None = None
    evaluator: Literal["human", "automated", "llm_judge"] = "human"
    notes: str | None = Field(default=None, max_length=5000)


class EvaluationResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    user_id: str
    kind: str
    model_id: str
    prompt_version: str
    schema_version: str
    test_case_id: str
    input_data: dict
    expected_output: dict | None
    actual_output: dict | None
    passed: bool | None
    score: float | None
    latency_ms: int | None
    tokens_used: int | None
    error: str | None
    evaluated_at: str
    evaluator: str
    notes: str | None
    created_at: str


class EvaluationRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    evaluation_id: str


class UsageStatsResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    period: str
    total_calls: int
    total_tokens: int
    total_cost_estimate_usd: float
    by_kind: dict[str, dict]
    by_model: dict[str, dict]


# ---- Quota Endpoints ----


@router.get("/quotas", response_model=list[QuotaResponse])
def list_quotas(
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """List all quotas for current user."""
    quotas = db.scalars(select(AIQuota).where(AIQuota.user_id == user.id)).all()
    result = []
    for q in quotas:
        # Calculate reset time
        if q.period == "day":
            reset_at = q.period_start + timedelta(days=1)
        else:
            # Next month
            next_month = q.period_start.replace(day=28) + timedelta(days=4)
            reset_at = next_month.replace(day=1)

        result.append(
            QuotaResponse(
                kind=q.kind,
                plan=q.plan,
                limit_calls=q.limit_calls,
                limit_tokens=q.limit_tokens,
                period=q.period,
                used_calls=q.used_calls,
                used_tokens=q.used_tokens,
                period_start=q.period_start.isoformat(),
                remaining_calls=max(0, q.limit_calls - q.used_calls),
                remaining_tokens=max(0, q.limit_tokens - q.used_tokens),
                reset_at=reset_at.isoformat(),
            )
        )
    return result


@router.get("/quotas/{kind}/{plan}", response_model=QuotaResponse)
def get_quota(
    kind: str,
    plan: str = "default",
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Get specific quota for current user."""
    quota = db.scalar(
        select(AIQuota).where(
            AIQuota.user_id == user.id,
            AIQuota.kind == kind,
            AIQuota.plan == plan,
        )
    )
    if not quota:
        raise HTTPException(404, "Quota não encontrada")

    if quota.period == "day":
        reset_at = quota.period_start + timedelta(days=1)
    else:
        next_month = quota.period_start.replace(day=28) + timedelta(days=4)
        reset_at = next_month.replace(day=1)

    return QuotaResponse(
        kind=quota.kind,
        plan=quota.plan,
        limit_calls=quota.limit_calls,
        limit_tokens=quota.limit_tokens,
        period=quota.period,
        used_calls=quota.used_calls,
        used_tokens=quota.used_tokens,
        period_start=quota.period_start.isoformat(),
        remaining_calls=max(0, quota.limit_calls - quota.used_calls),
        remaining_tokens=max(0, quota.limit_tokens - quota.used_tokens),
        reset_at=reset_at.isoformat(),
    )


@router.put("/quotas/{kind}/{plan}", response_model=QuotaResponse)
def update_quota(
    kind: str,
    plan: str,
    body: QuotaUpdateRequest,
    admin=Depends(current_admin),
    db: Session = Depends(get_db, scope="function"),
    user_id: str | None = Query(None, description="User ID to update quota for (admin only)"),
):
    """Update quota limits (admin only)."""
    # Admin can update quota for any user, or for a specific user if user_id provided
    target_user_id = user_id or admin.id
    quota = db.scalar(
        select(AIQuota).where(
            AIQuota.user_id == target_user_id,
            AIQuota.kind == kind,
            AIQuota.plan == plan,
        )
    )
    if not quota:
        raise HTTPException(404, "Quota não encontrada")

    if body.limit_calls is not None:
        quota.limit_calls = body.limit_calls
    if body.limit_tokens is not None:
        quota.limit_tokens = body.limit_tokens
    if body.period is not None:
        quota.period = body.period
        quota.period_start = now()

    if quota.period == "day":
        reset_at = quota.period_start + timedelta(days=1)
    else:
        next_month = quota.period_start.replace(day=28) + timedelta(days=4)
        reset_at = next_month.replace(day=1)

    return QuotaResponse(
        kind=quota.kind,
        plan=quota.plan,
        limit_calls=quota.limit_calls,
        limit_tokens=quota.limit_tokens,
        period=quota.period,
        used_calls=quota.used_calls,
        used_tokens=quota.used_tokens,
        period_start=quota.period_start.isoformat(),
        remaining_calls=max(0, quota.limit_calls - quota.used_calls),
        remaining_tokens=max(0, quota.limit_tokens - quota.used_tokens),
        reset_at=reset_at.isoformat(),
    )


# ---- Cost Table Endpoints (Admin) ----


@router.get("/cost-table", response_model=list[CostTableResponse])
def list_cost_table(
    admin=Depends(current_admin),
    db: Session = Depends(get_db, scope="function"),
):
    """List all cost table entries (admin only)."""
    entries = db.scalars(
        select(AICostTable).order_by(AICostTable.model_id, AICostTable.effective_from.desc())
    ).all()
    return [CostTableResponse.model_validate(serialize(e)) for e in entries]


@router.post("/cost-table", response_model=CostTableResponse, status_code=201)
def create_cost_table(
    body: CostTableCreate,
    admin=Depends(current_admin),
    db: Session = Depends(get_db, scope="function"),
):
    """Create or update cost table entry (admin only)."""
    # Deactivate previous versions for this model
    db.execute(
        select(AICostTable)
        .where(AICostTable.model_id == body.model_id)
        .update({AICostTable.is_active: False})
    )

    entry = AICostTable(
        model_id=body.model_id,
        version=body.version,
        input_usd_per_1m=body.input_usd_per_1m,
        output_usd_per_1m=body.output_usd_per_1m,
        effective_from=body.effective_from or now(),
        is_active=True,
    )
    db.add(entry)
    db.flush()
    return CostTableResponse.model_validate(serialize(entry))


@router.delete("/cost-table/{model_id}/{version}")
def delete_cost_table(
    model_id: str,
    version: str,
    admin=Depends(current_admin),
    db: Session = Depends(get_db, scope="function"),
):
    """Delete cost table entry (admin only)."""
    entry = db.scalar(
        select(AICostTable).where(
            AICostTable.model_id == model_id,
            AICostTable.version == version,
        )
    )
    if not entry:
        raise HTTPException(404, "Entrada não encontrada")
    db.delete(entry)
    return {"deleted": True}


# ---- Kill Switch Endpoints (Admin) ----


@router.get("/kill-switch", response_model=KillSwitchResponse)
def get_kill_switch(
    admin=Depends(current_admin),
    db: Session = Depends(get_db, scope="function"),
):
    """Get global kill switch status (admin only)."""
    kill_switch = db.get(AIKillSwitch, "s")
    if not kill_switch:
        kill_switch = AIKillSwitch(id="s", enabled=False)
        db.add(kill_switch)
        db.flush()
    return KillSwitchResponse.model_validate(serialize(kill_switch))


@router.put("/kill-switch", response_model=KillSwitchResponse)
def update_kill_switch(
    body: KillSwitchUpdate,
    admin=Depends(current_admin),
    db: Session = Depends(get_db, scope="function"),
):
    """Update global kill switch (admin only)."""
    kill_switch = db.get(AIKillSwitch, "s")
    if not kill_switch:
        kill_switch = AIKillSwitch(id="s")
        db.add(kill_switch)

    kill_switch.enabled = body.enabled
    kill_switch.reason = body.reason
    kill_switch.updated_at = now()
    kill_switch.updated_by = admin.id
    db.flush()
    return KillSwitchResponse.model_validate(serialize(kill_switch))


# ---- Evaluation Endpoints ----


@router.get("/evaluations", response_model=list[EvaluationResponse])
def list_evaluations(
    kind: str | None = None,
    model_id: str | None = None,
    passed: bool | None = None,
    limit: int = Query(50, ge=1, le=200),
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """List AI evaluations for current user."""
    query = select(AIEvaluation).where(AIEvaluation.user_id == user.id)
    if kind:
        query = query.where(AIEvaluation.kind == kind)
    if model_id:
        query = query.where(AIEvaluation.model_id == model_id)
    if passed is not None:
        query = query.where(AIEvaluation.passed == passed)
    query = query.order_by(AIEvaluation.evaluated_at.desc()).limit(limit)

    evaluations = db.scalars(query).all()
    return [EvaluationResponse.model_validate(serialize(e)) for e in evaluations]


@router.post("/evaluations", response_model=EvaluationResponse, status_code=201)
def create_evaluation(
    body: EvaluationCreate,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Create an evaluation test case."""
    evaluation = AIEvaluation(
        user_id=user.id,
        kind=body.kind,
        model_id=body.model_id,
        prompt_version=body.prompt_version,
        schema_version=body.schema_version,
        test_case_id=body.test_case_id,
        input_data=body.input_data,
        expected_output=body.expected_output,
        evaluator=body.evaluator,
        notes=body.notes,
    )
    db.add(evaluation)
    db.flush()
    return EvaluationResponse.model_validate(serialize(evaluation))


@router.post("/evaluations/{evaluation_id}/run", response_model=EvaluationResponse)
def run_evaluation(
    evaluation_id: str,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Run an evaluation test case against the AI gateway."""
    evaluation = db.scalar(
        select(AIEvaluation).where(
            AIEvaluation.id == evaluation_id,
            AIEvaluation.user_id == user.id,
        )
    )
    if not evaluation:
        raise HTTPException(404, "Avaliação não encontrada")

    # Import the schema dynamically
    from app.schemas import (
        Advice,
        JobData,
        ResumeExtraction,
    )

    schema_map = {
        "parse_resume": ResumeExtraction,
        "parse_job": JobData,
        "analyze_match": Advice,
        "generate_message": Advice,
        "prepare_interview": Advice,
        "career_coach": Advice,
    }

    schema = schema_map.get(evaluation.kind)
    if not schema:
        evaluation.error = f"Schema desconhecido para kind: {evaluation.kind}"
        evaluation.evaluated_at = now()
        return EvaluationResponse.model_validate(serialize(evaluation))

    # Execute through gateway
    gateway = AIGateway(db)
    start_time = __import__("time").monotonic()

    try:
        spec = AITaskSpec(
            kind=evaluation.kind,
            instruction=evaluation.input_data.get("instruction", ""),
            context=evaluation.input_data.get("context", {}),
            schema=schema,
            user_id=user.id,
            model=evaluation.model_id,
            prompt_version=evaluation.prompt_version,
            schema_version=evaluation.schema_version,
        )
        result = gateway.execute(spec)
        latency_ms = int((__import__("time").monotonic() - start_time) * 1000)

        evaluation.actual_output = (
            result.output.model_dump(mode="json")
            if hasattr(result.output, "model_dump")
            else result.output
        )
        evaluation.latency_ms = latency_ms
        evaluation.tokens_used = result.tokens_used

        # Compare with expected output if provided
        if evaluation.expected_output:
            # Simple comparison - in practice would use more sophisticated evaluation
            actual = evaluation.actual_output
            expected = evaluation.expected_output
            # For now, just check if key fields match
            passed = True
            if isinstance(actual, dict) and isinstance(expected, dict):
                for key, exp_value in expected.items():
                    if key not in actual or actual[key] != exp_value:
                        passed = False
                        break
            evaluation.passed = passed
            evaluation.score = 1.0 if passed else 0.0
        else:
            evaluation.passed = None
            evaluation.score = None

    except Exception as e:
        evaluation.error = str(e)
        evaluation.latency_ms = int((__import__("time").monotonic() - start_time) * 1000)
        evaluation.passed = False
        evaluation.score = 0.0

    evaluation.evaluated_at = now()
    return EvaluationResponse.model_validate(serialize(evaluation))


@router.delete("/evaluations/{evaluation_id}")
def delete_evaluation(
    evaluation_id: str,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Delete an evaluation."""
    db.delete(
        db.scalar(
            select(AIEvaluation).where(
                AIEvaluation.id == evaluation_id,
                AIEvaluation.user_id == user.id,
            )
        )
    )
    return {"deleted": True}


# ---- Usage Stats Endpoints ----


@router.get("/usage/stats", response_model=UsageStatsResponse)
def get_usage_stats(
    days: int = Query(30, ge=1, le=365),
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Get AI usage statistics for current user."""
    since = now() - timedelta(days=days)

    # Total stats
    total = db.execute(
        select(
            func.count(AIUsage.id),
            func.coalesce(func.sum(AIUsage.tokens), 0),
        ).where(
            AIUsage.user_id == user.id,
            AIUsage.created_at >= since,
            AIUsage.status == "completed",
        )
    ).one()
    total_calls, total_tokens = total

    # By kind
    by_kind_rows = db.execute(
        select(
            AIUsage.kind,
            func.count(AIUsage.id),
            func.coalesce(func.sum(AIUsage.tokens), 0),
        )
        .where(
            AIUsage.user_id == user.id,
            AIUsage.created_at >= since,
            AIUsage.status == "completed",
        )
        .group_by(AIUsage.kind)
    ).all()

    by_kind = {row.kind: {"calls": row[1], "tokens": row[2]} for row in by_kind_rows}

    # By model
    by_model_rows = db.execute(
        select(
            AIUsage.model,
            func.count(AIUsage.id),
            func.coalesce(func.sum(AIUsage.tokens), 0),
        )
        .where(
            AIUsage.user_id == user.id,
            AIUsage.created_at >= since,
            AIUsage.status == "completed",
        )
        .group_by(AIUsage.model)
    ).all()

    by_model = {row.model: {"calls": row[1], "tokens": row[2]} for row in by_model_rows}

    # Cost estimate
    cost_estimate = 0.0
    for model, stats in by_model.items():
        # Rough estimate
        tokens = stats["tokens"]
        cost_estimate += (tokens / 1_000_000) * 0.30  # Approximate blended rate

    return UsageStatsResponse(
        period=f"{days}d",
        total_calls=total_calls,
        total_tokens=total_tokens,
        total_cost_estimate_usd=round(cost_estimate, 4),
        by_kind=by_kind,
        by_model=by_model,
    )


@router.get("/usage/recent")
def get_recent_usage(
    limit: int = Query(20, ge=1, le=100),
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Get recent AI usage records."""
    usage = db.scalars(
        select(AIUsage)
        .where(AIUsage.user_id == user.id)
        .order_by(AIUsage.created_at.desc())
        .limit(limit)
    ).all()
    return [serialize(u) for u in usage]
