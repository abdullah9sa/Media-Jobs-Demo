from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from .config import Settings, get_settings
from .database import get_session


async def get_db_session() -> AsyncSession:
    async for session in get_session():
        yield session


def get_config() -> Settings:
    return get_settings()


async def require_api_key(
    x_api_key: str | None = Header(default=None),
    settings: Settings = Depends(get_config),
) -> None:
    if not x_api_key or x_api_key != settings.api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
        )


async def require_provider_token(
    x_provider_token: str | None = Header(default=None),
    settings: Settings = Depends(get_config),
) -> None:
    if not x_provider_token or x_provider_token != settings.provider_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid provider token",
        )

