"""Dependencias compartidas por los endpoints."""

from typing import Annotated

from fastapi import Depends, Request
from psycopg_pool import AsyncConnectionPool

from app.config import Settings, get_settings
from app.core.gemini import GeminiClient


def get_pool(request: Request) -> AsyncConnectionPool:
    return request.app.state.pool


def get_gemini(request: Request) -> GeminiClient:
    return request.app.state.gemini


PoolDep = Annotated[AsyncConnectionPool, Depends(get_pool)]
GeminiDep = Annotated[GeminiClient, Depends(get_gemini)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
