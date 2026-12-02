from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import CareerGoal, CareerPlan, CareerPlanMilestone, now
from app.schemas import (
    CareerPlanInput,
    CareerPlanMilestoneInput,
    CareerPlanMilestoneResponse,
    CareerPlanMilestoneUpdate,
    CareerPlanResponse,
    CareerPlanUpdate,
)
from app.security import api_rate_limit, current_user

router = APIRouter(prefix="/career-plans", tags=["career-plans"])


def _serialize_milestone(m: CareerPlanMilestone) -> CareerPlanMilestoneResponse:
    return CareerPlanMilestoneResponse(
        id=m.id,
        plan_id=m.plan_id,
        title=m.title,
        description=m.description,
        order=m.order,
        depends_on=m.depends_on,
        estimated_weeks=m.estimated_weeks,
        start_week=m.start_week,
        target_date=m.target_date.isoformat() if m.target_date else None,
        completion_criteria=m.completion_criteria,
        resources=m.resources,
        status=m.status,
        completed_at=m.completed_at.isoformat() if m.completed_at else None,
        evidence_id=m.evidence_id,
        version=m.version,
        created_at=m.created_at.isoformat(),
    )


def _serialize_plan(
    p: CareerPlan, milestones: list[CareerPlanMilestone] | None = None
) -> CareerPlanResponse:
    if milestones is None:
        milestones = []
    return CareerPlanResponse(
        id=p.id,
        goal_id=p.goal_id,
        title=p.title,
        description=p.description,
        horizon_weeks=p.horizon_weeks,
        hours_per_week=p.hours_per_week,
        budget=p.budget,
        status=p.status,
        started_at=p.started_at.isoformat() if p.started_at else None,
        completed_at=p.completed_at.isoformat() if p.completed_at else None,
        version=p.version,
        created_at=p.created_at.isoformat(),
        milestones=[_serialize_milestone(m) for m in milestones],
    )


def _check_circular_dependency(
    milestones: list[CareerPlanMilestone], milestone_id: str, new_depends_on: list[str]
) -> bool:
    """Check if adding dependencies would create a circular reference."""
    # Build adjacency list
    adj = {m.id: m.depends_on for m in milestones}
    adj[milestone_id] = new_depends_on

    # DFS cycle detection
    visited = set()
    rec_stack = set()

    def dfs(node: str) -> bool:
        visited.add(node)
        rec_stack.add(node)
        for dep in adj.get(node, []):
            if dep not in visited:
                if dfs(dep):
                    return True
            elif dep in rec_stack:
                return True
        rec_stack.remove(node)
        return False

    return dfs(milestone_id)


@router.post("", response_model=CareerPlanResponse, status_code=201)
def create_plan(
    body: CareerPlanInput,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
    _rate_limit=Depends(api_rate_limit),
):
    """Create a new career plan for a goal."""
    # Verify goal exists and belongs to user
    goal = db.scalar(
        select(CareerGoal).where(CareerGoal.id == body.goal_id, CareerGoal.user_id == user.id)
    )
    if not goal:
        raise HTTPException(404, "Objetivo não encontrado.")

    # Check if plan already exists for this goal
    existing = db.scalar(
        select(CareerPlan).where(CareerPlan.goal_id == body.goal_id, CareerPlan.user_id == user.id)
    )
    if existing:
        raise HTTPException(409, "Já existe um plano para este objetivo.")

    plan = CareerPlan(
        user_id=user.id,
        goal_id=body.goal_id,
        title=body.title,
        description=body.description,
        horizon_weeks=body.horizon_weeks,
        hours_per_week=body.hours_per_week,
        budget=body.budget,
        status="draft",
    )
    db.add(plan)
    db.commit()
    db.refresh(plan)

    return _serialize_plan(plan)


