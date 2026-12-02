from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import CareerGap, CareerGoal, Evidence, Job, JobRequirement, ProfileSkill, now
from app.schemas import (
    CareerGapCompute,
    CareerGapFilters,
    CareerGapResponse,
)
from app.security import api_rate_limit, current_user

router = APIRouter(prefix="/career-gap", tags=["career-gap"])


# Default weights per formula version v1
DEFAULT_WEIGHTS = {
    "frequency": 0.30,  # how often skill appears in job requirements
    "criticality": 0.30,  # mandatory vs nice-to-have
    "distance": 0.25,  # required_level - user_level
    "feasibility": 0.15,  # learning feasibility
}


def normalize_skill(name: str) -> str:
    """Normalize skill name for comparison."""
    return name.strip().lower()


def get_user_skill_level(db: Session, user_id: str, skill_name: str) -> tuple[int, str]:
    """Get user's skill level and evidence status for a skill."""
    norm = normalize_skill(skill_name)
    skill = db.scalar(
        select(ProfileSkill).where(
            ProfileSkill.user_id == user_id,
            ProfileSkill.normalized == norm,
        )
    )
    if not skill:
        return 0, "not_informed"

    # Check evidence
    evidence = db.scalar(select(Evidence).where(Evidence.skill_id == skill.id).limit(1))
    if evidence:
        return skill.level, "with_evidence"
    return skill.level, "declared"


def compute_feasibility(skill_name: str, user_level: int, required_level: int) -> float:
    """Estimate learning feasibility (0-1).
    Simplified heuristic based on skill category and distance."""
    # In a real implementation, this could use a knowledge graph or ML model
    # For now, use a simple heuristic
    distance = max(0, required_level - user_level)
    if distance == 0:
        return 1.0
    # Harder skills (lowercase heuristics)
    hard_keywords = ["kubernetes", "aws", "gcp", "azure", "terraform", "spark", "kafka"]
    is_hard = any(k in skill_name.lower() for k in hard_keywords)
    base = 0.7 if not is_hard else 0.5
    return max(0.1, base - (distance * 0.15))


def get_relevant_jobs(
    db: Session,
    user_id: str,
    filters: CareerGapFilters | None,
) -> list[Job]:
    """Get jobs matching the filters for gap analysis."""
    query = select(Job).where(Job.archived_at.is_(None))

    if filters:
        if filters.target_role:
            query = query.where(Job.title.ilike(f"%{filters.target_role}%"))
        if filters.target_seniority and filters.target_seniority != "unknown":
            query = query.where(Job.seniority == filters.target_seniority)
        if filters.target_work_model and filters.target_work_model != "unknown":
            query = query.where(Job.work_model == filters.target_work_model)
        if filters.target_location:
            query = query.where(Job.location.ilike(f"%{filters.target_location}%"))
        if filters.time_window_days:
            cutoff = now() - timedelta(days=filters.time_window_days)
            query = query.where(Job.created_at >= cutoff)

    # Order by most recent first
    query = query.order_by(Job.created_at.desc())
    return db.scalars(query).all()


