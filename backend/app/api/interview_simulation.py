from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.gateway import PROMPT_VERSION, AITaskSpec, get_gateway, run_ai_gateway
from app.db import get_db
from app.models import (
    InterviewFeedback,
    InterviewQuestion,
    InterviewResponse,
    InterviewSimulation,
    Job,
    now,
)
from app.schemas import (
    InterviewFeedbackDimension,
    InterviewFeedbackResponse,
    InterviewQuestionResponse,
    InterviewResponseInput,
    InterviewResponseResponse,
    InterviewSimulationInput,
    InterviewSimulationList,
    InterviewSimulationRespond,
    InterviewSimulationResponse,
    InterviewSimulationStart,
    InterviewSimulationUpdate,
)
from app.security import api_rate_limit, current_user

router = APIRouter(prefix="/interview-simulations", tags=["interview-simulations"])

# Rubric configuration
RUBRIC_VERSION = "v1.0"
RUBRIC_WEIGHTS = {
    "relevance": 0.30,  # Pertinência à pergunta
    "structure": 0.25,  # Estrutura / clareza
    "evidence": 0.25,  # Evidências e exemplos
    "depth": 0.20,  # Profundidade técnica/situacional
}

RUBRIC_DESCRIPTORS = {
    "relevance": {
        0: "Resposta não aborda a pergunta.",
        1: "Relação fraca, com omissões centrais.",
        2: "Responde parcialmente à solicitação.",
        3: "Responde de forma objetiva e adequada.",
        4: "Responde integralmente e com especificidade contextual.",
    },
    "structure": {
        0: "Sem estrutura discernível; confusa ou incoerente.",
        1: "Estrutura precária; difícil de seguir; saltos lógicos.",
        2: "Estrutura básica; sequência compreensível mas sem clareza.",
        3: "Estrutura clara; sequência lógica; concisa.",
        4: "Estrutura exemplar; fluidez, concisão e sinais de transição claros.",
    },
    "evidence": {
        0: "Nenhum exemplo concreto; apenas generalidades.",
        1: "Exemplo vago; contribuição não atribuível; sem resultado.",
        2: "Exemplo parcial; contribuição mencionada mas sem métricas.",
        3: "Exemplo concreto; contribuição clara; resultado mencionado.",
        4: "Exemplo específico e detalhado; contribuição atribuível; resultado quantificado/qualificado.",
    },
    "depth": {
        0: "Raciocínio superficial; não adequado ao cargo/nível.",
        1: "Raciocínio básico; omite considerações relevantes ao nível.",
        2: "Raciocínio adequado; cobre pontos principais do nível.",
        3: "Raciocínio aprofundado; antecipa complexidades do cargo/nível.",
        4: "Raciocínio sofisticado; demonstra domínio e visão sistêmica do cargo/nível.",
    },
}


def _serialize_question(q: InterviewQuestion) -> InterviewQuestionResponse:
    return InterviewQuestionResponse(
        id=q.id,
        simulation_id=q.simulation_id,
        index=q.index,
        question_type=q.question_type,
        question_text=q.question_text,
        expected_topics=q.expected_topics,
        difficulty=q.difficulty,
    )


def _serialize_response(r: InterviewResponse) -> InterviewResponseResponse:
    return InterviewResponseResponse(
        id=r.id,
        simulation_id=r.simulation_id,
        question_id=r.question_id,
        question_index=r.question_index,
        response_text=r.response_text,
        responded_at=r.responded_at.isoformat(),
    )


def _serialize_feedback(f: InterviewFeedback) -> InterviewFeedbackResponse:
    return InterviewFeedbackResponse(
        id=f.id,
        simulation_id=f.simulation_id,
        relevance=InterviewFeedbackDimension(
            score=f.relevance_score,
            justification=f.relevance_justification,
            citations=f.citations.get("relevance", []),
        ),
        structure=InterviewFeedbackDimension(
            score=f.structure_score,
            justification=f.structure_justification,
            citations=f.citations.get("structure", []),
        ),
        evidence=InterviewFeedbackDimension(
            score=f.evidence_score,
            justification=f.evidence_justification,
            citations=f.citations.get("evidence", []),
        ),
        depth=InterviewFeedbackDimension(
            score=f.depth_score,
            justification=f.depth_justification,
            citations=f.citations.get("depth", []),
        ),
        overall_score=f.overall_score,
        improvement_plan=f.improvement_plan,
        rubric_version=f.rubric_version,
        generated_at=f.generated_at.isoformat(),
        model_used=f.model_used,
        prompt_version=f.prompt_version,
    )


