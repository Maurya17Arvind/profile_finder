from fastapi import APIRouter
from pydantic import BaseModel

from app.core.plans import PlanLimits, load_plans

router = APIRouter(prefix="/public", tags=["public"])


class PublicPlan(BaseModel):
    id: str
    name: str
    tagline: str
    prices: dict[str, int]
    interval: str
    limits: PlanLimits
    features: list[str]
    highlight: bool


@router.get("/plans", response_model=list[PublicPlan])
def plans():
    """Public plan catalogue for the pricing page (amounts in minor units)."""
    return [PublicPlan.model_validate(p.model_dump()) for p in load_plans()]
