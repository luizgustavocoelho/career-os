from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import (
    AIUsage,
    Application,
    Document,
    Job,
    RateLimit,
    SessionToken,
    Task,
    User,
    WebAuthnCredential,
)
from app.security import current_admin
from app.serializers import serialize

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/metrics")
def admin_metrics(
    db: Session = Depends(get_db, scope="function"),
    admin=Depends(current_admin),
):
    """Métricas gerais do sistema."""
    total_users = db.scalar(select(func.count()).select_from(User))
    total_jobs = db.scalar(select(func.count()).select_from(Job))
    total_applications = db.scalar(select(func.count()).select_from(Application))
    total_documents = db.scalar(select(func.count()).select_from(Document))
    total_sessions = db.scalar(select(func.count()).select_from(SessionToken))
    total_ai_usage = db.scalar(select(func.count()).select_from(AIUsage))

    # Usuários ativos (login nos últimos 30 dias)
    thirty_days_ago = datetime.now() - timedelta(days=30)
    active_users = db.scalar(
        select(func.count()).select_from(User).where(User.created_at >= thirty_days_ago)
    )

    # Verificações de e-mail
    verified_users = db.scalar(
        select(func.count()).select_from(User).where(User.email_verified.is_(True))
    )

    # MFA habilitado
    mfa_enabled_users = db.scalar(
        select(func.count()).select_from(User).where(User.mfa_enabled.is_(True))
    )

    # Rate limits ativos
    active_rate_limits = db.scalar(select(func.count()).select_from(RateLimit))

    return {
        "users": {
            "total": total_users,
            "active_last_30_days": active_users,
            "email_verified": verified_users,
            "mfa_enabled": mfa_enabled_users,
        },
        "jobs": {"total": total_jobs},
        "applications": {"total": total_applications},
        "documents": {"total": total_documents},
        "sessions": {"total": total_sessions},
        "ai_usage": {"total": total_ai_usage},
        "rate_limits": {"active": active_rate_limits},
    }


@router.get("/users")
def admin_list_users(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    search: str = Query(""),
    db: Session = Depends(get_db, scope="function"),
    admin=Depends(current_admin),
):
    """Lista usuários com paginação e busca."""
    query = select(User)
    if search:
        query = query.where((User.email.icontains(search)) | (User.name.icontains(search)))

    total = db.scalar(select(func.count()).select_from(query.subquery()))
    users = (
        db.execute(
            query.order_by(User.created_at.desc()).offset((page - 1) * per_page).limit(per_page)
        )
        .scalars()
        .all()
    )

    return {
        "items": [
            {
                "id": u.id,
                "email": u.email,
                "name": u.name,
                "email_verified": u.email_verified,
                "mfa_enabled": u.mfa_enabled,
                "is_admin": u.is_admin,
                "created_at": u.created_at.isoformat() if u.created_at else None,
            }
            for u in users
        ],
        "total": total,
        "page": page,
        "per_page": per_page,
    }


@router.get("/users/{user_id}")
def admin_get_user(
    user_id: str,
    db: Session = Depends(get_db, scope="function"),
    admin=Depends(current_admin),
):
    """Detalhes de um usuário específico."""
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(404, "Usuário não encontrado.")

    # Conta objetos do usuário
    jobs_count = db.scalar(select(func.count()).select_from(Job).where(Job.user_id == user_id))
    apps_count = db.scalar(
        select(func.count()).select_from(Application).where(Application.user_id == user_id)
    )
    docs_count = db.scalar(
        select(func.count()).select_from(Document).where(Document.user_id == user_id)
    )
    sessions_count = db.scalar(
        select(func.count()).select_from(SessionToken).where(SessionToken.user_id == user_id)
    )
    webauthn_count = db.scalar(
        select(func.count())
        .select_from(WebAuthnCredential)
        .where(WebAuthnCredential.user_id == user_id)
    )
    ai_usage_count = db.scalar(
        select(func.count()).select_from(AIUsage).where(AIUsage.user_id == user_id)
    )

    return {
        "id": user.id,
        "email": user.email,
        "name": user.name,
        "email_verified": user.email_verified,
        "mfa_enabled": user.mfa_enabled,
        "mfa_totp_enabled": user.mfa_totp_enabled,
        "mfa_webauthn_enabled": user.mfa_webauthn_enabled,
        "is_admin": user.is_admin,
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "counts": {
            "jobs": jobs_count,
            "applications": apps_count,
            "documents": docs_count,
            "sessions": sessions_count,
            "webauthn_credentials": webauthn_count,
            "ai_usage": ai_usage_count,
        },
    }


