import json
import re

from fastapi import APIRouter, Depends, HTTPException, status
from services.date_resolution import resolve_due_date
from services.task_service import create_user_task
from auth.auth_service import get_current_user
from models.schemas import (
    TaskCreate,
    TaskExtractionRequest,
    TaskExtractionResponse
)
from services.llm_service import generate_response

router = APIRouter(prefix="/ai", tags=["AI Assistant"])


@router.post("/extract-task")
async def extract_task(
    request: TaskExtractionRequest,
    current_user: dict = Depends(get_current_user)
):
    messages = [
        {
            "role": "system",
            "content": """
You are NudgeMate, a task extraction assistant.

Extract task details from the user's message.
Return ONLY valid JSON with these fields:
- title
- due_date
- estimated_duration_minutes
- priority
- category

Use null for missing due_date, duration, or category.
Priority must be low, medium, or high (default medium).
Do not invent dates or details.
Do not include explanations.
"""
        },
        {
            "role": "user",
            "content": request.message
        }
    ]

    try:
        raw_response = await generate_response(messages)

        cleaned = re.sub(
            r"^```(?:json)?\s*|\s*```$",
            "",
            raw_response.strip(),
            flags=re.IGNORECASE
        )

        extracted = json.loads(cleaned)

        date_text = extracted.get("due_date")
        if date_text:
            resolved_date = resolve_due_date(date_text)
            if resolved_date is None:
                raise HTTPException(
                    status_code=422,
                    detail="Could not understand the due date. Please clarify."
                )
            extracted["due_date"] = resolved_date

        validated = TaskExtractionResponse.model_validate(extracted)
        preview_data = validated.model_dump()

        # Tell the frontend which fields the user still needs to fill/confirm
        missing_fields = ["due_time"]  # Date resolver returns date only, not time
        if not preview_data.get("due_date"):
            missing_fields.append("due_date")
        if not preview_data.get("estimated_duration_minutes"):
            missing_fields.append("estimated_duration_minutes")
        if not preview_data.get("category"):
            missing_fields.append("category")

        return {
            "message": "Task extracted. Review and confirm before saving.",
            "preview": preview_data,
            "missing_fields": missing_fields
        }

    except (json.JSONDecodeError, ValueError, TypeError):
        raise HTTPException(
            status_code=502,
            detail="AI returned an invalid task format. Please try again."
        )

    except RuntimeError as e:
        raise HTTPException(
            status_code=503,
            detail=str(e)
        )


@router.post("/confirm-task", status_code=status.HTTP_201_CREATED)
def confirm_ai_task(
    task: TaskCreate,
    current_user: dict = Depends(get_current_user)
):
    """
    Called after the user reviews/edits the AI preview and clicks Save.
    Uses the exact same shared TaskCreationService!
    """
    result = create_user_task(
        user_id=current_user["uid"],
        task=task,
        source="ai"
    )

    return {
        "message": "AI task confirmed and saved successfully",
        "task_id": result["task_id"],
        "task": result["task"]
    }