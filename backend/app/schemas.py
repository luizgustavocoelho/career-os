from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class AuthInput(Schema):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    email: EmailStr
    password: str = Field(min_length=9, max_length=128)
    name: str = Field(default="", max_length=160)


class CareerEntry(Schema):
    title: str = Field(max_length=240)
    organization: str = Field(default="", max_length=240)
    description: str = Field(default="", max_length=6000)
    start: str = Field(default="", max_length=10)
    end: str = Field(default="", max_length=10)
    url: str = Field(default="", max_length=2000)


class DNA(Schema):
    @field_validator(
        "desired_roles",
        "acceptable_roles",
        "interests",
        "target_companies",
        "sectors",
        "languages",
        mode="after",
    )
    @classmethod
    def clean_lists(cls, values):
        return list(dict.fromkeys(v.strip()[:240] for v in values if v.strip()))

    name: str = Field(default="", max_length=160)
    headline: str = Field(default="", max_length=240)
    summary: str = Field(default="", max_length=8000)
    location: str = Field(default="", max_length=240)
    email: str = Field(default="", max_length=320)
    phone: str = Field(default="", max_length=80)
    github: str = Field(default="", max_length=2000)
    linkedin: str = Field(default="", max_length=2000)
    portfolio: str = Field(default="", max_length=2000)
    desired_roles: list[str] = Field(default_factory=list, max_length=40)
    acceptable_roles: list[str] = Field(default_factory=list, max_length=40)
    seniority: str = "unknown"
    work_models: list[Literal["remote", "hybrid", "onsite"]] = Field(default_factory=list)
    relocation: bool = False
    salary_min: float | None = Field(default=None, ge=0)
    salary_currency: str = "BRL"
    salary_period: Literal["month", "year", "hour"] = "month"
    experience_months: int | None = Field(default=None, ge=0, le=960)
    education_level: int | None = Field(default=None, ge=0, le=5)
    interests: list[str] = Field(default_factory=list, max_length=40)
    target_companies: list[str] = Field(default_factory=list, max_length=80)
    sectors: list[str] = Field(default_factory=list, max_length=40)
    goals: str = Field(default="", max_length=4000)
    languages: list[str] = Field(default_factory=list, max_length=30)
    experiences: list[CareerEntry] = Field(default_factory=list, max_length=60)
    education: list[CareerEntry] = Field(default_factory=list, max_length=40)
    certifications: list[CareerEntry] = Field(default_factory=list, max_length=60)
    projects: list[CareerEntry] = Field(default_factory=list, max_length=80)
    ai_consent: bool = False
    follow_up_days: int = Field(default=7, ge=1, le=90)
    follow_up_enabled: bool = True


class ProfileUpdate(Schema):
    data: DNA
    version: int = Field(ge=1)


class SkillInput(Schema):
    name: str = Field(min_length=1, max_length=120)
    category: str = Field(default="technical", max_length=120)
    level: int = Field(default=1, ge=1, le=5)
    months: int | None = Field(default=None, ge=0, le=960)
    last_used: str | None = Field(default=None, max_length=10)
    developing: bool = False


class EvidenceInput(Schema):
    kind: Literal["experience", "project", "education", "certification", "course", "github"]
    title: str = Field(min_length=2, max_length=240)
    description: str = Field(min_length=10, max_length=6000)
    url: str | None = Field(default=None, max_length=2000)
    confidence: float = Field(default=1, ge=0, le=1)


class Requirement(Schema):
    skill: str = Field(min_length=1, max_length=120)
    mandatory: bool = True
    description: str = Field(default="", max_length=2000)


