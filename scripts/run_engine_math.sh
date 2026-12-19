#!/usr/bin/env bash
# Compare two release builds on one CPU allocation, with identical trajectories.
set -euo pipefail
if (( $# != 5 )); then
    echo "usage: $0 BASE_SOURCE CANDIDATE_SOURCE NEW_OUTPUT_DIR BASE_REF CANDIDATE_REF" >&2
    exit 2
fi
scripts=$(cd "$(dirname "$0")" && pwd -P)
base=$(cd "$1" && pwd -P)
candidate=$(cd "$2" && pwd -P)
[[ "$base" != "$candidate" ]] || { echo "supply two distinct engine trees" >&2; exit 2; }
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 RAYON_NUM_THREADS=1
export LC_ALL=C
unset SEAMS_PRODUCT SEAMS_SUM
mkdir "$3"
out=$(cd "$3" && pwd -P)
mkdir "$out"/{corpus,kernels}
for source in "$base" "$candidate"; do
    test -x "$source/build/tests/bench_ozaki"
    # The v2.18.8 public Eigen types use the engine's target alignment.
    grep 'absOrientation.cpp"' "$source/build/compile_commands.json" | grep -- '-march=native' > /dev/null
done
(
    cd "$base/input/traj"
    sha256sum ./*.lammpstrj > "$out/inputs.sha256"
)
(
    cd "$candidate/input/traj"
    sha256sum ./*.lammpstrj | cmp - "$out/inputs.sha256"
)
compile_driver() (
    local build=$1/build
    export PKG_CONFIG_PATH="$build/meson-uninstalled:${PKG_CONFIG_PATH:-}"
    local flags
    flags=$(pkg-config --cflags --libs seams-core)
    # pkg-config emits a shell word list. Meson's build paths must be space-free.
    # shellcheck disable=SC2086
    "${CXX:-g++}" -std=c++20 -O3 -march=native -DNDEBUG -DEIGEN_DONT_PARALLELIZE \
        -fopenmp -ffp-contract=off -Wall "$scripts/bench_engine_math.cpp" \
        $flags -Wl,-rpath,"$build/src:$build/subprojects/linkcell" -o "$out/driver-$2"
)
compile_driver "$base" base
compile_driver "$candidate" candidate
order=(base candidate candidate base)
for name in nucleation_three mW_cubic; do
    for i in "${!order[@]}"; do
        arm=${order[i]}
        "$out/driver-$arm" "$base/input/traj/$name.lammpstrj" \
            > "$out/kernels/$name-$((i+1))-$arm.tsv"
    done
done
for i in "${!order[@]}"; do
    arm=${order[i]}
    (
        cd "${!arm}"
        ./build/tests/bench_ozaki "$out/corpus/$((i+1))-$arm.json"
    )
done
uv run --no-project --python 3.12 python "$scripts/summarize_engine_math.py" \
    "$out/corpus" "$out/kernels" --candidate candidate \
    --baseline-ref "$4" --candidate-ref "$5" --output "$out/summary.json"
