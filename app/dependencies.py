"""FastAPI dependencies: how routes get settings, services and a database session.

Routes declare what they need, e.g. `chat: ChatService = Depends(get_chat_service)`,
and FastAPI builds it for every request. Tests can swap any of these with
`app.dependency_overrides[...]`.
"""
from functools import lru_cache

from fastapi import Depends
from sqlalchemy.orm import Session

from .config import Settings, get_settings
from .database import get_db
from .services import ChatService, GeminiService, HistoryRepository


@lru_cache
def get_gemini() -> GeminiService:
    """One Gemini client for the whole app (it is safe to reuse)."""
    s = get_settings()
    return GeminiService(
        api_key=s.ai_api_key,
        model=s.gemini_model,
        timeout_ms=s.gemini_timeout_ms,
        retry_attempts=s.gemini_retry_attempts,
    )


def get_history(db: Session = Depends(get_db)) -> HistoryRepository:
    return HistoryRepository(db)


def get_chat_service(
    gemini: GeminiService = Depends(get_gemini),
    history: HistoryRepository = Depends(get_history),
    settings: Settings = Depends(get_settings),
) -> ChatService:
    return ChatService(gemini, history, settings)