@router.post("/users/{user_id}/make-admin")
def admin_make_admin(
    user_id: str,
    db: Session = Depends(get_db, scope="function"),
    admin=Depends(current_admin),
):
    """Torna um usuário administrador."""
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(404, "Usuário não encontrado.")
    if user.is_admin:
        raise HTTPException(409, "Usuário já é administrador.")

    user.is_admin = True
    db.flush()

    return {"ok": True, "message": "Usuário promovido a administrador."}


@router.post("/users/{user_id}/remove-admin")
def admin_remove_admin(
    user_id: str,
    db: Session = Depends(get_db, scope="function"),
    admin=Depends(current_admin),
):
    """Remove privilégios de administrador."""
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(404, "Usuário não encontrado.")
    if not user.is_admin:
        raise HTTPException(409, "Usuário não é administrador.")
    if user.id == admin.id:
        raise HTTPException(409, "Não pode remover seus próprios privilégios de admin.")

    user.is_admin = False
    db.flush()

    return {"ok": True, "message": "Privilégios de administrador removidos."}


@router.get("/rate-limits")
def admin_rate_limits(
    db: Session = Depends(get_db, scope="function"),
    admin=Depends(current_admin),
):
    """Lista rate limits ativos."""
    limits = (
        db.execute(select(RateLimit).order_by(RateLimit.reset_at.desc()).limit(100)).scalars().all()
    )

    return {
        "items": [
            {
                "key": limit.key,
                "count": limit.count,
                "reset_at": limit.reset_at.isoformat() if limit.reset_at else None,
            }
            for limit in limits
        ]
    }


@router.delete("/rate-limits/{key}")
def admin_clear_rate_limit(
    key: str,
    db: Session = Depends(get_db, scope="function"),
    admin=Depends(current_admin),
):
    """Limpa um rate limit específico."""
    limit = db.get(RateLimit, key)
    if not limit:
        raise HTTPException(404, "Rate limit não encontrado.")

    db.delete(limit)
    db.flush()

    return {"ok": True, "message": "Rate limit removido."}


@router.get("/tasks")
def admin_tasks(
    status: str = Query(""),
    db: Session = Depends(get_db, scope="function"),
    admin=Depends(current_admin),
):
    """Lista tarefas do worker."""
    query = select(Task)
    if status:
        query = query.where(Task.status == status)

    tasks = db.execute(query.order_by(Task.created_at.desc()).limit(100)).scalars().all()

    return {"items": [serialize(t) for t in tasks]}


@router.get("/ai-usage")
def admin_ai_usage(
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db, scope="function"),
    admin=Depends(current_admin),
):
    """Estatísticas de uso de IA."""
    since = datetime.now() - timedelta(days=days)

    total_calls = db.scalar(
        select(func.count()).select_from(AIUsage).where(AIUsage.created_at >= since)
    )
    total_tokens = (
        db.scalar(
            select(func.sum(AIUsage.tokens)).select_from(AIUsage).where(AIUsage.created_at >= since)
        )
        or 0
    )

    # Por tipo de operação
    by_kind = db.execute(
        select(AIUsage.kind, func.count(), func.sum(AIUsage.tokens))
        .where(AIUsage.created_at >= since)
        .group_by(AIUsage.kind)
    ).all()

    # Por modelo
    by_model = db.execute(
        select(AIUsage.model, func.count(), func.sum(AIUsage.tokens))
        .where(AIUsage.created_at >= since)
        .group_by(AIUsage.model)
    ).all()

    return {
        "period_days": days,
        "total_calls": total_calls,
        "total_tokens": total_tokens,
        "by_kind": [{"kind": k, "calls": c, "tokens": t or 0} for k, c, t in by_kind],
        "by_model": [{"model": m, "calls": c, "tokens": t or 0} for m, c, t in by_model],
    }


@router.get("/health")
def admin_health(
    db: Session = Depends(get_db, scope="function"),
    admin=Depends(current_admin),
):
    """Health check detalhado para admin."""
    from app.services.health import expected_revision

    # Verifica revisão do Alembic
    try:
        revision = db.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        migrations_ok = revision == expected_revision()
    except Exception:
        migrations_ok = False
        revision = None

    # Conta tabelas principais
    tables = ["users", "jobs", "applications", "documents", "sessions", "rate_limits"]
    table_counts = {}
    for table in tables:
        try:
            table_counts[table] = db.scalar(text(f"SELECT COUNT(*) FROM {table}"))
        except Exception:
            table_counts[table] = "error"

    return {
        "status": "ok" if migrations_ok else "degraded",
        "database": "ok",
        "migrations": {
            "current_revision": revision,
            "expected_revision": expected_revision(),
            "ok": migrations_ok,
        },
        "table_counts": table_counts,
    }
