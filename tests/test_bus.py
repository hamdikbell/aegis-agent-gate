from app.bus import Bus


def test_messages_are_routed_and_logged():
    bus = Bus()
    bus.send("attacker", "runner", "scenarios", count=3)
    bus.send("runner", "judge", "results", passed=1)
    assert [m.kind for m in bus.inbox("runner")] == ["scenarios"]
    assert bus.inbox("judge", "results")[0].payload["passed"] == 1
    assert len(bus.export()) == 2