def analyze_gaps(
    db: Session,
    user_id: str,
    jobs: list[Job],
    min_jobs_threshold: int,
    weights: dict | None = None,
) -> tuple[list, list, int, bool, str | None]:
    """Analyze skill gaps from job requirements."""
    if len(jobs) < min_jobs_threshold:
        return (
            [],
            [],
            len(jobs),
            False,
            f"Amostra insuficiente: {len(jobs)} vagas (mínimo {min_jobs_threshold})",
        )

    weights = weights or DEFAULT_WEIGHTS

    # Collect all requirements from jobs
    job_ids = [j.id for j in jobs]
    requirements = db.scalars(
        select(JobRequirement).where(JobRequirement.job_id.in_(job_ids))
    ).all()

    # Aggregate by normalized skill
    skill_stats: dict[str, dict] = {}
    for req in requirements:
        norm = normalize_skill(req.skill)
        if norm not in skill_stats:
            skill_stats[norm] = {
                "skill": req.skill,
                "frequency": 0,
                "mandatory_count": 0,
                "total_count": 0,
            }
        skill_stats[norm]["frequency"] += 1
        skill_stats[norm]["total_count"] += 1
        if req.mandatory:
            skill_stats[norm]["mandatory_count"] += 1

    # Calculate metrics for each skill
    dimensions = []
    gaps = []

    for norm, stats in skill_stats.items():
        skill_name = stats["skill"]
        frequency = stats["frequency"] / len(jobs)  # 0-1
        criticality = stats["mandatory_count"] / stats["total_count"]  # 0-1

        user_level, evidence_status = get_user_skill_level(db, user_id, skill_name)
        # Estimate required level based on frequency and criticality
        required_level = min(5, max(1, int(1 + frequency * 4 + criticality * 2)))

        distance = max(0, required_level - user_level)
        coverage = 1.0 - (distance / 5.0) if required_level > 0 else 1.0
        feasibility = compute_feasibility(skill_name, user_level, required_level)

        # Priority score (higher = more important gap)
        priority = (
            weights["frequency"] * frequency
            + weights["criticality"] * criticality
            + weights["distance"] * (distance / 5.0)
            + weights["feasibility"] * (1.0 - feasibility)
        )

        dimensions.append(
            {
                "name": skill_name,
                "coverage": round(coverage, 2),
                "required_level": required_level,
                "user_level": user_level,
                "evidence_status": evidence_status,
                "job_count": stats["frequency"],
            }
        )

        if distance > 0:
            gaps.append(
                {
                    "skill": skill_name,
                    "priority": round(priority, 3),
                    "frequency": round(frequency, 2),
                    "criticality": round(criticality, 2),
                    "distance": distance,
                    "feasibility": round(feasibility, 2),
                    "suggested_actions": [
                        f"Estudar {skill_name} (nível alvo: {required_level})",
                        "Praticar com projetos reais",
                        "Buscar certificação ou curso reconhecido",
                    ],
                }
            )

    # Sort gaps by priority descending
    gaps.sort(key=lambda x: x["priority"], reverse=True)

    return dimensions, gaps, len(jobs), True, None


@router.post("/compute", response_model=CareerGapResponse)
def compute_gap(
    body: CareerGapCompute,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
    _rate_limit=Depends(api_rate_limit),
):
    """Compute career gap analysis for the active goal or specified goal."""
    # Determine which goal to use
    if body.goal_id:
        goal = db.scalar(
            select(CareerGoal).where(
                CareerGoal.id == body.goal_id,
                CareerGoal.user_id == user.id,
            )
        )
        if not goal:
            raise HTTPException(404, "Objetivo não encontrado.")
    else:
        # Use active goal
        if not user.active_goal_id:
            raise HTTPException(404, "Nenhum objetivo ativo. Crie ou ative um objetivo primeiro.")
        goal = db.get(CareerGoal, user.active_goal_id)
        if not goal or goal.user_id != user.id:
            raise HTTPException(404, "Objetivo ativo não encontrado.")

    # Check for existing gap analysis
    if not body.force_recompute:
        existing = db.scalar(
            select(CareerGap)
            .where(CareerGap.goal_id == goal.id, CareerGap.user_id == user.id)
            .order_by(CareerGap.created_at.desc())
        )
        if existing and not body.filters:  # Only return cached if no custom filters
            return CareerGapResponse(
                id=existing.id,
                goal_id=existing.goal_id,
                target_role=existing.target_role,
                target_seniority=existing.target_seniority,
                target_work_model=existing.target_work_model,
                target_location=existing.target_location,
                time_window_days=existing.time_window_days,
                min_jobs_threshold=existing.min_jobs_threshold,
                formula_version=existing.formula_version,
                weights=existing.weights,
                dimensions=existing.dimensions,
                gaps=existing.gaps,
                job_sample_size=existing.job_sample_size,
                sufficient_sample=existing.sufficient_sample,
                status=existing.status,
                error_message=existing.error_message,
                version=existing.version,
                created_at=existing.created_at.isoformat(),
            )

    # Prepare filters
    filters = body.filters or CareerGapFilters(
        target_role=goal.target_role,
        target_seniority=goal.target_seniority,
        target_work_model=goal.target_work_model,
        target_location=goal.target_location,
    )

    # Get relevant jobs
    jobs = get_relevant_jobs(db, user.id, filters)

    # Analyze gaps
    dimensions, gaps, job_sample_size, sufficient_sample, error = analyze_gaps(
        db, user.id, jobs, filters.min_jobs_threshold
    )

    # Save analysis
    gap_analysis = CareerGap(
        user_id=user.id,
        goal_id=goal.id,
        target_role=filters.target_role,
        target_seniority=filters.target_seniority,
        target_work_model=filters.target_work_model,
        target_location=filters.target_location,
        time_window_days=filters.time_window_days,
        min_jobs_threshold=filters.min_jobs_threshold,
        formula_version="v1",
        weights=DEFAULT_WEIGHTS,
        dimensions=dimensions,
        gaps=gaps,
        job_sample_size=job_sample_size,
        sufficient_sample=sufficient_sample,
        status="completed" if sufficient_sample else "insufficient_sample",
        error_message=error,
    )
    db.add(gap_analysis)
    db.commit()
    db.refresh(gap_analysis)

    return CareerGapResponse(
        id=gap_analysis.id,
        goal_id=gap_analysis.goal_id,
        target_role=gap_analysis.target_role,
        target_seniority=gap_analysis.target_seniority,
        target_work_model=gap_analysis.target_work_model,
        target_location=gap_analysis.target_location,
        time_window_days=gap_analysis.time_window_days,
        min_jobs_threshold=gap_analysis.min_jobs_threshold,
        formula_version=gap_analysis.formula_version,
        weights=gap_analysis.weights,
        dimensions=gap_analysis.dimensions,
        gaps=gap_analysis.gaps,
        job_sample_size=gap_analysis.job_sample_size,
        sufficient_sample=gap_analysis.sufficient_sample,
        status=gap_analysis.status,
        error_message=gap_analysis.error_message,
        version=gap_analysis.version,
        created_at=gap_analysis.created_at.isoformat(),
    )


