#!/usr/bin/env python3
import collections
import csv
import json
import statistics
import sys
from pathlib import Path

res = Path(sys.argv[1])
threads_list = [int(x) for x in sys.argv[2:]] if len(sys.argv) > 2 else [1, 8]
runs = {}
for b in ("off", "v060", "latest"):
    for t in threads_list:
        runs[(b, t)] = [json.loads((res / f"{b}_t{t}_r{r}.json").read_text()) for r in (1, 2)]


def m_avg(b, t, fn):
    return statistics.mean(fn(d) for d in runs[(b, t)])


summary = {"bench_ozaki": [], "label_parity": {}, "repro_stress": []}

print("\n=== BENCH_OZAKI PAIRED ABC-CBA SUMMARY (REAL SEAMS-CORE KERNELS) ===")
print(
    f"{'Metric':36s} {'T':>2s} {'OFF(ms)':>10s} {'v0.6.0(ms)':>11s} {'LATEST(ms)':>11s}"
    f" {'v060/OFF':>9s} {'LAT/OFF':>9s} {'LAT/v060':>9s}"
)
for t in threads_list:
    k_names = [
        "chill_plus_fp64",
        "chill_plus_dot2",
        "chill_plus_ozaki-i",
        "chill_plus_ozaki-ii",
        "steinhardt_q3_q12_fp64",
    ]
    for kn in k_names:
        def sum_k(d, name=kn):
            return sum(r["median_ms"] for r in d["kernels"] if r.get("kernel") == name)

        off_v = m_avg("off", t, sum_k)
        v60_v = m_avg("v060", t, sum_k)
        lat_v = m_avg("latest", t, sum_k)
        if off_v <= 0 or v60_v <= 0 or lat_v <= 0:
            continue
        print(
            f"{kn:36s} {t:2d} {off_v:10.3f} {v60_v:11.3f} {lat_v:11.3f}"
            f" {off_v / v60_v:8.2f}x {off_v / lat_v:8.2f}x {v60_v / lat_v:8.2f}x"
        )
        summary["bench_ozaki"].append({
            "metric": kn,
            "threads": t,
            "off_ms": off_v,
            "v060_ms": v60_v,
            "latest_ms": lat_v,
            "speedup_v060_vs_off": off_v / v60_v,
            "speedup_latest_vs_off": off_v / lat_v,
            "speedup_latest_vs_v060": v60_v / lat_v,
        })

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
        summary["bench_ozaki"].append({
            "metric": label,
            "threads": t,
            "off_ms": off_v,
            "v060_ms": v60_v,
            "latest_ms": lat_v,
            "speedup_v060_vs_off": off_v / v60_v,
            "speedup_latest_vs_off": off_v / lat_v,
            "speedup_latest_vs_v060": v60_v / lat_v,
        })

    for idx, n in enumerate((32, 64, 128, 256, 512)):
        off_v = m_avg("off", t, lambda d, i=idx: d["synthetic_gemm"][i]["ozaki2_median_ms"])
        v60_v = m_avg("v060", t, lambda d, i=idx: d["synthetic_gemm"][i]["ozaki2_median_ms"])
        lat_v = m_avg("latest", t, lambda d, i=idx: d["synthetic_gemm"][i]["ozaki2_median_ms"])
        off_err = max(d["synthetic_gemm"][idx]["max_abs_vs_fp64"] for d in runs[("off", t)])
        v60_err = max(d["synthetic_gemm"][idx]["max_abs_vs_fp64"] for d in runs[("v060", t)])
        lat_err = max(d["synthetic_gemm"][idx]["max_abs_vs_fp64"] for d in runs[("latest", t)])
        print(
            f"{f'ozaki2_gemm_{n}':36s} {t:2d} {off_v:10.3f} {v60_v:11.3f} {lat_v:11.3f}"
            f" {off_v / v60_v:8.2f}x {off_v / lat_v:8.2f}x {v60_v / lat_v:8.2f}x"
            f"  (err off={off_err:.2e} v60={v60_err:.2e} lat={lat_err:.2e})"
        )
        summary["bench_ozaki"].append({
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
        })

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
        summary["bench_ozaki"].append({
            "metric": label,
            "threads": t,
            "off_ms": off_v,
            "v060_ms": v60_v,
            "latest_ms": lat_v,
            "speedup_v060_vs_off": off_v / v60_v,
            "speedup_latest_vs_off": off_v / lat_v,
            "speedup_latest_vs_v060": v60_v / lat_v,
        })

print("\n=== LABEL & HASH PARITY CHECK (CHILL+ CORPUS) ===")
off_l = runs[("off", threads_list[0])][0]["labels"]
v60_l = runs[("v060", threads_list[0])][0]["labels"]
lat_l = runs[("latest", threads_list[0])][0]["labels"]


def all_modes_match(row, ref_hash):
    return all(
        row[m]["same_labels"] and row[m]["hash"] == ref_hash
        for m in ("fp64", "dot2", "ozaki-i", "ozaki-ii")
    )


same_off = sum(1 for a in off_l if all_modes_match(a, a["fp64"]["hash"]))
same_v60 = sum(1 for a, b in zip(off_l, v60_l) if all_modes_match(b, a["fp64"]["hash"]))
same_lat = sum(1 for a, b in zip(off_l, lat_l) if all_modes_match(b, a["fp64"]["hash"]))
summary["label_parity"] = {
    "frames": len(off_l),
    "off_exact_match": same_off,
    "v060_exact_match": same_v60,
    "latest_exact_match": same_lat,
    "repro_perm_off": runs[("off", threads_list[0])][0]["reductions"]["repro_bit_identical_across_permutations"],
    "repro_perm_v060": runs[("v060", threads_list[0])][0]["reductions"]["repro_bit_identical_across_permutations"],
    "repro_perm_latest": runs[("latest", threads_list[0])][0]["reductions"]["repro_bit_identical_across_permutations"],
}
print(json.dumps(summary["label_parity"], indent=2))

print("\n=== REPROSUM STRESS & EXACTNESS PROOF (SEAMS::PRODUCT::REPROSUM) ===")
rows = list(csv.DictReader((res / "repro_stress.csv").open()))
by_key = collections.defaultdict(list)
for r in rows:
    by_key[(r["case"], int(r["n"]), r["build"])].append(r)
print(
    f"{'Case':22s} {'N':>8s} {'v60==LAT':>8s} {'OFF==LAT':>8s} {'OFF(ms)':>10s}"
    f" {'v0.6.0(ms)':>11s} {'LATEST(ms)':>11s} {'LAT/OFF':>9s} {'LAT/v060':>9s}"
    f" {'OFF_err':>10s} {'LAT_err':>10s}"
)
for case in (
    "uniform_0_1",
    "narrow_signed",
    "wide_mixed_exp_500",
    "adversarial_cancel",
    "hard_cancel_cascade",
):
    for n in (65536, 1000000):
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
        summary["repro_stress"].append({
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
        })

(res / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
