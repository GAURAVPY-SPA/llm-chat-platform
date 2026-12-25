"""Chat use case: validate input, call Gemini, save the turn.

Used by both the HTML pages (routers/web.py) and the JSON API (routers/api.py),
so the rules live in one place.
"""
from dataclasses import dataclass

from ..config import Settings
from ..models import Message
from .attachments import AttachmentError, to_content_block
from .gemini import GeminiService
from .history import HistoryRepository

DEFAULT_FILE_PROMPT = "Describe and summarize the attached file(s)."


@dataclass
class UploadedFile:
    filename: str
    data: bytes


class ChatError(Exception):
    """A problem to show to the user, with a matching HTTP status code."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class ChatService:
    def __init__(self, gemini: GeminiService, history: HistoryRepository, settings: Settings):
        self.gemini = gemini
        self.history = history
        self.settings = settings

    def ask(
        self,
        prompt: str,
        conversation_id: int | None = None,
        files: list[UploadedFile] | None = None,
    ) -> Message:
        prompt = (prompt or "").strip()
        files = [f for f in (files or []) if f.filename]

        # 1. Validate
        if not prompt and not files:
            raise ChatError("Please type a question or attach a file.")
        if len(files) > self.settings.max_files:
            raise ChatError(f"You can attach up to {self.settings.max_files} files.")
        if sum(len(f.data) for f in files) > self.settings.max_upload_bytes:
            raise ChatError(
                f"Attachments are too large. The total limit is {self.settings.max_upload_mb} MB.", 413
            )
        try:
            blocks = [to_content_block(f.filename, f.data) for f in files]
        except AttachmentError as e:
            raise ChatError(str(e)) from e

        # 2. Follow-up? Continue from the conversation's last answer.
        conversation = self.history.get_conversation(conversation_id) if conversation_id else None
        previous_id, transcript = None, None
        if conversation and conversation.messages:
            previous_id = conversation.messages[-1].interaction_id
            transcript = [{"prompt": m.prompt, "answer": m.answer} for m in conversation.messages]

        # 3. Ask Gemini
        question = prompt or DEFAULT_FILE_PROMPT
        try:
            reply = self.gemini.ask(question, blocks, previous_id, transcript)
        except Exception as e:
            raise ChatError(friendly_error(e), 502) from e

        # 4. Save
        return self.history.add_message(
            question,
            reply.text,
            self.gemini.model,
            [f.filename for f in files],
            conversation=conversation,
            interaction_id=reply.interaction_id,
        )


def friendly_error(e: Exception) -> str:
    """Short, readable message for common Gemini API errors."""
    text = str(e)
    lower = text.lower()
    if "api key not valid" in lower or "api_key_invalid" in lower or "permission_denied" in lower:
        return "API key error: the AI_API_KEY in .env is not valid. Check the key and save .env."
    if "429" in text or "rate limit" in lower or "quota" in lower:
        return "Rate limit reached for this API key or model. Wait a minute and try again."
    if "503" in text or "high demand" in lower or "unavailable" in lower:
        return "The model is busy right now (high demand). Please try again in a moment."
    if "timed out" in lower or "timeout" in lower:
        return "The model took too long to answer. Please try again."
    if "404" in text or "not found" in lower:
        return f"Model not available: check GEMINI_MODEL in .env. ({text[:200]})"
    return f"Gemini request failed: {text[:300]}"
