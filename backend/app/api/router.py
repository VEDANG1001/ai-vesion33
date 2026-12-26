"""Aggregated API v1 router."""

from fastapi import APIRouter

from app.api import audio, chat, conversations, emotion, health, memory

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(conversations.router)
api_v1_router.include_router(emotion.router)
api_v1_router.include_router(chat.router)
api_v1_router.include_router(audio.router)
api_v1_router.include_router(memory.router)
