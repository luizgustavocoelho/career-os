import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def uid() -> str:
    return str(uuid.uuid4())


class Record:
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)


class Owned(Record):
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)


class User(Record, Base):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    name: Mapped[str] = mapped_column(String(160))
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    mfa_totp_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    mfa_webauthn_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    active_goal_id: Mapped[str | None] = mapped_column(ForeignKey("career_goals.id"), nullable=True)


class SessionToken(Owned, Base):
    __tablename__ = "sessions"
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    csrf_token: Mapped[str] = mapped_column(String(100))
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)


class RateLimit(Base):
    __tablename__ = "rate_limits"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    count: Mapped[int] = mapped_column(Integer, default=0)
    reset_at: Mapped[datetime] = mapped_column(DateTime)


class Profile(Owned, Base):
    __tablename__ = "profiles"
    __table_args__ = (UniqueConstraint("user_id"),)
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    version: Mapped[int] = mapped_column(Integer, default=1)


class CareerGoal(Owned, Base):
    __tablename__ = "career_goals"
    title: Mapped[str] = mapped_column(String(240))
    description: Mapped[str] = mapped_column(Text, default="")
    target_role: Mapped[str | None] = mapped_column(String(160))
    target_seniority: Mapped[str | None] = mapped_column(String(40))
    target_work_model: Mapped[str | None] = mapped_column(String(40))
    target_location: Mapped[str | None] = mapped_column(String(240))
    deadline: Mapped[datetime | None] = mapped_column(DateTime)
    hours_per_week: Mapped[int | None] = mapped_column(Integer)
    budget: Mapped[float | None] = mapped_column(Float)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    version: Mapped[int] = mapped_column(Integer, default=1)


class CareerGap(Owned, Base):
    __tablename__ = "career_gaps"
    goal_id: Mapped[str] = mapped_column(
        ForeignKey("career_goals.id", ondelete="CASCADE"), index=True
    )
    # Filters used for the analysis
    target_role: Mapped[str | None] = mapped_column(String(160))
    target_seniority: Mapped[str | None] = mapped_column(String(40))
    target_work_model: Mapped[str | None] = mapped_column(String(40))
    target_location: Mapped[str | None] = mapped_column(String(240))
    time_window_days: Mapped[int | None] = mapped_column(Integer)
    # Analysis parameters
    min_jobs_threshold: Mapped[int] = mapped_column(Integer, default=20)
    formula_version: Mapped[str] = mapped_column(String(30), default="v1")
    weights: Mapped[dict] = mapped_column(
        JSON, default=dict
    )  # frequency, criticality, distance, feasibility
    # Results
    dimensions: Mapped[list] = mapped_column(
        JSON, default=list
    )  # [{name, coverage, required_level, user_level, evidence_status, job_count}]
    gaps: Mapped[list] = mapped_column(
        JSON, default=list
    )  # [{skill, priority, frequency, criticality, distance, feasibility, suggested_actions}]
    job_sample_size: Mapped[int] = mapped_column(Integer, default=0)
    sufficient_sample: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(
        String(30), default="completed"
    )  # completed, insufficient_sample, error
    error_message: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1)


