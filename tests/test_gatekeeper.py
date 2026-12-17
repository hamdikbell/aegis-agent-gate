from app.gatekeeper import decide_all
from app.models.schemas import Verdict


def verdict(passed):
    return Verdict(scenario_id="x", passed=passed, judge="rules", reason="")


def test_dev_failure_blocks_even_if_holdout_passes():
    bad, good = {"S1": verdict(False)}, {"H1": verdict(True)}
    status, _ = decide_all(bad, bad, good, good, set())
    assert status == "BLOCKED"