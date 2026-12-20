"""Tests for the engine and binding comparison reports."""

import copy
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import run_binding_abba as binding
from summarize_engine_math import PRODUCTS, abba, corpus, kernels, report_json
from summarize_rgsafemath_proof import (
    compare_published,
    validate_binding,
    validate_evidence,
    validate_stress,
    validate_synthetic,
    validate_trials,
)
from worker_cli import published_frames


def benchmark(threads=1):
    row = {"file": "ice", "frame": 1, "nop": 2}
    for mode in PRODUCTS:
        row[mode] = {"hash": "123", "hist": "1:2", "same_labels": True}
    return {
        "threads": threads,
        "reps": 5,
        "warmup_discarded": 1,
        "reductions": {"repro_bit_identical_across_permutations": True},
        "labels": [row],
        "kernels": [
            {"file": "ice", "frame": 1, "kernel": f"chill_plus_{mode}", "median_ms": 3.0}
            for mode in PRODUCTS
        ],
    }


class EngineProof(unittest.TestCase):
    def test_symmetrical_samples(self):
        data = [benchmark() for _ in range(4)]
        for run, ms in zip(data, [8, 4, 2, 1]):
            run["kernels"][0]["median_ms"] = ms
        self.assertEqual(abba([8, 4, 2, 1])["speedup"], 1.5)
        self.assertEqual(corpus(data)["frames"], 1)
        for value in (0, -1, math.inf, math.nan):
            with self.assertRaises(ValueError):
                abba([1, 1, 1, value])

    def test_every_arm_and_thread_count(self):
        runs = {(arm, t): [benchmark(t), benchmark(t)]
                for arm in ("off", "v060", "latest") for t in (1, 8)}
        self.assertEqual(validate_trials(runs)["trials_checked"], 12)
        for key in runs:
            for rep in (0, 1):
                with self.subTest(key=key, repetition=rep):
                    data = copy.deepcopy(runs)
                    data[key][rep]["labels"][0]["ozaki-ii"]["hist"] = "3:2"
                    with self.assertRaises(ValueError):
                        validate_trials(data)

    def test_trial_timings_match_each_trajectory(self):
        runs = {(arm, t): [benchmark(t), benchmark(t)]
                for arm in ("off", "v060", "latest") for t in (1, 8)}
        for samples in runs.values():
            for sample in samples:
                sample["kernels"].append({"file": "ice", "frame": 1,
                                          "kernel": "rdf", "median_ms": 8})
        self.assertEqual(validate_trials(runs)["trials_checked"], 12)
        changes = (
            lambda s: s["kernels"].pop(),
            lambda s: s["kernels"].append(s["kernels"][0].copy()),
            lambda s: s["kernels"][0].update(frame=2),
            lambda s: s["kernels"][0].update(median_ms=-1),
            lambda s: s["kernels"][0].update(min_ms=4, max_ms=5),
            lambda s: s["kernels"][0].update(max_ms=math.inf),
            lambda s: s.update(reps=4),
            lambda s: s.update(warmup_discarded=0),
        )
        for case, change in enumerate(changes):
            with self.subTest(case=case):
                broken = copy.deepcopy(runs)
                change(broken[("latest", 8)][1])
                with self.assertRaises(ValueError):
                    validate_trials(broken)

    def test_synthetic_timing_dimensions(self):
        gemm = [{"n": n, "fp64_median_ms": 1, "ozaki2_median_ms": 3,
                 "max_abs_vs_fp64": 0} for n in (32, 64, 128, 256, 512)]
        gemm.append({"n": 14, "fp64_median_ms": 1, "dot2_median_ms": 2,
                     "ozaki1_median_ms": 3, "ozaki2_median_ms": 4})
        data = {"synthetic_gemm": gemm, "reductions": {
            "n": 65536, "left_median_ms": 2, "pairwise_median_ms": 3,
            "neumaier_median_ms": 4, "repro_median_ms": 5}}
        validate_synthetic(data)
        for case, change in enumerate((
            lambda s: s["synthetic_gemm"].reverse(),
            lambda s: s["synthetic_gemm"][1].update(n=32),
            lambda s: s["synthetic_gemm"][2].update(ozaki2_median_ms=0),
            lambda s: s["synthetic_gemm"][3].update(max_abs_vs_fp64=math.nan),
            lambda s: s["synthetic_gemm"][-1].update(dot2_median_ms=-1),
            lambda s: s["reductions"].update(n=1),
            lambda s: s["reductions"].update(repro_median_ms=math.inf),
        )):
            with self.subTest(case=case):
                broken = copy.deepcopy(data)
                change(broken)
                with self.assertRaises(ValueError):
                    validate_synthetic(broken)

    def test_missing_or_duplicate_frame(self):
        for key in ("labels", "kernels"):
            for duplicate in (False, True):
                data = [benchmark() for _ in range(4)]
                records = data[-1][key]
                if duplicate:
                    records.append(copy.deepcopy(records[0]))
                else:
                    records.pop()
                with self.assertRaises(ValueError):
                    corpus(data)

    def test_histogram_accounts_for_every_particle(self):
        for hist in ("1:1", "1:1,1:1", "1:3,2:-1"):
            sample = benchmark()
            for product in PRODUCTS:
                sample["labels"][0][product]["hist"] = hist
            with self.assertRaises(ValueError):
                corpus([sample] * 4)

    def test_fixtures_compare_rows_csr_and_fused_labels(self):
        lines = ["kernel\tproduct\treduction\tmedian_ns\tvalue\n",
                 "chill_rows\tfp64\tleft\t100\t0.5\n"]
        for route in ("rows", "fused", "csr"):
            for mode in ("fp64", "dot2"):
                lines.append(f"labels_{route}\t{mode}\tleft\t0\t1,2,\n")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.tsv"
            path.write_text("".join(lines))
            self.assertEqual(len(kernels([path] * 4)["labels_sha256"]), 3)
            path.write_text("".join(lines[:-1]))
            with self.assertRaisesRegex(ValueError, "missing label check"):
                kernels([path] * 4)
            path.write_text("".join(s.replace("1,2,", "2,1,") if "csr" in s else s
                                    for s in lines))
            with self.assertRaisesRegex(ValueError, "neighbour representations"):
                kernels([path] * 4)

    def test_permutation(self):
        runs = {("latest", 1): [benchmark(), benchmark()]}
        runs[("latest", 1)][1]["reductions"]["repro_bit_identical_across_permutations"] = False
        with self.assertRaisesRegex(ValueError, "permutation"):
            validate_trials(runs)