@router.get("/{gap_id}", response_model=CareerGapResponse)
def get_gap(
    gap_id: str,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Get a specific career gap analysis."""
    gap = db.scalar(select(CareerGap).where(CareerGap.id == gap_id, CareerGap.user_id == user.id))
    if not gap:
        raise HTTPException(404, "Análise de gap não encontrada.")

    return CareerGapResponse(
        id=gap.id,
        goal_id=gap.goal_id,
        target_role=gap.target_role,
        target_seniority=gap.target_seniority,
        target_work_model=gap.target_work_model,
        target_location=gap.target_location,
        time_window_days=gap.time_window_days,
        min_jobs_threshold=gap.min_jobs_threshold,
        formula_version=gap.formula_version,
        weights=gap.weights,
        dimensions=gap.dimensions,
        gaps=gap.gaps,
        job_sample_size=gap.job_sample_size,
        sufficient_sample=gap.sufficient_sample,
        status=gap.status,
        error_message=gap.error_message,
        version=gap.version,
        created_at=gap.created_at.isoformat(),
    )


@router.get("", response_model=list[CareerGapResponse])
def list_gaps(
    goal_id: str | None = Query(None),
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """List career gap analyses for the user (optionally filtered by goal)."""
    query = (
        select(CareerGap).where(CareerGap.user_id == user.id).order_by(CareerGap.created_at.desc())
    )
    if goal_id:
        query = query.where(CareerGap.goal_id == goal_id)

    gaps = db.scalars(query).all()
    return [
        CareerGapResponse(
            id=g.id,
            goal_id=g.goal_id,
            target_role=g.target_role,
            target_seniority=g.target_seniority,
            target_work_model=g.target_work_model,
            target_location=g.target_location,
            time_window_days=g.time_window_days,
            min_jobs_threshold=g.min_jobs_threshold,
            formula_version=g.formula_version,
            weights=g.weights,
            dimensions=g.dimensions,
            gaps=g.gaps,
            job_sample_size=g.job_sample_size,
            sufficient_sample=g.sufficient_sample,
            status=g.status,
            error_message=g.error_message,
            version=g.version,
            created_at=g.created_at.isoformat(),
        )
        for g in gaps
    ]


@router.delete("/{gap_id}", status_code=204)
def delete_gap(
    gap_id: str,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Delete a career gap analysis."""
    gap = db.scalar(select(CareerGap).where(CareerGap.id == gap_id, CareerGap.user_id == user.id))
    if not gap:
        raise HTTPException(404, "Análise de gap não encontrada.")

    db.delete(gap)
    db.commit()
