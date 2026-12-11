
from datetime import datetime
from zoneinfo import ZoneInfo
import dateparser


TIMEZONE = ZoneInfo("Asia/Kolkata")


def resolve_due_date(date_text: str | None) -> str | None:

    if not date_text:
        return None

    reference_time = datetime.now(TIMEZONE)

    parsed_date = dateparser.parse(
        date_text,
        settings={
            "RELATIVE_BASE": reference_time,
            "PREFER_DATES_FROM": "future",
            "TIMEZONE": "Asia/Kolkata",
            "RETURN_AS_TIMEZONE_AWARE": True
        }
    )

    if parsed_date is None:
        return None

    return parsed_date.astimezone(TIMEZONE).date().isoformat()
