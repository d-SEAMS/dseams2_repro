#!/usr/bin/env python3
"""Aggregate Part 1 (seams-core ABC-CBA + ReproSum + ASan) and Part 2
(multi-language bindings & CLI paired ABBA) rgsafemath proof artifacts."""

from __future__ import annotations

import argparse
import collections
import csv
import json
import math
import statistics
import struct
from pathlib import Path

from run_binding_abba import PRODUCTS, SUMS, same_labels
from summarize_engine_math import abba, kernel_timings, labels, report_json


STRESS_CASES = (
    "uniform_0_1",
    "narrow_signed",
    "wide_mixed_exp_500",
    "adversarial_cancel",
    "hard_cancel_cascade",
)
STRESS_SIZES = (65536, 1000000)
GEMM_SIZES = (32, 64, 128, 256, 512)


def validate_stress(rows):
    """Read the two samples of each sum in the ABC-CBA order of repro_stress."""
    expected = [
        (case, n, arm)
        for arm in ("off", "v060", "latest", "latest", "v060", "off")
        for n in STRESS_SIZES
        for case in STRESS_CASES
    ]
    if len(rows) != len(expected):
        raise ValueError(f"expected {len(expected)} stress rows, got {len(rows)}")
    by_key = collections.defaultdict(list)
    for row, key in zip(rows, expected):
        case, n, arm = key
        if (row["case"], int(row["n"]), row["build"]) != key:
            raise ValueError(f"stress order differs at {key}")
        value = float(row["val"])
        if not math.isfinite(value) or row["bits"] != "0x" + struct.pack(">d", value).hex():
            raise ValueError(f"{key}: stress value differs from its binary64 encoding")
        timing = float(row["median_ms"])
        if not math.isfinite(timing) or timing <= 0:
            raise ValueError(f"{key}: invalid stress timing")
        if row["rev_bit_same"] != "1":
            raise ValueError(f"{key}: sum changed under reversal")
        if by_key[key] and row["bits"] != by_key[key][0]["bits"]:
            raise ValueError(f"{key}: sum changed between samples")
        # repro_stress prints a six-place scientific error for the two
        # cancellation fixtures. It uses -1 for the three random inputs.
        if case == "adversarial_cancel":
            error = abs(value - (n // 4) * (1.0 + 1e-8))
        elif case == "hard_cancel_cascade":
            error = abs(value - (n // 8) * 1e-12)
        else:
            error = -1.0
        if float(row["abs_err"]) != float(f"{error:.6e}"):
            raise ValueError(f"{key}: stress error differs from the computed residual")
        by_key[key].append(row)
    return by_key


def validate_synthetic(sample):
    """Check the dimensions and individual measurements used in the report."""
    rows = sample["synthetic_gemm"]
    if tuple(row["n"] for row in rows) != (*GEMM_SIZES, 14):
        raise ValueError("expected the ordered GEMM sizes and length-14 dots")
    reductions = sample["reductions"]
    if reductions["n"] != 65536:
        raise ValueError("unexpected reduction size")

    def check_times(row, modes):
        for mode in modes:
            time = row.get(mode + "_median_ms", 0)
            if not math.isfinite(time) or time <= 0:
                raise ValueError(f"invalid {mode} timing at size {row['n']}")

    for row in rows[:-1]:
        check_times(row, ("fp64", "ozaki2"))
        error = row["max_abs_vs_fp64"]
        if not math.isfinite(error) or error < 0:
            raise ValueError(f"invalid GEMM error at size {row['n']}")
    check_times(rows[-1], ("fp64", "dot2", "ozaki1", "ozaki2"))
    check_times(reductions, ("left", "pairwise", "neumaier", "repro"))


def validate_trials(runs):
    """Compare each arm, repetition and thread count by (file, frame)."""
    reference = None
    schedule = None
    checks = 0
    matches = {}
    permutation = {}
    for (arm, threads), samples in runs.items():
        if len(samples) != 2:
            raise ValueError(f"{arm}/{threads}: two measurements required")
        for rep, sample in enumerate(samples, 1):
            tag = f"{arm}/{threads}/r{rep}"
            if sample["threads"] != threads:
                raise ValueError(f"{tag}: unexpected thread count")
            permutation[arm] = sample["reductions"]["repro_bit_identical_across_permutations"]
            if not permutation[arm]:
                raise ValueError(f"{tag}: sum changed under permutation")
            observed = labels(sample)
            timings = kernel_timings(sample, observed)
            profile = (sample["reps"], sample["warmup_discarded"], timings.keys())
            if reference is None:
                reference, schedule = observed, profile
            elif profile != schedule:
                raise ValueError(f"{tag}: different timing settings or kernel coverage")
            elif reference != observed:
                raise ValueError(f"{tag}: frame set or classifications changed")
            matches[arm] = len(observed)
            checks += 1
    if not reference:
        raise ValueError("empty benchmark")
    return {
        "frames": len(reference),
        "trials_checked": checks,
        **{f"{arm}_exact_match": count for arm, count in matches.items()},
        **{f"repro_perm_{arm}": passed for arm, passed in permutation.items()},
    }


def validate_binding(data, require_repro, expected_modes=None, require_sums=False):
    """Check all the reported products, including the unpaired repro product."""
    if not data["all_modes_parity"] or not data["modes"]:
        raise ValueError("no matching binding results")
    if expected_modes is not None and set(data["modes"]) != set(expected_modes):
        raise ValueError("binding results do not cover the requested products")
    fp64 = data["modes"]["fp64"]
    if require_sums or "sum_checks" in data:
        checks = data.get("sum_checks")
        if not isinstance(checks, dict) or set(checks) != {*PRODUCTS, "repro"}:
            raise ValueError("incomplete product set in sum checks")
        for product, results in checks.items():
            if not isinstance(results, dict) or set(results) != set(SUMS):
                raise ValueError(f"{product}: incomplete sum checks")
            for reduction, result in results.items():
                if (not isinstance(result, dict)
                        or not {"labels_sha256", "counts", "total_atoms"} <= result.keys()
                        or not same_labels(result, fp64)):
                    raise ValueError(f"{product}/{reduction}: classifications differ from FP64")
    if require_repro and "repro" not in data:
        raise ValueError("missing reproducible product")
    for mode, result in list(data["modes"].items()) + (
        [("repro", data["repro"])] if "repro" in data else []
    ):
        if not result["cross_mode_parity"] or any(
            result[k] != fp64[k] for k in ("labels_sha256", "counts", "total_atoms")
        ):
            raise ValueError(f"{mode}: classifications differ from FP64")
        if mode == "repro":
            timings = result["latest_ms"]
        else:
            if not result["arm_parity"]:
                raise ValueError(f"{mode}: control and candidate differ")
            measurements = abba([
                result["off_r1_ms"], result["latest_r1_ms"],
                result["latest_r2_ms"], result["off_r2_ms"],
            ])
            timings = [result["off_ms"], result["latest_ms"]]
            if timings != [measurements["baseline"], measurements["candidate"]]:
                raise ValueError(f"{mode}: means differ from the four measurements")
            if result["speedup_latest_vs_off"] != timings[0] / timings[1]:
                raise ValueError(f"{mode}: speedup differs from paired timings")
        if len(timings) != 2 or not all(math.isfinite(t) and t > 0 for t in timings):
            raise ValueError(f"{mode}: invalid binding timing")


def compare_published(bindings, names, nframes):
    """Require identical published CHILL+ labels for the configured fixture."""
    if nframes < 1 or not names:
        raise ValueError("specify the shared fixture size and bindings")
    reference = None
    products = None
    for name in names:
        data = bindings.get(name)
        if not data or data.get("status") != "ok":
            raise ValueError(f"{name}: missing binding result")
        modes = data["modes"]
        if products is None:
            products = set(modes)
        if "fp64" not in modes or set(modes) != products or "repro" not in data:
            raise ValueError(f"{name}: inconsistent product set")
        for product, report in [*modes.items(), ("repro", data["repro"])]:
            key = f"{name}/{product}"
            observed = report.get("published_chill_plus", {})
            sizes = observed.get("frame_sizes", [])
            hashes = observed.get("frame_sha256", [])
            if len(sizes) != nframes or len(hashes) != nframes or any(n <= 0 for n in sizes):
                raise ValueError(f"{key}: incomplete published CHILL+ frames")
            if name != "cli" and sum(sizes) != report["total_atoms"]:
                raise ValueError(f"{key}: incomplete published CHILL+ labels")
            if reference is None:
                reference = observed
            elif observed != reference:
                raise ValueError(f"{key}: published CHILL+ differs from {names[0]}/fp64")
    return {"bindings": names, "products": sorted(products | {"repro"}), **reference}


def check_eb_clean(path: Path) -> bool:
    if not path.is_file():
        return False
    return "eb-local check: no problems" in path.read_text(encoding="utf-8", errors="replace")


def validate_evidence(res, bdir, reports, expected):
    """Match the configured participants to their test and loader records."""
    for marker in ["smooth_cv_asan.ok", *(f"test_ozaki_{arm}.ok" for arm in ("off", "v060", "latest"))]:
        if not (res / marker).is_file():
            raise ValueError(f"missing test record {marker}")
    for arm in ("off", "v060", "latest"):
        if not check_eb_clean(res / f"eb_check_{arm}.txt"):
            raise ValueError(f"{arm}: missing or failed engine loader check")
    for name in expected:
        data = reports.get(name)
        if not data or data.get("binding") != name or data.get("status") != "ok":
            raise ValueError(f"missing or unsuccessful binding {name}")
        log = f"eb_check_{name}.txt"
        check = data.get("eb_check", {})
        if not (check.get("checked") and check.get("clean") and check.get("log") == log
                and check_eb_clean(bdir / log)):
            raise ValueError(f"{name}: missing or failed binding loader check")


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarize rgsafemath Part 1 + Part 2 proof")
    parser.add_argument("res_dir", help="Results directory (e.g. results/rgsafemath-proof)")
    parser.add_argument("threads", nargs="*", type=int, default=[1, 8])
    parser.add_argument("--bindings-dir", default="", help="Optional Part 2 bindings JSON directory")
    parser.add_argument(
        "--latest-label",
        default="v0.9.0",
        help="Display label for the latest rgsafemath arm (e.g. v0.9.0)",
    )
    parser.add_argument("--no-bindings", action="store_true", help="Ignore binding artifacts")
    parser.add_argument("--require-repro", action="store_true", help="Require the unpaired product check")
    parser.add_argument("--require-sums", action="store_true", help="Require all product and sum checks")
    parser.add_argument("--expected-modes", nargs="+", help="Products timed for every binding")
    parser.add_argument("--expected-bindings", nargs="+", help="Require these reports and their test and loader records")
    parser.add_argument("--compare-published", nargs="+", help="Bindings sharing the CLI fixture")
    parser.add_argument("--published-frames", type=int, default=0)
    parser.add_argument("--check", action="store_true", help="Compare against summary.json without writing")
    args = parser.parse_args()

    latest_label = args.latest_label
    short_lat = latest_label.replace(".", "")
    res = Path(args.res_dir)
    threads_list = args.threads if args.threads else [1, 8]

    runs = {}
    for b in ("off", "v060", "latest"):
        for t in threads_list:
            runs[(b, t)] = [
                json.loads((res / f"{b}_t{t}_r{r}.json").read_text(encoding="utf-8"))
                for r in (1, 2)
            ]

    validation = validate_trials(runs)
    for samples in runs.values():
        for sample in samples:
            validate_synthetic(sample)

    def m_avg(b, t, fn):
        return statistics.mean(fn(d) for d in runs[(b, t)])

    summary: dict = {
        "latest_label": latest_label,
        "part1": {
            "latest_label": latest_label,
            "bench_ozaki": [],
            "label_parity": {},
            "repro_stress": [],
            "eb_check": {
                arm: check_eb_clean(res / f"eb_check_{arm}.txt")
                for arm in ("off", "v060", "latest")
            },
            "smooth_cv_asan_ok": (res / "smooth_cv_asan.ok").is_file(),
        },
        "part2_bindings": {},
        # Keep top-level legacy keys for backwards compatibility with existing consumers.
        "bench_ozaki": [],
        "label_parity": {},
        "repro_stress": [],
    }

    print("\n=== PART 1: BENCH_OZAKI PAIRED ABC-CBA SUMMARY (REAL SEAMS-CORE KERNELS) ===")
    print(
        f"{'Metric':36s} {'T':>2s} {'OFF(ms)':>10s} {'v0.6.0(ms)':>11s} {f'{latest_label}(ms)':>11s}"
        f" {'v060/OFF':>9s} {f'{short_lat}/OFF':>9s} {f'{short_lat}/v060':>9s}"
    )
    for t in threads_list:
        k_names = [
            "chill_plus_fp64",
            "chill_plus_dot2",
            "chill_plus_ozaki-i",
            "chill_plus_ozaki-ii",
            "steinhardt_q3_q12_fp64",
            "steinhardt_q3_q12_pairwise",
            "steinhardt_q3_q12_ozaki1",
        ]
        for kn in k_names:
            def sum_k(d, name=kn):
                return sum(r["median_ms"] for r in d["kernels"] if r.get("kernel") == name)

            off_v = m_avg("off", t, sum_k)
            v60_v = m_avg("v060", t, sum_k)
            lat_v = m_avg("latest", t, sum_k)
            if not all(math.isfinite(v) and v > 0 for v in (off_v, v60_v, lat_v)):
                raise ValueError(f"{kn}/{t}: missing or invalid timing")
            print(
                f"{kn:36s} {t:2d} {off_v:10.3f} {v60_v:11.3f} {lat_v:11.3f}"
                f" {off_v / v60_v:8.2f}x {off_v / lat_v:8.2f}x {v60_v / lat_v:8.2f}x"
            )
            entry = {
                "metric": kn,
                "threads": t,
                "off_ms": off_v,
                "v060_ms": v60_v,
                "latest_ms": lat_v,
                "speedup_v060_vs_off": off_v / v60_v,
                "speedup_latest_vs_off": off_v / lat_v,
                "speedup_latest_vs_v060": v60_v / lat_v,
            }
            summary["part1"]["bench_ozaki"].append(entry)
            summary["bench_ozaki"].append(entry)

        for field, label in [
            ("dot2_median_ms", "short_dot14_dot2 (20k)"),
            ("ozaki2_median_ms", "short_dot14_ozaki2 (20k)"),
        ]:
            off_v = m_avg("off", t, lambda d, f=field: d["synthetic_gemm"][-1][f])
            v60_v = m_avg("v060", t, lambda d, f=field: d["synthetic_gemm"][-1][f])
            lat_v = m_avg("latest", t, lambda d, f=field: d["synthetic_gemm"][-1][f])
            print(
                f"{label:36s} {t:2d} {off_v:10.3f} {v60_v:11.3f} {lat_v:11.3f}"
                f" {off_v / v60_v:8.2f}x {off_v / lat_v:8.2f}x {v60_v / lat_v:8.2f}x"
            )
            entry = {
                "metric": label,
                "threads": t,
                "off_ms": off_v,
                "v060_ms": v60_v,
                "latest_ms": lat_v,
                "speedup_v060_vs_off": off_v / v60_v,
                "speedup_latest_vs_off": off_v / lat_v,
                "speedup_latest_vs_v060": v60_v / lat_v,
            }
            summary["part1"]["bench_ozaki"].append(entry)
            summary["bench_ozaki"].append(entry)

        for idx, n in enumerate(GEMM_SIZES):
            off_v = m_avg("off", t, lambda d, i=idx: d["synthetic_gemm"][i]["ozaki2_median_ms"])
            v60_v = m_avg("v060", t, lambda d, i=idx: d["synthetic_gemm"][i]["ozaki2_median_ms"])
            lat_v = m_avg("latest", t, lambda d, i=idx: d["synthetic_gemm"][i]["ozaki2_median_ms"])
            off_err = max(d["synthetic_gemm"][idx]["max_abs_vs_fp64"] for d in runs[("off", t)])
            v60_err = max(d["synthetic_gemm"][idx]["max_abs_vs_fp64"] for d in runs[("v060", t)])
            lat_err = max(d["synthetic_gemm"][idx]["max_abs_vs_fp64"] for d in runs[("latest", t)])
            print(
                f"{f'ozaki2_gemm_{n}':36s} {t:2d} {off_v:10.3f} {v60_v:11.3f} {lat_v:11.3f}"
                f" {off_v / v60_v:8.2f}x {off_v / lat_v:8.2f}x {v60_v / lat_v:8.2f}x"
                f"  (err off={off_err:.2e} v60={v60_err:.2e} {short_lat}={lat_err:.2e})"
            )
            entry = {
                "metric": f"ozaki2_gemm_{n}",
                "threads": t,
                "off_ms": off_v,
                "v060_ms": v60_v,
                "latest_ms": lat_v,
                "speedup_v060_vs_off": off_v / v60_v,
                "speedup_latest_vs_off": off_v / lat_v,
                "speedup_latest_vs_v060": v60_v / lat_v,
                "off_err": off_err,
                "v060_err": v60_err,
                "latest_err": lat_err,
            }
            summary["part1"]["bench_ozaki"].append(entry)
            summary["bench_ozaki"].append(entry)

        for field, label in [
            ("neumaier_median_ms", "reductions_65536_neumaier"),
            ("repro_median_ms", "reductions_65536_repro"),
        ]:
            off_v = m_avg("off", t, lambda d, f=field: d["reductions"][f])
            v60_v = m_avg("v060", t, lambda d, f=field: d["reductions"][f])
            lat_v = m_avg("latest", t, lambda d, f=field: d["reductions"][f])
            print(
                f"{label:36s} {t:2d} {off_v:10.4f} {v60_v:11.4f} {lat_v:11.4f}"
                f" {off_v / v60_v:8.2f}x {off_v / lat_v:8.2f}x {v60_v / lat_v:8.2f}x"
            )
            entry = {
                "metric": label,
                "threads": t,
                "off_ms": off_v,
                "v060_ms": v60_v,
                "latest_ms": lat_v,
                "speedup_v060_vs_off": off_v / v60_v,
                "speedup_latest_vs_off": off_v / lat_v,
                "speedup_latest_vs_v060": v60_v / lat_v,
            }
            summary["part1"]["bench_ozaki"].append(entry)
            summary["bench_ozaki"].append(entry)

    print("\n=== PART 1: LABEL & HASH PARITY CHECK (CHILL+ CORPUS) ===")
    parity_obj = {
        **validation,
        "smooth_cv_asan_ok": summary["part1"]["smooth_cv_asan_ok"],
        "eb_check": summary["part1"]["eb_check"],
    }
    summary["part1"]["label_parity"] = parity_obj
    summary["label_parity"] = parity_obj
    print(json.dumps(parity_obj, indent=2))

    print("\n=== PART 1: REPROSUM STRESS & EXACTNESS PROOF (SEAMS::PRODUCT::REPROSUM) ===")
    with (res / "repro_stress.csv").open(encoding="utf-8", newline="") as stream:
        by_key = validate_stress(list(csv.DictReader(stream)))
    print(
        f"{'Case':22s} {'N':>8s} {f'v60=={short_lat}':>9s} {f'OFF=={short_lat}':>9s} {'OFF(ms)':>10s}"
        f" {'v0.6.0(ms)':>11s} {f'{latest_label}(ms)':>11s} {f'{short_lat}/OFF':>9s} {f'{short_lat}/v060':>9s}"
        f" {'OFF_err':>10s} {f'{short_lat}_err':>10s}"
    )
    for case in STRESS_CASES:
        for n in STRESS_SIZES:
            b_off = {r["bits"] for r in by_key[(case, n, "off")]}
            b_060 = {r["bits"] for r in by_key[(case, n, "v060")]}
            b_lat = {r["bits"] for r in by_key[(case, n, "latest")]}
            eq_v60_lat = b_060 == b_lat and len(b_lat) == 1
            eq_off_lat = b_off == b_lat and len(b_lat) == 1
            t_off = statistics.mean(float(r["median_ms"]) for r in by_key[(case, n, "off")])
            t_060 = statistics.mean(float(r["median_ms"]) for r in by_key[(case, n, "v060")])
            t_lat = statistics.mean(float(r["median_ms"]) for r in by_key[(case, n, "latest")])
            e_off = float(by_key[(case, n, "off")][0]["abs_err"])
            e_lat = float(by_key[(case, n, "latest")][0]["abs_err"])
            e_off_s = f"{e_off:.2e}" if e_off >= 0 else "-"
            e_lat_s = f"{e_lat:.2e}" if e_lat >= 0 else "-"
            print(
                f"{case:22s} {n:8d} {str(eq_v60_lat):>8s} {str(eq_off_lat):>8s}"
                f" {t_off:10.4f} {t_060:11.4f} {t_lat:11.4f}"
                f" {t_off / t_lat:8.2f}x {t_060 / t_lat:8.2f}x {e_off_s:>10s} {e_lat_s:>10s}"
            )
            entry = {
                "case": case,
                "n": n,
                "v060_eq_latest": eq_v60_lat,
                "off_eq_latest": eq_off_lat,
                "off_bits": next(iter(b_off)),
                "v060_bits": next(iter(b_060)),
                "latest_bits": next(iter(b_lat)),
                "off_abs_err": e_off,
                "latest_abs_err": e_lat,
                "off_ms": t_off,
                "v060_ms": t_060,
                "latest_ms": t_lat,
                "speedup_latest_vs_off": t_off / t_lat,
                "speedup_latest_vs_v060": t_060 / t_lat,
                "rev_bit_same_latest": all(
                    r["rev_bit_same"] == "1" for r in by_key[(case, n, "latest")]
                ),
            }
            summary["part1"]["repro_stress"].append(entry)
            summary["repro_stress"].append(entry)

    bdir = Path(args.bindings_dir) if args.bindings_dir else (res / "bindings")
    if bdir.is_dir() and not args.no_bindings:
        order = ["cli", "python", "lua", "rust", "fortran", "r", "plumed", "julia"]
        found_files = [bdir / f"{name}.json" for name in order if (bdir / f"{name}.json").is_file()]
        if found_files:
            print(f"\n=== PART 2: MULTI-LANGUAGE BINDINGS & CLI PAIRED ABBA (OFF vs {latest_label}) ===")
            print(
                f"{'Binding':24s} {'Mode':10s} {'Parity':>7s} {'OFF(ms)':>10s}"
                f" {f'{latest_label}(ms)':>11s} {f'{short_lat}/OFF':>9s} {'eb-check':>10s}"
            )
            for path in found_files:
                data = json.loads(path.read_text(encoding="utf-8"))
                key = data.get("binding", path.stem)
                if key != path.stem:
                    raise ValueError(f"{path}: wrong binding name {key}")
                summary["part2_bindings"][key] = data
                lang = data.get("language", key)
                status = data.get("status", "unknown")
                if status != "ok" and status != "skipped_no_eessi_module":
                    raise ValueError(f"{path}: {status}")
                if status != "ok":
                    reason = data.get("reason", status)
                    print(f"{lang:24s} {'-':10s} {status:>7s} {'-':>10s} {'-':>11s} {'-':>9s} {'skip':>10s}  ({reason})")
                    continue
                validate_binding(data, args.require_repro, args.expected_modes, args.require_sums)
                eb_clean = "PASS" if data.get("eb_check", {}).get("clean") else "FAIL"
                eff = data.get("efficacy", {})
                for mode, mdata in data.get("modes", {}).items():
                    parity = "EXACT" if mdata.get("cross_mode_parity") else "DIFF"
                    off_ms = float(mdata["off_ms"])
                    lat_ms = float(mdata["latest_ms"])
                    sp = float(mdata["speedup_latest_vs_off"])
                    note = ""
                    if mode == "ozaki-ii" and "ozaki2_faster" in eff:
                        note = "  [faster]" if eff["ozaki2_faster"] else "  [CHECK]"
                    elif mode == "fp64" and "fp64_no_regression" in eff:
                        note = "  [no-reg]" if eff["fp64_no_regression"] else "  [CHECK]"
                    print(
                        f"{lang:24s} {mode:10s} {parity:>7s} {off_ms:10.3f}"
                        f" {lat_ms:11.3f} {sp:8.2f}x {eb_clean:>10s}{note}"
                    )

                if "repro" in data:
                    ms = statistics.mean(data["repro"]["latest_ms"])
                    print(f"{lang:24s} {'repro':10s} {'EXACT':>7s} {'-':>10s}"
                          f" {ms:11.3f} {'-':>9s} {eb_clean:>10s}")

    if args.require_sums and not any(
        x.get("status") == "ok" for x in summary["part2_bindings"].values()
    ):
        raise ValueError("no reports for product and sum checks")
    if args.expected_bindings:
        validate_evidence(res, bdir, summary["part2_bindings"], args.expected_bindings)
    if args.compare_published:
        proof = compare_published(summary["part2_bindings"], args.compare_published, args.published_frames)
        summary["published_chill_plus"] = proof
        print(f"Published CHILL+ matched across {', '.join(proof['bindings'])} "
              f"for {sum(proof['frame_sizes'])} particles in {len(proof['frame_sizes'])} frames.")

    report_json(res / "summary.json", summary, args.check)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