def _serialize_simulation(
    sim: InterviewSimulation,
    questions: list[InterviewQuestion] | None = None,
    responses: list[InterviewResponse] | None = None,
    feedback: InterviewFeedback | None = None,
) -> InterviewSimulationResponse:
    if questions is None:
        questions = []
    if responses is None:
        responses = []
    return InterviewSimulationResponse(
        id=sim.id,
        job_id=sim.job_id,
        title=sim.title,
        target_role=sim.target_role,
        target_seniority=sim.target_seniority,
        target_work_model=sim.target_work_model,
        interview_type=sim.interview_type,
        language=sim.language,
        max_questions=sim.max_questions,
        status=sim.status,
        current_question_index=sim.current_question_index,
        started_at=sim.started_at.isoformat() if sim.started_at else None,
        completed_at=sim.completed_at.isoformat() if sim.completed_at else None,
        settings=sim.settings,
        created_at=sim.created_at.isoformat(),
        questions=[_serialize_question(q) for q in questions],
        responses=[_serialize_response(r) for r in responses],
        feedback=_serialize_feedback(feedback) if feedback else None,
    )


def _build_ai_context(
    db: Session, user_id: str, simulation: InterviewSimulation, job: Job | None
) -> dict:
    """Build context for AI question generation and feedback."""
    from app.api.applications import get_profile, latest_analysis

    context = {}
    if job:
        context["job"] = {
            "title": job.title,
            "company": job.company,
            "description": job.description,
            "requirements": job.data.get("requirements", []) if job.data else [],
            "responsibilities": job.data.get("responsibilities", []) if job.data else [],
            "seniority": job.seniority,
            "work_model": job.work_model,
        }

    dna = get_profile(db, user_id).data
    context["profile"] = {
        "headline": dna.get("headline", ""),
        "summary": dna.get("summary", ""),
        "experiences": dna.get("experiences", []),
        "projects": dna.get("projects", []),
        "skills": dna.get("skills", []),
        "seniority": dna.get("seniority", "unknown"),
    }

    analysis = latest_analysis(db, user_id, job.id) if job else None
    if analysis:
        context["match_analysis"] = analysis.result

    context["simulation"] = {
        "target_role": simulation.target_role,
        "target_seniority": simulation.target_seniority,
        "target_work_model": simulation.target_work_model,
        "interview_type": simulation.interview_type,
        "language": simulation.language,
        "max_questions": simulation.max_questions,
    }

    return context


def _generate_questions_prompt(simulation: InterviewSimulation, job: Job | None) -> str:
    """Generate prompt for AI to create interview questions."""
    job_info = ""
    if job:
        job_info = f"""
Vaga: {job.title} na {job.company}
Senioridade: {job.seniority}
Modalidade: {job.work_model}
Descrição: {job.description[:3000]}
Requisitos: {", ".join([r.get("skill", "") for r in job.data.get("requirements", []) if r.get("skill")]) if job.data else "Não informados"}
"""

    type_instructions = {
        "behavioral": "Foque em perguntas comportamentais (STAR): situações passadas, desafios, conquistas, trabalho em equipe, liderança.",
        "technical": "Foque em perguntas técnicas: resolução de problemas, arquitetura, debugging, tecnologias específicas da vaga.",
        "situational": "Foque em perguntas situacionais/hipotéticas: como lidaria com cenários X, Y, Z do dia a dia do cargo.",
        "mixed": "Misture perguntas comportamentais, técnicas e situacionais de forma equilibrada.",
    }

    return f"""
Crie {simulation.max_questions} perguntas de entrevista para o seguinte contexto:

{job_info}

Cargo alvo: {simulation.target_role}
Senioridade alvo: {simulation.target_seniority}
Modalidade alvo: {simulation.target_work_model}
Tipo de entrevista: {simulation.interview_type} ({type_instructions.get(simulation.interview_type, "misturada")})
Idioma: {simulation.language}

Retorne JSON com array de objetos, cada um contendo:
- index: número da pergunta (0-based)
- question_type: "behavioral" | "technical" | "situational"
- question_text: texto da pergunta
- expected_topics: lista de tópicos/keywords esperados na resposta
- difficulty: "easy" | "medium" | "hard"

As perguntas devem ser progressivas em dificuldade e relevância para o cargo.
""".strip()


