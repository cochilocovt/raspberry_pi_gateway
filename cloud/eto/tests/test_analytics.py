"""Check summary statistics and gaps against a hand-calculated fixture."""
import math
import unittest

from eto_dashboard.analytics import analyze


def stroke(n, force, dose, run="a", revision=1, priming=False):
    return dict(stroke=n, force_n=force, dose_g=dose, run_id=run, recipe=1,
                revision=revision, calibration="SIM-CAL-1", priming=priming)


class AnalyticsTests(unittest.TestCase):
    def test_counts_and_moving_ranges(self):
        group, = analyze([
            stroke(0, 29, 1, priming=True),
            stroke(1, 28, 1), stroke(2, 30, 0), stroke(3, 30, None),
            stroke(5, 34, 1), stroke(1, 35, 1, run="b"),
        ])
        self.assertEqual((group["attempted"], group["priming"], group["invalid"]), (5, 1, 1))
        self.assertEqual((group["in_limit"], group["out_of_limit"]), (2, 2))
        self.assertEqual((group["force_in_limit"], group["dose_in_limit"]), (4, 3))
        self.assertAlmostEqual(group["force"]["mean"], 31.4)
        self.assertAlmostEqual(group["force"]["sd"], math.sqrt(8.8))
        self.assertEqual([p["moving"] for p in group["force"]["points"]], [None, 2, 0, None, None])
        self.assertEqual([p["moving"] for p in group["dose"]["points"]], [None, 1, None, None])
        self.assertEqual(group["paired"][1], [30, 0])

    def test_revision_change_prevents_pooling_and_reuse_of_limits(self):
        one, two = analyze([stroke(1, 29, 1), stroke(2, 30, 1, revision=2)])
        self.assertEqual((one["revision"], one["in_limit"]), (1, 1))
        self.assertEqual((two["revision"], two["in_limit"]), (2, 0))
        self.assertIsNone(two["force"]["sd"])
