"""Pollen engine: pure functions from a stack dict to a report dict.

This is the only place the rules live. The CLI, the dashboard and the agent
all read the report this module produces, so they cannot disagree.

The rules stay simple and explainable:

- dormant       paid, unused 14+ days or under 1 session a week
- over-tiered   declared rarely/never hitting limits; a saving is claimed
                only when a cheaper tier's price is on record
- underpowered  declared hitting limits often
- overlap       a job claimed by 2+ AIs that cost (or may cost) money
- redundant     every job it claims has another owner
- override      the user's decision beats Pollen's call until the revisit date

Savings come in two kinds and are never mixed:

- firm      cancelling a dormant seat, or a downgrade with a recorded price
- possible  seats that become unnecessary only if the user settles an overlap

Unknown prices stay unknown. Nothing is estimated on the user's behalf.
"""
from datetime import date

from . import SCHEMA_VERSION, __version__

DORMANT_DAYS = 14
DORMANT_SESSIONS = 1
RENEWAL_WARN_DAYS = 14
LOW_HEADROOM = ("rarely_hits", "never_hits")
HEADROOM = ("hits_often", "sometimes") + LOW_HEADROOM
EVIDENCE = ("measured", "declared", "inferred")

KEEP = "KEEP"
KEEP_YOUR_CALL = "KEEP (YOUR CALL)"
CANCEL = "CANCEL CANDIDATE"
DOWNGRADE = "DOWNGRADE"
CHECK_DOWNGRADE = "CHECK DOWNGRADE"
UPGRADE = "UPGRADE CANDIDATE"
CHECK_UPGRADE = "CHECK UPGRADE"
NO_JOB = "NO JOB"
REDUNDANT = "REDUNDANT"
OVERLAP = "OVERLAP"
PRICE_UNKNOWN = "PRICE UNKNOWN"

# Report order: what saves money first, what needs no action last.
_ORDER = [CANCEL, DOWNGRADE, REDUNDANT, NO_JOB, OVERLAP, CHECK_DOWNGRADE,
          UPGRADE, CHECK_UPGRADE, PRICE_UNKNOWN, KEEP_YOUR_CALL, KEEP]
# Verdicts where a renewal date is a deadline worth naming.
_DEADLINE = (CANCEL, DOWNGRADE, REDUNDANT, NO_JOB, OVERLAP, CHECK_DOWNGRADE)
# Verdicts that mean "the user may drop this seat".
AT_RISK = (CANCEL, REDUNDANT, NO_JOB)


