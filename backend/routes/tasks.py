from fastapi import APIRouter, Depends, HTTPException, status
from datetime import datetime, timezone

from firebase_config import db
from auth.auth_service import get_current_user
from models.schemas import TaskCreate, TaskUpdate
from services.task_service import create_user_task
from services.activity_service import record_activity
from services.scheduling_service import detect_conflicts
from services.reminder_service import sync_task_reminder, cancel_task_reminder


router = APIRouter(
    prefix="/tasks",
    tags=["Tasks"]
)


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_task(
    task: TaskCreate,
    current_user: dict = Depends(get_current_user)
):
    result = create_user_task(
        user_id=current_user["uid"],
        task=task,
        source="manual"
    )

    return {
        "message": "Task created successfully",
        "task_id": result["task_id"],
        "task": result["task"]
    }


@router.get("/")
def get_all_tasks(
    current_user: dict = Depends(get_current_user)
):
    user_id = current_user["uid"]

    tasks_ref = (
        db.collection("tasks")
        .where("user_id", "==", user_id)
        .stream()
    )

    task_list = []

    for document in tasks_ref:
        task_data = document.to_dict()
        task_data["task_id"] = document.id
        task_list.append(task_data)

    return {
        "message": "Tasks retrieved successfully",
        "total_tasks": len(task_list),
        "tasks": task_list
    }


@router.get("/{task_id}")
def get_task(
    task_id: str,
    current_user: dict = Depends(get_current_user)
):
    user_id = current_user["uid"]

    task_ref = db.collection("tasks").document(task_id)
    task_doc = task_ref.get()

    if not task_doc.exists:
        raise HTTPException(
            status_code=404,
            detail="Task not found"
        )

    task_data = task_doc.to_dict()

    if task_data.get("user_id") != user_id:
        raise HTTPException(
            status_code=404,
            detail="Task not found"
        )

    return {
        "message": "Task retrieved successfully",
        "task_id": task_doc.id,
        "task": task_data
    }


@router.patch("/{task_id}")
def update_task(
    task_id: str,
    task: TaskUpdate,
    current_user: dict = Depends(get_current_user)
):
    user_id = current_user["uid"]

    task_ref = db.collection("tasks").document(task_id)
    task_doc = task_ref.get()

    if not task_doc.exists:
        raise HTTPException(status_code=404, detail="Task not found")

    old_task_data = task_doc.to_dict()

    if old_task_data.get("user_id") != user_id:
        raise HTTPException(status_code=404, detail="Task not found")

    update_data = task.model_dump(exclude_unset=True)

    if "due_date" in update_data:
        due_date = update_data["due_date"]

        if due_date is not None:
            if due_date.tzinfo is None or due_date.utcoffset() is None:
                raise HTTPException(
                    status_code=400,
                    detail="Due date must include timezone information"
                )

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="No fields provided for update"
        )

    # Check schedule changes before saving
    schedule_changed = (
        "scheduled_start" in update_data
        or "scheduled_end" in update_data
    )

    if schedule_changed:
        start = update_data.get(
            "scheduled_start",
            old_task_data.get("scheduled_start")
        )

        end = update_data.get(
            "scheduled_end",
            old_task_data.get("scheduled_end")
        )

        # Both schedule fields must be set or both cleared
        if (start is None) != (end is None):
            raise HTTPException(
                status_code=400,
                detail="Both scheduled_start and scheduled_end are required"
            )

        if start is not None and end is not None:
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
                scheduled_end=end,
                exclude_task_id=task_id
            )

            if conflicts:
                raise HTTPException(
                    status_code=409,
                    detail={
                        "message": "Schedule conflict detected",
                        "conflicts": conflicts
                    }
                )

    # Save only after all validations pass
    update_data["updated_at"] = datetime.now(timezone.utc)
    task_ref.update(update_data)
    updated_data = task_ref.get().to_dict()

    if any(field in update_data for field in [
        "title",
        "status",
        "due_date",
        "scheduled_start",
        "scheduled_end"
    ]):
        sync_task_reminder(
            user_id=user_id,
            task_id=task_id,
            task_data=updated_data
        )

    # Track status changes
    if (
        "status" in update_data
        and old_task_data.get("status") != update_data["status"]
    ):
        new_status = update_data["status"]

        action = (
            "completed"
            if new_status == "completed"
            else "status_changed"
        )

        record_activity(
            user_id=user_id,
            task_id=task_id,
            action=action,
            old_value=old_task_data.get("status"),
            new_value=new_status
        )

    # Track due-date changes
    if (
        "due_date" in update_data
        and old_task_data.get("due_date") != update_data["due_date"]
    ):
        record_activity(
            user_id=user_id,
            task_id=task_id,
            action="due_date_changed",
            old_value=old_task_data.get("due_date"),
            new_value=update_data["due_date"]
        )

    # Track schedule changes
    if schedule_changed:
        record_activity(
            user_id=user_id,
            task_id=task_id,
            action="schedule_changed",
            old_value={
                "scheduled_start": old_task_data.get("scheduled_start"),
                "scheduled_end": old_task_data.get("scheduled_end")
            },
            new_value={
                "scheduled_start": update_data.get(
                    "scheduled_start",
                    old_task_data.get("scheduled_start")
                ),
                "scheduled_end": update_data.get(
                    "scheduled_end",
                    old_task_data.get("scheduled_end")
                )
            }
        )

    return {
        "message": "Task updated successfully",
        "task_id": task_id,
        "task": updated_data
    }


@router.delete("/{task_id}")
def delete_task(
    task_id: str,
    current_user: dict = Depends(get_current_user)
):
    user_id = current_user["uid"]

    task_ref = db.collection("tasks").document(task_id)
    task_doc = task_ref.get()

    if not task_doc.exists:
        raise HTTPException(
            status_code=404,
            detail="Task not found"
        )

    task_data = task_doc.to_dict()

    if task_data.get("user_id") != user_id:
        raise HTTPException(
            status_code=404,
            detail="Task not found"
        )

    task_ref.delete()
    cancel_task_reminder(task_id)

    record_activity(
        user_id=user_id,
        task_id=task_id,
        action="deleted",
        old_value={
            "title": task_data.get("title"),
            "status": task_data.get("status")
        }
    )

    return {
        "message": "Task deleted successfully",
        "task_id": task_id
    }


@router.get("/{task_id}/history")
def get_task_history(
    task_id: str,
    current_user: dict = Depends(get_current_user)
):
    user_id = current_user["uid"]

    task_ref = db.collection("tasks").document(task_id)
    task_doc = task_ref.get()

    if not task_doc.exists:
        raise HTTPException(
            status_code=404,
            detail="Task not found"
        )

    if task_doc.to_dict().get("user_id") != user_id:
        raise HTTPException(
            status_code=404,
            detail="Task not found"
        )

    activities_ref = (
        db.collection("task_activities")
        .where("task_id", "==", task_id)
        .stream()
    )

    activity_list = []

    for document in activities_ref:
        activity = document.to_dict()

        if activity.get("user_id") == user_id:
            activity["activity_id"] = document.id
            activity_list.append(activity)

    activity_list.sort(
        key=lambda item: item["timestamp"]
    )

    return {
        "message": "Task history retrieved successfully",
        "task_id": task_id,
        "total_activities": len(activity_list),
        "activities": activity_list
    }