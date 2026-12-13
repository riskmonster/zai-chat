from fastapi import APIRouter

from app.api.v1 import (
    auth,
    conversations,
    health,
    messages,
    model_config,
    runs,
    skills,
    users,
)

router = APIRouter(prefix="/api/v1")
router.include_router(health.router)
router.include_router(auth.router)
router.include_router(users.router)
router.include_router(model_config.router)
router.include_router(skills.router)
router.include_router(messages.router)
router.include_router(conversations.router)
router.include_router(runs.router)
