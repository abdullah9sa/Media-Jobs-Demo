from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import async_session_factory
from ..deps import get_db_session, require_api_key, require_provider_token
from ..schemas import MediaJobCreate, MediaJobRead, MediaJobWebhookUpdate
from ..services import jobs as job_service

router = APIRouter(
    prefix="/jobs",
    tags=["jobs"],
)


@router.post(
    "",
    response_model=MediaJobRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_api_key)],
    summary="Create a media job",
    description=(
        "Create a new media job, storing the input parameters and transitioning "
        "its status from `pending` to `running`. A background task simulates an "
        "external provider that will eventually complete or fail the job."
    ),
)
async def create_job_endpoint(
    payload: MediaJobCreate,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_db_session),
) -> MediaJobRead:
    """Create a job and enqueue a background task that simulates provider callbacks."""

    job = await job_service.create_job(
        session,
        input_params=payload.input_params,
        provider_reference=payload.provider_reference,
    )

    background_tasks.add_task(
        job_service.simulate_job_outcome,
        job.id,
        async_session_factory,
    )
    return MediaJobRead.model_validate(job)


@router.get(
    "/{job_id}",
    response_model=MediaJobRead,
    dependencies=[Depends(require_api_key)],
    summary="Get job by id",
    description="Fetch a single media job by id, returning status and details.",
)
async def get_job_endpoint(
    job_id: int,
    session: AsyncSession = Depends(get_db_session),
) -> MediaJobRead:
    """Return a single job by id or 404 if it does not exist."""

    try:
        job = await job_service.get_job(session, job_id)
    except job_service.JobNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    return MediaJobRead.model_validate(job)


@router.post(
    "/webhook",
    dependencies=[Depends(require_provider_token)],
    summary="Provider webhook to complete or fail a job",
    description=(
        "Webhook used by a media processing provider to mark a job as "
        "`completed` or `failed`. Invalid state transitions result in a "
        "`409 Conflict`."
    ),
)
async def webhook_endpoint(
    payload: MediaJobWebhookUpdate,
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    """Simulate an external provider completing or failing a job."""

    try:
        if payload.status == "completed":
            await job_service.complete_job(
                session,
                payload.job_id,
                result=payload.result,
                provider_reference=payload.provider_reference,
            )
        else:
            await job_service.fail_job(
                session,
                payload.job_id,
                error_message=payload.error_message or "Unknown error",
                provider_reference=payload.provider_reference,
            )
    except job_service.JobNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    except job_service.InvalidJobStateError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )

    return {"status": "ok"}

