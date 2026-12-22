"""Location check (spec 3.6). It deters; it cannot prove presence (spec concern 7)."""
import logging
import math

from . import errors, rules

log = logging.getLogger(__name__)
EARTH_RADIUS_M = 6_371_008.8


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle (haversine) distance in metres."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def _refuse(status: int, code: str, message: str, accuracy: float | None, distance: float | None):
    # Never log coordinates: only the reason, the reported accuracy and the distance rounded to 50 m.
    rounded = None if distance is None else int(round(distance / 50.0) * 50)
    log.info("location refused: reason=%s accuracy_m=%s distance_m=%s",
             code, None if accuracy is None else round(accuracy), rounded)
    return errors.ApiError(status, code, message)


def check_attendee(code, position: dict) -> None:
    """Rules 6 to 8: a position was sent, it is precise enough, and it is close enough."""
    lat, lon, acc = position.get("latitude"), position.get("longitude"), position.get("accuracy_m")
    if lat is None or lon is None or acc is None:
        raise _refuse(422, "location_required", "This session needs your location.", acc, None)
    if acc > rules.LOCATION_MAX_ACCURACY_M:
        raise _refuse(422, "location_imprecise", "Your location is not precise enough.", acc, None)
    distance = distance_m(code["latitude"], code["longitude"], lat, lon)
    if distance > rules.LOCATION_RADIUS_M:
        raise _refuse(403, "out_of_range", "You are too far from the session.", acc, distance)