class JobData(Schema):
    title: str = Field(min_length=1, max_length=240)
    company: str = Field(min_length=1, max_length=240)
    location: str = Field(default="", max_length=240)
    description: str = Field(min_length=20, max_length=60000)
    url: str | None = Field(default=None, max_length=2000)
    source: str = Field(default="manual", max_length=100)
    external_id: str | None = Field(default=None, max_length=160)
    work_model: Literal["remote", "hybrid", "onsite", "unknown"] = "unknown"
    seniority: Literal["intern", "junior", "mid", "senior", "lead", "unknown"] = "unknown"
    salary_min: float | None = Field(default=None, ge=0)
    salary_max: float | None = Field(default=None, ge=0)
    salary_currency: str = Field(default="BRL", max_length=10)
    salary_period: Literal["month", "year", "hour", "unknown"] = "month"
    experience_months: int | None = Field(default=None, ge=0, le=960)
    education_level: int | None = Field(default=None, ge=0, le=5)
    requirements: list[Requirement] = Field(default_factory=list, max_length=100)
    responsibilities: list[str] = Field(default_factory=list, max_length=80)
    soft_skills: list[str] = Field(default_factory=list, max_length=40)
    benefits: list[str] = Field(default_factory=list, max_length=60)
    languages: list[str] = Field(default_factory=list, max_length=30)
    keywords: list[str] = Field(default_factory=list, max_length=60)
    published_at: str | None = None
    deadline: str | None = None

    @model_validator(mode="after")
    def salary_range(self):
        if self.salary_min is not None and self.salary_max is not None:
            if self.salary_max < self.salary_min:
                raise ValueError("Salário máximo deve ser maior que o mínimo")
        return self


class ParseInput(Schema):
    text: str = Field(min_length=20, max_length=60000)


class UrlInput(Schema):
    url: str = Field(min_length=8, max_length=2000)


class StatusInput(Schema):
    status: str = Field(max_length=50)
    version: int = Field(ge=1)
    rejection_reason: str | None = Field(default=None, max_length=3000)


class TextInput(Schema):
    body: str = Field(min_length=1, max_length=12000)


class ContactInput(Schema):
    name: str = Field(min_length=1, max_length=240)
    email: EmailStr | None = None
    url: str | None = Field(default=None, max_length=2000)
    role: str = Field(default="", max_length=240)


class UtcSchema(Schema):
    @field_validator("*", mode="after")
    @classmethod
    def utc_datetime(cls, value):
        if isinstance(value, datetime):
            if value.tzinfo is None:
                raise ValueError("Informe data e hora com fuso horário")
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value


class FollowUpInput(UtcSchema):
    due_at: datetime


class VisitInput(UtcSchema):
    as_of: datetime


class InterviewInput(UtcSchema):
    title: str = Field(min_length=1, max_length=240)
    scheduled_at: datetime
    kind: Literal["hr", "technical", "case", "final"] = "hr"
    notes: str = Field(default="", max_length=8000)


class InterviewUpdate(Schema):
    feedback: str = Field(default="", max_length=12000)
    notes: str = Field(default="", max_length=8000)
    checklist: list[str] = Field(default_factory=list, max_length=30)


class InterviewSimulationInput(Schema):
    job_id: str | None = Field(default=None, max_length=100)
    title: str = Field(min_length=1, max_length=240)
    target_role: str = Field(min_length=1, max_length=160)
    target_seniority: Literal["intern", "junior", "mid", "senior", "lead", "unknown"] = "unknown"
    target_work_model: Literal["remote", "hybrid", "onsite", "unknown"] = "unknown"
    interview_type: Literal["behavioral", "technical", "situational", "mixed"] = "mixed"
    language: str = Field(default="pt-BR", max_length=10)
    max_questions: int = Field(default=5, ge=1, le=15)


class InterviewSimulationUpdate(Schema):
    status: Literal["created", "in_progress", "completed", "cancelled"] | None = None


class InterviewQuestionResponse(Schema):
    id: str
    simulation_id: str
    index: int
    question_type: str
    question_text: str
    expected_topics: list[str]
    difficulty: str


class InterviewResponseInput(Schema):
    response_text: str = Field(min_length=1, max_length=12000)


class InterviewResponseResponse(Schema):
    id: str
    simulation_id: str
    question_id: str
    question_index: int
    response_text: str
    responded_at: str


class InterviewFeedbackDimension(Schema):
    score: int = Field(ge=0, le=4)
    justification: str
    citations: list[str] = Field(default_factory=list)


class InterviewFeedbackResponse(Schema):
    id: str
    simulation_id: str
    relevance: InterviewFeedbackDimension
    structure: InterviewFeedbackDimension
    evidence: InterviewFeedbackDimension
    depth: InterviewFeedbackDimension
    overall_score: int | None
    improvement_plan: list[str]
    rubric_version: str
    generated_at: str
    model_used: str
    prompt_version: str


