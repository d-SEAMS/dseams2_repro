#!/usr/bin/env bash
#SBATCH --job-name=dseams-rgsm-proof
#SBATCH --partition=genoa
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=64
#SBATCH --mem=64G
#SBATCH --time=00:45:00
#SBATCH --output=/scratch-shared/rohitg/dseams-rgsm-proof/results/run-%j.out
#SBATCH --error=/scratch-shared/rohitg/dseams-rgsm-proof/results/run-%j.err

set -euo pipefail

BASE="/scratch-shared/$USER/dseams-rgsm-proof"
RES="$BASE/results"
WORK="$TMPDIR/dseams-rgsm-proof-$SLURM_JOB_ID"
mkdir -p "$RES" "$WORK"

module purge
module load 2026 eb-local/3.15.1
# Use stackhands eb-local dev to load EESSI/2026.06 modules + RPATH compiler wrappers for this Genoa (zen4) node
eval "$(eb-local dev \
  Eigen/3.4.1-GCCcore-15.2.0 \
  Meson/1.10.2-GCCcore-15.2.0 \
  Ninja/1.13.2-GCCcore-15.2.0 \
  Rust/1.99.1-GCCcore-15.2.0 \
  CMake/4.4.5-GCCcore-15.2.0 \
  pkgconf/2.5.1-GCCcore-15.2.0 \
  Python/3.14.2-GCCcore-15.2.0)"

CPUS="${SLURM_CPUS_PER_TASK:-16}"
export CARGO_BUILD_JOBS=$(( CPUS > 16 ? 16 : CPUS ))
export NINJA_JOBS="$CPUS"
export CARGO_NET_OFFLINE=true
export RUSTFLAGS="-C target-cpu=native"

echo "=== PROVENANCE (SNELLIUS GENOA + EESSI 2026.06 / STACKHANDS EB-LOCAL) ==="
echo "Host: $(hostname)"
echo "SlurmJob: ${SLURM_JOB_ID:-none} Partition: ${SLURM_JOB_PARTITION:-none} CPUs: $CPUS"
echo "EESSI_SOFTWARE_SUBDIR: ${EESSI_SOFTWARE_SUBDIR:-unset}"
echo "EB_LOCAL_DEV_PREFIX: ${EB_LOCAL_DEV_PREFIX:-unset}"
eb-local --version
lscpu | grep -E 'Model name|Socket|Core|Thread|Flags' | head -n 5
echo "Date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "seams_core_sha: $(git -C "$BASE/seams-core" rev-parse HEAD)"
echo "rgsafemath_v060_sha: $(git -C "$BASE/rgsafemath-v060" rev-parse HEAD)"
cat "$BASE/meta.txt" 2>/dev/null || true
rustc --version
cargo --version
meson --version
g++ --version | head -n 1

echo "=== PREPARE NODE-LOCAL TREES IN \$TMPDIR ==="
cp -a "$BASE/seams-core" "$WORK/src-v060"
cp -a "$BASE/rgsafemath-v060" "$WORK/rgsafemath-v060"
cp -a "$BASE/rgsafemath-latest" "$WORK/rgsafemath-latest"
rm -rf "$WORK/src-v060/subprojects/rgsafemath"
ln -s "$WORK/rgsafemath-v060" "$WORK/src-v060/subprojects/rgsafemath"

COMMON_OPTS=(
  -Dbuildtype=release
  -Dwith_tests=true
  -Dwith_cli=false
  -Dwith_mpi=disabled
  -Dwith_gpulite=disabled
  -Dwith_lammps=disabled
  -Dwith_gromacs=disabled
  -Dwith_openmm=disabled
  -Dwith_plumed=disabled
  -Dwith_ira=disabled
  -Dwith_spglib=disabled
  -Dwith_sphericart=disabled
  -Dwith_nauty=disabled
  -Dwith_chemfiles=disabled
  -Dwith_readcon=disabled
  -Dwith_rgdesc=disabled
  -Dwith_openmp=enabled
  -Dwith_linkcell=enabled
)

echo "=== [1/3] BUILD OFF (with_rgsafemath=disabled) ==="
cd "$WORK/src-v060"
meson setup build-off "${COMMON_OPTS[@]}" -Dwith_rgsafemath=disabled
ninja -j "$NINJA_JOBS" -C build-off tests/test_ozaki tests/bench_ozaki

