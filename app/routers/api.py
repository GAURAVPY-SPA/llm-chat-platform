"""JSON API (documented automatically at /docs)."""
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import get_chat_service, get_history
from ..schemas import AskRequest, AskResponse, ConversationOut, ConversationSummary, ErrorOut, MessageOut
from ..services import ChatError, ChatService, HistoryRepository, UploadedFile

router = APIRouter(prefix="/api", tags=["api"])

ERRORS = {400: {"model": ErrorOut}, 413: {"model": ErrorOut}, 502: {"model": ErrorOut}}


def _ask(chat: ChatService, prompt: str, conversation_id: int | None, files: list[UploadedFile]) -> AskResponse:
    try:
        message = chat.ask(prompt, conversation_id, files)
    except ChatError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message) from e
    return AskResponse(conversation_id=message.conversation_id, message=MessageOut.model_validate(message))


@router.post("/ask", response_model=AskResponse, responses=ERRORS, summary="Ask a question")
def ask(body: AskRequest, chat: ChatService = Depends(get_chat_service)):
    """Ask Gemini a question. Pass `conversation_id` to ask a follow-up in an existing chat."""
    return _ask(chat, body.prompt, body.conversation_id, [])


@router.post("/ask/upload", response_model=AskResponse, responses=ERRORS, summary="Ask with attached files")
def ask_with_files(
    prompt: Annotated[str, Form()] = "",
    conversation_id: Annotated[int | None, Form()] = None,
    files: Annotated[list[UploadFile] | None, File(description="Images, PDF, Office or text files")] = None,
    chat: ChatService = Depends(get_chat_service),
):
    """Same as /api/ask, but as multipart/form-data so files can be attached."""
    uploads = [UploadedFile(f.filename, f.file.read()) for f in (files or []) if f.filename]
    return _ask(chat, prompt, conversation_id, uploads)


@router.get("/conversations", response_model=list[ConversationSummary], summary="List chats")
def list_conversations(
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    history: HistoryRepository = Depends(get_history),
):
    return history.list_conversations(limit)


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationOut,
    responses={404: {"model": ErrorOut}},
    summary="Get one chat with its messages",
)
def get_conversation(conversation_id: int, history: HistoryRepository = Depends(get_history)):
    conversation = history.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Chat not found")
    return conversation


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {"model": ErrorOut}},
    summary="Delete one chat",
)
def delete_conversation(conversation_id: int, history: HistoryRepository = Depends(get_history)):
    if not history.delete_conversation(conversation_id):
        raise HTTPException(status_code=404, detail="Chat not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/conversations", status_code=status.HTTP_204_NO_CONTENT, summary="Delete all chats")
def clear_conversations(history: HistoryRepository = Depends(get_history)):
    history.clear()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/health", summary="Check that the app and database are up")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok"}
