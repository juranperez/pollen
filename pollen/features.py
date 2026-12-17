"""Match the feature feed to one person. At most one feature, or silence."""
from .engine import AT_RISK, norm, parse_date

WINDOW_DAYS = 60


def _fits(a, b):
    """Two labels fit if they are equal or one contains the other."""
    a, b = norm(a), norm(b)
    return a == b or (len(a) >= 4 and a in b) or (len(b) >= 4 and b in a)


def _text(value):
    return " ".join(str(value).split())


def match_feature(stack, feed, report, today):
    """Return the single best-fitting recent feature, or None.

    A feature must match a job the person actually does. A role match alone
    is not a clear fit, so it only raises the score.
    """
    person = stack.get("person") or {}
    subs = stack.get("subscriptions") or []
    jobs = list(person.get("jobs") or [])
    for sub in subs:
        jobs += sub.get("jobs") or []
    role = norm(person.get("role") or "")
    tools = person.get("tools") or []
    dismissed = {norm(n) for n in stack.get("dismissed_features") or []}

    best = None
    for feature in feed.get("features") or []:
        launched = parse_date(feature.get("launched"))
        if not launched or not 0 <= (today - launched).days <= WINDOW_DAYS:
            continue
        if norm(feature["name"]) in dismissed:
            continue
        matched = []
        for job in jobs:
            if any(_fits(job, h) for h in feature.get("helps_jobs") or []) \
                    and norm(job) not in map(norm, matched):
                matched.append(job)
        if not matched:
            continue
        role_fit = bool(role) and any(
            norm(r) in role for r in feature.get("helps_roles") or [])
        tool_fit = [t for t in tools
                    if any(_fits(t, h) for h in feature.get("helps_tools") or [])]
        score = (3 * len(matched) + 2 * role_fit + len(tool_fit), launched)
        if best is None or score > best[0]:
            best = (score, feature, matched, role_fit)
    if best is None:
        return None

    _, feature, matched, role_fit = best
    product = feature.get("product")
    have = next((s["name"] for s in subs
                 if product and _fits(s["name"], product)), None)
    heads_up = None
    if have:
        verdict = next(c["verdict"] for c in report["calls"] if c["name"] == have)
        if verdict in AT_RISK:
            heads_up = (f"This lives in {have}, which Pollen flagged as {verdict}. "
                        f"Try it this week before you decide.")
    elif product:
        heads_up = (f"You do not list {product} in your stack, so count its "
                    f"price in the math.")
    return {
        "name": feature["name"],
        "vendor": feature["vendor"],
        "launched": feature["launched"],
        "what": _text(feature["what"]),
        "cost": _text(feature["cost"]),
        "break_even": _text(feature["break_even"]),
        "source": _text(feature["source"]),
        "source_url": feature.get("source_url"),
        "matched_jobs": matched,
        "matched_role": role_fit,
        "product": product,
        "in_your_stack": have,
        "heads_up": heads_up,
    }
