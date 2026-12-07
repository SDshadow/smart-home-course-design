"""Sunrise/sunset calculation for the sun trigger.

Uses the NOAA simplified solar position algorithm. Returned datetimes are
naive local wall-clock times, matching the existing ``time`` trigger which uses
``datetime.now()``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from math import acos, asin, atan, cos, degrees, radians, sin, tan

ZENITH = 90.833


@dataclass(frozen=True)
class SunTimes:
    sunrise: datetime | None
    sunset: datetime | None


def parse_offset(value: object) -> timedelta:
    """Parse HA-style offsets: ``"-00:30:00"``, ``"+1:00"`` or seconds."""

    if value is None:
        return timedelta()
    if isinstance(value, (int, float)):
        return timedelta(seconds=float(value))
    text = str(value).strip()
    if not text:
        return timedelta()
    sign = -1 if text.startswith("-") else 1
    text = text.lstrip("+-")
    try:
        parts = [float(part) for part in text.split(":")]
    except ValueError:
        return timedelta()
    while len(parts) < 3:
        parts.append(0.0)
    seconds = parts[0] * 3600 + parts[1] * 60 + parts[2]
    return timedelta(seconds=sign * seconds)


def _sun_time(day: date, latitude: float, longitude: float, *, rise: bool) -> datetime | None:
    day_of_year = day.timetuple().tm_yday
    lng_hour = longitude / 15.0
    t = day_of_year + (((6 if rise else 18) - lng_hour) / 24.0)

    mean_anomaly = (0.9856 * t) - 3.289
    true_longitude = (
        mean_anomaly
        + (1.916 * sin(radians(mean_anomaly)))
        + (0.020 * sin(radians(2 * mean_anomaly)))
        + 282.634
    ) % 360
    right_ascension = degrees(atan(0.91764 * tan(radians(true_longitude)))) % 360

    longitude_quadrant = (true_longitude // 90) * 90
    ra_quadrant = (right_ascension // 90) * 90
    right_ascension = (right_ascension + longitude_quadrant - ra_quadrant) / 15.0

    sin_declination = 0.39782 * sin(radians(true_longitude))
    cos_declination = cos(asin(sin_declination))

    denominator = cos_declination * cos(radians(latitude))
    if abs(denominator) < 1e-9:
        return None
    cos_hour_angle = (
        cos(radians(ZENITH)) - sin_declination * sin(radians(latitude))
    ) / denominator
    if cos_hour_angle > 1 or cos_hour_angle < -1:
        return None

    hour_angle = degrees(acos(cos_hour_angle))
    if rise:
        hour_angle = 360 - hour_angle
    hour_angle /= 15.0

    local_mean_time = hour_angle + right_ascension - (0.06571 * t) - 6.622
    utc_hours = (local_mean_time - lng_hour) % 24
    return datetime.combine(day, time.min) + timedelta(hours=utc_hours)


def sun_times(
    day: date,
    latitude: float,
    longitude: float,
    *,
    tz_offset_hours: float = 0.0,
) -> SunTimes:
    """Calculate sunrise/sunset in local wall-clock time for ``day``."""

    def to_local(value: datetime | None) -> datetime | None:
        if value is None:
            return None
        hours = value.hour + value.minute / 60 + value.second / 3600
        local_hours = (hours + tz_offset_hours) % 24
        return datetime.combine(value.date(), time.min) + timedelta(hours=local_hours)

    return SunTimes(
        sunrise=to_local(_sun_time(day, latitude, longitude, rise=True)),
        sunset=to_local(_sun_time(day, latitude, longitude, rise=False)),
    )


def event_time(
    day: date,
    event: str,
    latitude: float,
    longitude: float,
    *,
    offset: object = None,
    tz_offset_hours: float = 0.0,
) -> datetime | None:
    times = sun_times(day, latitude, longitude, tz_offset_hours=tz_offset_hours)
    base = times.sunrise if event == "sunrise" else times.sunset
    return None if base is None else base + parse_offset(offset)
