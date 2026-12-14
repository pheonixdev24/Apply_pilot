from fastapi import APIRouter

from app.api import bot, health, profile, resumes

api_router = APIRouter(prefix="/api")
api_router.include_router(health.router)
api_router.include_router(profile.router)
api_router.include_router(resumes.router)
api_router.include_router(bot.router)
