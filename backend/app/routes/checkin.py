"""GET and POST /api/check-in (spec 3.4)."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from .. import checkin
from ..auth import User, current_user, get_conn

router = APIRouter()


class PositionIn(BaseModel):
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)
    accuracy_m: float | None = Field(None, ge=0)


@router.get("/api/check-in")
def pending(user: User = Depends(current_user), conn=Depends(get_conn)):
    return checkin.describe_pending(conn, user)


@router.post("/api/check-in", status_code=201)
def check_in(body: PositionIn | None = None, user: User = Depends(current_user), conn=Depends(get_conn)):
    return checkin.check_in(conn, user, (body or PositionIn()).model_dump())
