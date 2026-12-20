"""Test release comparisons independently of machine speed."""

import copy
import math
import tempfile
import unittest
from pathlib import Path

from run_binding_revisions import check_loader
from summarize_binding_revisions import VERSIONS, compare


class LoaderChecks(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.logs = Path(directory.name)
        self.lib = self.logs / "build prefix" / "lib"

    def test_missing_trace(self):
        with self.assertRaisesRegex(ValueError, "expected"):
            check_loader(self.logs, "a", self.lib, False)

    def test_loaded_engine_and_search_paths(self):
        (self.logs / "a.1").write_text(
            "1: trying file=/other/libyodaLib.so\n"
            f"1: calling init: {self.lib}/libyodaLib.so.2\n"
            f"1: calling init: {self.lib}/libyodaLib.so\n"
        )
        check_loader(self.logs, "a", self.lib, False)
        (self.logs / "a.2").write_text(f"2: calling init: {self.lib}-other/libseams.so\n")
        with self.assertRaisesRegex(ValueError, "observed"):
            check_loader(self.logs, "a", self.lib, False)

    def test_lua_requires_its_module_and_linkcell(self):
        (self.logs / "b.1").write_text(f"1: calling init: {self.lib}/dseams_core.so\n")
        with self.assertRaisesRegex(ValueError, "liblinkcell_eh"):
            check_loader(self.logs, "b", self.lib, True)
        (self.logs / "b.2").write_text(
            f"2: calling init: {self.lib}/subprojects/linkcell/liblinkcell_eh.so\n"
        )
        check_loader(self.logs, "b", self.lib, True)


class BindingRevisions(unittest.TestCase):
    def setUp(self):
        self.reference = {
            "labels_sha256": "a" * 64,
            "counts": {"water": 1, "cubic": 1},
            "total_atoms": 2,
            "published_chill_plus": {
                "frame_sizes": [2],
                "frame_sha256": ["b" * 64],
            },
        }
        self.records = {}
        for order, medians, ratio in (
            ("abba", [8, 5, 3, 8], 2.0),
            ("baab", [8, 7, 9, 8], 1.0),
        ):
            batch = []
            for arm, t in zip(order, medians, strict=True):
                batch.append(
                    dict(
                        copy.deepcopy(self.reference),
                        extra={"pydseams_version": VERSIONS[arm]},
                        times_ms=[t + 2, t, t - 2, t + 1, t - 1],
                        median_ms=t,
                        mean_ms=t,
                    )
                )
            self.records[order] = {"dot2": {order: batch, "ratio": ratio}}
        self.worker = self.records["baab"]["dot2"]["baab"][0]

    def compare(self):
        return compare(self.records, self.reference, "python", "dot2")

    def test_pool_process_medians_before_dividing(self):
        self.assertEqual(self.compare(), (8, 6, 2, 1, 4 / 3))

    def test_permuted_labels_with_identical_counts(self):
        self.worker["labels_sha256"] = "c" * 64
        with self.assertRaisesRegex(ValueError, "classification"):
            self.compare()

    def test_changed_counts(self):
        self.worker["counts"] = {"water": 2}
        with self.assertRaisesRegex(ValueError, "classification"):
            self.compare()

    def test_changed_published_frame(self):
        self.worker["published_chill_plus"]["frame_sha256"][0] = "c" * 64
        with self.assertRaisesRegex(ValueError, "classification"):
            self.compare()

    def test_wrong_version_in_reverse_order(self):
        self.worker["extra"]["pydseams_version"] = VERSIONS["a"]
        with self.assertRaisesRegex(ValueError, "expected pydseams_version"):
            self.compare()

    def test_incomplete_order(self):
        self.records["abba"]["dot2"]["abba"].pop()
        with self.assertRaises(ValueError):
            self.compare()

    def test_invalid_repeat(self):
        for times in ([8] * 4, [8] * 4 + [0], [8] * 4 + [math.nan], [8] * 4 + [math.inf]):
            with self.subTest(times=times):
                self.worker["times_ms"] = times
                with self.assertRaisesRegex(ValueError, "five positive"):
                    self.compare()

    def test_incorrect_statistics(self):
        for field in ("mean_ms", "median_ms"):
            with self.subTest(field=field):
                self.worker[field] = 8.01
                with self.assertRaisesRegex(ValueError, "process statistics"):
                    self.compare()
                self.worker[field] = 8

    def test_incorrect_order_ratio(self):
        self.records["abba"]["dot2"]["ratio"] = 1.0
        with self.assertRaisesRegex(ValueError, "abba ratio"):
            self.compare()


if __name__ == "__main__":
    unittest.main()
