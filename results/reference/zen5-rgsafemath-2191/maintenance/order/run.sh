#!/usr/bin/env bash
# Compare two ABI-compatible Linux builds using one executable.
set -euo pipefail
if [[ $# -ne 3 ]]; then
    echo "Usage: $0 engine-A engine-B new-output-directory" >&2
    exit 2
fi
a=$(cd "$1" && pwd -P)
b=$(cd "$2" && pwd -P)
test "$a" != "$b"
here=$(cd "$(dirname "$0")" && pwd -P)
mkdir "$3"
out=$(cd "$3" && pwd -P)
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 RAYON_NUM_THREADS=1
export LC_ALL=C DSEAMS_NO_CITE=1
unset SEAMS_PRODUCT SEAMS_SUM
inputs=(input/traj/{cubic-real-7.fixture,mW_cubic,nucleation_f1,clathrate-thf}.lammpstrj)
for tree in "$a" "$b"; do
    grep 'absOrientation.cpp"' "$tree/build/compile_commands.json" | grep -- '-march=native' > /dev/null
done
for path in "${inputs[@]}"; do
    cmp "$a/$path" "$b/$path"
done
flags=$(PKG_CONFIG_PATH="$a/build/meson-uninstalled:${PKG_CONFIG_PATH:-}" pkg-config --cflags --libs seams-core)
# Match the engine's Eigen alignment. RUNPATH permits selecting each library at launch.
# shellcheck disable=SC2086
"${CXX:-g++}" -std=c++20 -O3 -march=native -DNDEBUG -DEIGEN_DONT_PARALLELIZE \
    -fopenmp -ffp-contract=off -Wall "$here/measure.cpp" $flags -Wl,--enable-new-dtags -o "$out/ql"
# A toolchain wrapper can force DT_RPATH, which takes precedence over
# LD_LIBRARY_PATH. Convert it to RUNPATH on the benchmark executable only.
dynamic=$(LC_ALL=C readelf -d "$out/ql")
if [[ $dynamic == *"(RPATH)"* ]]; then
    rpath=$(patchelf --print-rpath "$out/ql")
    patchelf --set-rpath "$rpath" "$out/ql"
    dynamic=$(readelf -d "$out/ql")
    [[ $dynamic == *"(RUNPATH)"* ]]
fi
basepath=${LD_LIBRARY_PATH:-}
echo 'process,sha256,input,sites,product,order,median_ms' > "$out/runs.csv"
cd "$a"
for key in a1 b1 b2 a2 b3 a3 a4 b4 b5 a5 a6 b6 a7 b7 b8 a8; do
    tree=$a
    if [[ $key = b* ]]; then tree=$b; fi
    export LD_LIBRARY_PATH="$tree/build/src:$tree/build/subprojects/linkcell${basepath:+:$basepath}"
    ldd "$out/ql" > "$out/$key.libs"
    for lib in libyodaLib.so liblinkcell_eh.so; do
        grep -F "$lib => " "$out/$key.libs" | grep -F "$tree/build/" > /dev/null
    done
    "$out/ql" "${inputs[@]}" > "$out/$key.raw" 2> "$out/$key.log"
    test "$(wc -c < "$out/$key.raw")" -eq 2662400
    cmp "$out/a1.raw" "$out/$key.raw"
    digest=$(sha256sum "$out/$key.raw")
    awk -v key="$key" -v digest="${digest%% *}" 'BEGIN { OFS="," }
        $1=="ORDER" { print key,digest,$2,$3,$4,$5,$6 }' "$out/$key.log" >> "$out/runs.csv"
done
python "$here/summarize.py" "$out/runs.csv"
