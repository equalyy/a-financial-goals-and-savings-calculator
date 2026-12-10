import unittest

from savings.calculations import Parameters, format_units, project, validate


class CalculationTests(unittest.TestCase):
    def projection(self, target, initial=0, contribution=0, rate=0, months=12):
        return project(Parameters("Цель", target, initial, contribution, rate, months))

    def test_equal_payments_without_interest(self):
        plan = self.projection(12_000_000, contribution=1_000_000)
        self.assertEqual((plan.required, plan.final, plan.reached), (1_000_000, 12_000_000, 12))
        self.assertEqual(plan.status, "on_time")

    def test_nominal_rate_and_end_of_month_contribution(self):
        plan = self.projection(30_000_000, initial=10_000_000, rate=1200, months=1)
        self.assertEqual(plan.balances, (10_000_000, 10_100_000))
        self.assertEqual(plan.required, 19_900_000)
        with_payment = self.projection(30_000_000, 10_000_000, 1_000_000, 1200, 1)
        self.assertEqual(with_payment.final, 11_100_000)

    def test_already_met_and_unreachable(self):
        met = self.projection(500, initial=501)
        stalled = self.projection(500, initial=499)
        self.assertEqual((met.required, met.reached, met.status), (0, 0, "already"))
        self.assertEqual((stalled.final, stalled.reached, stalled.status), (499, None, "unreachable"))
        zero_with_interest = self.projection(500, rate=450)
        self.assertIsNone(zero_with_interest.reached)

    def test_search_continues_after_term_and_includes_month_600(self):
        late = self.projection(600, contribution=1, months=1)
        self.assertEqual((late.final, late.reached, late.status), (1, 600, "late"))
        missed = self.projection(601, contribution=1, months=600)
        self.assertEqual((missed.final, missed.reached, missed.status), (600, None, "unreachable"))
        self.assertEqual(len(missed.balances), 601)

    def test_minimum_payment_is_rounded_up(self):
        plan = self.projection(100, months=3)
        self.assertEqual(plan.required, 34)
        rated = self.projection(500_001, initial=100_000, rate=475, months=11)
        enough = self.projection(500_001, 100_000, rated.required, 475, 11)
        short = self.projection(500_001, 100_000, rated.required - 1, 475, 11)
        self.assertEqual(enough.reached, 11)
        self.assertGreater(short.reached, 11)

    def test_interest_accumulates_before_rounding(self):
        plan = self.projection(102, initial=100, rate=480, months=5)
        self.assertEqual(plan.balances, (100, 100, 101, 101, 102, 102))
        self.assertEqual(plan.reached, 5)

    def test_format_and_validation(self):
        values = {"name": " Цель ", "target": "120 000,50", "initial": "0", "contribution": "1000",
                  "rate": "12,34", "months": "600"}
        parameters, errors = validate(values)
        self.assertEqual(errors, {})
        self.assertEqual(parameters.name, "Цель")
        self.assertEqual(format_units(parameters.target), "120\u202f000,50")
        self.assertEqual(parameters.rate, 1234)
        _, errors = validate({**values, "target": "0", "rate": "-1", "contribution": "0,001", "months": "601"})
        self.assertEqual(set(errors), {"target", "rate", "contribution", "months"})