def _generate_feedback_prompt(
    simulation: InterviewSimulation,
    job: Job | None,
    questions: list[InterviewQuestion],
    responses: list[InterviewResponse],
) -> str:
    """Generate prompt for AI to evaluate responses using rubric."""
    qa_pairs = []
    for q, r in zip(questions, responses):
        qa_pairs.append(
            f"PERGUNTA {q.index + 1} ({q.question_type}): {q.question_text}\nRESPOSTA: {r.response_text}\n"
        )

    qa_text = "\n---\n".join(qa_pairs)

    job_info = ""
    if job:
        job_info = f"Vaga: {job.title} na {job.company} ({job.seniority}, {job.work_model})"

    return f"""
Avalie as seguintes respostas de entrevista usando a rubrica abaixo.

{job_info}
Cargo alvo: {simulation.target_role} ({simulation.target_seniority})

ENTREVISTA:
{qa_text}

RUBRICA (escala 0-4 por dimensão):
1. PERTINÊNCIA À PERGUNTA (peso 30%): A resposta atende à questão colocada?
   0: Não aborda a pergunta.
   1: Relação fraca, omissões centrais.
   2: Responde parcialmente.
   3: Responde de forma objetiva e adequada.
   4: Responde integralmente com especificidade contextual.

2. ESTRUTURA / CLAREZA (peso 25%): Sequência lógica, concisão, explicação?
   0: Sem estrutura discernível; confusa.
   1: Estrutura precária; difícil de seguir.
   2: Estrutura básica; compreensível mas sem clareza.
   3: Estrutura clara; sequência lógica; concisa.
   4: Estrutura exemplar; fluidez, concisão, transições claras.

3. EVIDÊNCIAS E EXEMPLOS (peso 25%): Exemplos concretos, contribuição atribuível, resultado?
   0: Nenhum exemplo concreto; apenas generalidades.
   1: Exemplo vago; contribuição não atribuível; sem resultado.
   2: Exemplo parcial; contribuição mencionada mas sem métricas.
   3: Exemplo concreto; contribuição clara; resultado mencionado.
   4: Exemplo específico; contribuição atribuível; resultado quantificado.

4. PROFUNDIDADE TÉCNICA/SITUACIONAL (peso 20%): Raciocínio adequado ao cargo e nível?
   0: Raciocínio superficial; não adequado ao cargo/nível.
   1: Raciocínio básico; omite considerações relevantes.
   2: Raciocínio adequado; cobre pontos principais.
   3: Raciocínio aprofundado; antecipa complexidades.
   4: Raciocínio sofisticado; domínio e visão sistêmica.

REGRAS:
- Cada dimensão recebe 0-4; NA se não há resposta suficiente (trate como 0 mas marque na justificativa).
- Nota global (0-100) = média ponderada apenas das dimensões aplicáveis.
- Para cada dimensão: forneça 'score' (0-4), 'justification' (explicação com trechos literais da resposta), 'citations' (array de trechos exatos da resposta que sustentam a nota).
- Gere 'improvement_plan': lista de 3-5 ações concretas para melhorar nas dimensões mais baixas.
- NÃO invente evidências. Se não há trechos confiáveis, nota baixa e justificativa honesta.
- NÃO prometa probabilidade de aprovação nem afirme que a IA representa recrutador real.

Retorne JSON com:
{{
  "relevance": {{"score": 0-4, "justification": "...", "citations": ["trecho1", "trecho2"]}},
  "structure": {{"score": 0-4, "justification": "...", "citations": ["trecho1"]}},
  "evidence": {{"score": 0-4, "justification": "...", "citations": ["trecho1"]}},
  "depth": {{"score": 0-4, "justification": "...", "citations": ["trecho1"]}},
  "overall_score": 0-100,
  "improvement_plan": ["ação 1", "ação 2", "ação 3"]
}}
""".strip()


