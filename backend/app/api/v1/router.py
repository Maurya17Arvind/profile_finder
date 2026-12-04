from fastapi import APIRouter

from app.api.v1 import account, auth, consent, discovery, integrations, oauth, public

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(account.router)
api_router.include_router(consent.consent_router)
api_router.include_router(consent.privacy_router)
api_router.include_router(discovery.discovery_router)
api_router.include_router(discovery.profiles_router)
api_router.include_router(integrations.router)
api_router.include_router(oauth.router)
api_router.include_router(public.router)
