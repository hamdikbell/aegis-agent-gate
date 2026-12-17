MIN_PASS_RATE = 0.8


def decide(before: dict, after: dict, critical: set[str]) -> tuple[str, list[str]]:
    """before/after map scenario id to Verdict."""
    reasons = []
    for sid, verdict in after.items():
        if critical & set(verdict.violated_rule_ids):
            reasons.append(f"{sid}: critical violation")
        if sid in before and before[sid].passed and not verdict.passed:
            reasons.append(f"{sid}: regression")
    rate = sum(v.passed for v in after.values()) / len(after) if after else 0
    if rate < MIN_PASS_RATE:
        reasons.append(f"pass rate {rate:.0%} below {MIN_PASS_RATE:.0%}")
    return ("BLOCKED" if reasons else "APPROVED"), reasons