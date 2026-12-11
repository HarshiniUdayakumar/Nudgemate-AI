
from datetime import datetime, timedelta, timezone
from firebase_config import db


def sync_task_reminder(user_id: str, task_id: str, task_data: dict):

    reminder_ref = db.collection("reminders").document(task_id)
    existing = reminder_ref.get()
    existing_data = existing.to_dict() if existing.exists else {}

    now = datetime.now(timezone.utc)

    # Preserve the user's explicit reminder preference
    disabled_by_user = existing_data.get("disabled_by_user", False)

    # Completed tasks should not have active reminders
    if task_data.get("status") == "completed":
        if existing.exists:
            reminder_ref.update({
                "enabled": False,
                "status": "cancelled",
                "updated_at": now
            })
        return

    scheduled_start = task_data.get("scheduled_start")
    due_date = task_data.get("due_date")

    reminder_time = None
    message = None

    # Scheduled start has priority
    if scheduled_start:
        reminder_time = scheduled_start - timedelta(minutes=15)
        message = f"Your task '{task_data['title']}' starts in 15 minutes."

    elif due_date:
        reminder_time = due_date - timedelta(hours=1)
        message = f"Your task '{task_data['title']}' is due in 1 hour."

    # No eligible reminder time
    if reminder_time is None or reminder_time <= now:
        if existing.exists:
            reminder_ref.update({
                "enabled": False,
                "status": "cancelled",
                "updated_at": now
            })
        return

    # Preserve original creation time
    created_at = existing_data.get("created_at", now)

    # Respect manual user disable
    enabled = not disabled_by_user

    reminder_ref.set({
        "user_id": user_id,
        "task_id": task_id,
        "reminder_time": reminder_time,
        "message": message,
        "enabled": enabled,
        "status": "pending" if enabled else "cancelled",
        "disabled_by_user": disabled_by_user,
        "created_at": created_at,
        "updated_at": now
    })


def cancel_task_reminder(task_id: str):

    reminder_ref = db.collection("reminders").document(task_id)

    if reminder_ref.get().exists:
        reminder_ref.update({
            "enabled": False,
            "status": "cancelled",
            "updated_at": datetime.now(timezone.utc)
        })
