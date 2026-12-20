"""Check the local water order comparison without installing either wheel."""

import unittest

from compare_water_order import CASES, summarize


def example():
    return [
        {
            "version": f"2.19.{arm}",
            "cases": {
                f"{case}_{kind}": {
                    "input_sha256": "f" * 64,
                    "times_ns": [2_000_000 // (1 + arm)] * 10 + [80_000_000],
                    "values": [None] + [0.5] * (n - 1),
                }
                for case, n in CASES.items()
                for kind in ("q", "lsi")
            },
        }
        for arm in (0, 1, 1, 0, 1, 0, 0, 1)
    ]


class WaterOrder(unittest.TestCase):
    def test_each_process_contributes_its_median(self):
        data = example()
        data[0]["cases"]["water_lsi"]["times_ns"] = [6_000_000] * 11
        report = summarize(data)
        self.assertEqual(len(report), 6)
        self.assertEqual(report["water_lsi"]["speedup"], 3)
        self.assertEqual(report["water_lsi"]["finite"], 4095)
        self.assertEqual(report["water_q"]["speedup"], 2)
        self.assertEqual(report["tilt_q"]["max_error"], 0)

    def test_check_every_site_in_the_last_process(self):
        for index, wrong in (
            (0, 0.5),
            (-1, None),
            (-1, 0.500000001),
            (-1, float("nan")),
        ):
            data = example()
            data[-1]["cases"]["water_q"]["values"][index] = wrong
            with (
                self.subTest(wrong=wrong),
                self.assertRaisesRegex(ValueError, "water_q"),
            ):
                summarize(data)

    def test_reject_incomplete_and_incomparable_samples(self):
        for key, bad in (
            ("times_ns", [7] * 10),
            ("times_ns", [7] * 10 + [0]),
            ("input_sha256", "0" * 64),
            ("values", [0.5]),
        ):
            data = example()
            data[3]["cases"]["bulk_lsi"][key] = bad
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "bulk_lsi"):
                summarize(data)
        data = example()
        data[4], data[5] = data[5], data[4]
        with self.assertRaisesRegex(ValueError, "order"):
            summarize(data)
        with self.assertRaisesRegex(ValueError, "order"):
            summarize(example()[:4])


if __name__ == "__main__":
    unittest.main()
