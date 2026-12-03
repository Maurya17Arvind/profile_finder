from fastapi import APIRouter

from app.api.v1 import auth, consent

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(consent.consent_router)
api_router.include_router(consent.privacy_router)
