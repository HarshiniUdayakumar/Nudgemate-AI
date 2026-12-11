
from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime, timezone

from auth.auth_service import get_current_user
from firebase_config import db
from models.schemas import ReminderUpdate

router = APIRouter(
    prefix="/reminders",
    tags=["Reminders"]
)


def format_reminder(doc):
    data = doc.to_dict()

    for field in ["reminder_time", "created_at", "updated_at"]:
        value = data.get(field)

        if value is not None:
            data[field] = value.isoformat()

    data["reminder_id"] = doc.id
    return data


# 1. GET ALL REMINDERS
@router.get("/")
def get_reminders(
    current_user: dict = Depends(get_current_user)
):
    user_id = current_user["uid"]

    docs = (
        db.collection("reminders")
        .where("user_id", "==", user_id)
        .stream()
    )

    reminders = [format_reminder(doc) for doc in docs]

    reminders.sort(key=lambda x: x["reminder_time"])

    return {
        "total": len(reminders),
        "reminders": reminders
    }


# 2. GET UPCOMING ACTIVE REMINDERS
@router.get("/upcoming")
def get_upcoming_reminders(
    current_user: dict = Depends(get_current_user)
):
    user_id = current_user["uid"]
    now = datetime.now(timezone.utc)

    docs = (
        db.collection("reminders")
        .where("user_id", "==", user_id)
        .stream()
    )

    reminders = []

    for doc in docs:
        data = doc.to_dict()
        reminder_time = data.get("reminder_time")

        if (
            data.get("enabled") is True
            and data.get("status") == "pending"
            and reminder_time is not None
            and reminder_time >= now
        ):
            reminders.append(format_reminder(doc))

    reminders.sort(key=lambda x: x["reminder_time"])

    return {
        "total": len(reminders),
        "reminders": reminders
    }


# 3. GET ONE REMINDER
@router.get("/{reminder_id}")
def get_reminder(
    reminder_id: str,
    current_user: dict = Depends(get_current_user)
):
    user_id = current_user["uid"]

    reminder_ref = db.collection("reminders").document(reminder_id)
    reminder_doc = reminder_ref.get()

    if not reminder_doc.exists:
        raise HTTPException(status_code=404, detail="Reminder not found")

    if reminder_doc.to_dict().get("user_id") != user_id:
        raise HTTPException(status_code=404, detail="Reminder not found")

    return {
        "reminder": format_reminder(reminder_doc)
    }


# 4. ENABLE / DISABLE REMINDER
@router.patch("/{reminder_id}")
def update_reminder(
    reminder_id: str,
    reminder: ReminderUpdate,
    current_user: dict = Depends(get_current_user)
):
    user_id = current_user["uid"]

    reminder_ref = db.collection("reminders").document(reminder_id)
    reminder_doc = reminder_ref.get()

    if not reminder_doc.exists:
        raise HTTPException(status_code=404, detail="Reminder not found")

    old_data = reminder_doc.to_dict()

    if old_data.get("user_id") != user_id:
        raise HTTPException(status_code=404, detail="Reminder not found")

    now = datetime.now(timezone.utc)

    if reminder.enabled:
        reminder_time = old_data.get("reminder_time")

        if reminder_time is None or reminder_time <= now:
            raise HTTPException(
                status_code=400,
                detail="Cannot enable a reminder whose scheduled time has passed"
            )

        new_status = "pending"

    else:
        new_status = "cancelled"

    reminder_ref.update({
        "enabled": reminder.enabled,
        "status": new_status,
        "disabled_by_user": not reminder.enabled,
        "updated_at": now
    })

    return {
        "message": "Reminder updated successfully",
        "reminder": format_reminder(reminder_ref.get())
    }


# 5. CANCEL REMINDER
@router.delete("/{reminder_id}")
def delete_reminder(
    reminder_id: str,
    current_user: dict = Depends(get_current_user)
):
    user_id = current_user["uid"]

    reminder_ref = db.collection("reminders").document(reminder_id)
    reminder_doc = reminder_ref.get()

    if not reminder_doc.exists:
        raise HTTPException(status_code=404, detail="Reminder not found")

    if reminder_doc.to_dict().get("user_id") != user_id:
        raise HTTPException(status_code=404, detail="Reminder not found")

    # Soft cancellation: preserve the user's preference
    now = datetime.now(timezone.utc)

    reminder_ref.update({
        "enabled": False,
        "status": "cancelled",
        "disabled_by_user": True,
        "updated_at": now
    })

    return {
        "message": "Reminder cancelled successfully",
        "reminder_id": reminder_id
    }