class InterviewSimulationResponse(Schema):
    id: str
    job_id: str | None
    title: str
    target_role: str
    target_seniority: str
    target_work_model: str
    interview_type: str
    language: str
    max_questions: int
    status: str
    current_question_index: int
    started_at: str | None
    completed_at: str | None
    settings: dict
    created_at: str
    questions: list[InterviewQuestionResponse] = Field(default_factory=list)
    responses: list[InterviewResponseResponse] = Field(default_factory=list)
    feedback: InterviewFeedbackResponse | None = None


class InterviewSimulationList(Schema):
    simulations: list[InterviewSimulationResponse]


class InterviewSimulationStart(Schema):
    """Response when starting a simulation - returns first question."""

    simulation: InterviewSimulationResponse
    current_question: InterviewQuestionResponse | None


class InterviewSimulationRespond(Schema):
    """Response after submitting a response - returns next question or completion."""

    simulation: InterviewSimulationResponse
    current_question: InterviewQuestionResponse | None
    is_complete: bool


class MessageInput(Schema):
    kind: Literal[
        "first_contact",
        "linkedin",
        "email",
        "application",
        "follow_up",
        "thanks",
        "reply",
        "interest",
        "update",
    ]
    instructions: str = Field(default="", max_length=3000)


class CoachInput(Schema):
    body: str = Field(min_length=1, max_length=6000)
    conversation_id: str | None = None
    job_id: str | None = None


class CareerGoalInput(Schema):
    title: str = Field(min_length=1, max_length=240)
    description: str = Field(default="", max_length=4000)
    target_role: str | None = Field(default=None, max_length=160)
    target_seniority: Literal["intern", "junior", "mid", "senior", "lead", "unknown"] | None = (
        "unknown"
    )
    target_work_model: Literal["remote", "hybrid", "onsite", "unknown"] | None = "unknown"
    target_location: str | None = Field(default=None, max_length=240)
    deadline: datetime | None = None
    hours_per_week: int | None = Field(default=None, ge=1, le=60)
    budget: float | None = Field(default=None, ge=0)


class CareerGoalUpdate(Schema):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    description: str | None = Field(default=None, max_length=4000)
    target_role: str | None = Field(default=None, max_length=160)
    target_seniority: Literal["intern", "junior", "mid", "senior", "lead", "unknown"] | None = None
    target_work_model: Literal["remote", "hybrid", "onsite", "unknown"] | None = None
    target_location: str | None = Field(default=None, max_length=240)
    deadline: datetime | None = None
    hours_per_week: int | None = Field(default=None, ge=1, le=60)
    budget: float | None = Field(default=None, ge=0)
    is_active: bool | None = None
    version: int = Field(ge=1)


class CareerGoalResponse(Schema):
    id: str
    title: str
    description: str
    target_role: str | None
    target_seniority: str | None
    target_work_model: str | None
    target_location: str | None
    deadline: str | None
    hours_per_week: int | None
    budget: float | None
    is_active: bool
    completed_at: str | None
    version: int
    created_at: str


class CareerGoalList(Schema):
    goals: list[CareerGoalResponse]
    active_goal_id: str | None


class CareerGapDimension(Schema):
    name: str
    coverage: float  # 0-1
    required_level: int  # 1-5
    user_level: int  # 0-5 (0 = not informed)
    evidence_status: Literal["not_informed", "declared", "with_evidence", "assessed"]
    job_count: int


class CareerGapItem(Schema):
    skill: str
    priority: float
    frequency: float  # how often appears in job requirements
    criticality: float  # mandatory vs nice-to-have weight
    distance: float  # required_level - user_level
    feasibility: float  # learning feasibility 0-1
    suggested_actions: list[str]


class CareerGapFilters(Schema):
    target_role: str | None = Field(default=None, max_length=160)
    target_seniority: Literal["intern", "junior", "mid", "senior", "lead", "unknown"] | None = None
    target_work_model: Literal["remote", "hybrid", "onsite", "unknown"] | None = None
    target_location: str | None = Field(default=None, max_length=240)
    time_window_days: int | None = Field(default=None, ge=1, le=365)
    min_jobs_threshold: int = Field(default=20, ge=5, le=100)


class CareerGapCompute(Schema):
    goal_id: str | None = None
    filters: CareerGapFilters | None = None
    force_recompute: bool = False


