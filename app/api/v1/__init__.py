from fastapi import APIRouter

from app.api.v1 import validate

router = APIRouter(prefix="/v1")
router.include_router(validate.router)
