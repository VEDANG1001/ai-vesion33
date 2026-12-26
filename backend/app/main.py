"""FastAPI entry point for MoodAI — Emotion-Aware Real-Time AI Voice Assistant."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.router import api_v1_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import setup_logging
from app.database.session import close_db, init_db
from app.websocket.voice_ws import router as ws_router

settings = get_settings()
setup_logging(settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database schema on startup and dispose resources on shutdown."""
    logger.info("Starting %s v%s (%s)...", settings.app_name, __version__, settings.app_env)
    try:
        await init_db()
    except Exception as exc:
        logger.error("Database initialization failed on startup: %s", exc)
    yield
    await close_db()
    logger.info("%s stopped.", settings.app_name)


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    app = FastAPI(
        title="MoodAI — Emotion-Aware AI Voice Assistant API",
        description=(
            "Real-time emotion-aware voice assistant backend featuring VAD, Whisper STT, "
            "Hugging Face Speech Emotion Recognition, emotion-adapted LLM streaming, "
            "and multi-provider Text-to-Speech."
        ),
        version=__version__,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    app.include_router(api_v1_router, prefix=settings.api_v1_prefix)
    app.include_router(ws_router)

    @app.get("/", tags=["Root"])
    async def root() -> dict:
        return {
            "name": settings.app_name,
            "version": __version__,
            "docs": "/docs",
            "health": f"{settings.api_v1_prefix}/health",
            "websocket": "/ws/voice/{conversation_id}",
        }

    return app


app = create_app()