class CareerGapResponse(Schema):
    id: str
    goal_id: str
    target_role: str | None
    target_seniority: str | None
    target_work_model: str | None
    target_location: str | None
    time_window_days: int | None
    min_jobs_threshold: int
    formula_version: str
    weights: dict
    dimensions: list[CareerGapDimension]
    gaps: list[CareerGapItem]
    job_sample_size: int
    sufficient_sample: bool
    status: str
    error_message: str | None
    version: int
    created_at: str


class CareerPlanResource(Schema):
    title: str = Field(min_length=1, max_length=240)
    url: str = Field(min_length=8, max_length=2000)
    type: Literal["course", "book", "article", "video", "certification", "tool", "other"] = "course"
    access_type: Literal["free", "freemium", "paid", "subscription"] = "free"
    checked_at: datetime | None = None


class CareerPlanMilestoneInput(Schema):
    title: str = Field(min_length=1, max_length=240)
    description: str = Field(default="", max_length=4000)
    order: int = Field(default=0, ge=0)
    depends_on: list[str] = Field(default_factory=list)
    estimated_weeks: int = Field(default=1, ge=1, le=52)
    start_week: int | None = Field(default=None, ge=0)
    target_date: datetime | None = None
    completion_criteria: str = Field(default="", max_length=2000)
    resources: list[CareerPlanResource] = Field(default_factory=list)


class CareerPlanMilestoneUpdate(Schema):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    description: str | None = Field(default=None, max_length=4000)
    order: int | None = Field(default=None, ge=0)
    depends_on: list[str] | None = None
    estimated_weeks: int | None = Field(default=None, ge=1, le=52)
    start_week: int | None = Field(default=None, ge=0)
    target_date: datetime | None = None
    completion_criteria: str | None = Field(default=None, max_length=2000)
    resources: list[CareerPlanResource] | None = None
    status: Literal["pending", "in_progress", "completed", "skipped"] | None = None
    version: int = Field(ge=1)


class CareerPlanMilestoneResponse(Schema):
    id: str
    plan_id: str
    title: str
    description: str
    order: int
    depends_on: list[str]
    estimated_weeks: int
    start_week: int | None
    target_date: str | None
    completion_criteria: str
    resources: list[CareerPlanResource]
    status: str
    completed_at: str | None
    evidence_id: str | None
    version: int
    created_at: str


class CareerPlanInput(Schema):
    goal_id: str
    title: str = Field(min_length=1, max_length=240)
    description: str = Field(default="", max_length=4000)
    horizon_weeks: int = Field(default=12, ge=1, le=104)
    hours_per_week: int = Field(default=10, ge=1, le=60)
    budget: float | None = Field(default=None, ge=0)


class CareerPlanUpdate(Schema):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    description: str | None = Field(default=None, max_length=4000)
    horizon_weeks: int | None = Field(default=None, ge=1, le=104)
    hours_per_week: int | None = Field(default=None, ge=1, le=60)
    budget: float | None = Field(default=None, ge=0)
    status: Literal["draft", "active", "paused", "completed"] | None = None
    version: int = Field(ge=1)


class CareerPlanResponse(Schema):
    id: str
    goal_id: str
    title: str
    description: str
    horizon_weeks: int
    hours_per_week: int
    budget: float | None
    status: str
    started_at: str | None
    completed_at: str | None
    version: int
    created_at: str
    milestones: list[CareerPlanMilestoneResponse]


class SourceInput(Schema):
    provider: Literal["greenhouse", "lever"]
    board: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,100}$")
    enabled: bool = True


class TitleInput(Schema):
    title: str = Field(min_length=1, max_length=240)


class ArchiveInput(Schema):
    archived: bool


class SearchInput(Schema):
    name: str = Field(min_length=1, max_length=160)
    keywords: list[str] = Field(min_length=1, max_length=3)
    location: str = Field(default="", max_length=240)
    work_models: list[Literal["remote", "hybrid", "onsite"]] = Field(default_factory=list)
    seniority: Literal["unknown", "intern", "junior", "mid", "senior", "lead"] = "unknown"
    salary_min: float | None = Field(default=None, ge=0)
    providers: list[Literal["jooble", "greenhouse", "lever"]] = Field(min_length=1, max_length=3)
    enabled: bool = True
    cadence_hours: Literal[12, 24, 48, 168] | None = None

    @field_validator("keywords")
    @classmethod
    def terms(cls, values):
        if any(not v.strip() or len(v) > 160 for v in values):
            raise ValueError("Use de um a três termos, com até 160 caracteres cada.")
        return list(dict.fromkeys(v.strip() for v in values))


