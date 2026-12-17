import unittest

from pollen.validate import validate_feed, validate_stack


def errors(stack):
    return validate_stack(stack)[0]


class Stack(unittest.TestCase):
    def test_minimal_stack_is_valid(self):
        self.assertEqual(validate_stack({"subscriptions": []}), ([], []))

    def test_not_an_object(self):
        self.assertTrue(errors([]))

    def test_subscriptions_required(self):
        self.assertTrue(errors({}))

    def test_name_required(self):
        self.assertIn("subscriptions[0].name is required.", errors({"subscriptions": [{}]}))

    def test_duplicate_names_ignoring_case(self):
        e = errors({"subscriptions": [{"name": "Claude"}, {"name": "claude"}]})
        self.assertTrue(any("twice" in x for x in e))

    def test_bad_values_are_all_reported_at_once(self):
        e = errors({"subscriptions": [{
            "name": "A", "monthly_cost_usd": "20", "jobs": "writing",
            "sessions_per_week": -1, "limit_headroom": "lots",
            "evidence": "vibes", "renews_on": "soon",
            "downgrade_option": {"plan": "x"}, "override": {"revisit": "2027-01-01"}}]})
        self.assertEqual(len(e), 8)

    def test_true_is_not_a_price(self):
        self.assertTrue(errors({"subscriptions": [{"name": "A", "monthly_cost_usd": True}]}))

    def test_null_price_is_allowed(self):
        self.assertFalse(errors({"subscriptions": [{"name": "A", "monthly_cost_usd": None}]}))

    def test_routing_must_name_a_real_subscription(self):
        self.assertTrue(errors({"subscriptions": [{"name": "A", "jobs": ["x"]}],
                                "routing": {"x": "B"}}))

    def test_typos_are_warnings_not_errors(self):
        e, w = validate_stack({"subscriptions": [{"name": "A", "montly_cost_usd": 5}],
                               "subscription": []})
        self.assertEqual(e, [])
        self.assertEqual(len(w), 2)


class Feed(unittest.TestCase):
    good = {"name": "X", "vendor": "V", "launched": "2026-12-14", "what": "w",
            "helps_roles": ["r"], "helps_jobs": ["j"], "cost": "c",
            "break_even": "b", "source": "s"}

    def test_good_feed(self):
        self.assertEqual(validate_feed({"features": [self.good]}), [])

    def test_missing_break_even_is_rejected(self):
        bad = dict(self.good, break_even="")
        self.assertTrue(validate_feed({"features": [bad]}))

    def test_bad_date_and_duplicate(self):
        bad = dict(self.good, launched="last week")
        self.assertEqual(len(validate_feed({"features": [bad, bad]})), 3)


if __name__ == "__main__":
    unittest.main()