@router.post("", response_model=InterviewSimulationResponse, status_code=201)
def create_simulation(
    body: InterviewSimulationInput,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
    _rate_limit=Depends(api_rate_limit),
):
    """Create a new interview simulation."""
    job = None
    if body.job_id:
        job = db.scalar(select(Job).where(Job.id == body.job_id, Job.user_id == user.id))
        if not job:
            raise HTTPException(404, "Vaga não encontrada.")

    sim = InterviewSimulation(
        user_id=user.id,
        job_id=body.job_id,
        title=body.title,
        target_role=body.target_role,
        target_seniority=body.target_seniority,
        target_work_model=body.target_work_model,
        interview_type=body.interview_type,
        language=body.language,
        max_questions=body.max_questions,
        status="created",
        settings={"rubric_version": RUBRIC_VERSION},
    )
    db.add(sim)
    db.commit()
    db.refresh(sim)

    return _serialize_simulation(sim)


@router.get("", response_model=InterviewSimulationList)
def list_simulations(
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
    status: str | None = Query(None),
):
    """List all interview simulations for the current user."""
    query = select(InterviewSimulation).where(InterviewSimulation.user_id == user.id)
    if status:
        query = query.where(InterviewSimulation.status == status)
    query = query.order_by(InterviewSimulation.created_at.desc())

    sims = db.scalars(query).all()

    result = []
    for sim in sims:
        questions = db.scalars(
            select(InterviewQuestion)
            .where(InterviewQuestion.simulation_id == sim.id)
            .order_by(InterviewQuestion.index)
        ).all()
        responses = db.scalars(
            select(InterviewResponse)
            .where(InterviewResponse.simulation_id == sim.id)
            .order_by(InterviewResponse.question_index)
        ).all()
        feedback = db.scalar(
            select(InterviewFeedback).where(InterviewFeedback.simulation_id == sim.id)
        )
        result.append(_serialize_simulation(sim, questions, responses, feedback))

    return InterviewSimulationList(simulations=result)