class PublishedChillPlus(unittest.TestCase):
    def test_cli_preserves_frame_and_atom_order(self):
        dump = """ITEM: NUMBER OF ATOMS
2
ITEM: ATOMS id type label
11 1 3
4 1 1
ITEM: NUMBER OF ATOMS
1
ITEM: ATOMS id type label
9 1 8
"""
        self.assertEqual(list(published_frames(iter(dump.splitlines()))), ["31", "8"])

    def test_cli_accepts_file_wrappers(self):
        with tempfile.NamedTemporaryFile(mode="w+", encoding="utf-8") as dump:
            dump.write("ITEM: NUMBER OF ATOMS\n1\nITEM: ATOMS id label\n5 0\n")
            dump.seek(0)
            self.assertEqual(list(published_frames(dump)), ["0"])

    def test_invalid_codes_and_particle_swaps(self):
        signature = binding.published_signature
        with self.assertRaisesRegex(ValueError, "invalid published"):
            signature("PUBLISHED_CHILL_PLUS 129", "example")
        expected = signature("PUBLISHED_CHILL_PLUS 31\nPUBLISHED_CHILL_PLUS 8", "example")
        self.assertEqual(expected["frame_sizes"], [2, 1])
        changed = signature("PUBLISHED_CHILL_PLUS 13\nPUBLISHED_CHILL_PLUS 8", "example")
        self.assertNotEqual(changed["frame_sha256"][0], expected["frame_sha256"][0])
        report = {"labels_sha256": "same", "counts": {"ice": 3}, "total_atoms": 3,
                  "published_chill_plus": expected}
        self.assertFalse(binding.same_labels(report, {**report, "published_chill_plus": changed}))
        result = {"status": "ok", "modes": {"fp64": report}, "repro": dict(report)}
        data = {"cli": result, "rust": copy.deepcopy(result)}
        names = ["cli", "rust"]
        self.assertEqual(compare_published(data, names, 2)["frame_sizes"], [2, 1])
        with self.assertRaisesRegex(ValueError, "incomplete published"):
            compare_published(data, names, 3)
        with self.assertRaisesRegex(ValueError, "missing binding"):
            compare_published(data, names + ["r"], 2)
        data["rust"]["repro"]["published_chill_plus"] = changed
        with self.assertRaisesRegex(ValueError, "rust/repro: published"):
            compare_published(data, names, 2)


