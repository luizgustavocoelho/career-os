from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import CareerGoal, now
from app.schemas import CareerGoalInput, CareerGoalList, CareerGoalResponse, CareerGoalUpdate
from app.security import current_user

router = APIRouter(prefix="/career-goals", tags=["career-goals"])


@router.get("", response_model=CareerGoalList)
def list_goals(
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """List all career goals for the current user."""
    goals = db.scalars(
        select(CareerGoal)
        .where(CareerGoal.user_id == user.id)
        .order_by(CareerGoal.created_at.desc())
    ).all()
    return {
        "goals": [
            CareerGoalResponse(
                id=g.id,
                title=g.title,
                description=g.description,
                target_role=g.target_role,
                target_seniority=g.target_seniority,
                target_work_model=g.target_work_model,
                target_location=g.target_location,
                deadline=g.deadline.isoformat() if g.deadline else None,
                hours_per_week=g.hours_per_week,
                budget=g.budget,
                is_active=g.is_active,
                completed_at=g.completed_at.isoformat() if g.completed_at else None,
                version=g.version,
                created_at=g.created_at.isoformat(),
            )
            for g in goals
        ],
        "active_goal_id": user.active_goal_id,
    }


@router.post("", response_model=CareerGoalResponse, status_code=201)
def create_goal(
    body: CareerGoalInput,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Create a new career goal."""
    # If this is set as active, deactivate any existing active goal
    if body.is_active:
        existing_active = db.scalar(
            select(CareerGoal).where(CareerGoal.user_id == user.id, CareerGoal.is_active.is_(True))
        )
        if existing_active:
            existing_active.is_active = False

    goal = CareerGoal(
        user_id=user.id,
        title=body.title,
        description=body.description,
        target_role=body.target_role,
        target_seniority=body.target_seniority,
        target_work_model=body.target_work_model,
        target_location=body.target_location,
        deadline=body.deadline,
        hours_per_week=body.hours_per_week,
        budget=body.budget,
        is_active=body.is_active,
    )
    db.add(goal)
    db.flush()

    # Update user's active_goal_id if this is active
    if goal.is_active:
        user.active_goal_id = goal.id

    db.commit()
    db.refresh(goal)

    return CareerGoalResponse(
        id=goal.id,
        title=goal.title,
        description=goal.description,
        target_role=goal.target_role,
        target_seniority=goal.target_seniority,
        target_work_model=goal.target_work_model,
        target_location=goal.target_location,
        deadline=goal.deadline.isoformat() if goal.deadline else None,
        hours_per_week=goal.hours_per_week,
        budget=goal.budget,
        is_active=goal.is_active,
        completed_at=goal.completed_at.isoformat() if goal.completed_at else None,
        version=goal.version,
        created_at=goal.created_at.isoformat(),
    )


@router.get("/{goal_id}", response_model=CareerGoalResponse)
def get_goal(
    goal_id: str,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Get a specific career goal."""
    goal = db.scalar(
        select(CareerGoal).where(CareerGoal.id == goal_id, CareerGoal.user_id == user.id)
    )
    if not goal:
        raise HTTPException(404, "Objetivo não encontrado.")

    return CareerGoalResponse(
        id=goal.id,
        title=goal.title,
        description=goal.description,
        target_role=goal.target_role,
        target_seniority=goal.target_seniority,
        target_work_model=goal.target_work_model,
        target_location=goal.target_location,
        deadline=goal.deadline.isoformat() if goal.deadline else None,
        hours_per_week=goal.hours_per_week,
        budget=goal.budget,
        is_active=goal.is_active,
        completed_at=goal.completed_at.isoformat() if goal.completed_at else None,
        version=goal.version,
        created_at=goal.created_at.isoformat(),
    )


@router.patch("/{goal_id}", response_model=CareerGoalResponse)
def update_goal(
    goal_id: str,
    body: CareerGoalUpdate,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Update a career goal."""
    goal = db.scalar(
        select(CareerGoal).where(CareerGoal.id == goal_id, CareerGoal.user_id == user.id)
    )
    if not goal:
        raise HTTPException(404, "Objetivo não encontrado.")

    if body.version != goal.version:
        raise HTTPException(
            409, "Objetivo foi alterado por outro processo. Recarregue e tente novamente."
        )

    # Handle activation
    if body.is_active is True and not goal.is_active:
        existing_active = db.scalar(
            select(CareerGoal).where(CareerGoal.user_id == user.id, CareerGoal.is_active.is_(True))
        )
        if existing_active:
            existing_active.is_active = False
        goal.is_active = True
        user.active_goal_id = goal.id
    elif body.is_active is False and goal.is_active:
        goal.is_active = False
        if user.active_goal_id == goal.id:
            user.active_goal_id = None

    # Update fields
    if body.title is not None:
        goal.title = body.title
    if body.description is not None:
        goal.description = body.description
    if body.target_role is not None:
        goal.target_role = body.target_role
    if body.target_seniority is not None:
        goal.target_seniority = body.target_seniority
    if body.target_work_model is not None:
        goal.target_work_model = body.target_work_model
    if body.target_location is not None:
        goal.target_location = body.target_location
    if body.deadline is not None:
        goal.deadline = body.deadline
    if body.hours_per_week is not None:
        goal.hours_per_week = body.hours_per_week
    if body.budget is not None:
        goal.budget = body.budget

    goal.version += 1
    db.commit()
    db.refresh(goal)

    return CareerGoalResponse(
        id=goal.id,
        title=goal.title,
        description=goal.description,
        target_role=goal.target_role,
        target_seniority=goal.target_seniority,
        target_work_model=goal.target_work_model,
        target_location=goal.target_location,
        deadline=goal.deadline.isoformat() if goal.deadline else None,
        hours_per_week=goal.hours_per_week,
        budget=goal.budget,
        is_active=goal.is_active,
        completed_at=goal.completed_at.isoformat() if goal.completed_at else None,
        version=goal.version,
        created_at=goal.created_at.isoformat(),
    )


@router.delete("/{goal_id}", status_code=204)
def delete_goal(
    goal_id: str,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Delete a career goal."""
    goal = db.scalar(
        select(CareerGoal).where(CareerGoal.id == goal_id, CareerGoal.user_id == user.id)
    )
    if not goal:
        raise HTTPException(404, "Objetivo não encontrado.")

    if goal.is_active:
        user.active_goal_id = None

    db.delete(goal)
    db.commit()


@router.post("/{goal_id}/complete", response_model=CareerGoalResponse)
def complete_goal(
    goal_id: str,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Mark a career goal as completed."""
    goal = db.scalar(
        select(CareerGoal).where(CareerGoal.id == goal_id, CareerGoal.user_id == user.id)
    )
    if not goal:
        raise HTTPException(404, "Objetivo não encontrado.")

    if goal.completed_at:
        raise HTTPException(409, "Objetivo já foi concluído.")

    goal.completed_at = now()
    goal.is_active = False
    if user.active_goal_id == goal.id:
        user.active_goal_id = None

    db.commit()
    db.refresh(goal)

    return CareerGoalResponse(
        id=goal.id,
        title=goal.title,
        description=goal.description,
        target_role=goal.target_role,
        target_seniority=goal.target_seniority,
        target_work_model=goal.target_work_model,
        target_location=goal.target_location,
        deadline=goal.deadline.isoformat() if goal.deadline else None,
        hours_per_week=goal.hours_per_week,
        budget=goal.budget,
        is_active=goal.is_active,
        completed_at=goal.completed_at.isoformat() if goal.completed_at else None,
        version=goal.version,
        created_at=goal.created_at.isoformat(),
    )


@router.post("/{goal_id}/activate", response_model=CareerGoalResponse)
def activate_goal(
    goal_id: str,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Activate a career goal (deactivates any other active goal)."""
    goal = db.scalar(
        select(CareerGoal).where(CareerGoal.id == goal_id, CareerGoal.user_id == user.id)
    )
    if not goal:
        raise HTTPException(404, "Objetivo não encontrado.")

    if goal.completed_at:
        raise HTTPException(409, "Não é possível ativar um objetivo concluído.")

    existing_active = db.scalar(
        select(CareerGoal).where(CareerGoal.user_id == user.id, CareerGoal.is_active.is_(True))
    )
    if existing_active:
        existing_active.is_active = False

    goal.is_active = True
    user.active_goal_id = goal.id

    db.commit()
    db.refresh(goal)

    return CareerGoalResponse(
        id=goal.id,
        title=goal.title,
        description=goal.description,
        target_role=goal.target_role,
        target_seniority=goal.target_seniority,
        target_work_model=goal.target_work_model,
        target_location=goal.target_location,
        deadline=goal.deadline.isoformat() if goal.deadline else None,
        hours_per_week=goal.hours_per_week,
        budget=goal.budget,
        is_active=goal.is_active,
        completed_at=goal.completed_at.isoformat() if goal.completed_at else None,
        version=goal.version,
        created_at=goal.created_at.isoformat(),
    )