@router.get("/{simulation_id}", response_model=InterviewSimulationResponse)
def get_simulation(
    simulation_id: str,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Get a specific interview simulation with all details."""
    sim = db.scalar(
        select(InterviewSimulation).where(
            InterviewSimulation.id == simulation_id,
            InterviewSimulation.user_id == user.id,
        )
    )
    if not sim:
        raise HTTPException(404, "Simulação não encontrada.")

    questions = db.scalars(
        select(InterviewQuestion)
        .where(InterviewQuestion.simulation_id == sim.id)
        .order_by(InterviewQuestion.index)
    ).all()
    responses = db.scalars(
        select(InterviewResponse)
        .where(InterviewResponse.simulation_id == sim.id)
        .order_by(InterviewResponse.question_index)
    ).all()
    feedback = db.scalar(select(InterviewFeedback).where(InterviewFeedback.simulation_id == sim.id))

    return _serialize_simulation(sim, questions, responses, feedback)


@router.patch("/{simulation_id}", response_model=InterviewSimulationResponse)
def update_simulation(
    simulation_id: str,
    body: InterviewSimulationUpdate,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
    _rate_limit=Depends(api_rate_limit),
):
    """Update a simulation (e.g., cancel)."""
    sim = db.scalar(
        select(InterviewSimulation).where(
            InterviewSimulation.id == simulation_id,
            InterviewSimulation.user_id == user.id,
        )
    )
    if not sim:
        raise HTTPException(404, "Simulação não encontrada.")

    if body.status is not None:
        if sim.status == "completed" and body.status != "completed":
            raise HTTPException(409, "Simulação concluída não pode ter status alterado.")
        sim.status = body.status
        if body.status == "cancelled" and not sim.completed_at:
            sim.completed_at = now()

    db.commit()
    db.refresh(sim)

    questions = db.scalars(
        select(InterviewQuestion)
        .where(InterviewQuestion.simulation_id == sim.id)
        .order_by(InterviewQuestion.index)
    ).all()
    responses = db.scalars(
        select(InterviewResponse)
        .where(InterviewResponse.simulation_id == sim.id)
        .order_by(InterviewResponse.question_index)
    ).all()
    feedback = db.scalar(select(InterviewFeedback).where(InterviewFeedback.simulation_id == sim.id))

    return _serialize_simulation(sim, questions, responses, feedback)


@router.delete("/{simulation_id}", status_code=204)
def delete_simulation(
    simulation_id: str,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Delete a simulation and all its data."""
    sim = db.scalar(
        select(InterviewSimulation).where(
            InterviewSimulation.id == simulation_id,
            InterviewSimulation.user_id == user.id,
        )
    )
    if not sim:
        raise HTTPException(404, "Simulação não encontrada.")

    db.delete(sim)
    db.commit()


@router.post("/{simulation_id}/start", response_model=InterviewSimulationStart)
def start_simulation(
    simulation_id: str,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
    _rate_limit=Depends(api_rate_limit),
):
    """Start a simulation - generates questions and returns the first one."""
    sim = db.scalar(
        select(InterviewSimulation).where(
            InterviewSimulation.id == simulation_id,
            InterviewSimulation.user_id == user.id,
        )
    )
    if not sim:
        raise HTTPException(404, "Simulação não encontrada.")

    if sim.status != "created":
        raise HTTPException(409, f"Simulação não pode ser iniciada (status: {sim.status}).")

    # Check AI consent
    from app.api.ai_consent import check_ai_consent

    if not check_ai_consent(db, user.id, "prepare_interview"):
        raise HTTPException(403, "Consentimento para preparação de entrevista não concedido.")

    job = None
    if sim.job_id:
        job = db.scalar(select(Job).where(Job.id == sim.job_id, Job.user_id == user.id))

    # Generate questions using AI
    context = _build_ai_context(db, user.id, sim, job)
    prompt = _generate_questions_prompt(sim, job)

    from app.ai.provider import Advice

    try:
        result = run_ai_gateway(db, user.id, "prepare_interview", prompt, context, Advice)
        # The gateway returns Advice object with body, citations, missing_information
        # Parse the body as JSON to get questions array
        import json

        questions_data = json.loads(result.body)
    except Exception:
        # Fallback to rule-based questions
        questions_data = _generate_fallback_questions(sim, job)

    # Save questions
    questions = []
    for q_data in questions_data:
        if isinstance(q_data, dict):
            q = InterviewQuestion(
                user_id=user.id,
                simulation_id=sim.id,
                index=q_data.get("index", len(questions)),
                question_type=q_data.get("question_type", "mixed"),
                question_text=q_data.get("question_text", ""),
                expected_topics=q_data.get("expected_topics", []),
                difficulty=q_data.get("difficulty", "medium"),
            )
            db.add(q)
            questions.append(q)

    # Update simulation
    sim.status = "in_progress"
    sim.started_at = now()
    sim.current_question_index = 0
    db.commit()

    # Refresh to get IDs
    for q in questions:
        db.refresh(q)

    first_question = questions[0] if questions else None

    return InterviewSimulationStart(
        simulation=_serialize_simulation(sim, questions, [], None),
        current_question=_serialize_question(first_question) if first_question else None,
    )


@router.post("/{simulation_id}/respond", response_model=InterviewSimulationRespond)
def respond_to_question(
    simulation_id: str,
    body: InterviewResponseInput,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
    _rate_limit=Depends(api_rate_limit),
):
    """Submit a response to the current question."""
    sim = db.scalar(
        select(InterviewSimulation).where(
            InterviewSimulation.id == simulation_id,
            InterviewSimulation.user_id == user.id,
        )
    )
    if not sim:
        raise HTTPException(404, "Simulação não encontrada.")

    if sim.status != "in_progress":
        raise HTTPException(409, f"Simulação não está em andamento (status: {sim.status}).")

    # Get current question
    current_idx = sim.current_question_index
    question = db.scalar(
        select(InterviewQuestion).where(
            InterviewQuestion.simulation_id == sim.id,
            InterviewQuestion.index == current_idx,
        )
    )
    if not question:
        raise HTTPException(404, "Pergunta atual não encontrada.")

    # Save response
    response = InterviewResponse(
        user_id=user.id,
        simulation_id=sim.id,
        question_id=question.id,
        question_index=current_idx,
        response_text=body.response_text,
        responded_at=now(),
    )
    db.add(response)

    # Move to next question
    sim.current_question_index += 1

    # Check if complete
    q_count = db.scalars(
        select(InterviewQuestion.id).where(InterviewQuestion.simulation_id == sim.id)
    )
    q_count = len(list(q_count))

    is_complete = sim.current_question_index >= q_count

    if is_complete:
        sim.status = "completed"
        sim.completed_at = now()

    db.commit()
    db.refresh(response)

    # Get next question if not complete
    next_question = None
    if not is_complete:
        next_question = db.scalar(
            select(InterviewQuestion).where(
                InterviewQuestion.simulation_id == sim.id,
                InterviewQuestion.index == sim.current_question_index,
            )
        )

    # Get all questions and responses for serialization
    questions = db.scalars(
        select(InterviewQuestion)
        .where(InterviewQuestion.simulation_id == sim.id)
        .order_by(InterviewQuestion.index)
    ).all()
    responses = db.scalars(
        select(InterviewResponse)
        .where(InterviewResponse.simulation_id == sim.id)
        .order_by(InterviewResponse.question_index)
    ).all()

    return InterviewSimulationRespond(
        simulation=_serialize_simulation(sim, questions, responses, None),
        current_question=_serialize_question(next_question) if next_question else None,
        is_complete=is_complete,
    )


@router.post("/{simulation_id}/finish", response_model=InterviewSimulationResponse)
def finish_simulation(
    simulation_id: str,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
    _rate_limit=Depends(api_rate_limit),
):
    """Complete the simulation and generate feedback."""
    sim = db.scalar(
        select(InterviewSimulation).where(
            InterviewSimulation.id == simulation_id,
            InterviewSimulation.user_id == user.id,
        )
    )
    if not sim:
        raise HTTPException(404, "Simulação não encontrada.")

    if sim.status != "completed":
        raise HTTPException(409, "Simulação deve estar concluída para gerar feedback.")

    # Check if feedback already exists
    existing_feedback = db.scalar(
        select(InterviewFeedback).where(InterviewFeedback.simulation_id == sim.id)
    )
    if existing_feedback:
        questions = db.scalars(
            select(InterviewQuestion)
            .where(InterviewQuestion.simulation_id == sim.id)
            .order_by(InterviewQuestion.index)
        ).all()
        responses = db.scalars(
            select(InterviewResponse)
            .where(InterviewResponse.simulation_id == sim.id)
            .order_by(InterviewResponse.question_index)
        ).all()
        return _serialize_simulation(sim, questions, responses, existing_feedback)

    # Check AI consent for career_coach (used for feedback)
    from app.api.ai_consent import check_ai_consent

    if not check_ai_consent(db, user.id, "career_coach"):
        raise HTTPException(403, "Consentimento para coaching de carreira não concedido.")

    job = None
    if sim.job_id:
        job = db.scalar(select(Job).where(Job.id == sim.job_id, Job.user_id == user.id))

    questions = db.scalars(
        select(InterviewQuestion)
        .where(InterviewQuestion.simulation_id == sim.id)
        .order_by(InterviewQuestion.index)
    ).all()
    responses = db.scalars(
        select(InterviewResponse)
        .where(InterviewResponse.simulation_id == sim.id)
        .order_by(InterviewResponse.question_index)
    ).all()

    if not questions or not responses:
        raise HTTPException(400, "Simulação sem perguntas ou respostas.")

    # Generate feedback using AI
    prompt = _generate_feedback_prompt(sim, job, questions, responses)
    context = _build_ai_context(db, user.id, sim, job)

    from app.ai.provider import Advice

    try:
        gateway = get_gateway(db)
        spec = AITaskSpec(
            kind="career_coach",
            instruction=prompt,
            context=context,
            schema=Advice,
            user_id=user.id,
        )
        result = gateway.execute(spec)
        feedback_data = result.output
        ai_usage_id = None  # Would need to query AIUsage to get this
        model_used = (
            result.output.model if hasattr(result.output, "model") else gateway.cfg.ai_model
        )
        prompt_version = PROMPT_VERSION
    except Exception:
        # Fallback to rule-based feedback
        feedback_data = _generate_fallback_feedback(questions, responses)
        ai_usage_id = None
        model_used = "rules"
        prompt_version = "fallback"

    # Calculate overall score
    dims = ["relevance", "structure", "evidence", "depth"]
    total_weight = 0
    weighted_sum = 0
    for dim in dims:
        weight = RUBRIC_WEIGHTS[dim]
        score = feedback_data.get(dim, {}).get("score", 0)
        weighted_sum += weight * (score / 4.0) * 100
        total_weight += weight
    overall_score = int(round(weighted_sum / total_weight)) if total_weight > 0 else None

    # Save feedback
    feedback = InterviewFeedback(
        user_id=user.id,
        simulation_id=sim.id,
        relevance_score=feedback_data.get("relevance", {}).get("score", 0),
        structure_score=feedback_data.get("structure", {}).get("score", 0),
        evidence_score=feedback_data.get("evidence", {}).get("score", 0),
        depth_score=feedback_data.get("depth", {}).get("score", 0),
        overall_score=overall_score,
        relevance_justification=feedback_data.get("relevance", {}).get("justification", ""),
        structure_justification=feedback_data.get("structure", {}).get("justification", ""),
        evidence_justification=feedback_data.get("evidence", {}).get("justification", ""),
        depth_justification=feedback_data.get("depth", {}).get("justification", ""),
        citations={
            "relevance": feedback_data.get("relevance", {}).get("citations", []),
            "structure": feedback_data.get("structure", {}).get("citations", []),
            "evidence": feedback_data.get("evidence", {}).get("citations", []),
            "depth": feedback_data.get("depth", {}).get("citations", []),
        },
        improvement_plan=feedback_data.get("improvement_plan", []),
        rubric_version=RUBRIC_VERSION,
        model_used=model_used,
        prompt_version=prompt_version,
        ai_usage_id=ai_usage_id,
    )
    db.add(feedback)
    db.commit()
    db.refresh(feedback)

    return _serialize_simulation(sim, questions, responses, feedback)


def _generate_fallback_questions(simulation: InterviewSimulation, job: Job | None) -> list[dict]:
    """Generate fallback questions when AI is unavailable."""
    questions = []
    q_types = ["behavioral", "technical", "situational"]

    base_questions = {
        "behavioral": [
            "Conte sobre um desafio técnico significativo que você enfrentou e como o resolveu.",
            "Descreva uma situação em que você teve que aprender uma nova tecnologia rapidamente.",
            "Como você lida com feedback crítico sobre seu trabalho?",
        ],
        "technical": [
            "Explique como você arquitetaria uma solução para [problema relevante da vaga].",
            "Como você faria debug de um problema de performance em produção?",
            "Descreva sua experiência com [tecnologia principal da vaga].",
        ],
        "situational": [
            "Como você priorizaria tarefas se recebesse demandas urgentes de múltiplos stakeholders?",
            "Se descobrir um bug crítico às vésperas de um deploy, o que faria?",
            "Como você abordaria a refatoração de um sistema legado sem quebrar funcionalidades?",
        ],
    }

    for i in range(simulation.max_questions):
        q_type = (
            q_types[i % len(q_types)]
            if simulation.interview_type == "mixed"
            else simulation.interview_type
        )
        type_questions = base_questions.get(q_type, base_questions["behavioral"])
        q_text = type_questions[i % len(type_questions)]

        questions.append(
            {
                "index": i,
                "question_type": q_type,
                "question_text": q_text,
                "expected_topics": [simulation.target_role, q_type],
                "difficulty": "medium" if i < 2 else "hard",
            }
        )

    return questions


def _generate_fallback_feedback(
    questions: list[InterviewQuestion], responses: list[InterviewResponse]
) -> dict:
    """Generate basic fallback feedback when AI is unavailable."""
    feedback = {}
    for dim in ["relevance", "structure", "evidence", "depth"]:
        feedback[dim] = {
            "score": 2,  # Neutral score
            "justification": f"Avaliação automática indisponível. {RUBRIC_DESCRIPTORS[dim][2]}",
            "citations": [],
        }
    feedback["improvement_plan"] = [
        "Pratique a estrutura STAR (Situação, Tarefa, Ação, Resultado) para respostas comportamentais.",
        "Prepare exemplos concretos com métricas para suas principais competências técnicas.",
        "Estude os fundamentos técnicos da vaga alvo e prepare-se para explicar trade-offs.",
        "Simule entrevistas com colegas ou mentores para ganhar confiança.",
    ]
    return feedback
