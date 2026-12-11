from datetime import datetime, timezone
from firebase_config import db


def record_activity(
    user_id: str,
    task_id: str,
    action: str,
    old_value=None,
    new_value=None
):
    activity_data = {
        "user_id": user_id,
        "task_id": task_id,
        "action": action,
        "old_value": old_value,
        "new_value": new_value,
        "timestamp": datetime.now(timezone.utc)
    }

    db.collection("task_activities").add(activity_data)

    return activity_data