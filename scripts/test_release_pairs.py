"""Check the products and provenance of comparisons involving 2.19.1."""

import unittest

from summarize_binding_revisions import ORDERS, PAIRS, compare, shared_products


class ReleasePairs(unittest.TestCase):
    def test_common_products(self):
        common = ("fp64", "dot2", "ozaki-i", "ozaki-ii")
        self.assertEqual(set(PAIRS), {"2.18.8..2.19.0", "2.18.8..2.19.1", "2.19.0..2.19.1"})
        for key in ("2.18.8..2.19.0", "2.18.8..2.19.1"):
            self.assertEqual(shared_products(PAIRS[key]), common)
        self.assertEqual(shared_products(PAIRS["2.19.0..2.19.1"]), (*common, "repro"))

    def test_unversioned_interface_requires_both_stamps(self):
        versions = {"a": "2.19.0", "b": "2.19.1"}
        ref = {"labels_sha256": "a" * 64, "total_atoms": 1, "counts": {"cubic": 1}}
        records = {}
        for order in ORDERS:
            runs = []
            for arm in order:
                time = 7 if arm == "a" else 5
                runs.append(dict(ref, times_ms=[time] * 5, median_ms=time, mean_ms=time))
            records[order] = {"repro": {order: runs, "ratio": 7 / 5, "versions": versions}}
        self.assertEqual(
            compare(records, ref, "lua", "repro", versions), (7, 5, 7 / 5, 7 / 5, 7 / 5)
        )
        batch = records["baab"]["repro"]
        for pair in ({"a": "2.19.1", "b": "2.19.0"}, PAIRS["2.18.8..2.19.1"], None):
            if pair is None:
                del batch["versions"]
            else:
                batch["versions"] = pair
            with self.subTest(pair=pair), self.assertRaisesRegex(ValueError, "baab.*release pair"):
                compare(records, ref, "lua", "repro", versions)


if __name__ == "__main__":
    unittest.main()
