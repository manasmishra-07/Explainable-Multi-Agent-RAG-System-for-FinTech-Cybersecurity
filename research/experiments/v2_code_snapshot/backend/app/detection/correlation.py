from datetime import timedelta
from backend.app.schemas.events import SecurityEvent


def correlate(events: list[SecurityEvent], anchor: SecurityEvent, minutes=10):
    """Bounded, direct entity links only. No future events or transitive chains."""
    lower = anchor.timestamp - timedelta(minutes=minutes)
    result = []
    for event in events:
        if lower <= event.timestamp <= anchor.timestamp and (
            event.user_id == anchor.user_id
            or bool(anchor.ip_address and event.ip_address == anchor.ip_address)
            or bool(anchor.device_id and event.device_id == anchor.device_id)
        ):
            result.append(event)
    return sorted(result, key=lambda e: (e.timestamp, e.event_id))
