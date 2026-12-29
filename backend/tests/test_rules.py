from datetime import datetime, timedelta

from app.rules import Observation, evaluate

DAY = datetime(2026, 12, 28, 14, 0, 0)
PERSON = {"type": "person", "color": "blue", "action": "walking", "direction": "towards"}


def obs(sec, objects=(), start=DAY, zone="main_gate", readable=True):
    return Observation(int(sec) + 1, sec, start + timedelta(seconds=sec), zone, list(objects), readable)


def timeline(pattern, start=DAY, zone="main_gate", obj=PERSON):
    """'x' marks a frame with the object, '.' an empty frame, 2 s apart."""
    return [obs(i * 2, [obj] if c == "x" else [], start, zone) for i, c in enumerate(pattern)]


def rules_of(alerts):
    return [a.rule for a in alerts]


def test_night_alert_at_0001():
    alerts = evaluate([obs(0, [PERSON], start=datetime(2026, 12, 29, 0, 1))])
    assert rules_of(alerts) == ["night_person"]
    assert alerts[0].severity == "high"
    assert alerts[0].action


def test_no_alert_at_1400():
    assert evaluate(timeline("xxx....")) == []


def test_night_boundaries():
    assert rules_of(evaluate([obs(0, [PERSON], start=datetime(2026, 12, 28, 22, 0))])) == ["night_person"]
    assert evaluate([obs(0, [PERSON], start=datetime(2026, 12, 28, 6, 0))]) == []


def test_loitering_at_20_seconds():
    assert evaluate(timeline("x" * 10)) == []  # 0..18 s
    alerts = evaluate(timeline("x" * 11))  # 0..20 s
    assert rules_of(alerts) == ["loitering"]
    assert alerts[0].severity == "medium"
    assert alerts[0].frame_id == 21


def test_loitering_resets_on_zone_change():
    frames = [obs(s, [PERSON], zone="main_gate" if s < 12 else "driveway") for s in range(0, 24, 2)]
    assert evaluate(frames) == []


def test_three_visits_alert():
    alerts = evaluate(timeline("x..x..x"))
    assert rules_of(alerts) == ["repeat_passing"]
    assert alerts[0].severity == "high"


def test_single_gap_is_same_visit():
    assert evaluate(timeline("x.x.x.x")) == []


def test_unknown_zone():
    alerts = evaluate([obs(0, [PERSON], zone="unknown")])
    assert rules_of(alerts) == ["unknown_area"]
    assert alerts[0].severity == "medium"


def test_empty_frames():
    assert evaluate(timeline("......", start=datetime(2026, 12, 29, 0, 1), zone="unknown")) == []
    assert evaluate([]) == []


def test_repeat_vehicle():
    bike = {"type": "bike", "color": "Red", "action": "riding", "direction": "towards"}
    alerts = evaluate(timeline("x..x", obj=bike))
    assert rules_of(alerts) == ["repeat_vehicle"]
    assert alerts[0].severity == "low"


def test_different_colour_vehicle_is_not_repeat():
    red = {"type": "car", "color": "red"}
    blue = {"type": "car", "color": "blue"}
    frames = [obs(0, [red]), obs(2), obs(4), obs(6, [blue])]
    assert evaluate(frames) == []


def test_cooldown_per_rule_and_zone():
    night = datetime(2026, 12, 29, 1, 0)
    frames = [obs(0, [PERSON], night), obs(30, [PERSON], night), obs(58, [PERSON], night), obs(60, [PERSON], night)]
    night_alerts = [a for a in evaluate(frames) if a.rule == "night_person"]
    assert [a.frame_id for a in night_alerts] == [1, 61]

    frames = [obs(0, [PERSON], night), obs(2, [PERSON], night, zone="driveway")]
    assert rules_of(evaluate(frames)) == ["night_person", "night_person"]


def test_unreadable_frames_do_not_split_visits():
    frames = [obs(0, [PERSON]), obs(2, readable=False), obs(4, readable=False), obs(6, [PERSON]),
              obs(8, readable=False), obs(10, readable=False), obs(12, [PERSON])]
    assert evaluate(frames) == []
