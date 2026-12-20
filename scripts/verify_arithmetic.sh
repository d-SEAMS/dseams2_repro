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
    python scripts/summarize_engine_math.py "$archive/paired/corpus" \
        "$archive/paired/kernels" --candidate candidate \
        --baseline-ref "$baseline" --candidate-ref "$revision" \
        --output "$archive/paired/summary.json" --check
}

check_pair() {
    echo "Checking $1 in $2"
    python scripts/summarize_binding_revisions.py --comparison "$1" \
        --campaign "$reference/$2" --check
}

check_backend zen5-rgsafemath-v090 bdb4223e9639a2067e8688e9e66d5bb597ae20bd
check_pair 2.18.8..2.19.0 zen5-binding-revisions-219
check_pair 2.18.8..2.19.0 zen5-binding-revisions-219/replay
