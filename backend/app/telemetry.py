import math
from dataclasses import dataclass
from datetime import datetime, timedelta

from pydantic import BaseModel, Field, field_validator

UNKNOWN_ZONE = "unknown"


class TelemetryPoint(BaseModel):
    sec: float = Field(ge=0)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    alt: float | None = None


class Telemetry(BaseModel):
    start_time: datetime
    points: list[TelemetryPoint] = Field(min_length=1)

    @field_validator("start_time")
    @classmethod
    def naive_local_time(cls, value: datetime) -> datetime:
        # Frames store local wall-clock time; the night rule depends on it.
        return value.replace(tzinfo=None)

    @field_validator("points")
    @classmethod
    def sort_points(cls, value: list[TelemetryPoint]) -> list[TelemetryPoint]:
        return sorted(value, key=lambda p: p.sec)


@dataclass(frozen=True)
class Zone:
    name: str
    lat: float
    lon: float
    radius_m: float


# Simulated property layout. 0.0001 degrees of latitude is about 11 m.
ZONES: list[Zone] = [
    Zone("main_gate", 18.5204, 73.8567, 15),
    Zone("driveway", 18.5208, 73.8567, 20),
    Zone("parking", 18.5208, 73.8572, 20),
    Zone("garden", 18.5213, 73.8567, 25),
    Zone("back_gate", 18.5218, 73.8567, 15),
]


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def zone_for(lat: float, lon: float, zones: list[Zone] = ZONES) -> str:
    best, best_dist = UNKNOWN_ZONE, math.inf
    for zone in zones:
        dist = haversine_m(lat, lon, zone.lat, zone.lon)
        if dist <= zone.radius_m and dist < best_dist:
            best, best_dist = zone.name, dist
    return best


def lookup(telemetry: Telemetry, sec: float) -> TelemetryPoint:
    return min(telemetry.points, key=lambda p: abs(p.sec - sec))


def timestamp_at(telemetry: Telemetry, sec: float) -> datetime:
    return telemetry.start_time + timedelta(seconds=sec)


def zone_at(telemetry: Telemetry, sec: float) -> str:
    point = lookup(telemetry, sec)
    return zone_for(point.lat, point.lon)
