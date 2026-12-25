from fastapi import APIRouter

from app.api.v1.audio import router as audio_router
from app.api.v1.auth import router as auth_router
from app.api.v1.auth import users as auth_users_router
from app.api.v1.chat import conversations, messages, runs
from app.api.v1.files import router as files_router
from app.api.v1.medrag import medrag_router
from app.api.v1.meta import about, health, skills
from app.api.v1.translation import router as translation_router

router = APIRouter(prefix="/api/v1")
router.include_router(about.router)
router.include_router(health.router)
router.include_router(auth_router.router)
router.include_router(auth_users_router.router)
router.include_router(audio_router.router)
router.include_router(files_router.router)
router.include_router(skills.router)
router.include_router(messages.router)
router.include_router(conversations.router)
router.include_router(runs.router)
router.include_router(translation_router.router)
router.include_router(medrag_router.router)
