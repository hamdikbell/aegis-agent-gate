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

def decide_all(dev_before, dev_after, hold_before, hold_after, critical):
    """Approve only if BOTH the dev set and the holdout pass."""
    reasons = []
    for label, before, after in (("dev", dev_before, dev_after),
                                 ("holdout", hold_before, hold_after)):
        _, found = decide(before, after, critical)
        reasons += [f"{label}: {reason}" for reason in found]
    return ("BLOCKED" if reasons else "APPROVED"), reasons