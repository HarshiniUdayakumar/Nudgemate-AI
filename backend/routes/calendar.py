from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime
from auth.auth_service import get_current_user
from firebase_config import db
from datetime import datetime, timezone

router = APIRouter(
    prefix="/calendar",
    tags=["Calendar"]
)


@router.get("/tasks")
def get_calendar_tasks(
    start_date: datetime,
    end_date: datetime,
    current_user: dict = Depends(get_current_user)
):
    if start_date.tzinfo is None or end_date.tzinfo is None:
        raise HTTPException(
            status_code=400,
            detail="Dates must include timezone information"
        )

    if start_date > end_date:
        raise HTTPException(
            status_code=400,
            detail="start_date must be before end_date"
        )

    user_id = current_user["uid"]

    tasks_ref = (
        db.collection("tasks")
        .where("user_id", "==", user_id)
        .where("due_date", ">=", start_date)
        .where("due_date", "<=", end_date)
        .stream()
    )

    tasks = []

    for doc in tasks_ref:
        task = doc.to_dict()
        task["task_id"] = doc.id
        tasks.append(task)

    tasks.sort(key=lambda task: task["due_date"])

    return {
        "message": "Calendar tasks retrieved successfully",
        "total_tasks": len(tasks),
        "tasks": tasks
    }
@router.get("/upcoming")
def get_upcoming_tasks(
    current_user: dict = Depends(get_current_user)
):
    user_id = current_user["uid"]

    now = datetime.now(timezone.utc)

    tasks_ref = (
        db.collection("tasks")
        .where("user_id", "==", user_id)
        .where("due_date", ">=", now)
        .stream()
    )

    tasks = []

    for doc in tasks_ref:
        task = doc.to_dict()
        task["task_id"] = doc.id
        tasks.append(task)

    tasks.sort(key=lambda task: task["due_date"])

    return {
        "message": "Upcoming deadlines retrieved successfully",
        "total_tasks": len(tasks),
        "tasks": tasks
    }
@router.get("/summary")
def get_calendar_summary(
    start_date: datetime,
    end_date: datetime,
    current_user: dict = Depends(get_current_user)
):
    if start_date.tzinfo is None or end_date.tzinfo is None:
        raise HTTPException(
            status_code=400,
            detail="Dates must include timezone information"
        )

    if start_date > end_date:
        raise HTTPException(
            status_code=400,
            detail="start_date must be before end_date"
        )

    user_id = current_user["uid"]

    tasks_ref = (
        db.collection("tasks")
        .where("user_id", "==", user_id)
        .where("due_date", ">=", start_date)
        .where("due_date", "<=", end_date)
        .stream()
    )

    tasks = [doc.to_dict() for doc in tasks_ref]

    return {
        "message": "Calendar summary retrieved successfully",
        "total_tasks": len(tasks),
        "pending": sum(t["status"] == "pending" for t in tasks),
        "in_progress": sum(t["status"] == "in_progress" for t in tasks),
        "completed": sum(t["status"] == "completed" for t in tasks)
    }