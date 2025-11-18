from __future__ import annotations

"""
Service layer for media jobs.

This module contains the job lifecycle/state machine and hides persistence details
behind a small set of functions. FastAPI routes call into this layer so that HTTP
transport concerns remain thin and job logic stays centralized.
"""

import asyncio
import logging
import random
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from ..models import MediaJob

logger = logging.getLogger(__name__)


class JobNotFoundError(Exception):
    """Raised when a media job cannot be located."""


class InvalidJobStateError(Exception):
    """Raised when a job transition is not allowed for the current state."""


async def _get_job(session: AsyncSession, job_id: int) -> MediaJob:
    """Retrieve a single job by id or raise JobNotFoundError."""

    result = await session.execute(
        select(MediaJob).where(MediaJob.id == job_id),
    )
    job = result.scalar_one_or_none()
    if not job:
        raise JobNotFoundError(f"Job {job_id} not found")
    return job


async def create_job(
    session: AsyncSession,
    *,
    input_params: dict[str, Any],
    provider_reference: str | None = None,
) -> MediaJob:
    """
    Create a new media job and transition it from ``pending`` to ``running``.

    The initial row is inserted with a ``pending`` status and then immediately
    updated to ``running`` to reflect that the job has been accepted for
    processing.
    """

    job = MediaJob(
        status="pending",
        input_params=input_params,
        provider_reference=provider_reference,
    )
    session.add(job)
    await session.flush()

    # Transition to running immediately after persisting the initial record.
    job.status = "running"
    await session.commit()
    await session.refresh(job)
    logger.info("Created job %s with status %s", job.id, job.status)
    return job


async def get_job(session: AsyncSession, job_id: int) -> MediaJob:
    """Return a media job by id or raise JobNotFoundError."""

    return await _get_job(session, job_id)


async def complete_job(
    session: AsyncSession,
    job_id: int,
    *,
    result: dict[str, Any] | None = None,
    provider_reference: str | None = None,
) -> MediaJob:
    """
    Mark a job as completed.

    Allowed from ``pending`` or ``running`` only. Other states raise
    InvalidJobStateError to prevent overwriting terminal states.
    """

    job = await _get_job(session, job_id)
    if job.status not in {"running", "pending"}:
        raise InvalidJobStateError(
            f"Cannot complete job {job_id} from status {job.status}",
        )

    previous_status = job.status
    job.status = "completed"
    job.result = result
    job.error_message = None
    if provider_reference is not None:
        job.provider_reference = provider_reference

    await session.commit()
    await session.refresh(job)
    logger.info(
        "Completed job %s (status %s -> %s)",
        job.id,
        previous_status,
        job.status,
    )
    return job


async def fail_job(
    session: AsyncSession,
    job_id: int,
    *,
    error_message: str,
    provider_reference: str | None = None,
) -> MediaJob:
    """
    Mark a job as failed.

    Allowed from ``pending`` or ``running`` only. Other states raise
    InvalidJobStateError to prevent overwriting terminal states.
    """

    job = await _get_job(session, job_id)
    if job.status not in {"running", "pending"}:
        raise InvalidJobStateError(
            f"Cannot fail job {job_id} from status {job.status}",
        )

    previous_status = job.status
    job.status = "failed"
    job.error_message = error_message
    if provider_reference is not None:
        job.provider_reference = provider_reference

    await session.commit()
    await session.refresh(job)
    logger.info(
        "Failed job %s (status %s -> %s): %s",
        job.id,
        previous_status,
        job.status,
        error_message,
    )
    return job


async def simulate_job_outcome(
    job_id: int,
    session_factory: async_sessionmaker[AsyncSession],
    delay_range: tuple[float, float] = (2.0, 5.0),
    success_rate: float = 0.7,
) -> None:
    """
    Naive simulation that randomly completes or fails a job after a delay.

    This is intended to mimic an external provider calling back into the system.
    It shares the same state transition functions used by the webhook so that
    all job lifecycle rules are enforced consistently.
    """

    await asyncio.sleep(random.uniform(*delay_range))

    async with session_factory() as session:
        try:
            if random.random() <= success_rate:
                await complete_job(
                    session,
                    job_id,
                    result={"message": "Simulated success"},
                )
            else:
                await fail_job(
                    session,
                    job_id,
                    error_message="Simulated failure",
                )
        except JobNotFoundError:
            # Job was deleted or never existed; nothing to do.
            logger.info("Simulated job %s no longer exists; ignoring", job_id)
            return
        except InvalidJobStateError:
            # Already completed externally; ignore.
            logger.info(
                "Simulated job %s already in terminal state; ignoring", job_id
            )
            return


