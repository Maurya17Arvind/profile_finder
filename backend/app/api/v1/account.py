from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import User
from app.schemas.account import DashboardOverview
from app.services import dashboard_service

router = APIRouter(prefix="/account", tags=["account"])


@router.get("/overview", response_model=DashboardOverview)
def overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Everything the dashboard needs in one round trip: plan usage, counts, security, activity."""
    return dashboard_service.overview(db, user)
