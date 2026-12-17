"""Command line for Pollen. Standard library only."""
import argparse
import json
import sys
import webbrowser
from datetime import date
from pathlib import Path

from . import __version__, history
from .dashboard import build_dashboard
from .engine import build_report, norm, parse_date
from .features import match_feature
from .render import render_text
from .validate import validate_feed, validate_stack

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FEED = ROOT / "features.json"
COMMANDS = ("report", "validate", "dashboard", "override")


class PollenError(Exception):
    """A problem with the user's input, shown without a traceback."""


def read_json(path, what):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise PollenError(f"{what} not found: {path}")
    except ValueError as exc:
        raise PollenError(f"{what} is not valid JSON ({path}): {exc}")
    except OSError as exc:
        raise PollenError(f"Could not read {what.lower()} {path}: {exc}")


def load_stack(path):
    stack = read_json(path, "Stack file")
    errors, warnings = validate_stack(stack)
    if errors:
        raise PollenError("Pollen cannot read this stack yet:\n"
                          + "\n".join(f"  - {e}" for e in errors))
    return stack, warnings


def load_feed(path):
    if path is None and not DEFAULT_FEED.exists():
        return {"features": []}
    feed = read_json(path or DEFAULT_FEED, "Feature feed")
    errors = validate_feed(feed)
    if errors:
        raise PollenError("The feature feed has problems:\n"
                          + "\n".join(f"  - {e}" for e in errors))
    return feed


def make_report(args):
    """Stack file in, finished report out. Shared by report and dashboard."""
    stack, warnings = load_stack(args.stack)
    today = args.today or date.today()
    report = build_report(stack, today)
    if not args.no_features:
        report["feature"] = match_feature(stack, load_feed(args.feed), report, today)
    path = history.history_path(args.stack)
    entries = history.load(path)
    snap = history.snapshot(report)
    prev = history.previous(entries, snap["date"])
    if prev:
        report["changes"] = history.diff(prev, snap)
    if getattr(args, "save", False):
        history.save(path, entries, snap)
    return report, warnings


def warn(warnings):
    for warning in warnings:
        print(f"note: {warning}", file=sys.stderr)


def cmd_report(args):
    report, warnings = make_report(args)
    warn(warnings)
    print(json.dumps(report, indent=2, ensure_ascii=False) if args.json
          else render_text(report))
    return 0


def cmd_dashboard(args):
    report, warnings = make_report(args)
    warn(warnings)
    out = Path(args.output)
    out.write_text(build_dashboard(report), encoding="utf-8")
    print(f"Dashboard written to {out}. Open it in any browser; it runs offline.")
    if args.open:
        webbrowser.open(out.resolve().as_uri())
    return 0


def cmd_validate(args):
    if not args.stack and not args.feed:
        raise PollenError("Give a stack file, --feed, or both.")
    if args.stack:
        _, warnings = load_stack(args.stack)
        warn(warnings)
        print(f"OK: {args.stack} is a valid stack.")
    if args.feed:
        feed = load_feed(args.feed)
        print(f"OK: {args.feed} is a valid feed with {len(feed['features'])} feature(s).")
    return 0


def cmd_override(args):
    stack, _ = load_stack(args.stack)
    matches = [s for s in stack["subscriptions"] if norm(s["name"]) == norm(args.name)]
    if not matches:
        names = ", ".join(s["name"] for s in stack["subscriptions"]) or "none"
        raise PollenError(f"No subscription called {args.name!r}. You have: {names}.")
    sub = matches[0]
    if args.clear:
        sub.pop("override", None)
        message = f"Override cleared on {sub['name']}. Pollen's own call applies again."
    else:
        if not args.decision:
            raise PollenError("Say what you decided with --decision, or use --clear.")
        today = args.today or date.today()
        if args.revisit and args.revisit <= today:
            raise PollenError("--revisit must be a date in the future.")
        sub["override"] = {"decision": args.decision,
                           "revisit": args.revisit.isoformat() if args.revisit else None,
                           "decided_on": today.isoformat()}
        message = (f"Recorded on {sub['name']}. No saving counted, no re-nagging"
                   + (f" until {args.revisit.isoformat()}." if args.revisit else "."))
    Path(args.stack).write_text(
        json.dumps(stack, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(message)
    return 0


def _date(text):
    parsed = parse_date(text)
    if parsed is None:
        raise argparse.ArgumentTypeError(f"{text!r} is not a date like 2027-01-31")
    return parsed


def build_parser():
    parser = argparse.ArgumentParser(
        prog="pollen", description="Your AI stack, rebalanced weekly.")
    parser.add_argument("--version", action="version", version=f"pollen {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p):
        p.add_argument("stack", help="path to your stack.json")
        p.add_argument("--today", type=_date, help=argparse.SUPPRESS)
        p.add_argument("--feed", help="feature feed to match (default: features.json)")
        p.add_argument("--no-features", action="store_true",
                       help="skip the feature feed this run")
        p.add_argument("--save", action="store_true",
                       help="remember this run so next week leads with what changed")

    p = sub.add_parser("report", help="this week's calls, routing and one feature at most")
    common(p)
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("dashboard", help="write a self-contained dashboard.html")
    common(p)
    p.add_argument("-o", "--output", default="pollen-dashboard.html")
    p.add_argument("--open", action="store_true", help="open it in your browser")
    p.set_defaults(func=cmd_dashboard)

    p = sub.add_parser("validate", help="check a stack file or a feature feed")
    p.add_argument("stack", nargs="?")
    p.add_argument("--feed", help="feature feed to check")
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("override", help="record that you overruled a call")
    p.add_argument("stack")
    p.add_argument("name", help="subscription name")
    p.add_argument("--decision", help="what you decided, in your own words")
    p.add_argument("--revisit", type=_date, help="date to raise it again")
    p.add_argument("--clear", action="store_true", help="remove the override")
    p.add_argument("--today", type=_date, help=argparse.SUPPRESS)
    p.set_defaults(func=cmd_override)
    return parser


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    # `pollen stack.json` is shorthand for `pollen report stack.json`.
    if argv and argv[0] not in COMMANDS and not argv[0].startswith("-"):
        argv.insert(0, "report")
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except PollenError as exc:
        print(f"pollen: {exc}", file=sys.stderr)
        return 2
