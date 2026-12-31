#!/usr/bin/env bash
#SBATCH --job-name=dseams-rgsm-liza
#SBATCH --partition=tutti
#SBATCH --nodelist=r3n2
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=16G
#SBATCH --time=00:25:00
#SBATCH --output=/home/rohitg/dseams-rgsm-proof/results/run-%j.out
#SBATCH --error=/home/rohitg/dseams-rgsm-proof/results/run-%j.err

set -euo pipefail

BASE="$HOME/dseams-rgsm-proof"
RES="$BASE/results"
WORK="${TMPDIR:-/tmp}/dseams-rgsm-proof-$SLURM_JOB_ID"
mkdir -p "$RES" "$WORK"

module purge
module load EESSI/2026.06
RUST_MOD=$(module -t avail Rust/1.9 2>&1 | grep 'GCCcore-15.2.0' | sort -V | tail -n 1)
CMAKE_MOD=$(module -t avail CMake 2>&1 | grep 'GCCcore-15.2.0' | sort -V | tail -n 1)
PKG_MOD=$(module -t avail pkgconf 2>&1 | grep 'GCCcore-15.2.0' | sort -V | tail -n 1)
PY_MOD=$(module -t avail Python/3.1 2>&1 | grep 'GCCcore-15.2.0' | sort -V | tail -n 1)
module load Eigen/3.4.1-GCCcore-15.2.0 Meson/1.10.2-GCCcore-15.2.0 Ninja/1.13.2-GCCcore-15.2.0 "${RUST_MOD}" "${CMAKE_MOD}" "${PKG_MOD}" "${PY_MOD}"

CPUS="${SLURM_CPUS_PER_TASK:-16}"
export CARGO_BUILD_JOBS=$(( CPUS > 8 ? 8 : CPUS ))
export NINJA_JOBS="$CPUS"
export CARGO_NET_OFFLINE=true
export RUSTFLAGS="-C target-cpu=native"

echo "=== PROVENANCE (LIZA GRANITE RAPIDS + EESSI 2026.06) ==="
echo "Host: $(hostname)"
echo "SlurmJob: ${SLURM_JOB_ID:-none} Partition: ${SLURM_JOB_PARTITION:-none} CPUs: $CPUS"
echo "EESSI_SOFTWARE_SUBDIR: ${EESSI_SOFTWARE_SUBDIR:-unset}"
lscpu | grep -E 'Model name|Socket|Core|Thread' | head -n 4
echo "Date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "seams_core_sha: $(git -C "$BASE/seams-core" rev-parse HEAD)"
echo "rgsafemath_v060_sha: $(git -C "$BASE/rgsafemath-v060" rev-parse HEAD)"
cat "$BASE/meta.txt" 2>/dev/null || true
rustc --version
meson --version
g++ --version | head -n 1

cp -a "$BASE/seams-core" "$WORK/src-v060"
cp -a "$BASE/rgsafemath-v060" "$WORK/rgsafemath-v060"
cp -a "$BASE/rgsafemath-latest" "$WORK/rgsafemath-latest"
rm -rf "$WORK/src-v060/subprojects/rgsafemath"
ln -s "$WORK/rgsafemath-v060" "$WORK/src-v060/subprojects/rgsafemath"

COMMON_OPTS=(
  -Dbuildtype=release -Dwith_tests=true -Dwith_cli=false
  -Dwith_mpi=disabled -Dwith_gpulite=disabled -Dwith_lammps=disabled
  -Dwith_gromacs=disabled -Dwith_openmm=disabled -Dwith_plumed=disabled
  -Dwith_ira=disabled -Dwith_spglib=disabled -Dwith_sphericart=disabled
  -Dwith_nauty=disabled -Dwith_chemfiles=disabled -Dwith_readcon=disabled
  -Dwith_rgdesc=disabled -Dwith_openmp=enabled -Dwith_linkcell=enabled
)

cd "$WORK/src-v060"
meson setup build-off "${COMMON_OPTS[@]}" -Dwith_rgsafemath=disabled
ninja -j "$NINJA_JOBS" -C build-off tests/test_ozaki tests/bench_ozaki

meson setup build-v060 "${COMMON_OPTS[@]}" -Dwith_rgsafemath=enabled
ninja -j "$NINJA_JOBS" -C build-v060 tests/test_ozaki tests/bench_ozaki

cp -a "$WORK/src-v060" "$WORK/src-latest"
rm -rf "$WORK/src-latest/subprojects/rgsafemath"
ln -s "$WORK/rgsafemath-latest" "$WORK/src-latest/subprojects/rgsafemath"
cd "$WORK/src-latest"
meson setup build-latest "${COMMON_OPTS[@]}" -Dwith_rgsafemath=enabled
ninja -j "$NINJA_JOBS" -C build-latest tests/test_ozaki tests/bench_ozaki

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

for t in 1 8; do
  run_oz "$WORK/src-v060/build-off/tests/bench_ozaki" "$WORK/src-v060/build-off/src" "$t" "$RES/off_t${t}_r1.json"
  run_oz "$WORK/src-v060/build-v060/tests/bench_ozaki" "$WORK/src-v060/build-v060/src" "$t" "$RES/v060_t${t}_r1.json"
  run_oz "$WORK/src-latest/build-latest/tests/bench_ozaki" "$WORK/src-latest/build-latest/src" "$t" "$RES/latest_t${t}_r1.json"
  run_oz "$WORK/src-latest/build-latest/tests/bench_ozaki" "$WORK/src-latest/build-latest/src" "$t" "$RES/latest_t${t}_r2.json"
  run_oz "$WORK/src-v060/build-v060/tests/bench_ozaki" "$WORK/src-v060/build-v060/src" "$t" "$RES/v060_t${t}_r2.json"
  run_oz "$WORK/src-v060/build-off/tests/bench_ozaki" "$WORK/src-v060/build-off/src" "$t" "$RES/off_t${t}_r2.json"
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

python3 "$BASE/summarize_proof.py" "$RES" 1 8 | tee "$RES/summary.txt"
rm -rf "$WORK"
echo "=== PROOF LIZA GRANITE RAPIDS DONE ==="
