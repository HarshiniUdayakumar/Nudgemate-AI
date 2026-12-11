
from datetime import datetime, timezone
from google.cloud import firestore
from firebase_config import db


@firestore.transactional
def deliver_notification(transaction, reminder_ref, notification_ref, now):

    reminder = reminder_ref.get(transaction=transaction)

    if not reminder.exists:
        return False

    data = reminder.to_dict()

    if data.get("enabled") is not True:
        return False

    if data.get("status") != "pending":
        return False

    reminder_time = data.get("reminder_time")

    if not reminder_time or reminder_time > now:
        return False

    notification_data = {
        "user_id": data["user_id"],
        "task_id": data["task_id"],
        "reminder_id": reminder_ref.id,
        "title": "Task Reminder",
        "message": data["message"],
        "type": "task_reminder",
        "read": False,
        "created_at": now
    }

    transaction.create(notification_ref, notification_data)

    transaction.update(reminder_ref, {
        "enabled": False,
        "status": "sent",
        "sent_at": now,
        "updated_at": now
    })

    return True


def process_due_reminders():

    now = datetime.now(timezone.utc)

    reminders = db.collection("reminders").stream()

    for doc in reminders:

        data = doc.to_dict()

        if data.get("enabled") is not True:
            continue

        if data.get("status") != "pending":
            continue

        reminder_time = data.get("reminder_time")

        if not reminder_time or reminder_time > now:
            continue

        notification_ref = db.collection("notifications").document()
        transaction = db.transaction()

        try:
            delivered = deliver_notification(
                transaction,
                doc.reference,
                notification_ref,
                now
            )

            if delivered:
                print(f"Notification delivered for task: {data['task_id']}")

        except Exception as error:
            print(f"Notification error for {doc.id}: {error}")
