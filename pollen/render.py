"""Render a report as the plain text an agent or a person reads."""
from .engine import AT_RISK, money


def render_text(report):
    out = []
    spend, savings = report["spend"], report["savings"]
    out.append(f"# Pollen rebalance: {report['role'] or 'your stack'}")
    out.append(f"Week of {report['generated_on']}")
    out.append("")

    if spend["known_monthly_usd"] is None:
        out.append("Known spend: unknown. No prices on record yet, so Pollen "
                   "claims no savings.")
    else:
        line = (f"Known spend: {money(spend['known_monthly_usd'])}/mo across "
                f"{spend['priced_subscriptions']} priced subscription(s)")
        if spend["unpriced_subscriptions"]:
            line += f", plus {spend['unpriced_subscriptions']} with no price on record"
        out.append(line + ".")
        if savings["firm_monthly_usd"]:
            out.append(
                f"Firm saving: {money(savings['firm_monthly_usd'])}/mo "
                f"({savings['firm_pct_of_known_spend']}% of known spend, "
                f"{money(savings['firm_yearly_usd'])}/yr) from dormant and "
                f"over-tiered seats.")
        else:
            out.append("Firm saving: none this week.")
        if savings["possible_monthly_usd"]:
            out.append(
                f"Possible on top: up to {money(savings['possible_monthly_usd'])}/mo "
                f"({money(savings['possible_yearly_usd'])}/yr) if you confirm the "
                f"routing below. Not counted until you decide.")

    changes = report.get("changes")
    if changes:
        out += ["", f"## What changed since {changes['since']}"]
        out += [f"- {line}" for line in changes["lines"]] or ["- Nothing. Same calls as last time."]

    out += ["", "## This week's calls"]
    if not report["calls"]:
        out.append("- No subscriptions on record yet.")
    for call in report["calls"]:
        out.append(f"- {call['name']}: {call['verdict']} [{call['evidence']}]. "
                   f"{call['why']}")
        out.append(f"  What would change this: {call['would_change']}")

    out += ["", "## Routing: one job each"]
    if not report["routing"]:
        out.append("- No jobs on record yet.")
    for route in report["routing"]:
        if route["owner"] is None:
            out.append(f"- {route['job']} → undecided between "
                       f"{', '.join(route['claimed_by'])}. Pick one.")
            continue
        notes = []
        if route["decided_by"] == "you":
            notes.append("your call")
        if route["also_claimed_by"]:
            notes.append(f"also claimed by {', '.join(route['also_claimed_by'])}")
        if route["owner_verdict"] in AT_RISK:
            notes.append(f"{route['owner']} is a {route['owner_verdict']}, so this "
                         f"job needs a new owner if you drop it")
        out.append(f"- {route['job']} → {route['owner']}"
                   + (f" ({'; '.join(notes)})" if notes else ""))

    feature = report.get("feature")
    if feature:
        jobs = ", ".join(feature["matched_jobs"])
        out += ["", "## New for you",
                f"{feature['name']} ({feature['vendor']}, launched "
                f"{feature['launched']}). Fits your job: {jobs}.",
                f"- What it is: {feature['what']}",
                f"- Cost: {feature['cost']}",
                f"- Break-even: {feature['break_even']}",
                f"- Source: {feature['source']}"]
        if feature["heads_up"]:
            out.append(f"- Heads up: {feature['heads_up']}")
        out.append(f"Worth trying this week, or skip? To hide it, add "
                   f"\"{feature['name']}\" to dismissed_features.")

    out += ["", "Evidence is shown in brackets on every call: measured (local logs "
                "and prices you entered), declared (what you told Pollen) or "
                "inferred (an estimate). Usage inside cloud apps cannot be "
                "measured and is never invented."]
    return "\n".join(out)
