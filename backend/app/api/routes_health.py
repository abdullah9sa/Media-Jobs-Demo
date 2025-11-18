from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ..deps import get_db_session

router = APIRouter(tags=["health"])


@router.get(
    "/healthz",
    summary="Health check",
    description="Returns OK if the service and database connection are healthy.",
)
async def healthcheck(session: AsyncSession = Depends(get_db_session)) -> dict[str, str]:
    """Perform a lightweight DB check to ensure the connection is healthy."""

    await session.execute(text("SELECT 1"))
    return {"status": "ok"}