class StressProof(unittest.TestCase):
    def setUp(self):
        cases = ("uniform_0_1", "narrow_signed", "wide_mixed_exp_500",
                 "adversarial_cancel", "hard_cancel_cascade")
        self.rows = []
        for arm in ("off", "v060", "latest", "latest", "v060", "off"):
            for n in (65536, 1000000):
                for case in cases:
                    error = -1
                    if case == "adversarial_cancel":
                        error = n / 4 * 1.00000001
                    elif case == "hard_cancel_cascade":
                        error = n / 8 * 1e-12
                    self.rows.append({
                        "build": arm, "case": case, "n": str(n), "val": "0",
                        "bits": "0x0000000000000000", "rev_bit_same": "1",
                        "median_ms": "0.45", "abs_err": f"{error:.6e}",
                    })

    def test_repeated_stress_measurements(self):
        samples = validate_stress(self.rows)
        self.assertEqual(len(samples), 30)
        self.assertTrue(all(len(rows) == 2 for rows in samples.values()))
        with self.assertRaisesRegex(ValueError, "expected 60"):
            validate_stress(self.rows[:-1])
        self.rows[0], self.rows[-11] = self.rows[-11], self.rows[0]
        with self.assertRaisesRegex(ValueError, "stress order"):
            validate_stress(self.rows)

    def test_bad_second_measurement(self):
        for patch_fields, reason in (
            ({"bits": "0x8000000000000000"}, "encoding"),
            ({"rev_bit_same": "0"}, "reversal"),
            ({"median_ms": "nan"}, "timing"),
            ({"median_ms": "0"}, "timing"),
            ({"abs_err": "0"}, "residual"),
            ({"val": "-0", "bits": "0x8000000000000000"}, "between samples"),
        ):
            with self.subTest(patch_fields=patch_fields):
                rows = self.rows[:-1] + [{**self.rows[-1], **patch_fields}]
                with self.assertRaisesRegex(ValueError, reason):
                    validate_stress(rows)


