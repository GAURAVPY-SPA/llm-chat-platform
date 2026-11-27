"""Turn uploaded files into Gemini content blocks."""
import base64
import os

from werkzeug.datastructures import FileStorage

IMAGE_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".bmp": "image/bmp",
    ".heic": "image/heic",
    ".heif": "image/heif",
}

DOCUMENT_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".doc": "application/msword",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".xls": "application/vnd.ms-excel",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".ppt": "application/vnd.ms-powerpoint",
}

# Sent to the model as plain text.
TEXT_EXTENSIONS = {
    ".txt", ".md", ".csv", ".json", ".xml", ".html", ".css", ".js", ".ts",
    ".py", ".php", ".sql", ".java", ".c", ".cpp", ".cs", ".go", ".rb", ".yml", ".yaml", ".log",
}

ALLOWED_EXTENSIONS = set(IMAGE_TYPES) | set(DOCUMENT_TYPES) | TEXT_EXTENSIONS


class AttachmentError(ValueError):
    """Raised for files we can't send to the model."""


def to_content_block(file: FileStorage) -> dict:
    """Build an interactions content block (image, document or text) from an uploaded file."""
    name = os.path.basename(file.filename or "file")
    ext = os.path.splitext(name)[1].lower()
    data = file.read()

    if not data:
        raise AttachmentError(f"'{name}' is empty.")

    if ext in IMAGE_TYPES:
        return {"type": "image", "mime_type": IMAGE_TYPES[ext], "data": _b64(data)}

    if ext in DOCUMENT_TYPES:
        return {"type": "document", "mime_type": DOCUMENT_TYPES[ext], "data": _b64(data)}

    if ext in TEXT_EXTENSIONS:
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = data.decode("latin-1")
        return {"type": "text", "text": f"--- File: {name} ---\n{text}\n--- End of {name} ---"}

    raise AttachmentError(
        f"'{name}' is not a supported file type. Use images, PDF, Office documents or text/code files."
    )


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")