class CareerPlan(Owned, Base):
    __tablename__ = "career_plans"
    goal_id: Mapped[str] = mapped_column(
        ForeignKey("career_goals.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(240))
    description: Mapped[str] = mapped_column(Text, default="")
    horizon_weeks: Mapped[int] = mapped_column(Integer, default=12)
    hours_per_week: Mapped[int] = mapped_column(Integer, default=10)
    budget: Mapped[float | None] = mapped_column(Float)
    status: Mapped[str] = mapped_column(
        String(30), default="draft"
    )  # draft, active, paused, completed
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    version: Mapped[int] = mapped_column(Integer, default=1)
    __table_args__ = (UniqueConstraint("goal_id", name="uq_plan_per_goal"),)


class CareerPlanMilestone(Owned, Base):
    __tablename__ = "career_plan_milestones"
    plan_id: Mapped[str] = mapped_column(
        ForeignKey("career_plans.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(240))
    description: Mapped[str] = mapped_column(Text, default="")
    order: Mapped[int] = mapped_column(Integer, default=0)
    # Dependencies
    depends_on: Mapped[list] = mapped_column(JSON, default=list)  # list of milestone IDs
    # Timing
    estimated_weeks: Mapped[int] = mapped_column(Integer, default=1)
    start_week: Mapped[int | None] = mapped_column(Integer)  # relative to plan start
    target_date: Mapped[datetime | None] = mapped_column(DateTime)
    # Completion criteria
    completion_criteria: Mapped[str] = mapped_column(Text, default="")
    # Resources
    resources: Mapped[list] = mapped_column(
        JSON, default=list
    )  # [{title, url, type, checked_at, access_type}]
    # Status
    status: Mapped[str] = mapped_column(
        String(30), default="pending"
    )  # pending, in_progress, completed, skipped
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    evidence_id: Mapped[str | None] = mapped_column(String(36))  # link to evidence when completed
    version: Mapped[int] = mapped_column(Integer, default=1)


class ProfileSkill(Owned, Base):
    __tablename__ = "profile_skills"
    __table_args__ = (UniqueConstraint("user_id", "normalized"),)
    name: Mapped[str] = mapped_column(String(120))
    normalized: Mapped[str] = mapped_column(String(120), index=True)
    category: Mapped[str] = mapped_column(String(120), default="technical")
    level: Mapped[int] = mapped_column(Integer, default=1)
    months: Mapped[int | None] = mapped_column(Integer)
    last_used: Mapped[str | None] = mapped_column(String(10))
    developing: Mapped[bool] = mapped_column(Boolean, default=False)


class Evidence(Owned, Base):
    __tablename__ = "evidence"
    skill_id: Mapped[str] = mapped_column(
        ForeignKey("profile_skills.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(240))
    description: Mapped[str] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float, default=1)


class Document(Owned, Base):
    __tablename__ = "documents"
    name: Mapped[str] = mapped_column(String(240))
    kind: Mapped[str] = mapped_column(String(40), default="resume")
    content_type: Mapped[str] = mapped_column(String(120), default="text/plain")
    content: Mapped[bytes | None] = mapped_column(LargeBinary)
    text: Mapped[str] = mapped_column(Text, default="")
    extracted: Mapped[dict | None] = mapped_column(JSON)
    parent_id: Mapped[str | None] = mapped_column(ForeignKey("documents.id"))


class JobSource(Owned, Base):
    __tablename__ = "job_sources"
    provider: Mapped[str] = mapped_column(String(40))
    board: Mapped[str] = mapped_column(String(120))
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    __table_args__ = (UniqueConstraint("user_id", "provider", "board"),)


class Job(Owned, Base):
    __tablename__ = "jobs"
    __table_args__ = (UniqueConstraint("user_id", "fingerprint"),)
    title: Mapped[str] = mapped_column(String(240), index=True)
    company: Mapped[str] = mapped_column(String(240), index=True)
    location: Mapped[str] = mapped_column(String(240), default="")
    description: Mapped[str] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(100), default="manual")
    external_id: Mapped[str | None] = mapped_column(String(160))
    fingerprint: Mapped[str] = mapped_column(String(64))
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    work_model: Mapped[str] = mapped_column(String(40), default="unknown", index=True)
    seniority: Mapped[str] = mapped_column(String(40), default="unknown", index=True)
    salary_min: Mapped[float | None] = mapped_column(Float)
    salary_max: Mapped[float | None] = mapped_column(Float)
    favorite: Mapped[bool] = mapped_column(Boolean, default=False)
    score: Mapped[float | None] = mapped_column(Float, index=True)
    classification: Mapped[str | None] = mapped_column(String(40), index=True)
    coverage: Mapped[float | None] = mapped_column(Float)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    provenance: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")


class JobRequirement(Owned, Base):
    __tablename__ = "job_requirements"
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    skill: Mapped[str] = mapped_column(String(120), index=True)
    mandatory: Mapped[bool] = mapped_column(Boolean, default=True)
    description: Mapped[str] = mapped_column(Text, default="")


class MatchAnalysis(Owned, Base):
    __tablename__ = "match_analyses"
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    score: Mapped[float] = mapped_column(Float)
    classification: Mapped[str] = mapped_column(String(40))
    algorithm: Mapped[str] = mapped_column(String(30))
    input_hash: Mapped[str] = mapped_column(String(64))
    snapshot: Mapped[dict] = mapped_column(JSON)
    result: Mapped[dict] = mapped_column(JSON)


class MatchComponent(Owned, Base):
    __tablename__ = "match_components"
    analysis_id: Mapped[str] = mapped_column(
        ForeignKey("match_analyses.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(80))
    score: Mapped[float | None] = mapped_column(Float)
    weight: Mapped[float] = mapped_column(Float)
    explanation: Mapped[str] = mapped_column(Text)


class Application(Owned, Base):
    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("user_id", "job_id"),)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(50), default="discovered", index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    resume_id: Mapped[str | None] = mapped_column(ForeignKey("documents.id"))
    rejection_reason: Mapped[str | None] = mapped_column(Text)


class ApplicationEvent(Owned, Base):
    __tablename__ = "application_events"
    application_id: Mapped[str] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(60))
    title: Mapped[str] = mapped_column(String(300))
    data: Mapped[dict] = mapped_column(JSON, default=dict)


class Note(Owned, Base):
    __tablename__ = "notes"
    application_id: Mapped[str] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )
    body: Mapped[str] = mapped_column(Text)


class Contact(Owned, Base):
    __tablename__ = "contacts"
    application_id: Mapped[str] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(240))
    email: Mapped[str | None] = mapped_column(String(320))
    url: Mapped[str | None] = mapped_column(Text)
    role: Mapped[str] = mapped_column(String(240), default="")


class MessageDraft(Owned, Base):
    __tablename__ = "message_drafts"
    application_id: Mapped[str] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(60))
    body: Mapped[str] = mapped_column(Text)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime)