class DocumentInput(Schema):
    name: str = Field(min_length=1, max_length=240)
    kind: Literal["resume", "cover_letter", "note"] = "note"
    text: str = Field(min_length=1, max_length=60000)
    parent_id: str | None = None


class ResumeSelection(Schema):
    profile_version: int = Field(ge=1)
    experiences: list[int] | None = Field(default=None, max_length=60)
    projects: list[int] | None = Field(default=None, max_length=80)


class ResumeMode(str):
    ATS = "ats"
    HUMAN = "human"


class ResumeExportRequest(Schema):
    application_id: str
    mode: Literal["ats", "human"] = "ats"
    format: Literal["html", "docx"] = "docx"
    selection: ResumeSelection | None = None


class ResumeExportResponse(Schema):
    document_id: str
    filename: str
    content_base64: str
    mime_type: str
    mode: str
    format: str
    preview_text: str
    ats_compatibility_note: str


class ResumePreviewRequest(Schema):
    application_id: str
    mode: Literal["ats", "human"] = "ats"
    selection: ResumeSelection | None = None


class ResumePreviewResponse(Schema):
    text: str
    mode: str
    parent_id: str | None


class PasswordResetRequest(Schema):
    email: EmailStr


class PasswordResetConfirm(Schema):
    token: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=9, max_length=128)


class EmailVerificationRequest(Schema):
    email: EmailStr


class EmailVerificationConfirm(Schema):
    token: str = Field(min_length=1, max_length=128)


class AccountDeletionConfirm(Schema):
    password: str = Field(min_length=9, max_length=128)


class MFASetupTOTPResponse(Schema):
    secret: str
    qr_code_url: str
    backup_codes: list[str]


class MFATOTPVerify(Schema):
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class MFAWebAuthnRegisterBegin(Schema):
    name: str = Field(min_length=1, max_length=100)


class MFAWebAuthnRegisterComplete(Schema):
    id: str
    raw_id: str
    response: dict
    type: str = "public-key"
    name: str = Field(min_length=1, max_length=100)


class MFAWebAuthnAuthenticateBegin(Schema):
    challenge_token: str | None = None  # Required for login flow


class MFAWebAuthnAuthenticateComplete(Schema):
    id: str
    raw_id: str
    response: dict
    type: str = "public-key"
    challenge_token: str  # Required for login flow


class MFAStatus(Schema):
    mfa_enabled: bool
    mfa_totp_enabled: bool
    mfa_webauthn_enabled: bool
    backup_codes_remaining: int


class MFADisable(Schema):
    password: str = Field(min_length=9, max_length=128)


class MFALoginChallenge(Schema):
    """Response indicating MFA is required to complete login."""

    mfa_required: bool = True
    user_id: str
    mfa_totp_enabled: bool
    mfa_webauthn_enabled: bool
    backup_codes_remaining: int
    challenge_token: str  # Short-lived token to complete MFA login


class MFALoginVerify(Schema):
    """Request to verify MFA during login."""

    challenge_token: str
    method: Literal["totp", "webauthn", "backup"]
    code: str | None = None  # For TOTP or backup code
    credential: dict | None = None  # For WebAuthn


class AIConsentKind(str):
    PARSE_RESUME = "parse_resume"
    PARSE_JOB = "parse_job"
    ANALYZE_MATCH = "analyze_match"
    GENERATE_MESSAGE = "generate_message"
    PREPARE_INTERVIEW = "prepare_interview"
    CAREER_COACH = "career_coach"


class AIConsentRequest(Schema):
    kind: Literal[
        "parse_resume",
        "parse_job",
        "analyze_match",
        "generate_message",
        "prepare_interview",
        "career_coach",
    ]
    granted: bool


class AIConsentResponse(Schema):
    kind: str
    granted: bool
    granted_at: str | None
    revoked_at: str | None


class AIConsentStatus(Schema):
    consents: dict[str, AIConsentResponse]
