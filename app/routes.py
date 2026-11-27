"""Web routes."""
from flask import Blueprint, abort, current_app, redirect, render_template, request, url_for
from werkzeug.exceptions import RequestEntityTooLarge

from .services import ALLOWED_EXTENSIONS, AttachmentError, to_content_block

bp = Blueprint("main", __name__)

DEFAULT_FILE_PROMPT = "Describe and summarize the attached file(s)."

SUGGESTIONS = [
    "Explain how AI works in simple words",
    "Write a polite leave application email",
    "Plan a 3-day trip to Goa on a budget",
    "What are the best practices for PHP security?",
]


def _history():
    return current_app.extensions["history"]


def _friendly_error(e: Exception) -> str:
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


def _render(
    conversation_id: int | None = None,
    prompt: str = "",
    error: str | None = None,
    status: int = 200,
):
    turns = _history().conversation(conversation_id) if conversation_id else []
    if conversation_id and not turns and not error:
        abort(404)
    return (
        render_template(
            "index.html",
            model=current_app.extensions["gemini"].model,
            conversation_id=conversation_id if turns else None,
            turns=turns,
            prompt=prompt,
            error=error,
            conversations=_history().conversations(current_app.config["HISTORY_LIMIT"]),
            # History sidebar is hidden by default; ?history=1 opens it (used after delete/clear).
            show_history=request.args.get("history") == "1",
            suggestions=SUGGESTIONS,
            accept=",".join(sorted(ALLOWED_EXTENSIONS)),
            max_files=current_app.config["MAX_FILES"],
            max_upload_mb=current_app.config["MAX_UPLOAD_MB"],
        ),
        status,
    )


@bp.get("/")
def index():
    return _render(conversation_id=request.args.get("c", type=int))


@bp.post("/")
def ask():
    gemini = current_app.extensions["gemini"]
    prompt = request.form.get("prompt", "").strip()
    conversation_id = request.form.get("conversation_id", type=int)
    files = [f for f in request.files.getlist("files") if f and f.filename]

    def fail(message: str, status: int):
        return _render(conversation_id, prompt=prompt, error=message, status=status)

    if not prompt and not files:
        return fail("Please type a question or attach a file.", 400)

    max_files = current_app.config["MAX_FILES"]
    if len(files) > max_files:
        return fail(f"You can attach up to {max_files} files.", 400)

    try:
        blocks = [to_content_block(f) for f in files]
    except AttachmentError as e:
        return fail(str(e), 400)

    # Follow-up: continue from the conversation's last answer.
    previous_id, transcript = None, None
    if conversation_id:
        transcript = _history().conversation(conversation_id)
        if not transcript:
            conversation_id = None  # conversation was deleted; start a new one
        else:
            previous_id = transcript[-1]["interaction_id"]

    question = prompt or DEFAULT_FILE_PROMPT
    try:
        reply = gemini.ask(question, blocks, previous_id, transcript)
    except Exception as e:  # bad key, busy model, rate limit... keep the question so it can be retried
        current_app.logger.warning("Gemini request failed: %s", e)
        return fail(_friendly_error(e), 502)

    turn_id, conversation_id = _history().add(
        question,
        reply.text,
        gemini.model,
        [f.filename for f in files],
        conversation_id=conversation_id,
        interaction_id=reply.interaction_id,
    )
    # Redirect after POST: the box comes back empty and refreshing won't resend the question.
    return redirect(url_for("main.index", c=conversation_id, _anchor=f"turn-{turn_id}"))


@bp.post("/c/<int:conversation_id>/delete")
def delete_conversation(conversation_id: int):
    _history().delete_conversation(conversation_id)
    current = request.form.get("current", type=int)
    if current and current != conversation_id:
        return redirect(url_for("main.index", c=current, history=1))
    return redirect(url_for("main.index", history=1))  # keep the sidebar open


@bp.post("/history/clear")
def clear_history():
    _history().clear()
    return redirect(url_for("main.index", history=1))


@bp.app_errorhandler(RequestEntityTooLarge)
def too_large(_e):
    mb = current_app.config["MAX_UPLOAD_MB"]
    return _render(error=f"Attachments are too large. The total limit is {mb} MB.", status=413)
