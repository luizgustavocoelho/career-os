"""Radar / Market Intelligence API - real job sources with provenance."""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.integrations.jobs import PROVIDERS, from_url
from app.integrations.search import ProviderError, request_page
from app.models import Job, JobSource, SavedJobSearch, now
from app.security import api_rate_limit, current_user, owned
from app.serializers import serialize
from app.services.scheduling import enqueue

router = APIRouter(prefix="/radar", tags=["radar"], dependencies=[Depends(api_rate_limit)])


class ProviderStatus(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    name: str
    type: Literal["search", "board"]
    configured: bool
    region: str | None = None
    last_error: str | None = None
    rate_limit_remaining: dict | None = None


class RadarSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    keywords: list[str] = Field(min_length=1, max_length=3)
    location: str = Field(default="", max_length=240)
    work_models: list[Literal["remote", "hybrid", "onsite"]] = Field(default_factory=list)
    seniority: Literal["unknown", "intern", "junior", "mid", "senior", "lead"] = "unknown"
    salary_min: float | None = Field(default=None, ge=0)
    providers: list[Literal["jooble", "greenhouse", "lever"]] = Field(min_length=1, max_length=3)
    page: int = Field(default=1, ge=1)
    per_page: int = Field(default=20, ge=1, le=100)


class RadarJobResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    title: str
    company: str
    location: str
    description: str
    url: str | None
    source: str
    external_id: str | None
    work_model: Literal["remote", "hybrid", "onsite", "unknown"]
    seniority: Literal["unknown", "intern", "junior", "mid", "senior", "lead"]
    salary_min: float | None
    salary_max: float | None
    salary_currency: str
    salary_period: Literal["month", "year", "hour", "unknown"]
    published_at: str | None
    provenance: dict  # provider, board, fetched_at, etc.


class RadarSearchResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    jobs: list[RadarJobResult]
    total: int
    page: int
    per_page: int
    providers_queried: list[str]
    provider_errors: dict[str, str]
    deduplicated_count: int
    filters_applied: dict


class SavedSearchRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    search_id: str


@router.get("/providers", response_model=list[ProviderStatus])
def list_providers(user=Depends(current_user)):
    """List available job providers with configuration status."""
    cfg = settings()
    providers = [
        ProviderStatus(
            id="jooble",
            name="Jooble",
            type="search",
            configured=bool(cfg.jooble_api_key),
            region=cfg.jooble_region,
        ),
        ProviderStatus(
            id="greenhouse",
            name="Greenhouse",
            type="board",
            configured=True,
        ),
        ProviderStatus(
            id="lever",
            name="Lever",
            type="board",
            configured=True,
        ),
    ]
    return providers


@router.post("/search", response_model=RadarSearchResponse)
def search_jobs(
    body: RadarSearchRequest,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Manual job search across configured providers with provenance tracking."""
    cfg = settings()
    all_jobs = []
    provider_errors = {}
    providers_queried = []

    # Track seen identities for deduplication
    seen_identities = set()
    deduplicated = 0

    for provider in body.providers:
        providers_queried.append(provider)
        try:
            if provider == "jooble":
                if not cfg.jooble_api_key:
                    provider_errors["jooble"] = "Jooble não configurado. Defina JOOBLE_API_KEY."
                    continue

                # Search Jooble for each keyword
                for keyword in body.keywords:
                    payload = request_page(keyword, body.location, body.page)
                    rows = payload.get("jobs", [])
                    if not isinstance(rows, list):
                        provider_errors["jooble"] = "Formato inesperado da API Jooble."
                        break

                    for row in rows[: body.per_page]:
                        from app.integrations.jobs import plain

                        description = plain(row.get("snippet"))[:60000]
                        if not row.get("title") or not row.get("company") or len(description) < 20:
                            continue

                        identity = f"jooble:{row.get('id')}"
                        if identity in seen_identities:
                            deduplicated += 1
                            continue
                        seen_identities.add(identity)

                        job_data = {
                            "id": identity,
                            "title": plain(row["title"])[:240],
                            "company": plain(row["company"])[:240],
                            "location": plain(row.get("location"))[:240],
                            "description": description,
                            "url": row.get("link"),
                            "source": "jooble",
                            "external_id": str(row["id"])[:160],
                            "work_model": "unknown",
                            "seniority": "unknown",
                            "salary_min": None,
                            "salary_max": None,
                            "salary_currency": "",
                            "salary_period": "unknown",
                            "published_at": None,
                            "provenance": {
                                "provider": "jooble",
                                "keyword": keyword,
                                "page": body.page,
                                "fetched_at": now().isoformat(),
                            },
                        }
                        all_jobs.append(job_data)

            elif provider in ("greenhouse", "lever"):
                # Search configured board sources
                sources = db.scalars(
                    select(JobSource).where(
                        JobSource.user_id == user.id,
                        JobSource.provider == provider,
                        JobSource.enabled.is_(True),
                    )
                ).all()

                if not sources:
                    provider_errors[provider] = f"Nenhuma fonte {provider} ativa configurada."
                    continue

                for source in sources:
                    for data in PROVIDERS[provider].list_jobs(source.board):
                        # Filter by keywords
                        from app.domain.skills import normalize

                        if not any(
                            normalize(term) in normalize(data.title + " " + data.description)
                            for term in body.keywords
                        ):
                            continue
                        # Filter by location (unknown locations pass through)
                        if body.location and data.location:
                            if normalize(body.location) not in normalize(data.location):
                                continue

                        identity = f"{provider}:{source.board}:{data.external_id}"
                        if identity in seen_identities:
                            deduplicated += 1
                            continue
                        seen_identities.add(identity)

                        job_data = {
                            "id": identity,
                            "title": data.title,
                            "company": data.company,
                            "location": data.location,
                            "description": data.description,
                            "url": data.url,
                            "source": f"{provider}:{source.board}",
                            "external_id": data.external_id,
                            "work_model": data.work_model,
                            "seniority": data.seniority,
                            "salary_min": data.salary_min,
                            "salary_max": data.salary_max,
                            "salary_currency": data.salary_currency,
                            "salary_period": data.salary_period,
                            "published_at": data.published_at.isoformat()
                            if data.published_at
                            else None,
                            "provenance": {
                                "provider": provider,
                                "board": source.board,
                                "fetched_at": now().isoformat(),
                            },
                        }
                        all_jobs.append(job_data)

        except ProviderError as e:
            provider_errors[provider] = str(e)
        except Exception as e:
            provider_errors[provider] = f"Erro inesperado: {type(e).__name__}"

    # Apply filters that don't silently discard unknown (FR-202)
    filtered_jobs = []
    for job in all_jobs:
        # Work model filter - unknown passes through
        if (
            body.work_models
            and job["work_model"] != "unknown"
            and job["work_model"] not in body.work_models
        ):
            continue
        # Seniority filter - unknown passes through
        if (
            body.seniority != "unknown"
            and job["seniority"] != "unknown"
            and job["seniority"] != body.seniority
        ):
            continue
        # Salary filter - only applies when currency/period match and max salary known
        if body.salary_min is not None and job["salary_max"] is not None:
            if job["salary_currency"] == "BRL" and job["salary_period"] == "month":
                if job["salary_max"] < body.salary_min:
                    continue
        filtered_jobs.append(job)

    # Paginate
    total = len(filtered_jobs)
    start = (body.page - 1) * body.per_page
    end = start + body.per_page
    paginated = filtered_jobs[start:end]

    return RadarSearchResponse(
        jobs=[RadarJobResult(**j) for j in paginated],
        total=total,
        page=body.page,
        per_page=body.per_page,
        providers_queried=providers_queried,
        provider_errors=provider_errors,
        deduplicated_count=deduplicated,
        filters_applied={
            "keywords": body.keywords,
            "location": body.location,
            "work_models": body.work_models,
            "seniority": body.seniority,
            "salary_min": body.salary_min,
        },
    )


@router.post("/search/from-url")
def search_from_url(
    body: dict,
    user=Depends(current_user),
):
    """Import a single job from a Greenhouse/Lever URL."""
    url = body.get("url")
    if not url:
        raise HTTPException(422, "URL é obrigatória.")
    return {
        "data": from_url(url).model_dump(),
        "method": "public_api",
        "review_required": True,
    }


@router.get("/saved-searches")
def list_saved_searches(
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """List saved searches with last run status."""
    searches = db.scalars(
        select(SavedJobSearch)
        .where(SavedJobSearch.user_id == user.id)
        .order_by(SavedJobSearch.created_at.desc())
    ).all()
    return [serialize(s) for s in searches]


@router.post("/saved-searches", status_code=201)
def create_saved_search(
    body: dict,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Create a saved search for periodic execution."""
    from app.schemas import SearchInput

    search_input = SearchInput(**body)
    search = SavedJobSearch(
        user_id=user.id,
        **search_input.model_dump(),
        next_run_at=now() if search_input.enabled and search_input.cadence_hours else None,
    )
    db.add(search)
    db.flush()
    return serialize(search)


@router.put("/saved-searches/{search_id}")
def update_saved_search(
    search_id: str,
    body: dict,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Update a saved search."""
    from datetime import timedelta

    from app.schemas import SearchInput

    search = owned(db, SavedJobSearch, search_id, user.id)
    search_input = SearchInput(**body)
    for k, v in search_input.model_dump().items():
        setattr(search, k, v)
    search.updated_at = now()
    search.next_run_at = (
        now() + timedelta(hours=search_input.cadence_hours)
        if search_input.enabled and search_input.cadence_hours
        else None
    )
    return serialize(search)


@router.delete("/saved-searches/{search_id}")
def delete_saved_search(
    search_id: str,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Delete a saved search."""
    db.delete(owned(db, SavedJobSearch, search_id, user.id))
    return {"deleted": True}


@router.post("/saved-searches/{search_id}/run", status_code=202)
def run_saved_search(
    search_id: str,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Manually trigger a saved search run."""
    search = owned(db, SavedJobSearch, search_id, user.id)
    if not search.enabled:
        raise HTTPException(409, "Ative a busca para executar.")
    return serialize(enqueue(db, search))


@router.get("/sources")
def list_sources(
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """List configured board sources (Greenhouse/Lever)."""
    from app.models import JobSource

    return [serialize(s) for s in db.scalars(select(JobSource).where(JobSource.user_id == user.id))]


@router.post("/sources", status_code=201)
def add_source(
    body: dict,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Add a board source (Greenhouse/Lever)."""
    from app.schemas import SourceInput

    source_input = SourceInput(**body)
    source = db.scalar(
        select(JobSource).where(
            JobSource.user_id == user.id,
            JobSource.provider == source_input.provider,
            JobSource.board == source_input.board,
        )
    )
    if not source:
        source = JobSource(user_id=user.id, **source_input.model_dump())
        db.add(source)
        db.flush()
    return serialize(source)


@router.post("/sources/{source_id}/sync", status_code=202)
def sync_source(
    source_id: str,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Sync a board source."""
    from fastapi import HTTPException

    from app.models import JobSource, Task

    source = owned(db, JobSource, source_id, user.id)
    if not source.enabled:
        raise HTTPException(409, "Ative a fonte antes de sincronizar.")

    # Check for existing pending/running sync
    tasks = db.scalars(
        select(Task).where(
            Task.user_id == user.id,
            Task.kind == "sync",
            Task.status.in_(["pending", "running"]),
        )
    )
    for t in tasks:
        if t.payload.get("source_id") == source_id:
            return serialize(t)

    task = Task(
        user_id=user.id,
        kind="sync",
        payload={"source_id": source_id},
        active_key=f"sync:{source_id}",
    )
    db.add(task)
    db.flush()
    return serialize(task)


@router.put("/sources/{source_id}")
def update_source(
    source_id: str,
    body: dict,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Update a board source."""
    from app.schemas import SourceInput

    source = owned(db, JobSource, source_id, user.id)
    source_input = SourceInput(**body)
    for key, value in source_input.model_dump().items():
        setattr(source, key, value)
    return serialize(source)


@router.delete("/sources/{source_id}")
def delete_source(
    source_id: str,
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """Delete a board source."""
    from app.models import JobSource

    db.delete(owned(db, JobSource, source_id, user.id))
    return {"deleted": True}


@router.get("/jobs")
def list_radar_jobs(
    q: str = "",
    company: str = "",
    location: str = "",
    work_model: str = "",
    seniority: str = "",
    source: str = "",
    favorite: bool = False,
    archived: bool = False,
    min_score: float | None = None,
    since: datetime | None = None,
    sort: str = "recent",
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    user=Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    """List jobs from radar (same as jobs listing but radar-specific)."""
    from sqlalchemy import case, func, or_

    query = (
        select(Job, JobSource)
        .outerjoin(JobSource, Job.source == JobSource.id)
        .where(
            Job.user_id == user.id,
            Job.archived_at.is_not(None) if archived else Job.archived_at.is_(None),
        )
    )
    for column, value in ((Job.company, company), (Job.location, location)):
        if value:
            query = query.where(column.icontains(value, autoescape=True))
    if q:
        query = query.where(
            or_(
                Job.title.icontains(q, autoescape=True),
                Job.company.icontains(q, autoescape=True),
                Job.description.icontains(q, autoescape=True),
            )
        )
    for column, value in (
        (Job.work_model, work_model),
        (Job.seniority, seniority),
        (Job.source, source),
    ):
        if value:
            query = query.where(column == value)
    if favorite:
        query = query.where(Job.favorite.is_(True))
    if min_score is not None:
        query = query.where(Job.score >= min_score)
    if since:
        query = query.where(Job.created_at >= since.replace(tzinfo=None))

    order = {
        "score": Job.score.desc().nullslast(),
        "priority": case(
            (Job.classification == "high", 4),
            (Job.classification == "worth", 3),
            (Job.classification == "review", 2),
            (Job.classification == "low", 1),
            else_=0,
        ).desc(),
        "salary": Job.salary_max.desc().nullslast(),
    }.get(sort, Job.created_at.desc())

    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.execute(
        query.order_by(order, Job.score.desc().nullslast(), Job.id)
        .offset((page - 1) * per_page)
        .limit(per_page)
    ).all()

    return {
        "items": [
            {
                **serialize(j, exclude=("description", "data")),
                "source_info": serialize(s) if s else None,
            }
            for j, s in rows
        ],
        "total": total,
        "page": page,
        "per_page": per_page,
    }
