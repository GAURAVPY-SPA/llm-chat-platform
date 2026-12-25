"""Entry point: python main.py

Starts the Uvicorn server. Same as:
    uvicorn app.main:app --port 5050 --reload
"""
import uvicorn

from app.config import get_settings

if __name__ == "__main__":
    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=settings.port,
        reload=settings.debug,
        # In debug mode, editing .py files or .env restarts the server.
        reload_includes=[".env"] if settings.debug else None,
    )
