import unittest
from datetime import date

from pollen import engine
from pollen.engine import build_report

TODAY = date(2026, 12, 17)


def sub(name, cost=20, jobs=("writing",), sessions=7, idle=0, **extra):
    return dict(name=name, monthly_cost_usd=cost, jobs=list(jobs),
                sessions_per_week=sessions, last_used_days_ago=idle, **extra)


def report(*subs, **top):
    return build_report({"subscriptions": list(subs), **top}, TODAY)


def call(rep, name):
    return next(c for c in rep["calls"] if c["name"] == name)


class Verdicts(unittest.TestCase):
    def test_keep(self):
        rep = report(sub("A"))
        self.assertEqual(call(rep, "A")["verdict"], engine.KEEP)
        self.assertEqual(rep["savings"]["firm_monthly_usd"], 0)

    def test_dormant_by_idle_days_is_a_firm_saving(self):
        rep = report(sub("A", cost=40, idle=14))
        self.assertEqual(call(rep, "A")["verdict"], engine.CANCEL)
        self.assertEqual(rep["savings"]["firm_monthly_usd"], 40)
        self.assertEqual(rep["savings"]["firm_yearly_usd"], 480)
        self.assertEqual(rep["savings"]["firm_pct_of_known_spend"], 100)

    def test_dormant_by_sessions(self):
        self.assertEqual(call(report(sub("A", sessions=0.5)), "A")["verdict"], engine.CANCEL)

    def test_thirteen_days_idle_is_not_dormant(self):
        self.assertEqual(call(report(sub("A", idle=13)), "A")["verdict"], engine.KEEP)

    def test_unknown_usage_is_never_called_dormant(self):
        rep = report(sub("A", sessions=None, idle=None))
        self.assertEqual(call(rep, "A")["verdict"], engine.KEEP)

    def test_free_tool_is_never_a_cancel_candidate(self):
        rep = report(sub("A", cost=0, idle=90))
        self.assertEqual(call(rep, "A")["verdict"], engine.KEEP)
        self.assertIn("Free", call(rep, "A")["why"])

    def test_downgrade_needs_a_recorded_price(self):
        with_price = report(sub("A", cost=200, limit_headroom="rarely_hits",
                                downgrade_option={"plan": "Small", "monthly_cost_usd": 100}))
        self.assertEqual(call(with_price, "A")["verdict"], engine.DOWNGRADE)
        self.assertEqual(with_price["savings"]["firm_monthly_usd"], 100)
        without = report(sub("A", cost=200, limit_headroom="never_hits"))
        self.assertEqual(call(without, "A")["verdict"], engine.CHECK_DOWNGRADE)
        self.assertEqual(without["savings"]["firm_monthly_usd"], 0)

    def test_downgrade_option_that_costs_more_is_ignored(self):
        rep = report(sub("A", cost=20, limit_headroom="rarely_hits",
                         downgrade_option={"monthly_cost_usd": 30}))
        self.assertEqual(call(rep, "A")["verdict"], engine.CHECK_DOWNGRADE)

    def test_upgrade_states_break_even_hours_when_hour_value_known(self):
        s = sub("A", cost=20, limit_headroom="hits_often",
                upgrade_option={"plan": "Max", "monthly_cost_usd": 200})
        rep = build_report({"person": {"hour_value_usd": 90}, "subscriptions": [s]}, TODAY)
        self.assertEqual(call(rep, "A")["verdict"], engine.UPGRADE)
        self.assertIn("2.0 hours a month", call(rep, "A")["why"])
        self.assertEqual(rep["savings"]["firm_monthly_usd"], 0)

    def test_hits_limits_without_upgrade_price(self):
        rep = report(sub("A", limit_headroom="hits_often"))
        self.assertEqual(call(rep, "A")["verdict"], engine.CHECK_UPGRADE)

    def test_unknown_price_claims_nothing(self):
        rep = report(sub("A", cost=None, idle=30))
        self.assertEqual(call(rep, "A")["verdict"], engine.PRICE_UNKNOWN)
        self.assertIsNone(rep["spend"]["known_monthly_usd"])
        self.assertEqual(rep["savings"]["firm_monthly_usd"], 0)
        self.assertEqual(rep["savings"]["possible_monthly_usd"], 0)

    def test_paid_with_no_job(self):
        rep = report(sub("A", jobs=()))
        self.assertEqual(call(rep, "A")["verdict"], engine.NO_JOB)
        self.assertEqual(rep["savings"]["possible_monthly_usd"], 20)
        self.assertEqual(rep["savings"]["firm_monthly_usd"], 0)

    def test_empty_stack(self):
        rep = report()
        self.assertEqual(rep["calls"], [])
        self.assertIsNone(rep["spend"]["known_monthly_usd"])