def is_num(value):
    """True for real numbers; bools are not numbers here."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def norm(text):
    """Case and whitespace insensitive key for names and jobs."""
    return " ".join(str(text).lower().split())


def money(value):
    if float(value).is_integer():
        return f"${value:,.0f}"
    return f"${value:,.2f}"


def parse_date(value):
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _join(items):
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _sentence(text):
    text = " ".join(str(text).split())
    return text if text.endswith((".", "!", "?")) else text + "."


def _could_cost(sub):
    cost = sub.get("monthly_cost_usd")
    return cost is None or (is_num(cost) and cost > 0)


def route_jobs(stack):
    """One owner per job.

    The user's own routing decision wins. Otherwise the claimant used most
    keeps the job. If usage cannot pick a winner, the owner is left open
    rather than guessed.
    """
    subs = stack.get("subscriptions") or []
    decided = {norm(job): norm(owner)
               for job, owner in (stack.get("routing") or {}).items()}
    labels, claims = {}, {}
    for sub in subs:
        for job in sub.get("jobs") or []:
            key = norm(job)
            labels.setdefault(key, job)
            if sub not in claims.setdefault(key, []):
                claims[key].append(sub)

    routes = []
    for key, claimants in claims.items():
        owner, decided_by = None, "undecided"
        chosen = [s for s in claimants if norm(s["name"]) == decided.get(key)]
        if chosen:
            owner, decided_by = chosen[0], "you"
        elif len(claimants) == 1:
            owner, decided_by = claimants[0], "only claimant"
        else:
            ranked = sorted(
                claimants,
                key=lambda s: s.get("sessions_per_week")
                if is_num(s.get("sessions_per_week")) else -1,
                reverse=True)
            top, second = (r.get("sessions_per_week") for r in ranked[:2])
            if is_num(top) and (not is_num(second) or top > second):
                owner, decided_by = ranked[0], "most used"
        routes.append({
            "job": labels[key],
            "owner": owner["name"] if owner else None,
            "decided_by": decided_by,
            "claimed_by": [s["name"] for s in claimants],
            "also_claimed_by": [s["name"] for s in claimants if s is not owner],
            "contested": sum(1 for s in claimants if _could_cost(s)) > 1,
        })
    return routes


def _usage(sub):
    parts = []
    sessions, idle = sub.get("sessions_per_week"), sub.get("last_used_days_ago")
    if is_num(sessions):
        parts.append(f"{sessions:g} sessions/wk")
    if is_num(idle):
        parts.append(f"last used {idle:g} days ago")
    return ", ".join(parts)


def _underlying(sub, routes, person):
    """Pollen's own call for one subscription, before any override."""
    name = sub["name"]
    cost = sub.get("monthly_cost_usd")
    paid = is_num(cost) and cost > 0
    sessions, idle = sub.get("sessions_per_week"), sub.get("last_used_days_ago")
    dormant = (is_num(idle) and idle >= DORMANT_DAYS) or (
        is_num(sessions) and sessions < DORMANT_SESSIONS)
    headroom = sub.get("limit_headroom")
    down = sub.get("downgrade_option") or {}
    up = sub.get("upgrade_option") or {}
    jobs = sub.get("jobs") or []

    mine = [r for r in routes if name in r["claimed_by"]]
    contested = [r for r in mine if r["contested"]] if _could_cost(sub) else []
    lost = [r for r in contested if r["owner"] not in (None, name)]
    undecided = [r for r in contested if r["owner"] is None]
    won = [r for r in contested if r["owner"] == name]
    kept = [r["job"] for r in mine if r not in lost]

    call = {"verdict": KEEP, "why": "", "would_change": "",
            "firm_saving_monthly_usd": 0, "possible_saving_monthly_usd": 0}

    if dormant and paid:
        call.update(
            verdict=CANCEL, firm_saving_monthly_usd=cost,
            why=f"{money(cost)}/mo, barely used ({_usage(sub)}). "
                f"Cancel and keep {money(cost * 12)}/yr.",
            would_change="Using it at least weekly for a job no other AI owns.")
    elif paid and headroom in LOW_HEADROOM and is_num(down.get("monthly_cost_usd")) \
            and 0 <= down["monthly_cost_usd"] < cost:
        saving = cost - down["monthly_cost_usd"]
        note = f" ({' '.join(str(down['note']).split())})" if down.get("note") else ""
        call.update(
            verdict=DOWNGRADE, firm_saving_monthly_usd=saving,
            why=f"{money(cost)}/mo and you {headroom.replace('_', ' ')} its limits. "
                f"{down.get('plan') or 'The lower tier'} is "
                f"{money(down['monthly_cost_usd'])}/mo{note}. "
                f"Saving: {money(saving)}/mo, {money(saving * 12)}/yr. "
                f"Test the lower tier for one month before dropping further.",
            would_change="Hitting this tier's limits in a normal week.")
    elif paid and headroom in LOW_HEADROOM:
        call.update(
            verdict=CHECK_DOWNGRADE,
            why=f"{money(cost)}/mo and you {headroom.replace('_', ' ')} its limits, "
                f"so this tier may be too big. No lower-tier price is on record, "
                f"so no saving is claimed yet.",
            would_change="Record a downgrade_option with a price you have checked.")
    elif is_num(cost) and headroom == "hits_often" \
            and is_num(up.get("monthly_cost_usd")) and up["monthly_cost_usd"] > cost:
        extra = up["monthly_cost_usd"] - cost
        hour = person.get("hour_value_usd")
        if is_num(hour) and hour > 0:
            even = (f"At {money(hour)}/hr for your time, it pays for itself if it "
                    f"unblocks {extra / hour:.1f} hours a month.")
        else:
            even = (f"Upgrade only if the blocked hours are worth more than "
                    f"{money(extra)}/mo to you.")
        call.update(
            verdict=UPGRADE,
            why=f"{money(cost)}/mo and you hit its limits often. "
                f"{up.get('plan') or 'The higher tier'} is "
                f"{money(up['monthly_cost_usd'])}/mo, {money(extra)}/mo more. {even}",
            would_change="Limits stop getting in the way of a job that matters.")
    elif paid and not jobs:
        call.update(
            verdict=NO_JOB, possible_saving_monthly_usd=cost,
            why=f"{money(cost)}/mo with no job assigned. Give it one job it does "
                f"better than the rest of your stack, or cancel it.",
            would_change="Naming the recurring job it owns.")
    elif lost and not kept:
        owners = _join(sorted({r["owner"] for r in lost}))
        call.update(
            verdict=REDUNDANT,
            possible_saving_monthly_usd=cost if paid else 0,
            why=f"Every job it claims ({_join(r['job'] for r in lost)}) is owned by "
                f"{owners}. "
                + (f"If that routing is right, cancelling keeps {money(cost)}/mo, "
                   f"{money(cost * 12)}/yr." if paid else
                   "Its price is unknown, so no saving is claimed."),
            would_change="Giving it a job of its own, or setting routing in "
                         "stack.json to make it the owner.")
    elif lost or undecided:
        bits = []
        for r in lost:
            bits.append(f"Hand {r['job']} to {r['owner']}.")
        for r in undecided:
            bits.append(f"{r['job']} is shared with {_join(n for n in r['claimed_by'] if n != name)} "
                        f"and usage does not pick a winner: choose one owner.")
        owned = [j for j in kept if j not in [r["job"] for r in undecided]]
        if owned and lost:
            bits.append(f"It still owns {_join(owned)}; check whether a cheaper "
                        f"tier covers that.")
        call.update(
            verdict=OVERLAP, why=" ".join(bits),
            would_change="One owner per job, recorded under routing in stack.json.")
    elif cost is None:
        call.update(
            verdict=PRICE_UNKNOWN,
            why="No price on record, so no saving is claimed."
                + (" It also looks barely used." if dormant else ""),
            would_change="Add monthly_cost_usd to complete the audit.")
    elif headroom == "hits_often":
        call.update(
            verdict=CHECK_UPGRADE,
            why=f"{money(cost)}/mo and you hit its limits often. No higher-tier "
                f"price is on record, so Pollen cannot do the math yet.",
            would_change="Record an upgrade_option with a price you have checked.")
    else:
        price = f"{money(cost)}/mo" if cost else "Free"
        why = f"{price}, owns {_join(jobs) or 'its job'}."
        if won:
            others = sorted({n for r in won for n in r["also_claimed_by"]})
            why += (f" {_join(others)} also claim{'s' if len(others) == 1 else ''} "
                    f"{_join(r['job'] for r in won)}, but this is the owner.")
        call.update(why=why,
                    would_change="Going two weeks unused, or another AI taking "
                                 "over its jobs.")
    return call


