import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from pollen import history
from pollen.cli import main
from pollen.dashboard import PLACEHOLDER, build_dashboard, embed_json

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = sorted((ROOT / "examples").glob("*.stack.json"))


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class Cli(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.stack = self.tmp / "stack.json"
        shutil.copy(ROOT / "examples" / "operator.stack.json", self.stack)

    def test_every_example_validates_and_reports(self):
        self.assertGreaterEqual(len(EXAMPLES), 3)
        for example in EXAMPLES:
            with self.subTest(example=example.name):
                self.assertEqual(run("validate", str(example))[0], 0)
                code, out, _ = run("report", str(example), "--json")
                self.assertEqual(code, 0)
                self.assertIn("calls", json.loads(out))

    def test_shipped_feed_is_valid(self):
        self.assertEqual(run("validate", "--feed", str(ROOT / "features.json"))[0], 0)

    def test_operator_example_numbers(self):
        _, out, _ = run("report", str(self.stack), "--json", "--today", "2026-12-17")
        rep = json.loads(out)
        self.assertEqual(rep["spend"]["known_monthly_usd"], 120)
        self.assertEqual(rep["savings"]["firm_monthly_usd"], 40)
        self.assertEqual(rep["feature"]["name"], "ChatGPT Skydive")

    def test_text_report_has_no_em_dashes(self):
        _, out, _ = run("report", str(self.stack), "--today", "2026-12-17")
        self.assertIn("## This week's calls", out)
        self.assertNotIn("—", out)

    def test_bare_path_is_shorthand_for_report(self):
        self.assertEqual(run(str(self.stack))[0], 0)

    def test_v0_script_still_works(self):
        done = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "rebalance.py"), str(self.stack), "--json"],
            capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("calls", json.loads(done.stdout))

    def test_missing_file_is_a_clean_error(self):
        code, _, err = run("report", str(self.tmp / "nope.json"))
        self.assertEqual(code, 2)
        self.assertIn("not found", err)
        self.assertNotIn("Traceback", err)

    def test_broken_json_is_a_clean_error(self):
        self.stack.write_text("{oops")
        code, _, err = run("report", str(self.stack))
        self.assertEqual(code, 2)
        self.assertIn("not valid JSON", err)

    def test_invalid_stack_lists_what_to_fix(self):
        self.stack.write_text(json.dumps({"subscriptions": [{"name": "A", "monthly_cost_usd": "x"}]}))
        code, _, err = run("report", str(self.stack))
        self.assertEqual(code, 2)
        self.assertIn("A.monthly_cost_usd", err)

    def test_history_leads_with_what_changed(self):
        run("report", str(self.stack), "--save", "--today", "2026-12-10")
        data = json.loads(self.stack.read_text())
        data["subscriptions"][3]["last_used_days_ago"] = 1
        data["subscriptions"][3]["sessions_per_week"] = 5
        self.stack.write_text(json.dumps(data))
        _, out, _ = run("report", str(self.stack), "--save", "--today", "2026-12-17")
        self.assertIn("## What changed since 2026-12-10", out)
        self.assertIn("ChatGPT: CANCEL CANDIDATE → KEEP.", out)
        # Running twice on the same day replaces the entry instead of stacking it.
        run("report", str(self.stack), "--save", "--today", "2026-12-17")
        self.assertEqual(len(history.load(history.history_path(self.stack))), 2)

    def test_report_without_save_writes_nothing(self):
        run("report", str(self.stack))
        self.assertEqual([p.name for p in self.tmp.iterdir()], ["stack.json"])

    def test_override_round_trip(self):
        code, out, _ = run("override", str(self.stack), "chatgpt", "--decision",
                           "Keeping it for voice", "--revisit", "2027-01-15",
                           "--today", "2026-12-17")
        self.assertEqual(code, 0)
        _, rep, _ = run("report", str(self.stack), "--json", "--today", "2026-12-17")
        rep = json.loads(rep)
        chatgpt = next(c for c in rep["calls"] if c["name"] == "ChatGPT")
        self.assertEqual(chatgpt["verdict"], "KEEP (YOUR CALL)")
        self.assertEqual(rep["savings"]["firm_monthly_usd"], 0)
        _, rep, _ = run("report", str(self.stack), "--json", "--today", "2027-01-15")
        self.assertEqual(json.loads(rep)["savings"]["firm_monthly_usd"], 40)
        run("override", str(self.stack), "ChatGPT", "--clear")
        self.assertNotIn("override", json.loads(self.stack.read_text())["subscriptions"][3])

    def test_override_unknown_name(self):
        code, _, err = run("override", str(self.stack), "Grok", "--decision", "x")
        self.assertEqual(code, 2)
        self.assertIn("You have: Muse", err)


class Dashboard(unittest.TestCase):
    def test_build_writes_a_self_contained_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "d.html"
            code, _, _ = run("dashboard", str(ROOT / "examples" / "operator.stack.json"),
                             "-o", str(out))
            self.assertEqual(code, 0)
            html = out.read_text()
        self.assertNotIn(PLACEHOLDER, html)
        self.assertIn("CANCEL CANDIDATE", html)
        self.assertNotIn("http://", html.split("<script")[0])

    def test_hostile_stack_text_cannot_break_out_of_the_page(self):
        evil = '</script><script>alert(1)</script><img src=x onerror=alert(1)>'
        html = build_dashboard({"calls": [{"name": evil}]})
        self.assertEqual(html.count("</script>"), 2)
        self.assertNotIn("<img", html)
        self.assertEqual(json.loads(embed_json({"n": evil}))["n"], evil)

    def test_template_never_injects_html(self):
        template = (ROOT / "pollen" / "dashboard.template.html").read_text()
        for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
            self.assertNotIn(sink, template)

    def test_committed_example_dashboard_is_up_to_date(self):
        committed = (ROOT / "dashboard.html").read_text()
        embedded = committed.split('type="application/json">')[1].split("</script>")[0]
        today = json.loads(embedded)["generated_on"]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "d.html"
            run("dashboard", str(ROOT / "examples" / "operator.stack.json"),
                "-o", str(out), "--today", today)
            self.assertEqual(out.read_text(), committed,
                             "Rebuild it: python3 -m pollen dashboard "
                             "examples/operator.stack.json -o dashboard.html")


if __name__ == "__main__":
    unittest.main()
