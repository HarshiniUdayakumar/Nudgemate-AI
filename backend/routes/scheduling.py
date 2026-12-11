from fastapi import APIRouter, Depends, HTTPException
from auth.auth_service import get_current_user
from models.schemas import SchedulingCheckRequest
from services.scheduling_service import detect_conflicts

router = APIRouter(
    prefix="/scheduling",
    tags=["Scheduling"]
)


@router.post("/check")
def check_schedule(
    data: SchedulingCheckRequest,
    current_user: dict = Depends(get_current_user)
):
    start = data.scheduled_start
    end = data.scheduled_end

    if start.tzinfo is None or end.tzinfo is None:
        raise HTTPException(
            status_code=400,
            detail="Schedule times must include timezone information"
        )

    if start >= end:
        raise HTTPException(
            status_code=400,
            detail="End time must be after start time"
        )

    conflicts = detect_conflicts(
        user_id=current_user["uid"],
        scheduled_start=start,
        scheduled_end=end
    )

    return {
        "has_conflict": len(conflicts) > 0,
        "total_conflicts": len(conflicts),
        "conflicts": conflicts
    }