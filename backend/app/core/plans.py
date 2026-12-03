"""Plan catalogue loaded from configuration (``config/plans.json`` or ``PLANS_CONFIG_PATH``)."""

import json
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel

from app.core.config import get_settings

DEFAULT_PATH = Path(__file__).resolve().parents[2] / "config" / "plans.json"


class PlanLimits(BaseModel):
    discovery_jobs_per_month: int
    connected_accounts: int
    platforms_per_job: int
    seats: int


class Plan(BaseModel):
    id: str
    name: str
    tagline: str
    prices: dict[str, int]
    interval: str
    limits: PlanLimits
    features: list[str]
    highlight: bool = False
    provider_price_env: dict[str, str] = {}


@lru_cache
def load_plans() -> list[Plan]:
    path = Path(get_settings().plans_config_path or DEFAULT_PATH)
    data = json.loads(path.read_text(encoding="utf-8"))
    return [Plan.model_validate(p) for p in data["plans"]]


def get_plan(plan_id: str) -> Plan:
    for plan in load_plans():
        if plan.id == plan_id:
            return plan
    raise KeyError(plan_id)
