#!/usr/bin/env python3
"""Pollen weekly rebalance: read a stack.json, print keep/cancel calls.

Rules are deliberately simple and explainable:
- overlap: a job owned by 2+ paid AIs
- dormant: paid, unused 14+ days or under 1 session/week
- over-tiered: declared rarely/never hitting limits, with a cheaper
  downgrade_option whose price was declared or verified (never invented)
- underpowered: declared hitting limits often, with an upgrade_option
- unknown prices stay unknown; savings are only claimed on known prices
- an override is data: if the user already decided to keep something
  Pollen would cut, the call becomes KEEP (YOUR CALL), no saving is
  counted, and Pollen does not re-nag until the revisit date
"""
import json
import sys
from collections import defaultdict


def load(path):
    with open(path) as f:
        return json.load(f)


def rebalance(stack):
    subs = stack.get("subscriptions", [])
    known = [s for s in subs if isinstance(s.get("monthly_cost_usd"), (int, float))]
    total = sum(s["monthly_cost_usd"] for s in known)

    job_owners = defaultdict(list)
    for s in subs:
        for job in s.get("jobs", []):
            job_owners[job].append(s["name"])
    overlaps = {j: o for j, o in job_owners.items() if len(o) > 1}

    calls = []
    overlap_cost = 0.0
    for s in subs:
        cost = s.get("monthly_cost_usd")
        sessions = s.get("sessions_per_week")
        idle = s.get("last_used_days_ago")
        shared = [j for j in s.get("jobs", []) if j in overlaps]
        dormant = (isinstance(idle, (int, float)) and idle >= 14) or (
            isinstance(sessions, (int, float)) and sessions < 1
        )
        headroom = s.get("limit_headroom")
        down = s.get("downgrade_option") or {}
        down_cost = down.get("monthly_cost_usd")
        up = s.get("upgrade_option") or {}
        up_cost = up.get("monthly_cost_usd")
        override = s.get("override") or {}
        if override.get("decision"):
            revisit = override.get("revisit")
            calls.append((s["name"], "KEEP (YOUR CALL)",
                          f"Pollen flagged this, you decided: {override['decision']}"
                          + (f" Revisit {revisit}, not before." if revisit else "")
                          + " No saving counted, no re-nagging."))
        elif dormant and cost:
            calls.append((s["name"], "CANCEL CANDIDATE",
                          f"paid ${cost:.0f}/mo, barely used "
                          f"({sessions} sessions/wk, last used {idle}d ago). "
                          f"Saving if cancelled: ${cost * 12:.0f}/yr."))
            overlap_cost += cost
        elif cost and headroom in ("rarely_hits", "never_hits") and isinstance(down_cost, (int, float)) and down_cost < cost:
            saving = cost - down_cost
            calls.append((s["name"], "DOWNGRADE",
                          f"paid ${cost:.0f}/mo and declared {headroom.replace('_', ' ')} "
                          f"its limits. {down.get('plan', 'Lower tier')} at "
                          f"${down_cost:.0f}/mo"
                          + (f" ({down['note']})" if down.get("note") else "")
                          + f". Saving: ${saving:.0f}/mo, ${saving * 12:.0f}/yr. "
                          f"Test the lower tier for one month before dropping further."))
            overlap_cost += saving
        elif cost and headroom in ("rarely_hits", "never_hits"):
            calls.append((s["name"], "CHECK DOWNGRADE",
                          f"paid ${cost:.0f}/mo and declared {headroom.replace('_', ' ')} "
                          f"its limits, so this tier may be too big. No lower-tier "
                          f"price is recorded, so no saving is claimed yet."))
        elif cost is not None and headroom == "hits_often" and isinstance(up_cost, (int, float)) and up_cost > cost:
            calls.append((s["name"], "UPGRADE CANDIDATE",
                          f"paid ${cost:.0f}/mo and declared hitting limits often. "
                          f"{up.get('plan', 'Higher tier')} at ${up_cost:.0f}/mo "
                          f"costs ${up_cost - cost:.0f}/mo more; upgrade only if "
                          f"the blocked hours are worth more than that."))
        elif shared:
            calls.append((s["name"], "OVERLAP",
                          f"shares job(s) {', '.join(shared)} with "
                          f"{', '.join(o for j in shared for o in overlaps[j] if o != s['name'])}. "
                          f"Give each job one owner; downgrade the loser."))
            # Count duplicated work once per shared job: only non-primary
            # owners (fewest sessions) add half their seat to the estimate.
            primary = max((x for x in subs if x["name"] in
                           [o for j in shared for o in overlaps[j]]),
                          key=lambda x: x.get("sessions_per_week") or 0)
            if cost and s["name"] != primary["name"]:
                overlap_cost += cost / 2
        elif cost is None:
            calls.append((s["name"], "PRICE UNKNOWN",
                          "no price declared, so no saving is claimed. "
                          "Add monthly_cost_usd to complete the audit."))
        else:
            calls.append((s["name"], "KEEP",
                          f"${cost:.0f}/mo, owns {', '.join(s.get('jobs', [])) or 'its job'} "
                          f"with no overlap."))
    return total, known, overlaps, calls, overlap_cost


def routing(stack):
    """One owner per job: the AI used most for it keeps it."""
    subs = stack.get("subscriptions", [])
    by_job = defaultdict(list)
    for s in subs:
        for job in s.get("jobs", []):
            by_job[job].append(s)
    rows = []
    for job, owners in by_job.items():
        primary = max(owners, key=lambda x: x.get("sessions_per_week") or 0)
        others = [o["name"] for o in owners if o["name"] != primary["name"]]
        rows.append((job, primary["name"], others))
    return rows


def main():
    args = [a for a in sys.argv[1:] if a != "--json"]
    if len(args) != 1:
        print("Usage: python3 scripts/rebalance.py <stack.json> [--json]")
        return 2
    stack = load(args[0])
    person = stack.get("person", {})
    total, known, overlaps, calls, overlap_cost = rebalance(stack)
    routes = routing(stack)
    if "--json" in sys.argv:
        print(json.dumps({
            "role": person.get("role"),
            "known_spend_monthly_usd": total if known else None,
            "saving_on_table_monthly_usd": overlap_cost,
            "saving_on_table_yearly_usd": overlap_cost * 12,
            "calls": [{"name": n, "verdict": v, "why": w} for n, v, w in calls],
            "routing": [{"job": j, "owner": o, "also_claimed_by": a}
                        for j, o, a in routes],
        }, indent=2))
        return 0

    print(f"# Pollen rebalance — {person.get('role', 'your stack')}")
    print()
    if known:
        print(f"Known spend: ${total:.0f}/mo across {len(known)} priced subscription(s).")
        if overlap_cost:
            pct = round(100 * overlap_cost / total) if total else 0
            print(f"Estimated saving on the table (overlap, dormant, over-tiered): ${overlap_cost:.0f}/mo "
                  f"({pct}% of known spend, ${overlap_cost * 12:.0f}/yr).")
    else:
        print("Known spend: unknown. No prices declared yet, so Pollen claims no savings.")
    print()
    print("## This week's calls")
    for name, verdict, why in calls:
        print(f"- {name}: {verdict} — {why}")
    print()
    print("## Routing: one job each")
    for job, owner, others in routes:
        note = f" (also claimed by {', '.join(others)} — pick one)" if others else ""
        print(f"- {job} → {owner}{note}")
    print()
    print("Evidence: declared by the user unless a subscription says otherwise. "
          "Cloud app usage is not measurable and is never invented.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
