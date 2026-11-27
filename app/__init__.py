"""Flask application factory."""
import os

from flask import Flask

from .config import Config
from .services import GeminiService, HistoryService


def create_app(config_class: type = Config) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)

    if not app.config["GEMINI_API_KEY"]:
        raise RuntimeError("AI_API_KEY is not set in .env")

    app.extensions["gemini"] = GeminiService(
        api_key=app.config["GEMINI_API_KEY"],
        model=app.config["GEMINI_MODEL"],
        timeout_ms=app.config["GEMINI_TIMEOUT_MS"],
        retry_attempts=app.config["GEMINI_RETRY_ATTEMPTS"],
    )

    # History database lives in instance/ (kept out of git).
    os.makedirs(app.instance_path, exist_ok=True)
    db_path = app.config.get("HISTORY_DB") or os.path.join(app.instance_path, "history.db")
    app.extensions["history"] = HistoryService(db_path)

    from .routes import bp
    app.register_blueprint(bp)

    return app
