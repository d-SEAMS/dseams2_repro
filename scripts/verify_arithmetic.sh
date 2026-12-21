#!/usr/bin/env bash
# Recompute the release comparisons without rebuilding the engines or writing reports.
set -euo pipefail
cd "$(dirname "$0")/.."
reference=results/reference
baseline=c8bfae8b8a5c8b7971c72b4bc806aa8df9df1efd
export PYTHONDONTWRITEBYTECODE=1

check_backend() {
    local archive="$reference/$1" revision=$2
    shift 2
    echo "Checking $archive"
    (cd "$archive" && sha256sum --quiet --strict --check SHA256SUMS)
    grep -Fxq "seams_core=$revision" "$archive/sources.txt"
    python scripts/summarize_rgsafemath_proof.py "$archive" 1 8 \
        --expected-modes fp64 dot2 ozaki-i ozaki-ii \
        --expected-bindings cli python lua rust fortran r plumed julia \
        --compare-published cli python lua rust fortran r julia \
        --published-frames 3 --require-repro --check "$@"
}

check_engine() {
    local archive="$reference/$1" outer=$2 inner=$3
    echo "Checking $archive"
    python scripts/summarize_engine_math.py "$archive/corpus" \
        "$archive/kernels" --candidate candidate \
        --baseline-ref "$outer" --candidate-ref "$inner" \
        --output "$archive/summary.json" --check
}

check_pair() {
    echo "Checking $1 in $2"
    python scripts/summarize_binding_revisions.py --comparison "$1" \
        --campaign "$reference/$2" --check
}

v2190=bdb4223e9639a2067e8688e9e66d5bb597ae20bd
measured=58013e6e3796890e6974c7be4d2a840f21928eb8
patch=zen5-rgsafemath-2191
check_backend zen5-rgsafemath-v090 "$v2190"
check_engine zen5-rgsafemath-v090/paired "$baseline" "$v2190"
check_engine "$patch/paired" "$baseline" "$measured"
order_dir="$reference/$patch/maintenance/order"
python "$order_dir/summarize.py"
python "$order_dir/summarize.py" "$order_dir/replay.csv"
cmp <(cut -d, -f1-6 "$order_dir/runs.csv") <(cut -d, -f1-6 "$order_dir/replay.csv")
for order in original abba baab; do
    dir="$patch/maintenance/$order"
    cmp "$reference/$patch/paired/inputs.sha256" "$reference/$dir/inputs.sha256"
    if [[ $order == baab ]]; then
        check_engine "$dir" "$measured" "$v2190"
    else
        check_engine "$dir" "$v2190" "$measured"
    fi
done
python scripts/compare_water_order.py --check "$reference/$patch/maintenance/water_order.json"
check_pair 2.18.8..2.19.0 zen5-binding-revisions-219
check_pair 2.18.8..2.19.0 zen5-binding-revisions-219/replay