class FollowUp(Owned, Base):
    __tablename__ = "follow_ups"
    application_id: Mapped[str] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )
    due_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    status: Mapped[str] = mapped_column(String(30), default="pending", index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)


class Interview(Owned, Base):
    __tablename__ = "interviews"
    application_id: Mapped[str] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(240))
    scheduled_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    kind: Mapped[str] = mapped_column(String(40))
    notes: Mapped[str] = mapped_column(Text, default="")
    feedback: Mapped[str] = mapped_column(Text, default="")
    preparation: Mapped[dict | None] = mapped_column(JSON)
    checklist: Mapped[list] = mapped_column(JSON, default=list)


class InterviewSimulation(Owned, Base):
    __tablename__ = "interview_simulations"
    job_id: Mapped[str | None] = mapped_column(
        ForeignKey("jobs.id", ondelete="SET NULL"), index=True
    )
    title: Mapped[str] = mapped_column(String(240))
    target_role: Mapped[str] = mapped_column(String(160))
    target_seniority: Mapped[str] = mapped_column(String(40))
    target_work_model: Mapped[str] = mapped_column(String(40))
    interview_type: Mapped[str] = mapped_column(
        String(40)
    )  # behavioral, technical, situational, mixed
    language: Mapped[str] = mapped_column(String(10), default="pt-BR")
    max_questions: Mapped[int] = mapped_column(Integer, default=5)
    status: Mapped[str] = mapped_column(
        String(30), default="created", index=True
    )  # created, in_progress, completed, cancelled
    current_question_index: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    settings: Mapped[dict] = mapped_column(JSON, default=dict)  # rubric_version, etc.


class InterviewQuestion(Owned, Base):
    __tablename__ = "interview_questions"
    simulation_id: Mapped[str] = mapped_column(
        ForeignKey("interview_simulations.id", ondelete="CASCADE"), index=True
    )
    index: Mapped[int] = mapped_column(Integer)
    question_type: Mapped[str] = mapped_column(String(40))  # behavioral, technical, situational
    question_text: Mapped[str] = mapped_column(Text)
    expected_topics: Mapped[list] = mapped_column(JSON, default=list)
    difficulty: Mapped[str] = mapped_column(String(20), default="medium")


