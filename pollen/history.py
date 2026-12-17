"""Weekly memory: a local snapshot per run, so Pollen can lead with what changed."""
import json
from pathlib import Path

from .engine import money


def history_path(stack_path):
    path = Path(stack_path)
    return path.with_name(path.stem + ".history.jsonl")


def snapshot(report):
    return {
        "date": report["generated_on"],
        "known_monthly_usd": report["spend"]["known_monthly_usd"],
        "firm_monthly_usd": report["savings"]["firm_monthly_usd"],
        "calls": {c["name"]: c["verdict"] for c in report["calls"]},
    }


def load(path):
    path = Path(path)
    if not path.exists():
        return []
    entries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and "date" in entry and isinstance(entry.get("calls"), dict):
            entries.append(entry)
    return entries


def previous(entries, today_iso):
    """The latest snapshot from before today, if any."""
    earlier = [e for e in entries if e["date"] < today_iso]
    return max(earlier, key=lambda e: e["date"]) if earlier else None


def diff(prev, now):
    """What changed between two snapshots, as plain lines."""
    lines = []
    for name, verdict in now["calls"].items():
        before = prev["calls"].get(name)
        if before is None:
            lines.append(f"New: {name} ({verdict}).")
        elif before != verdict:
            lines.append(f"{name}: {before} → {verdict}.")
    for name in prev["calls"]:
        if name not in now["calls"]:
            lines.append(f"Gone: {name}.")
    a, b = prev.get("known_monthly_usd"), now.get("known_monthly_usd")
    if a != b and a is not None and b is not None:
        lines.append(f"Known spend: {money(a)}/mo → {money(b)}/mo.")
    return {"since": prev["date"], "lines": lines}


def save(path, entries, snap):
    """Append today's snapshot, replacing an earlier run from the same day."""
    kept = [e for e in entries if e["date"] != snap["date"]] + [snap]
    kept.sort(key=lambda e: e["date"])
    Path(path).write_text(
        "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in kept),
        encoding="utf-8")
