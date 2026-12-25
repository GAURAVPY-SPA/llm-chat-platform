"""FastAPI application: creates the app, mounts static files and plugs in the routers."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .config import BASE_DIR
from .database import init_db
from .routers import api, web


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()  # create tables on startup
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="LLM Demo",
        description="Ask Google Gemini questions, attach files and keep chat history in MySQL.",
        version="2.0.0",
        lifespan=lifespan,
    )
    app.mount("/static", StaticFiles(directory=BASE_DIR / "app" / "static"), name="static")
    app.include_router(web.router)
    app.include_router(api.router)
    return app


app = create_app()