echo "=== [2/3] BUILD v0.6.0 (with_rgsafemath=enabled, rgsafemath v0.6.0) ==="
meson setup build-v060 "${COMMON_OPTS[@]}" -Dwith_rgsafemath=enabled
ninja -j "$NINJA_JOBS" -C build-v060 tests/test_ozaki tests/bench_ozaki

cp -a "$BASE/seams-core" "$WORK/src-latest"
rm -rf "$WORK/src-latest/subprojects/rgsafemath"
ln -s "$WORK/rgsafemath-latest" "$WORK/src-latest/subprojects/rgsafemath"

echo "=== [3/3] BUILD LATEST (with_rgsafemath=enabled, rgsafemath develop snapshot) ==="
cd "$WORK/src-latest"
meson setup build-latest "${COMMON_OPTS[@]}" -Dwith_rgsafemath=enabled
ninja -j "$NINJA_JOBS" -C build-latest tests/test_ozaki tests/bench_ozaki

echo "=== STACKHANDS EB-LOCAL CHECK ON BUILT BINARIES ==="
eb-local check "$WORK/src-latest/build-latest/tests/bench_ozaki" || true

echo "=== UNIT TESTS (test_ozaki) ON ALL 3 BUILDS ==="
cd "$WORK/src-v060"
LD_LIBRARY_PATH="$WORK/src-v060/build-off/src" ./build-off/tests/test_ozaki
LD_LIBRARY_PATH="$WORK/src-v060/build-v060/src" ./build-v060/tests/test_ozaki
cd "$WORK/src-latest"
LD_LIBRARY_PATH="$WORK/src-latest/build-latest/src" ./build-latest/tests/test_ozaki

echo "=== INTERLEAVED PAIRED ABC-CBA BENCHMARKS (bench_ozaki, T=1 & T=8) ==="
run_oz() {
  local bin="$1" libdir="$2" threads="$3" out="$4"
  cd "$WORK/src-v060"
  OMP_NUM_THREADS="$threads" OMP_PROC_BIND=close OMP_PLACES=cores \
    LD_LIBRARY_PATH="$libdir" "$bin" "$out"
}

B_OFF="$WORK/src-v060/build-off/tests/bench_ozaki"
L_OFF="$WORK/src-v060/build-off/src"
B_060="$WORK/src-v060/build-v060/tests/bench_ozaki"
L_060="$WORK/src-v060/build-v060/src"
B_LAT="$WORK/src-latest/build-latest/tests/bench_ozaki"
L_LAT="$WORK/src-latest/build-latest/src"

for t in 1 8; do
  echo "--- bench_ozaki threads=$t (ABC-CBA) ---"
  run_oz "$B_OFF" "$L_OFF" "$t" "$RES/off_t${t}_r1.json"
  run_oz "$B_060" "$L_060" "$t" "$RES/v060_t${t}_r1.json"
  run_oz "$B_LAT" "$L_LAT" "$t" "$RES/latest_t${t}_r1.json"
  run_oz "$B_LAT" "$L_LAT" "$t" "$RES/latest_t${t}_r2.json"
  run_oz "$B_060" "$L_060" "$t" "$RES/v060_t${t}_r2.json"
  run_oz "$B_OFF" "$L_OFF" "$t" "$RES/off_t${t}_r2.json"
done

echo "=== SEAMS::PRODUCT::REPROSUM STRESS & EXACTNESS PROOF (ABC-CBA) ==="
echo "build,case,n,bits,val,abs_err,median_ms,rev_bit_same" > "$RES/repro_stress.csv"
for pair in "off:$WORK/src-v060/build-off" "v060:$WORK/src-v060/build-v060" "latest:$WORK/src-latest/build-latest"; do
  name="${pair%%:*}"
  bdir="${pair#*:}"
  g++ -O3 -std=c++20 -ffp-contract=off \
    -I"$WORK/src-v060/src/include/internal" -I"$WORK/src-v060/src/include/external" \
    "$BASE/repro_stress.cpp" -L"$bdir/src" -lyodaLib -Wl,-rpath,"$bdir/src" \
    -o "$WORK/repro_stress_${name}"
done
for name in off v060 latest latest v060 off; do
  "$WORK/repro_stress_${name}" "$name" >> "$RES/repro_stress.csv"
done

echo "=== SUMMARY ANALYSIS ==="
python3 "$BASE/summarize_proof.py" "$RES" 1 8 | tee "$RES/summary.txt"

echo "=== PROOF SNELLIUS GENOA DONE ==="