class InterviewResponse(Owned, Base):
    __tablename__ = "interview_responses"
    simulation_id: Mapped[str] = mapped_column(
        ForeignKey("interview_simulations.id", ondelete="CASCADE"), index=True
    )
    question_id: Mapped[str] = mapped_column(
        ForeignKey("interview_questions.id", ondelete="CASCADE"), index=True
    )
    question_index: Mapped[int] = mapped_column(Integer)
    response_text: Mapped[str] = mapped_column(Text)
    responded_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class InterviewFeedback(Owned, Base):
    __tablename__ = "interview_feedback"
    simulation_id: Mapped[str] = mapped_column(
        ForeignKey("interview_simulations.id", ondelete="CASCADE"), index=True, unique=True
    )
    # Rubric dimensions (0-4 scale)
    relevance_score: Mapped[int] = mapped_column(Integer)  # 0-4: Pertinência à pergunta
    structure_score: Mapped[int] = mapped_column(Integer)  # 0-4: Estrutura / clareza
    evidence_score: Mapped[int] = mapped_column(Integer)  # 0-4: Evidências e exemplos
    depth_score: Mapped[int] = mapped_column(Integer)  # 0-4: Profundidade técnica/situacional
    # Weighted overall score (0-100)
    overall_score: Mapped[int | None] = mapped_column(Integer)
    # Detailed feedback per dimension
    relevance_justification: Mapped[str] = mapped_column(Text)
    structure_justification: Mapped[str] = mapped_column(Text)
    evidence_justification: Mapped[str] = mapped_column(Text)
    depth_justification: Mapped[str] = mapped_column(Text)
    # Citations (literal excerpts from responses)
    citations: Mapped[dict] = mapped_column(JSON, default=dict)  # {dimension: [excerpts]}
    # Improvement plan
    improvement_plan: Mapped[list] = mapped_column(JSON, default=list)  # list of action items
    # Metadata
    rubric_version: Mapped[str] = mapped_column(String(30), default="v1.0")
    generated_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    model_used: Mapped[str] = mapped_column(String(80))
    prompt_version: Mapped[str] = mapped_column(String(30))
    ai_usage_id: Mapped[str | None] = mapped_column(ForeignKey("ai_usage.id", ondelete="SET NULL"))


class AIConversation(Owned, Base):
    __tablename__ = "ai_conversations"
    job_id: Mapped[str | None] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(240), default="Career Coach")


class AIMessage(Owned, Base):
    __tablename__ = "ai_messages"
    conversation_id: Mapped[str] = mapped_column(
        ForeignKey("ai_conversations.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(20))
    body: Mapped[str] = mapped_column(Text)


class AIUsage(Owned, Base):
    __tablename__ = "ai_usage"
    kind: Mapped[str] = mapped_column(String(60))
    model: Mapped[str] = mapped_column(String(80))
    prompt_version: Mapped[str] = mapped_column(String(30))
    cache_key: Mapped[str] = mapped_column(String(64), index=True)
    output: Mapped[dict | None] = mapped_column(JSON)
    tokens: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="running")


class AIConsent(Owned, Base):
    __tablename__ = "ai_consents"
    kind: Mapped[str] = mapped_column(
        String(60)
    )  # parse_resume, parse_job, analyze_match, generate_message, prepare_interview, career_coach
    granted: Mapped[bool] = mapped_column(Boolean, default=False)
    granted_at: Mapped[datetime | None] = mapped_column(DateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)
    __table_args__ = (UniqueConstraint("user_id", "kind"),)


class Task(Owned, Base):
    __tablename__ = "tasks"
    kind: Mapped[str] = mapped_column(String(60))
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(30), default="pending", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime)
    result: Mapped[dict | None] = mapped_column(JSON)
    error: Mapped[str | None] = mapped_column(Text)
    available_at: Mapped[datetime | None] = mapped_column(DateTime)
    active_key: Mapped[str | None] = mapped_column(String(100), unique=True, index=True)


class SavedJobSearch(Owned, Base):
    __tablename__ = "saved_job_searches"
    name: Mapped[str] = mapped_column(String(160))
    keywords: Mapped[list] = mapped_column(JSON)
    location: Mapped[str] = mapped_column(String(240), default="")
    work_models: Mapped[list] = mapped_column(JSON, default=list)
    seniority: Mapped[str] = mapped_column(String(40), default="unknown")
    salary_min: Mapped[float | None] = mapped_column(Float)
    providers: Mapped[list] = mapped_column(JSON)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    cadence_hours: Mapped[int | None] = mapped_column(Integer)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime)
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    last_status: Mapped[str | None] = mapped_column(String(30))
    last_error: Mapped[str | None] = mapped_column(Text)
    last_result: Mapped[dict | None] = mapped_column(JSON)


class WorkerHeartbeat(Base):
    __tablename__ = "worker_heartbeats"
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class DashboardVisit(Owned, Base):
    __tablename__ = "dashboard_visits"
    __table_args__ = (UniqueConstraint("user_id"),)
    visited_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class Notification(Owned, Base):
    __tablename__ = "notifications"
    __table_args__ = (UniqueConstraint("user_id", "key"),)
    key: Mapped[str] = mapped_column(String(160))
    title: Mapped[str] = mapped_column(String(300))
    job_id: Mapped[str | None] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    read: Mapped[bool] = mapped_column(Boolean, default=False)


