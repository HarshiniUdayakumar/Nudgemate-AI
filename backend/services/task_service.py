from datetime import datetime, timezone
from fastapi import HTTPException

from firebase_config import db
from models.schemas import TaskCreate
from services.scheduling_service import detect_conflicts
from services.reminder_service import sync_task_reminder
from services.activity_service import record_activity


def create_user_task(
    user_id: str,
    task: TaskCreate,
    source: str = "manual"
) -> dict:
    """
    Shared pipeline used by BOTH manual task creation and confirmed AI tasks.
    """
    task_data = task.model_dump()
    task_data["user_id"] = user_id
    task_data["source"] = source  # Tracks whether created via "manual" or "ai"

    # 1. Validate due_date timezone
    due_date = task_data.get("due_date")
    if due_date is not None:
        if due_date.tzinfo is None or due_date.utcoffset() is None:
            raise HTTPException(
                status_code=400,
                detail="Due date must include timezone information"
            )

    # 2. Validate scheduling times & check conflicts
    start = task_data.get("scheduled_start")
    end = task_data.get("scheduled_end")

    if (start is None) != (end is None):
        raise HTTPException(
            status_code=400,
            detail="Both scheduled_start and scheduled_end are required"
        )

    if start and end:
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
            user_id=user_id,
            scheduled_start=start,
            scheduled_end=end
        )

        if conflicts:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": "Schedule conflict detected",
                    "conflicts": conflicts
                }
            )

    # 3. Save task to Firestore
    now = datetime.now(timezone.utc)
    task_data["created_at"] = now
    task_data["updated_at"] = now

    task_ref = db.collection("tasks").document()
    task_ref.set(task_data)

    # 4. Sync reminder
    sync_task_reminder(
        user_id=user_id,
        task_id=task_ref.id,
        task_data=task_data
    )

    # 5. Record activity
    record_activity(
        user_id=user_id,
        task_id=task_ref.id,
        action="created",
        new_value={
            "title": task_data["title"],
            "status": task_data["status"],
            "source": source
        }
    )

    return {
        "task_id": task_ref.id,
        "task": task_data
    }