
import firebase_config

from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from auth.auth_service import get_current_user
from routes.tasks import router as task_router
from routes.calendar import router as calendar_router
from routes.scheduling import router as scheduling_router
from routes.reminders import router as reminder_router

from services.notification_scheduler import process_due_reminders
from routes.notifications import router as notification_router
from routes.ai import router as ai_router
from routes.location_reminders import router as location_router


# Background scheduler
scheduler = AsyncIOScheduler(timezone="UTC")


@asynccontextmanager
async def lifespan(app: FastAPI):

    scheduler.add_job(
        process_due_reminders,
        trigger="interval",
        seconds=15,
        id="reminder_checker",
        max_instances=1,
        coalesce=True
    )

    scheduler.start()
    print("Notification scheduler started!")

    yield

    scheduler.shutdown(wait=False)
    print("Notification scheduler stopped!")


app = FastAPI(
    title="NudgeMate AI",
    description="Intelligent Daily Routine Assistant",
    version="1.0",
    lifespan=lifespan
)


# Register routers
app.include_router(task_router)
app.include_router(calendar_router)
app.include_router(scheduling_router)
app.include_router(reminder_router)
app.include_router(notification_router)
app.include_router(ai_router)
app.include_router(location_router)

@app.get("/")
def home():
    return {
        "message": "Welcome to NudgeMate AI"
    }


@app.get("/auth/me")
def get_my_profile(
    current_user: dict = Depends(get_current_user)
):
    return {
        "message": "Authentication successful",
        "user": current_user
    }
