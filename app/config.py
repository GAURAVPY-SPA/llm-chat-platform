"""App settings, read from environment variables (loaded from .env)."""
import os

from dotenv import load_dotenv

# Path of the .env file in the project root (also watched by the dev server, see main.py).
ENV_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")

# override=True: values in .env win over values already in the process environment.
# Without it, an old key inherited from before a restart would keep being used.
load_dotenv(ENV_FILE, override=True)


class Config:
    # AI_API_KEY is the name used in .env; GEMINI_API_KEY also works.
    GEMINI_API_KEY = os.getenv("AI_API_KEY") or os.getenv("GEMINI_API_KEY")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

    # Fail fast instead of retrying silently for minutes when the model is busy.
    GEMINI_TIMEOUT_MS = int(os.getenv("GEMINI_TIMEOUT_MS", "60000"))
    GEMINI_RETRY_ATTEMPTS = int(os.getenv("GEMINI_RETRY_ATTEMPTS", "2"))

    # Attachments: total upload size per question, and number of files.
    MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "20"))
    MAX_CONTENT_LENGTH = MAX_UPLOAD_MB * 1024 * 1024  # Flask rejects bigger requests
    MAX_FILES = int(os.getenv("MAX_FILES", "5"))

    HISTORY_LIMIT = int(os.getenv("HISTORY_LIMIT", "50"))  # entries shown on the page

    PORT = int(os.getenv("PORT", "5050"))  # 5000 is used by another program on this PC
    DEBUG = os.getenv("FLASK_DEBUG", "1") == "1"
