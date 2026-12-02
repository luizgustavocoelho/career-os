"""Retention and purge policies for automated data cleanup."""

from datetime import timedelta

from sqlalchemy import delete, select

from app.db import SessionLocal
from app.models import (
    AIUsage,
    BackupCode,
    EmailVerificationToken,
    Notification,
    PasswordResetToken,
    RateLimit,
    SessionToken,
    Task,
    WorkerHeartbeat,
    now,
)

# Retention periods (in days)
RETENTION = {
    "sessions": 30,  # Expired sessions cleaned on login, but also here as safety
    "rate_limits": 7,  # Expired rate limits cleaned on access, but also here as safety
    "password_reset_tokens": 2,  # Tokens expire in 1 hour, keep 2 days for audit
    "email_verification_tokens": 2,  # Tokens expire in 24 hours, keep 2 days for audit
    "backup_codes_used": 90,  # Used backup codes kept for 90 days
    "ai_usage": 90,  # AI usage records kept for 90 days
    "tasks": 30,  # Completed/failed tasks kept for 30 days
    "notifications_read": 30,  # Read notifications kept for 30 days
    "worker_heartbeats": 7,  # Worker heartbeats kept for 7 days
}


def purge_expired_sessions(db) -> int:
    """Delete expired session tokens."""
    result = db.execute(delete(SessionToken).where(SessionToken.expires_at < now()))
    return result.rowcount


def purge_expired_rate_limits(db) -> int:
    """Delete expired rate limit entries."""
    result = db.execute(delete(RateLimit).where(RateLimit.reset_at < now()))
    return result.rowcount


def purge_expired_password_reset_tokens(db) -> int:
    """Delete expired password reset tokens."""
    cutoff = now() - timedelta(days=RETENTION["password_reset_tokens"])
    result = db.execute(
        delete(PasswordResetToken).where(
            (PasswordResetToken.expires_at < now())
            | (PasswordResetToken.used.is_(True) & (PasswordResetToken.updated_at < cutoff))
        )
    )
    return result.rowcount


def purge_expired_email_verification_tokens(db) -> int:
    """Delete expired email verification tokens."""
    cutoff = now() - timedelta(days=RETENTION["email_verification_tokens"])
    result = db.execute(
        delete(EmailVerificationToken).where(
            (EmailVerificationToken.expires_at < now())
            | (EmailVerificationToken.used.is_(True) & (EmailVerificationToken.updated_at < cutoff))
        )
    )
    return result.rowcount


def purge_used_backup_codes(db) -> int:
    """Delete used backup codes older than retention period."""
    cutoff = now() - timedelta(days=RETENTION["backup_codes_used"])
    result = db.execute(
        delete(BackupCode).where(BackupCode.used_at.is_not(None), BackupCode.used_at < cutoff)
    )
    return result.rowcount


def purge_old_ai_usage(db) -> int:
    """Delete AI usage records older than retention period."""
    cutoff = now() - timedelta(days=RETENTION["ai_usage"])
    result = db.execute(delete(AIUsage).where(AIUsage.created_at < cutoff))
    return result.rowcount


def purge_old_tasks(db) -> int:
    """Delete completed/failed tasks older than retention period."""
    cutoff = now() - timedelta(days=RETENTION["tasks"])
    result = db.execute(
        delete(Task).where(
            Task.status.in_(["completed", "failed", "cancelled"]),
            Task.created_at < cutoff,
        )
    )
    return result.rowcount


def purge_old_notifications(db) -> int:
    """Delete read notifications older than retention period."""
    cutoff = now() - timedelta(days=RETENTION["notifications_read"])
    result = db.execute(
        delete(Notification).where(Notification.read.is_(True), Notification.created_at < cutoff)
    )
    return result.rowcount


def purge_old_worker_heartbeats(db) -> int:
    """Delete old worker heartbeat records."""
    cutoff = now() - timedelta(days=RETENTION["worker_heartbeats"])
    result = db.execute(delete(WorkerHeartbeat).where(WorkerHeartbeat.updated_at < cutoff))
    return result.rowcount


def run_retention_purge() -> dict:
    """
    Run all retention purge operations.
    Returns a dict with counts of deleted records per category.
    """
    with SessionLocal() as db:
        counts = {
            "sessions": purge_expired_sessions(db),
            "rate_limits": purge_expired_rate_limits(db),
            "password_reset_tokens": purge_expired_password_reset_tokens(db),
            "email_verification_tokens": purge_expired_email_verification_tokens(db),
            "backup_codes_used": purge_used_backup_codes(db),
            "ai_usage": purge_old_ai_usage(db),
            "tasks": purge_old_tasks(db),
            "notifications_read": purge_old_notifications(db),
            "worker_heartbeats": purge_old_worker_heartbeats(db),
        }
        db.commit()
        return counts


def enqueue_retention_task(db) -> Task:
    """Enqueue a retention purge task."""
    existing = db.scalar(select(Task).where(Task.active_key == "retention:purge"))
    if existing:
        return existing
    task = Task(
        user_id=None,  # System task
        kind="retention",
        payload={},
        active_key="retention:purge",
    )
    db.add(task)
    db.flush()
    return task


def schedule_retention(db) -> None:
    """Schedule the retention purge task if not already scheduled."""
    from datetime import timedelta

    heartbeat = db.get(WorkerHeartbeat, "retention")
    if heartbeat is None:
        heartbeat = WorkerHeartbeat(id="retention")
        db.add(heartbeat)
        db.flush()  # Ensure default updated_at is set
    # Run daily
    if heartbeat.updated_at < now() - timedelta(days=1):
        heartbeat.updated_at = now()
        enqueue_retention_task(db)


def process_retention_task(db, task) -> dict:
    """Process a retention purge task."""
    counts = run_retention_purge()
    return counts