class Overlap(unittest.TestCase):
    def test_most_used_owns_the_job_and_loser_keeps_other_jobs(self):
        rep = report(sub("A", jobs=["writing"], sessions=7),
                     sub("B", jobs=["writing", "research"], sessions=3))
        self.assertEqual(call(rep, "A")["verdict"], engine.KEEP)
        self.assertEqual(call(rep, "B")["verdict"], engine.OVERLAP)
        # A partial overlap has no honest dollar figure, so none is claimed.
        self.assertEqual(rep["savings"]["firm_monthly_usd"], 0)
        self.assertEqual(rep["savings"]["possible_monthly_usd"], 0)

    def test_losing_every_job_is_redundant_and_only_a_possible_saving(self):
        rep = report(sub("A", sessions=7), sub("B", cost=30, sessions=3))
        self.assertEqual(call(rep, "B")["verdict"], engine.REDUNDANT)
        self.assertEqual(rep["savings"]["possible_monthly_usd"], 30)
        self.assertEqual(rep["savings"]["firm_monthly_usd"], 0)

    def test_a_tie_is_left_undecided_not_guessed(self):
        rep = report(sub("A", sessions=5), sub("B", sessions=5))
        self.assertIsNone(rep["routing"][0]["owner"])
        self.assertEqual(call(rep, "A")["verdict"], engine.OVERLAP)
        self.assertEqual(call(rep, "B")["verdict"], engine.OVERLAP)
        self.assertEqual(rep["savings"]["possible_monthly_usd"], 0)

    def test_unknown_usage_is_left_undecided(self):
        rep = report(sub("A", sessions=None), sub("B", sessions=None))
        self.assertIsNone(rep["routing"][0]["owner"])

    def test_user_routing_beats_usage(self):
        rep = report(sub("A", sessions=7), sub("B", sessions=3),
                     routing={"Writing": "b"})
        self.assertEqual(rep["routing"][0]["owner"], "B")
        self.assertEqual(rep["routing"][0]["decided_by"], "you")
        self.assertEqual(call(rep, "A")["verdict"], engine.REDUNDANT)

    def test_free_tool_sharing_a_job_is_not_paying_twice(self):
        rep = report(sub("A", sessions=7), sub("B", cost=0, sessions=3))
        self.assertFalse(rep["routing"][0]["contested"])
        self.assertEqual(call(rep, "A")["verdict"], engine.KEEP)
        self.assertEqual(call(rep, "B")["verdict"], engine.KEEP)

    def test_job_names_match_ignoring_case_and_spacing(self):
        rep = report(sub("A", jobs=["Deep  Writing"]), sub("B", jobs=["deep writing"], sessions=1))
        self.assertEqual(len(rep["routing"]), 1)

    def test_three_way_overlap_is_judged_per_job(self):
        # B shares writing with A and research with C. Each job gets its own owner.
        rep = report(sub("A", jobs=["writing"], sessions=9),
                     sub("B", jobs=["writing", "research"], sessions=5),
                     sub("C", jobs=["research"], sessions=2))
        owners = {r["job"]: r["owner"] for r in rep["routing"]}
        self.assertEqual(owners, {"writing": "A", "research": "B"})
        self.assertEqual(call(rep, "C")["verdict"], engine.REDUNDANT)
        self.assertEqual(call(rep, "B")["verdict"], engine.OVERLAP)

    def test_routing_flags_a_job_whose_owner_may_be_cancelled(self):
        rep = report(sub("A", idle=30))
        self.assertEqual(rep["routing"][0]["owner_verdict"], engine.CANCEL)


class Overrides(unittest.TestCase):
    def dormant(self, **override):
        return sub("A", cost=40, idle=30, override=override)

    def test_active_override_counts_no_saving(self):
        rep = report(self.dormant(decision="Keeping it", revisit="2027-01-15"))
        c = call(rep, "A")
        self.assertEqual(c["verdict"], engine.KEEP_YOUR_CALL)
        self.assertEqual(c["overruled"], engine.CANCEL)
        self.assertIn("2027-01-15", c["why"])
        self.assertEqual(rep["savings"]["firm_monthly_usd"], 0)

    def test_override_without_revisit_never_expires(self):
        rep = report(self.dormant(decision="Keeping it"))
        self.assertEqual(call(rep, "A")["verdict"], engine.KEEP_YOUR_CALL)

    def test_override_expires_on_the_revisit_date(self):
        rep = report(self.dormant(decision="Keeping it", revisit="2026-12-17"))
        c = call(rep, "A")
        self.assertEqual(c["verdict"], engine.CANCEL)
        self.assertTrue(c["override_expired"])
        self.assertIn("back on the table", c["why"])
        self.assertEqual(rep["savings"]["firm_monthly_usd"], 40)

    def test_override_on_a_keep_does_not_claim_pollen_flagged_it(self):
        rep = report(sub("A", override={"decision": "Love it"}))
        c = call(rep, "A")
        self.assertIsNone(c["overruled"])
        self.assertNotIn("Pollen's call was", c["why"])


class Details(unittest.TestCase):
    def test_renewal_inside_two_weeks_is_a_deadline(self):
        rep = report(sub("A", idle=30, renews_on="2026-12-22"))
        self.assertEqual(call(rep, "A")["renews_in_days"], 5)
        self.assertIn("Renews in 5 days", call(rep, "A")["why"])

    def test_renewal_is_not_mentioned_on_a_keep(self):
        self.assertNotIn("renews_in_days", call(report(sub("A", renews_on="2026-12-22")), "A"))

    def test_money_cuts_come_first(self):
        rep = report(sub("Keep"), sub("Small", cost=10, jobs=["x"], idle=30),
                     sub("Big", cost=90, jobs=["y"], idle=30))
        self.assertEqual([c["name"] for c in rep["calls"]], ["Big", "Small", "Keep"])

    def test_bools_are_not_prices(self):
        self.assertFalse(engine.is_num(True))

    def test_money_format(self):
        self.assertEqual(engine.money(1200), "$1,200")
        self.assertEqual(engine.money(12.5), "$12.50")

    def test_evidence_defaults_to_declared(self):
        self.assertEqual(call(report(sub("A")), "A")["evidence"], "declared")
        self.assertEqual(call(report(sub("A", evidence="measured")), "A")["evidence"], "measured")


if __name__ == "__main__":
    unittest.main()
