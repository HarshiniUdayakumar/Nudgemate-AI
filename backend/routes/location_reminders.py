from fastapi import APIRouter, Depends, HTTPException, Query, status
from auth.auth_service import get_current_user
from firebase_config import db
from models.schemas import (
    LocationReminderCreate,
    LocationCheckRequest,
    SavedPlaceCreate
)
from services.location_service import (
    search_places_nominatim,
    create_location_reminder,
    check_user_location,
    save_user_place
)

router = APIRouter(
    prefix="/location-reminders",
    tags=["Location Reminders"]
)


@router.get("/search-place")
async def search_place(
    q: str = Query(min_length=2, description="Place or shop name to search"),
    current_user: dict = Depends(get_current_user)
):
    results = await search_places_nominatim(q)
    return {
        "query": q,
        "total": len(results),
        "results": results
    }


@router.post("/", status_code=status.HTTP_201_CREATED)
async def add_location_reminder(
    data: LocationReminderCreate,
    current_user: dict = Depends(get_current_user)
):
    result = await create_location_reminder(current_user["uid"], data)
    return {
        "message": "Location reminder created successfully",
        "location_reminder_id": result["location_reminder_id"],
        "reminder": result["reminder"]
    }


@router.get("/")
def list_location_reminders(
    current_user: dict = Depends(get_current_user)
):
    docs = (
        db.collection("location_reminders")
        .where("user_id", "==", current_user["uid"])
        .stream()
    )

    items = []
    for doc in docs:
        item = doc.to_dict()
        item["location_reminder_id"] = doc.id
        items.append(item)

    return {
        "total": len(items),
        "reminders": items
    }


@router.delete("/{reminder_id}")
def delete_location_reminder(
    reminder_id: str,
    current_user: dict = Depends(get_current_user)
):
    doc_ref = db.collection("location_reminders").document(reminder_id)
    doc = doc_ref.get()

    if not doc.exists or doc.to_dict().get("user_id") != current_user["uid"]:
        raise HTTPException(status_code=404, detail="Location reminder not found")

    doc_ref.delete()
    return {
        "message": "Location reminder deleted",
        "location_reminder_id": reminder_id
    }


@router.post("/check")
def check_location(
    coords: LocationCheckRequest,
    current_user: dict = Depends(get_current_user)
):
    triggered = check_user_location(
        user_id=current_user["uid"],
        current_lat=coords.lat,
        current_lng=coords.lng
    )
    return {
        "checked": True,
        "triggered_count": len(triggered),
        "triggered": triggered
    }


@router.post("/places", status_code=status.HTTP_201_CREATED)
async def add_saved_place(
    data: SavedPlaceCreate,
    current_user: dict = Depends(get_current_user)
):
    result = await save_user_place(current_user["uid"], data)
    return {
        "message": "Place saved successfully",
        "place_id": result["place_id"],
        "place": result["place"]
    }


@router.get("/places")
def get_saved_places(
    current_user: dict = Depends(get_current_user)
):
    docs = (
        db.collection("saved_places")
        .where("user_id", "==", current_user["uid"])
        .stream()
    )

    places = []
    for doc in docs:
        p = doc.to_dict()
        p["place_id"] = doc.id
        places.append(p)

    return {
        "total": len(places),
        "places": places
    }


@router.delete("/places/{place_id}")
def delete_saved_place(
    place_id: str,
    current_user: dict = Depends(get_current_user)
):
    doc_ref = db.collection("saved_places").document(place_id)
    doc = doc_ref.get()

    if not doc.exists or doc.to_dict().get("user_id") != current_user["uid"]:
        raise HTTPException(status_code=404, detail="Saved place not found")

    doc_ref.delete()
    return {
        "message": "Saved place deleted",
        "place_id": place_id
    }