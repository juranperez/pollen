"""Validate a stack file or a feature feed. Plain English errors, no deps."""
from .engine import EVIDENCE, HEADROOM, is_num, norm, parse_date

PERSON_KEYS = {"role", "tools", "jobs", "ai_hours_per_week", "hour_value_usd"}
STACK_KEYS = {"$schema", "schema_version", "person", "subscriptions", "routing",
              "dismissed_features"}
SUB_KEYS = {"name", "plan", "monthly_cost_usd", "jobs", "sessions_per_week",
            "last_used_days_ago", "limit_headroom", "evidence", "renews_on",
            "downgrade_option", "upgrade_option", "override"}
FEATURE_REQUIRED = ("name", "vendor", "launched", "what", "helps_roles",
                    "helps_jobs", "cost", "break_even", "source")


def _strings(value):
    return isinstance(value, list) and all(isinstance(v, str) and v.strip() for v in value)


def _amount(value, where, errors, required=False):
    if value is None and not required:
        return
    if not is_num(value) or value < 0:
        errors.append(f"{where} must be a number 0 or higher"
                      + ("" if required else ", or null if unknown")
                      + f" (got {value!r}).")


def _option(sub, key, where, errors):
    option = sub.get(key)
    if option is None:
        return
    if not isinstance(option, dict):
        errors.append(f"{where}.{key} must be an object with plan and monthly_cost_usd.")
        return
    _amount(option.get("monthly_cost_usd"), f"{where}.{key}.monthly_cost_usd",
            errors, required=True)


def validate_stack(stack):
    """Return (errors, warnings). Errors block a report; warnings do not."""
    errors, warnings = [], []
    if not isinstance(stack, dict):
        return ["The stack file must be a JSON object."], warnings
    for key in sorted(set(stack) - STACK_KEYS):
        warnings.append(f"Unknown top-level key {key!r} is ignored.")

    person = stack.get("person", {})
    if not isinstance(person, dict):
        errors.append("person must be an object.")
        person = {}
    for key in ("tools", "jobs"):
        if person.get(key) is not None and not _strings(person[key]):
            errors.append(f"person.{key} must be a list of non-empty strings.")
    _amount(person.get("ai_hours_per_week"), "person.ai_hours_per_week", errors)
    _amount(person.get("hour_value_usd"), "person.hour_value_usd", errors)
    for key in sorted(set(person) - PERSON_KEYS):
        warnings.append(f"Unknown key person.{key} is ignored.")

    subs = stack.get("subscriptions")
    if not isinstance(subs, list):
        errors.append("subscriptions must be a list (it can be empty).")
        return errors, warnings

    seen, claims = set(), {}
    for i, sub in enumerate(subs):
        where = f"subscriptions[{i}]"
        if not isinstance(sub, dict):
            errors.append(f"{where} must be an object.")
            continue
        name = sub.get("name")
        if not isinstance(name, str) or not name.strip():
            errors.append(f"{where}.name is required.")
            continue
        where = f"{name}"
        if norm(name) in seen:
            errors.append(f"{name!r} appears twice. Subscription names must be unique.")
        seen.add(norm(name))
        _amount(sub.get("monthly_cost_usd"), f"{where}.monthly_cost_usd", errors)
        _amount(sub.get("sessions_per_week"), f"{where}.sessions_per_week", errors)
        _amount(sub.get("last_used_days_ago"), f"{where}.last_used_days_ago", errors)
        jobs = sub.get("jobs", [])
        if not _strings(jobs):
            errors.append(f"{where}.jobs must be a list of non-empty strings.")
            jobs = []
        for job in jobs:
            claims.setdefault(norm(job), set()).add(norm(name))
        if sub.get("limit_headroom") not in (None,) + HEADROOM:
            errors.append(f"{where}.limit_headroom must be one of "
                          f"{', '.join(HEADROOM)} (got {sub['limit_headroom']!r}).")
        if sub.get("evidence") not in (None,) + EVIDENCE:
            errors.append(f"{where}.evidence must be one of {', '.join(EVIDENCE)} "
                          f"(got {sub['evidence']!r}).")
        if sub.get("renews_on") is not None and not parse_date(sub["renews_on"]):
            errors.append(f"{where}.renews_on must be a date like 2027-01-31.")
        _option(sub, "downgrade_option", where, errors)
        _option(sub, "upgrade_option", where, errors)
        override = sub.get("override")
        if override is not None:
            if not isinstance(override, dict) or not isinstance(
                    override.get("decision"), str) or not override["decision"].strip():
                errors.append(f"{where}.override needs a decision in your own words.")
            elif override.get("revisit") is not None and not parse_date(override["revisit"]):
                errors.append(f"{where}.override.revisit must be a date like 2027-01-31.")
        for key in sorted(set(sub) - SUB_KEYS):
            warnings.append(f"Unknown key {where}.{key} is ignored.")

    routing = stack.get("routing", {})
    if not isinstance(routing, dict):
        errors.append("routing must be an object of job: subscription name.")
        routing = {}
    for job, owner in routing.items():
        if not isinstance(owner, str) or norm(owner) not in seen:
            errors.append(f"routing sends {job!r} to {owner!r}, which is not one of "
                          f"your subscriptions.")
        elif norm(owner) not in claims.get(norm(job), ()):
            warnings.append(f"routing sends {job!r} to {owner}, but {owner} does not "
                            f"list that job, so it is ignored.")
    dismissed = stack.get("dismissed_features")
    if dismissed is not None and not _strings(dismissed):
        errors.append("dismissed_features must be a list of feature names.")
    return errors, warnings


def validate_feed(feed):
    """Return a list of errors for a feature feed."""
    errors = []
    features = feed.get("features") if isinstance(feed, dict) else None
    if not isinstance(features, list):
        return ['The feed must be an object with a "features" list.']
    seen = set()
    for i, feature in enumerate(features):
        if not isinstance(feature, dict):
            errors.append(f"features[{i}] must be an object.")
            continue
        where = feature.get("name") or f"features[{i}]"
        for key in FEATURE_REQUIRED:
            value = feature.get(key)
            if key in ("helps_roles", "helps_jobs"):
                if not _strings(value) or not value:
                    errors.append(f"{where}: {key} must be a non-empty list of strings.")
            elif not isinstance(value, str) or not value.strip():
                errors.append(f"{where}: {key} is required.")
        if isinstance(feature.get("launched"), str) and not parse_date(feature["launched"]):
            errors.append(f"{where}: launched must be a date like 2026-12-14.")
        if feature.get("helps_tools") is not None and not _strings(feature["helps_tools"]):
            errors.append(f"{where}: helps_tools must be a list of strings.")
        if isinstance(feature.get("name"), str):
            if norm(feature["name"]) in seen:
                errors.append(f"{where}: listed twice.")
            seen.add(norm(feature["name"]))
    return errors
