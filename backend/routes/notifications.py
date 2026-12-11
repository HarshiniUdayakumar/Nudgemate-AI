
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException

from firebase_config import db
from auth.auth_service import get_current_user

router = APIRouter(
    prefix="/notifications",
    tags=["Notifications"]
)


def format_notification(doc):
    data = doc.to_dict()

    for field in ["created_at"]:
        if isinstance(data.get(field), datetime):
            data[field] = data[field].isoformat()

    data["notification_id"] = doc.id

    return data


# Get all notifications
@router.get("/")
def get_notifications(
    current_user: dict = Depends(get_current_user)
):
    docs = (
        db.collection("notifications")
        .where("user_id", "==", current_user["uid"])
        .stream()
    )

    notifications = [
        format_notification(doc) for doc in docs
    ]

    notifications.sort(
        key=lambda x: x.get("created_at", ""),
        reverse=True
    )

    return {
        "total": len(notifications),
        "notifications": notifications
    }


# Mark notification as read
@router.patch("/{notification_id}/read")
def mark_notification_read(
    notification_id: str,
    current_user: dict = Depends(get_current_user)
):
    notification_ref = db.collection("notifications").document(
        notification_id
    )

    doc = notification_ref.get()

    if not doc.exists:
        raise HTTPException(
            status_code=404,
            detail="Notification not found"
        )

    data = doc.to_dict()

    if data.get("user_id") != current_user["uid"]:
        raise HTTPException(
            status_code=403,
            detail="You cannot access this notification"
        )

    notification_ref.update({
        "read": True
    })

    return {
        "message": "Notification marked as read",
        "notification_id": notification_id
    }