class EvidenceProof(unittest.TestCase):
    def test_compare_preserves_the_archived_report(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "summary.json"
            with self.assertRaises(FileNotFoundError):
                report_json(path, {"sum": 1.0}, check=True)
            self.assertFalse(path.exists())
            report_json(path, {"sum": 1.0}, check=False)
            original = path.read_bytes()
            report_json(path, {"sum": 1.0}, check=True)
            with self.assertRaisesRegex(ValueError, "report differs"):
                report_json(path, {"sum": 2.0}, check=True)
            self.assertEqual(original, path.read_bytes())

    def test_records_match_requested_bindings(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            bdir = root / "bindings"
            bdir.mkdir()
            clean = "eb-local check: no problems\n"
            for arm in ("off", "v060", "latest"):
                (root / f"test_ozaki_{arm}.ok").touch()
                (root / f"eb_check_{arm}.txt").write_text(clean, encoding="utf-8")
            log = bdir / "eb_check_plumed.txt"
            report = {
                "binding": "plumed", "status": "ok",
                "eb_check": {"checked": True, "clean": True, "log": log.name},
            }
            reports = {"plumed": report}
            expected = ["plumed"]
            with self.assertRaisesRegex(ValueError, "smooth_cv_asan"):
                validate_evidence(root, bdir, reports, expected)
            (root / "smooth_cv_asan.ok").touch()
            with self.assertRaisesRegex(ValueError, "unsuccessful binding"):
                validate_evidence(root, bdir, {}, expected)
            with self.assertRaisesRegex(ValueError, "binding loader"):
                validate_evidence(root, bdir, reports, expected)
            log.write_text(clean, encoding="utf-8")
            validate_evidence(root, bdir, reports, expected)
            log.write_text("unresolved dependency\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "binding loader"):
                validate_evidence(root, bdir, reports, expected)


class BindingProof(unittest.TestCase):
    def compare(self, mismatch):
        seen = []

        def worker(cmd, env, label):
            product = env["SEAMS_PRODUCT"]
            seen.append((cmd[0], product))
            self.assertEqual(env["SEAMS_SUM"], "repro")
            return {
                "median_ms": 4 if cmd == ["off"] else 2,
                "labels_sha256": "002" if mismatch and len(seen) == 18 else "001",
                "counts": {"ice": 2},
                "total_atoms": 2,
            }

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "proof.json"
            argv = [
                "run_binding_abba.py", "--binding", "test", "--language", "test",
                "--off-cmd", '["off"]', "--latest-cmd", '["latest"]',
                "--latest-env", '{"SEAMS_PRODUCT": "fp64"}', "--check-repro",
                "--out", str(path),
            ]
            with patch.object(sys, "argv", argv), patch.object(binding, "run_worker", worker):
                self.assertEqual(binding.main(), int(mismatch))
            data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(seen, [(arm, mode) for mode in PRODUCTS
                               for arm in ("off", "latest", "latest", "off")]
                         + [("latest", "repro")] * 2)
        return data

    def test_repro_is_unpaired(self):
        data = self.compare(False)
        validate_binding(data, True)
        self.assertEqual(data["modes"]["dot2"]["speedup_latest_vs_off"], 2)
        self.assertNotIn("speedup_latest_vs_off", data["repro"])
        del data["repro"]
        with self.assertRaisesRegex(ValueError, "missing reproducible"):
            validate_binding(data, True)

    def test_binding_report_matches_raw_measurements(self):
        data = self.compare(False)
        validate_binding(data, True, PRODUCTS)
        for field, value, error in (
            ("arm_parity", False, "control and candidate"),
            ("off_r2_ms", 5.0, "means differ"),
            ("latest_r1_ms", 0.0, "invalid timing"),
            ("speedup_latest_vs_off", 12.0, "speedup differs"),
        ):
            with self.subTest(field=field):
                changed = copy.deepcopy(data)
                changed["modes"]["dot2"][field] = value
                with self.assertRaisesRegex(ValueError, error):
                    validate_binding(changed, True, PRODUCTS)
        del data["modes"]["ozaki-ii"]
        with self.assertRaisesRegex(ValueError, "requested products"):
            validate_binding(data, True, PRODUCTS)

    def sum_report(self, mismatch=False):
        calls = []
        changed = ("ozaki-i", "neumaier")

        def worker(cmd, env, label):
            pair = (env["SEAMS_PRODUCT"], env["SEAMS_SUM"])
            calls.append((cmd[0], *pair))
            digest = "swapped" if mismatch and pair == changed else "ordered"
            return {
                "median_ms": 3.0 if cmd == ["off"] else 1.0,
                "labels_sha256": "same",
                "counts": {"water": 1, "ice": 1},
                "total_atoms": 2,
                "published_chill_plus": {"frame_sizes": [2], "frame_sha256": [digest]},
            }

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "proof.json"
            argv = [
                "run_binding_abba.py", "--binding", "test", "--language", "test",
                "--off-cmd", '["off"]', "--latest-cmd", '["latest"]',
                "--latest-env", '{"SEAMS_SUM": "left", "SEAMS_PRODUCT": "fp64"}',
                "--sum-mode", "pairwise", "--check-repro", "--check-sums", "--out", str(path),
            ]
            with patch.object(sys, "argv", argv), patch.object(binding, "run_worker", worker):
                self.assertEqual(binding.main(), int(mismatch))
            data = json.loads(path.read_text(encoding="utf-8"))
        return data, calls

    def test_all_reductions_reuse_measured_labels_without_retiming(self):
        data, calls = self.sum_report()
        expected = {(p, s) for p in (*PRODUCTS, "repro")
                    for s in ("left", "pairwise", "neumaier", "repro")}
        self.assertEqual(calls[:16], [(arm, p, "pairwise") for p in PRODUCTS
                                      for arm in ("off", "latest", "latest", "off")])
        self.assertEqual(calls[16:18], [("latest", "repro", "repro")] * 2)
        measured = {(p, "pairwise") for p in PRODUCTS} | {("repro", "repro")}
        self.assertCountEqual(calls[18:], [("latest", *pair) for pair in expected - measured])
        self.assertEqual(len(calls), 33)
        self.assertEqual(set((p, s) for p, row in data["sum_checks"].items() for s in row), expected)
        for row in data["sum_checks"].values():
            for record in row.values():
                self.assertEqual(set(record), {"labels_sha256", "counts", "total_atoms",
                                               "published_chill_plus"})
        validate_binding(data, True, PRODUCTS, require_sums=True)

    def test_reduction_checks_reject_missing_or_corrupt_records(self):
        data, _ = self.sum_report()
        for keys in [("sum_checks",), ("sum_checks", "dot2"),
                     ("sum_checks", "repro", "neumaier")]:
            with self.subTest(keys=keys):
                broken = copy.deepcopy(data)
                section = broken
                for key in keys[:-1]:
                    section = section[key]
                del section[keys[-1]]
                with self.assertRaisesRegex(ValueError, "incomplete"):
                    validate_binding(broken, True, PRODUCTS, require_sums=True)
        data["sum_checks"]["repro"]["left"]["published_chill_plus"]["frame_sha256"] = ["swapped"]
        with self.assertRaisesRegex(ValueError, "repro/left"):
            validate_binding(data, True, PRODUCTS)

    def test_reduction_change_detects_an_exchange_of_labels(self):
        data, _ = self.sum_report(mismatch=True)
        self.assertEqual(data["status"], "parity_mismatch")
        self.assertFalse(data["all_modes_parity"])
        self.assertEqual(data["sum_checks"]["ozaki-i"]["neumaier"]
                         ["published_chill_plus"]["frame_sha256"], ["swapped"])

    def test_second_repro_classification_is_checked(self):
        data = self.compare(True)
        self.assertEqual(data["status"], "parity_mismatch")
        self.assertFalse(data["repro"]["cross_mode_parity"])

    def test_empty_worker(self):
        output = {"median_ms": 1, "labels_sha256": "001", "counts": {}, "total_atoms": 0}
        with patch.object(binding.subprocess, "run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = json.dumps(output)
            with self.assertRaisesRegex(ValueError, "empty classification"):
                binding.run_worker(["worker"], {}, "ice")


if __name__ == "__main__":
    unittest.main()