@router.get("/{plan_id}", response_model=CareerPlanResponse)
def get_plan(
    plan_id: str,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Get a career plan with its milestones."""
    plan = db.scalar(
        select(CareerPlan).where(CareerPlan.id == plan_id, CareerPlan.user_id == user.id)
    )
    if not plan:
        raise HTTPException(404, "Plano não encontrado.")

    milestones = db.scalars(
        select(CareerPlanMilestone)
        .where(CareerPlanMilestone.plan_id == plan_id, CareerPlanMilestone.user_id == user.id)
        .order_by(CareerPlanMilestone.order)
    ).all()

    return _serialize_plan(plan, milestones)


@router.get("", response_model=list[CareerPlanResponse])
def list_plans(
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """List all career plans for the current user."""
    plans = db.scalars(
        select(CareerPlan)
        .where(CareerPlan.user_id == user.id)
        .order_by(CareerPlan.created_at.desc())
    ).all()

    result = []
    for plan in plans:
        milestones = db.scalars(
            select(CareerPlanMilestone)
            .where(CareerPlanMilestone.plan_id == plan.id, CareerPlanMilestone.user_id == user.id)
            .order_by(CareerPlanMilestone.order)
        ).all()
        result.append(_serialize_plan(plan, milestones))

    return result


@router.patch("/{plan_id}", response_model=CareerPlanResponse)
def update_plan(
    plan_id: str,
    body: CareerPlanUpdate,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
    _rate_limit=Depends(api_rate_limit),
):
    """Update a career plan."""
    plan = db.scalar(
        select(CareerPlan).where(CareerPlan.id == plan_id, CareerPlan.user_id == user.id)
    )
    if not plan:
        raise HTTPException(404, "Plano não encontrado.")

    if body.version != plan.version:
        raise HTTPException(
            409, "Plano foi alterado por outro processo. Recarregue e tente novamente."
        )

    if body.title is not None:
        plan.title = body.title
    if body.description is not None:
        plan.description = body.description
    if body.horizon_weeks is not None:
        plan.horizon_weeks = body.horizon_weeks
    if body.hours_per_week is not None:
        plan.hours_per_week = body.hours_per_week
    if body.budget is not None:
        plan.budget = body.budget
    if body.status is not None:
        old_status = plan.status
        plan.status = body.status
        if body.status == "active" and old_status != "active":
            plan.started_at = now()
        elif body.status == "completed" and old_status != "completed":
            plan.completed_at = now()

    plan.version += 1
    db.commit()
    db.refresh(plan)

    milestones = db.scalars(
        select(CareerPlanMilestone)
        .where(CareerPlanMilestone.plan_id == plan_id, CareerPlanMilestone.user_id == user.id)
        .order_by(CareerPlanMilestone.order)
    ).all()

    return _serialize_plan(plan, milestones)


@router.delete("/{plan_id}", status_code=204)
def delete_plan(
    plan_id: str,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Delete a career plan and all its milestones."""
    plan = db.scalar(
        select(CareerPlan).where(CareerPlan.id == plan_id, CareerPlan.user_id == user.id)
    )
    if not plan:
        raise HTTPException(404, "Plano não encontrado.")

    db.delete(plan)
    db.commit()


# Milestone endpoints


@router.post("/{plan_id}/milestones", response_model=CareerPlanMilestoneResponse, status_code=201)
def create_milestone(
    plan_id: str,
    body: CareerPlanMilestoneInput,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
    _rate_limit=Depends(api_rate_limit),
):
    """Add a milestone to a career plan."""
    plan = db.scalar(
        select(CareerPlan).where(CareerPlan.id == plan_id, CareerPlan.user_id == user.id)
    )
    if not plan:
        raise HTTPException(404, "Plano não encontrado.")

    # Verify dependencies exist in this plan
    existing_milestones = db.scalars(
        select(CareerPlanMilestone).where(
            CareerPlanMilestone.plan_id == plan_id, CareerPlanMilestone.user_id == user.id
        )
    ).all()
    existing_ids = {m.id for m in existing_milestones}
    for dep_id in body.depends_on:
        if dep_id not in existing_ids:
            raise HTTPException(400, f"Dependência {dep_id} não existe neste plano.")

    # Check circular dependency
    if _check_circular_dependency(existing_milestones, "new", body.depends_on):
        raise HTTPException(400, "Dependência criaria referência circular.")

    # Calculate start_week if not provided
    start_week = body.start_week
    if start_week is None and body.depends_on:
        # Start after the latest dependency ends
        max_end = 0
        for m in existing_milestones:
            if m.id in body.depends_on:
                end = (m.start_week or 0) + m.estimated_weeks
                max_end = max(max_end, end)
        start_week = max_end

    milestone = CareerPlanMilestone(
        user_id=user.id,
        plan_id=plan_id,
        title=body.title,
        description=body.description,
        order=body.order,
        depends_on=body.depends_on,
        estimated_weeks=body.estimated_weeks,
        start_week=start_week,
        target_date=body.target_date,
        completion_criteria=body.completion_criteria,
        resources=[r.model_dump(mode="json") for r in body.resources],
        status="pending",
    )
    db.add(milestone)
    db.commit()
    db.refresh(milestone)

    return _serialize_milestone(milestone)


@router.get("/{plan_id}/milestones", response_model=list[CareerPlanMilestoneResponse])
def list_milestones(
    plan_id: str,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """List all milestones for a career plan."""
    plan = db.scalar(
        select(CareerPlan).where(CareerPlan.id == plan_id, CareerPlan.user_id == user.id)
    )
    if not plan:
        raise HTTPException(404, "Plano não encontrado.")

    milestones = db.scalars(
        select(CareerPlanMilestone)
        .where(CareerPlanMilestone.plan_id == plan_id, CareerPlanMilestone.user_id == user.id)
        .order_by(CareerPlanMilestone.order)
    ).all()

    return [_serialize_milestone(m) for m in milestones]


@router.get("/{plan_id}/milestones/{milestone_id}", response_model=CareerPlanMilestoneResponse)
def get_milestone(
    plan_id: str,
    milestone_id: str,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Get a specific milestone."""
    plan = db.scalar(
        select(CareerPlan).where(CareerPlan.id == plan_id, CareerPlan.user_id == user.id)
    )
    if not plan:
        raise HTTPException(404, "Plano não encontrado.")

    milestone = db.scalar(
        select(CareerPlanMilestone).where(
            CareerPlanMilestone.id == milestone_id,
            CareerPlanMilestone.plan_id == plan_id,
            CareerPlanMilestone.user_id == user.id,
        )
    )
    if not milestone:
        raise HTTPException(404, "Marco não encontrado.")

    return _serialize_milestone(milestone)


@router.patch("/{plan_id}/milestones/{milestone_id}", response_model=CareerPlanMilestoneResponse)
def update_milestone(
    plan_id: str,
    milestone_id: str,
    body: CareerPlanMilestoneUpdate,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
    _rate_limit=Depends(api_rate_limit),
):
    """Update a milestone."""
    plan = db.scalar(
        select(CareerPlan).where(CareerPlan.id == plan_id, CareerPlan.user_id == user.id)
    )
    if not plan:
        raise HTTPException(404, "Plano não encontrado.")

    milestone = db.scalar(
        select(CareerPlanMilestone).where(
            CareerPlanMilestone.id == milestone_id,
            CareerPlanMilestone.plan_id == plan_id,
            CareerPlanMilestone.user_id == user.id,
        )
    )
    if not milestone:
        raise HTTPException(404, "Marco não encontrado.")

    if body.version != milestone.version:
        raise HTTPException(
            409, "Marco foi alterado por outro processo. Recarregue e tente novamente."
        )

    # Check dependencies if being updated
    if body.depends_on is not None:
        existing_milestones = db.scalars(
            select(CareerPlanMilestone).where(
                CareerPlanMilestone.plan_id == plan_id, CareerPlanMilestone.user_id == user.id
            )
        ).all()
        existing_ids = {m.id for m in existing_milestones}
        for dep_id in body.depends_on:
            if dep_id not in existing_ids:
                raise HTTPException(400, f"Dependência {dep_id} não existe neste plano.")

        if _check_circular_dependency(existing_milestones, milestone_id, body.depends_on):
            raise HTTPException(400, "Dependência criaria referência circular.")
        milestone.depends_on = body.depends_on

    if body.title is not None:
        milestone.title = body.title
    if body.description is not None:
        milestone.description = body.description
    if body.order is not None:
        milestone.order = body.order
    if body.estimated_weeks is not None:
        milestone.estimated_weeks = body.estimated_weeks
    if body.start_week is not None:
        milestone.start_week = body.start_week
    if body.target_date is not None:
        milestone.target_date = body.target_date
    if body.completion_criteria is not None:
        milestone.completion_criteria = body.completion_criteria
    if body.resources is not None:
        milestone.resources = [r.model_dump(mode="json") for r in body.resources]
    if body.status is not None:
        old_status = milestone.status
        milestone.status = body.status
        if body.status == "completed" and old_status != "completed":
            milestone.completed_at = now()

    milestone.version += 1
    db.commit()
    db.refresh(milestone)

    return _serialize_milestone(milestone)


@router.delete("/{plan_id}/milestones/{milestone_id}", status_code=204)
def delete_milestone(
    plan_id: str,
    milestone_id: str,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Delete a milestone."""
    plan = db.scalar(
        select(CareerPlan).where(CareerPlan.id == plan_id, CareerPlan.user_id == user.id)
    )
    if not plan:
        raise HTTPException(404, "Plano não encontrado.")

    milestone = db.scalar(
        select(CareerPlanMilestone).where(
            CareerPlanMilestone.id == milestone_id,
            CareerPlanMilestone.plan_id == plan_id,
            CareerPlanMilestone.user_id == user.id,
        )
    )
    if not milestone:
        raise HTTPException(404, "Marco não encontrado.")

    # Check if other milestones depend on this one
    other_milestones = db.scalars(
        select(CareerPlanMilestone).where(
            CareerPlanMilestone.plan_id == plan_id,
            CareerPlanMilestone.user_id == user.id,
            CareerPlanMilestone.id != milestone_id,
        )
    ).all()
    for m in other_milestones:
        if milestone_id in m.depends_on:
            raise HTTPException(
                409, f"Marco {m.title} depende deste. Remova a dependência primeiro."
            )

    db.delete(milestone)
    db.commit()


@router.post(
    "/{plan_id}/milestones/{milestone_id}/complete", response_model=CareerPlanMilestoneResponse
)
def complete_milestone(
    plan_id: str,
    milestone_id: str,
    evidence_id: str | None = None,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
    _rate_limit=Depends(api_rate_limit),
):
    """Mark a milestone as completed."""
    plan = db.scalar(
        select(CareerPlan).where(CareerPlan.id == plan_id, CareerPlan.user_id == user.id)
    )
    if not plan:
        raise HTTPException(404, "Plano não encontrado.")

    milestone = db.scalar(
        select(CareerPlanMilestone).where(
            CareerPlanMilestone.id == milestone_id,
            CareerPlanMilestone.plan_id == plan_id,
            CareerPlanMilestone.user_id == user.id,
        )
    )
    if not milestone:
        raise HTTPException(404, "Marco não encontrado.")

    if milestone.status == "completed":
        raise HTTPException(409, "Marco já foi concluído.")

    milestone.status = "completed"
    milestone.completed_at = now()
    if evidence_id:
        milestone.evidence_id = evidence_id
    milestone.version += 1

    # Check if all milestones are completed
    all_milestones = db.scalars(
        select(CareerPlanMilestone).where(
            CareerPlanMilestone.plan_id == plan_id, CareerPlanMilestone.user_id == user.id
        )
    ).all()
    if all(m.status == "completed" for m in all_milestones):
        plan.status = "completed"
        plan.completed_at = now()

    db.commit()
    db.refresh(milestone)

    return _serialize_milestone(milestone)


@router.post(
    "/{plan_id}/milestones/{milestone_id}/reopen", response_model=CareerPlanMilestoneResponse
)
def reopen_milestone(
    plan_id: str,
    milestone_id: str,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
    _rate_limit=Depends(api_rate_limit),
):
    """Reopen a completed milestone (set back to in_progress)."""
    plan = db.scalar(
        select(CareerPlan).where(CareerPlan.id == plan_id, CareerPlan.user_id == user.id)
    )
    if not plan:
        raise HTTPException(404, "Plano não encontrado.")

    milestone = db.scalar(
        select(CareerPlanMilestone).where(
            CareerPlanMilestone.id == milestone_id,
            CareerPlanMilestone.plan_id == plan_id,
            CareerPlanMilestone.user_id == user.id,
        )
    )
    if not milestone:
        raise HTTPException(404, "Marco não encontrado.")

    if milestone.status != "completed":
        raise HTTPException(409, "Apenas marcos concluídos podem ser reabertos.")

    milestone.status = "in_progress"
    milestone.completed_at = None
    milestone.evidence_id = None
    milestone.version += 1

    if plan.status == "completed":
        plan.status = "active"

    db.commit()
    db.refresh(milestone)

    return _serialize_milestone(milestone)