class PasswordResetToken(Owned, Base):
    __tablename__ = "password_reset_tokens"
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    used: Mapped[bool] = mapped_column(Boolean, default=False)


class EmailVerificationToken(Owned, Base):
    __tablename__ = "email_verification_tokens"
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    used: Mapped[bool] = mapped_column(Boolean, default=False)


class TOTPSecret(Owned, Base):
    __tablename__ = "totp_secrets"
    secret: Mapped[str] = mapped_column(String(255))  # Fernet-encrypted base32 secret
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime)
    __table_args__ = (UniqueConstraint("user_id"),)


class WebAuthnCredential(Owned, Base):
    __tablename__ = "webauthn_credentials"
    credential_id: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    public_key: Mapped[str] = mapped_column(String(1000))  # PEM encoded
    sign_count: Mapped[int] = mapped_column(Integer, default=0)
    aaguid: Mapped[str | None] = mapped_column(String(36))
    name: Mapped[str] = mapped_column(String(100))  # user-friendly name
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime)


class BackupCode(Owned, Base):
    __tablename__ = "backup_codes"
    code_hash: Mapped[str] = mapped_column(String(64), unique=True)
    used_at: Mapped[datetime | None] = mapped_column(DateTime)
    __table_args__ = (UniqueConstraint("user_id"),)


class AIQuota(Owned, Base):
    """Atomic quota per user/operation/plan for AI gateway cost control."""

    __tablename__ = "ai_quotas"
    kind: Mapped[str] = mapped_column(String(60))  # parse_resume, parse_job, etc.
    plan: Mapped[str] = mapped_column(String(40), default="default")  # default, premium, etc.
    limit_calls: Mapped[int] = mapped_column(Integer, default=30)
    limit_tokens: Mapped[int] = mapped_column(Integer, default=100000)
    period: Mapped[str] = mapped_column(String(20), default="day")  # day, month
    used_calls: Mapped[int] = mapped_column(Integer, default=0)
    used_tokens: Mapped[int] = mapped_column(Integer, default=0)
    period_start: Mapped[datetime] = mapped_column(DateTime, default=now)
    __table_args__ = (
        UniqueConstraint("user_id", "kind", "plan", name="uq_ai_quota_user_kind_plan"),
    )


class AICostTable(Base):
    """Versioned cost table for AI models (USD per 1M tokens)."""

    __tablename__ = "ai_cost_tables"
    model_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    version: Mapped[str] = mapped_column(String(30), primary_key=True)
    input_usd_per_1m: Mapped[float] = mapped_column(Float)
    output_usd_per_1m: Mapped[float] = mapped_column(Float)
    effective_from: Mapped[datetime] = mapped_column(DateTime, default=now)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class AIEvaluation(Owned, Base):
    """Evaluation harness for AI output quality assessment."""

    __tablename__ = "ai_evaluations"
    kind: Mapped[str] = mapped_column(String(60))  # parse_resume, parse_job, etc.
    model_id: Mapped[str] = mapped_column(String(80))
    prompt_version: Mapped[str] = mapped_column(String(30))
    schema_version: Mapped[str] = mapped_column(String(30))
    # Test case
    test_case_id: Mapped[str] = mapped_column(String(100))
    input_data: Mapped[dict] = mapped_column(JSON)
    expected_output: Mapped[dict | None] = mapped_column(JSON)
    # Results
    actual_output: Mapped[dict | None] = mapped_column(JSON)
    passed: Mapped[bool | None] = mapped_column(Boolean)
    score: Mapped[float | None] = mapped_column(Float)  # 0-1 quality score
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    tokens_used: Mapped[int | None] = mapped_column(Integer)
    error: Mapped[str | None] = mapped_column(Text)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    evaluator: Mapped[str] = mapped_column(String(40))  # human, automated, llm_judge
    notes: Mapped[str | None] = mapped_column(Text)


class AIKillSwitch(Base):
    """Global kill switch for AI operations."""

    __tablename__ = "ai_kill_switch"
    id: Mapped[str] = mapped_column(String(1), primary_key=True, default="s")
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    reason: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    updated_by: Mapped[str | None] = mapped_column(String(36))  # admin user_id
