import math
from datetime import datetime, timezone
import httpx
from fastapi import HTTPException
from firebase_config import db
from models.schemas import LocationReminderCreate, SavedPlaceCreate

NOMINATIM_SEARCH_URL = "https://nominatim.openstreetmap.org/search"
NOMINATIM_HEADERS = {"User-Agent": "NudgeMateAI/1.0"}


async def search_places_nominatim(query: str, limit: int = 5) -> list:
    """Fetches matching places and coordinates from OpenStreetMap (free, no API key)."""
    params = {
        "q": query,
        "format": "json",
        "limit": limit,
        "addressdetails": 1
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                NOMINATIM_SEARCH_URL,
                params=params,
                headers=NOMINATIM_HEADERS
            )
            response.raise_for_status()
            results = response.json()

        return [
            {
                "place_name": item.get("display_name"),
                "lat": float(item["lat"]),
                "lng": float(item["lon"])
            }
            for item in results
        ]
    except httpx.RequestError:
        raise HTTPException(status_code=503, detail="Place search service unavailable")


def calculate_distance_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    earth_radius = 6371000
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)

    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return earth_radius * c


async def resolve_location_details(
    user_id: str,
    place_query: str | None,
    saved_place_id: str | None = None,
    lat: float | None = None,
    lng: float | None = None
) -> dict:
    """Resolves place_name, lat, and lng from either a saved shortcut, coordinates, or text search."""
    if saved_place_id:
        doc = db.collection("saved_places").document(saved_place_id).get()
        if not doc.exists or doc.to_dict().get("user_id") != user_id:
            raise HTTPException(status_code=404, detail="Saved place not found")
        place = doc.to_dict()
        return {
            "place_name": f"{place['label']} ({place['place_name']})",
            "lat": place["lat"],
            "lng": place["lng"]
        }

    if lat is not None and lng is not None:
        return {
            "place_name": place_query or "Pinned Location",
            "lat": lat,
            "lng": lng
        }

    if place_query:
        matches = await search_places_nominatim(place_query, limit=1)
        if not matches:
            raise HTTPException(
                status_code=404,
                detail=f"Could not find location '{place_query}'. Try adding area or city name."
            )
        return matches[0]

    raise HTTPException(
        status_code=400,
        detail="Provide either place_query, saved_place_id, or coordinates"
    )


async def create_location_reminder(user_id: str, data: LocationReminderCreate) -> dict:
    resolved = await resolve_location_details(
        user_id=user_id,
        place_query=data.place_query,
        saved_place_id=data.saved_place_id,
        lat=data.lat,
        lng=data.lng
    )

    now = datetime.now(timezone.utc)
    reminder_data = {
        "user_id": user_id,
        "title": data.title,
        "place_name": resolved["place_name"],
        "lat": resolved["lat"],
        "lng": resolved["lng"],
        "radius_meters": data.radius_meters,
        "trigger": data.trigger,
        "status": "active",
        "created_at": now,
        "updated_at": now
    }

    doc_ref = db.collection("location_reminders").document()
    doc_ref.set(reminder_data)

    return {
        "location_reminder_id": doc_ref.id,
        "reminder": reminder_data
    }


def check_user_location(user_id: str, current_lat: float, current_lng: float) -> list:
    now = datetime.now(timezone.utc)

    docs = (
        db.collection("location_reminders")
        .where("user_id", "==", user_id)
        .where("status", "==", "active")
        .stream()
    )

    triggered = []

    for doc in docs:
        data = doc.to_dict()
        distance = calculate_distance_meters(
            current_lat, current_lng, data["lat"], data["lng"]
        )

        radius = data.get("radius_meters", 150)
        trigger = data.get("trigger", "enter")

        matched = (
            (trigger == "enter" and distance <= radius)
            or (trigger == "exit" and distance > radius)
        )

        if matched:
            action_word = "arrived near" if trigger == "enter" else "left"
            message = f"You {action_word} {data['place_name']}: {data['title']}"

            notif_ref = db.collection("notifications").document()
            notif_ref.set({
                "user_id": user_id,
                "task_id": None,
                "reminder_id": doc.id,
                "title": "Location Reminder",
                "message": message,
                "type": "location_reminder",
                "read": False,
                "created_at": now
            })

            doc.reference.update({
                "status": "triggered",
                "triggered_at": now,
                "updated_at": now
            })

            triggered.append({
                "location_reminder_id": doc.id,
                "title": data["title"],
                "place_name": data["place_name"],
                "distance_meters": round(distance, 1),
                "message": message
            })

    return triggered


async def save_user_place(user_id: str, data: SavedPlaceCreate) -> dict:
    resolved = await resolve_location_details(
        user_id=user_id,
        place_query=data.place_query,
        lat=data.lat,
        lng=data.lng
    )

    now = datetime.now(timezone.utc)
    place_data = {
        "user_id": user_id,
        "label": data.label,
        "place_name": resolved["place_name"],
        "lat": resolved["lat"],
        "lng": resolved["lng"],
        "created_at": now
    }

    doc_ref = db.collection("saved_places").document()
    doc_ref.set(place_data)

    return {
        "place_id": doc_ref.id,
        "place": place_data
    }