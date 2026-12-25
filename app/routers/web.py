"""HTML pages (server-rendered with Jinja2)."""
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from ..config import BASE_DIR, Settings, get_settings
from ..dependencies import get_chat_service, get_gemini, get_history
from ..services import ALLOWED_EXTENSIONS, ChatError, ChatService, GeminiService, HistoryRepository, UploadedFile

router = APIRouter(tags=["pages"], include_in_schema=False)

templates = Jinja2Templates(directory=BASE_DIR / "app" / "templates")


def _localtime(value: datetime | None, fmt: str = "%Y-%m-%d %H:%M") -> str:
    """Show database timestamps in this computer's time zone."""
    if value is None:
        return ""
    if value.tzinfo is not None:
        value = value.astimezone()
    return value.strftime(fmt)


templates.env.filters["localtime"] = _localtime

SUGGESTIONS = [
    "Explain how AI works in simple words",
    "Write a polite leave application email",
    "Plan a 3-day trip to Goa on a budget",
    "What are the best practices for PHP security?",
]


def _render(
    request: Request,
    history: HistoryRepository,
    gemini: GeminiService,
    settings: Settings,
    conversation_id: int | None = None,
    prompt: str = "",
    error: str | None = None,
    status_code: int = 200,
) -> HTMLResponse:
    conversation = history.get_conversation(conversation_id) if conversation_id else None
    if conversation_id and conversation is None and not error:
        raise HTTPException(status_code=404, detail="Chat not found")
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "model": gemini.model,
            "conversation_id": conversation.id if conversation else None,
            "turns": conversation.messages if conversation else [],
            "prompt": prompt,
            "error": error,
            "conversations": history.list_conversations(settings.history_limit),
            # History sidebar is hidden by default; ?history=1 opens it (used after delete/clear).
            "show_history": request.query_params.get("history") == "1",
            "suggestions": SUGGESTIONS,
            "accept": ",".join(sorted(ALLOWED_EXTENSIONS)),
            "max_files": settings.max_files,
            "max_upload_mb": settings.max_upload_mb,
        },
        status_code=status_code,
    )


@router.get("/", response_class=HTMLResponse, name="index")
def index(
    request: Request,
    c: int | None = None,
    history: HistoryRepository = Depends(get_history),
    gemini: GeminiService = Depends(get_gemini),
    settings: Settings = Depends(get_settings),
):
    return _render(request, history, gemini, settings, conversation_id=c)


@router.post("/", response_class=HTMLResponse, name="ask")
def ask(
    request: Request,
    prompt: Annotated[str, Form()] = "",
    conversation_id: Annotated[int | None, Form()] = None,
    files: Annotated[list[UploadFile] | None, File()] = None,
    chat: ChatService = Depends(get_chat_service),
    history: HistoryRepository = Depends(get_history),
    gemini: GeminiService = Depends(get_gemini),
    settings: Settings = Depends(get_settings),
):
    uploads = [UploadedFile(f.filename, f.file.read()) for f in (files or []) if f.filename]
    try:
        message = chat.ask(prompt, conversation_id, uploads)
    except ChatError as e:
        # Show the page again with the error and the question still in the box.
        return _render(
            request, history, gemini, settings,
            conversation_id=conversation_id, prompt=prompt, error=e.message, status_code=e.status_code,
        )
    # Post/Redirect/Get: the box comes back empty and refreshing won't resend the question.
    url = f"{request.url_for('index')}?c={message.conversation_id}#turn-{message.id}"
    return RedirectResponse(url, status_code=303)


@router.post("/c/{conversation_id}/delete", name="delete_conversation")
def delete_conversation(
    request: Request,
    conversation_id: int,
    current: Annotated[int | None, Form()] = None,
    history: HistoryRepository = Depends(get_history),
):
    history.delete_conversation(conversation_id)
    url = f"{request.url_for('index')}?history=1"  # keep the sidebar open
    if current and current != conversation_id:
        url += f"&c={current}"
    return RedirectResponse(url, status_code=303)


@router.post("/history/clear", name="clear_history")
def clear_history(request: Request, history: HistoryRepository = Depends(get_history)):
    history.clear()
    return RedirectResponse(f"{request.url_for('index')}?history=1", status_code=303)
