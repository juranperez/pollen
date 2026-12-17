import unittest
from datetime import date

from pollen.engine import build_report
from pollen.features import match_feature

TODAY = date(2026, 12, 17)


def feature(name="Skydive", launched="2026-12-14", jobs=("hands-on Mac tasks",), **extra):
    return dict(name=name, vendor="V", launched=launched, what="w", cost="c",
                break_even="b", source="s", helps_roles=["founder"],
                helps_jobs=list(jobs), **extra)


def match(stack, *features):
    return match_feature(stack, {"features": list(features)},
                         build_report(stack, TODAY), TODAY)


def stack(jobs=("Hands-on Mac tasks",), **top):
    return {"person": {"role": "Founder / operator"},
            "subscriptions": [{"name": "ChatGPT", "monthly_cost_usd": 20,
                               "jobs": list(jobs), "sessions_per_week": 5,
                               "last_used_days_ago": 0}], **top}


class Matching(unittest.TestCase):
    def test_matches_on_a_job_the_person_does(self):
        found = match(stack(), feature())
        self.assertEqual(found["name"], "Skydive")
        self.assertEqual(found["matched_jobs"], ["Hands-on Mac tasks"])
        self.assertTrue(found["matched_role"])

    def test_role_alone_is_not_a_clear_fit(self):
        self.assertIsNone(match(stack(jobs=["deep writing"]), feature()))

    def test_silence_when_nothing_fits(self):
        self.assertIsNone(match(stack(), ))

    def test_old_and_future_features_are_skipped(self):
        self.assertIsNone(match(stack(), feature(launched="2026-09-01")))
        self.assertIsNone(match(stack(), feature(launched="2027-01-01")))

    def test_dismissed_features_stay_dismissed(self):
        self.assertIsNone(match(stack(dismissed_features=["skydive"]), feature()))

    def test_at_most_one_and_the_best_fit_wins(self):
        s = stack(jobs=["hands-on Mac tasks", "file wrangling"])
        found = match(s, feature("One"), feature("Two", jobs=["hands-on Mac tasks", "file wrangling"]))
        self.assertEqual(found["name"], "Two")

    def test_heads_up_when_the_feature_lives_in_a_seat_pollen_would_cut(self):
        s = stack()
        s["subscriptions"][0]["last_used_days_ago"] = 30
        found = match(s, feature(product="ChatGPT"))
        self.assertIn("CANCEL CANDIDATE", found["heads_up"])

    def test_heads_up_when_you_do_not_pay_for_the_product(self):
        found = match(stack(), feature(product="Gemini"))
        self.assertIn("count its price", found["heads_up"])


if __name__ == "__main__":
    unittest.main()
