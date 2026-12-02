from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import AIConsent, now
from app.schemas import AIConsentRequest, AIConsentResponse, AIConsentStatus
from app.security import current_user

router = APIRouter(prefix="/ai/consent", tags=["ai-consent"])


AI_KINDS = [
    "parse_resume",
    "parse_job",
    "analyze_match",
    "generate_message",
    "prepare_interview",
    "career_coach",
]


@router.get("", response_model=AIConsentStatus)
def get_consent_status(
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Get current AI consent status for all operations."""
    consents = db.scalars(select(AIConsent).where(AIConsent.user_id == user.id)).all()
    consent_map = {c.kind: c for c in consents}

    return {
        "consents": {
            kind: AIConsentResponse(
                kind=kind,
                granted=consent_map.get(kind).granted if consent_map.get(kind) else False,
                granted_at=consent_map.get(kind).granted_at.isoformat()
                if consent_map.get(kind) and consent_map.get(kind).granted_at
                else None,
                revoked_at=consent_map.get(kind).revoked_at.isoformat()
                if consent_map.get(kind) and consent_map.get(kind).revoked_at
                else None,
            )
            for kind in AI_KINDS
        }
    }


@router.post("", response_model=AIConsentResponse)
def update_consent(
    body: AIConsentRequest,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Grant or revoke consent for a specific AI operation."""
    if body.kind not in AI_KINDS:
        raise HTTPException(400, "Tipo de operação IA inválido.")

    consent = db.scalar(
        select(AIConsent).where(AIConsent.user_id == user.id, AIConsent.kind == body.kind)
    )

    if body.granted:
        if consent:
            consent.granted = True
            consent.granted_at = now()
            consent.revoked_at = None
        else:
            consent = AIConsent(user_id=user.id, kind=body.kind, granted=True, granted_at=now())
            db.add(consent)
    else:
        if consent:
            consent.granted = False
            consent.revoked_at = now()
        else:
            consent = AIConsent(user_id=user.id, kind=body.kind, granted=False, revoked_at=now())
            db.add(consent)

    db.flush()

    return AIConsentResponse(
        kind=consent.kind,
        granted=consent.granted,
        granted_at=consent.granted_at.isoformat() if consent.granted_at else None,
        revoked_at=consent.revoked_at.isoformat() if consent.revoked_at else None,
    )


def check_ai_consent(db: Session, user_id: str, kind: str) -> bool:
    """Check if user has granted consent for a specific AI operation.
    Falls back to global ai_consent flag for backward compatibility."""
    # Check granular consent first
    consent = db.scalar(
        select(AIConsent).where(
            AIConsent.user_id == user_id, AIConsent.kind == kind, AIConsent.granted.is_(True)
        )
    )
    if consent:
        return True
    # Fallback: check global ai_consent flag in profile
    from app.models import Profile

    profile = db.scalar(select(Profile).where(Profile.user_id == user_id))
    if profile and profile.data.get("ai_consent"):
        return True
    return False