def assess(sub, routes, person, today):
    call = _underlying(sub, routes, person)
    override = sub.get("override") or {}
    revisit = parse_date(override.get("revisit"))
    if override.get("decision"):
        if revisit is None or today < revisit:
            overruled = call["verdict"] if call["verdict"] not in (
                KEEP, PRICE_UNKNOWN) else None
            lead = (f"Pollen's call was {overruled}. You decided: "
                    if overruled else "You pinned this: ")
            call = {
                "verdict": KEEP_YOUR_CALL,
                "overruled": overruled,
                "why": lead + _sentence(override["decision"])
                + (f" Revisit on {revisit.isoformat()}, not before." if revisit else "")
                + " No saving counted, no re-nagging.",
                "would_change": "Only you. Clear the override to hear Pollen's "
                                "call again.",
                "firm_saving_monthly_usd": 0,
                "possible_saving_monthly_usd": 0,
            }
        else:
            call["override_expired"] = True
            call["why"] = (f"Your override ran until {revisit.isoformat()}, so this "
                           f"is back on the table. " + call["why"])

    renews = parse_date(sub.get("renews_on"))
    if renews and call["verdict"] in _DEADLINE:
        days = (renews - today).days
        if 0 <= days <= RENEWAL_WARN_DAYS:
            call["renews_in_days"] = days
            when = "today" if days == 0 else f"in {days} day{'s' if days != 1 else ''}"
            call["why"] += f" Renews {when} ({renews.isoformat()}): decide before then."

    return dict(name=sub["name"], plan=sub.get("plan"),
                monthly_cost_usd=sub.get("monthly_cost_usd"),
                evidence=sub.get("evidence") or "declared", **call)


def build_report(stack, today=None):
    """Turn a validated stack into the report every surface renders."""
    today = today or date.today()
    subs = stack.get("subscriptions") or []
    person = stack.get("person") or {}
    routes = route_jobs(stack)
    calls = [assess(s, routes, person, today) for s in subs]
    calls.sort(key=lambda c: (_ORDER.index(c["verdict"]),
                              -c["firm_saving_monthly_usd"],
                              -c["possible_saving_monthly_usd"]))

    verdicts = {c["name"]: c["verdict"] for c in calls}
    for route in routes:
        route["owner_verdict"] = verdicts.get(route["owner"])

    priced = [s for s in subs if is_num(s.get("monthly_cost_usd"))]
    known = sum(s["monthly_cost_usd"] for s in priced)
    firm = sum(c["firm_saving_monthly_usd"] for c in calls)
    possible = sum(c["possible_saving_monthly_usd"] for c in calls)
    return {
        "pollen_version": __version__,
        "schema_version": SCHEMA_VERSION,
        "generated_on": today.isoformat(),
        "role": person.get("role"),
        "spend": {
            "known_monthly_usd": known if priced else None,
            "priced_subscriptions": len(priced),
            "unpriced_subscriptions": len(subs) - len(priced),
        },
        "savings": {
            "firm_monthly_usd": firm,
            "firm_yearly_usd": firm * 12,
            "firm_pct_of_known_spend": round(100 * firm / known) if known else None,
            "possible_monthly_usd": possible,
            "possible_yearly_usd": possible * 12,
        },
        "calls": calls,
        "routing": routes,
        "feature": None,
        "changes": None,
    }
