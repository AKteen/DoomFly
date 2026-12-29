"""Security rules. Pure functions: no database or network access."""

from dataclasses import dataclass, field
from datetime import datetime

from .telemetry import UNKNOWN_ZONE

LOITER_SECONDS = 20
COOLDOWN_SECONDS = 60
VISIT_GAP_FRAMES = 2
REPEAT_PASSING_VISITS = 3
VEHICLES = ("car", "bike", "truck")
UNKNOWN_COLORS = {"", "unknown", "unclear", "none", "n/a"}


@dataclass(frozen=True)
class Observation:
    frame_id: int
    sec: float
    ts: datetime
    zone: str
    objects: list[dict] = field(default_factory=list)
    readable: bool = True


@dataclass(frozen=True)
class Alert:
    frame_id: int
    rule: str
    severity: str
    message: str
    action: str
    zone: str


@dataclass
class _Track:
    visits: int = 0
    active: bool = False
    missing: int = 0

    def update(self, present: bool) -> bool:
        """Advance one frame. Returns True when a new visit starts."""
        if present:
            started = not self.active
            if started:
                self.visits += 1
                self.active = True
            self.missing = 0
            return started
        if self.active:
            self.missing += 1
            if self.missing >= VISIT_GAP_FRAMES:
                self.active = False
                self.missing = 0
        return False


def _zone_label(zone: str) -> str:
    return "an unknown area" if zone == UNKNOWN_ZONE else zone.replace("_", " ")


def _clock(ts: datetime) -> str:
    return ts.strftime("%H:%M:%S")


def is_night(ts: datetime) -> bool:
    return ts.hour >= 22 or ts.hour < 6


def normalise_color(color: str | None) -> str:
    c = " ".join((color or "").strip().lower().split())
    return "gray" if c == "grey" else c.replace("grey", "gray")


def _vehicle_keys(objects: list[dict]) -> set[tuple[str, str]]:
    keys = set()
    for obj in objects:
        kind = obj.get("type")
        color = normalise_color(obj.get("color"))
        if kind in VEHICLES and color not in UNKNOWN_COLORS:
            keys.add((kind, color))
    return keys


def evaluate(observations: list[Observation]) -> list[Alert]:
    alerts: list[Alert] = []
    last_fired: dict[tuple[str, str], float] = {}

    def fire(obs: Observation, rule: str, severity: str, message: str, action: str) -> None:
        key = (rule, obs.zone)
        previous = last_fired.get(key)
        if previous is not None and obs.sec - previous < COOLDOWN_SECONDS:
            return
        last_fired[key] = obs.sec
        alerts.append(Alert(obs.frame_id, rule, severity, message, action, obs.zone))

    person = _Track()
    vehicles: dict[tuple[str, str], _Track] = {}
    loiter_zone: str | None = None
    loiter_start = 0.0

    for obs in sorted(observations, key=lambda o: o.sec):
        if not obs.readable:
            continue

        has_person = any(o.get("type") == "person" for o in obs.objects)
        new_visit = person.update(has_person)
        where = _zone_label(obs.zone)
        when = _clock(obs.ts)

        if has_person:
            if is_night(obs.ts):
                fire(
                    obs, "night_person", "high",
                    f"A person was seen at {where} at {when}, during night hours.",
                    "Check the footage now and contact security or the police if the person is not expected.",
                )

            if new_visit or loiter_zone != obs.zone:
                loiter_zone, loiter_start = obs.zone, obs.sec
            stayed = obs.sec - loiter_start
            if stayed >= LOITER_SECONDS:
                fire(
                    obs, "loitering", "medium",
                    f"A person stayed at {where} for {int(stayed)} seconds or more (seen at {when}).",
                    "Review the clip and ask someone on site to check why the person is waiting.",
                )

            if new_visit and person.visits >= REPEAT_PASSING_VISITS:
                fire(
                    obs, "repeat_passing", "high",
                    f"A person passed through {person.visits} times in this clip, most recently at {where} at {when}.",
                    "Review the visits and increase patrols around this area.",
                )

            if obs.zone == UNKNOWN_ZONE:
                fire(
                    obs, "unknown_area", "medium",
                    f"A person was seen outside the known property zones at {when}.",
                    "Confirm the drone's position and check whether this area should be monitored.",
                )

        present = _vehicle_keys(obs.objects)
        for key in present:
            vehicles.setdefault(key, _Track())
        for key, track in vehicles.items():
            if track.update(key in present) and track.visits >= 2:
                kind, color = key
                fire(
                    obs, "repeat_vehicle", "low",
                    f"A {color} {kind} returned to {where} at {when}.",
                    "Note the vehicle and keep an eye out for further visits.",
                )

    return alerts
