from firebase_config import db


def detect_conflicts(
    user_id: str,
    scheduled_start,
    scheduled_end,
    exclude_task_id=None
):
    tasks_ref = (
        db.collection("tasks")
        .where("user_id", "==", user_id)
        .stream()
    )

    conflicts = []

    for doc in tasks_ref:
        if doc.id == exclude_task_id:
            continue

        task = doc.to_dict()

        existing_start = task.get("scheduled_start")
        existing_end = task.get("scheduled_end")

        if not existing_start or not existing_end:
            continue

        if task.get("status") == "completed":
            continue

        if scheduled_start < existing_end and scheduled_end > existing_start:
            conflicts.append({
                "task_id": doc.id,
                "title": task.get("title"),
                 "scheduled_start": existing_start.isoformat(),
                 "scheduled_end": existing_end.isoformat()
            })

    return conflicts