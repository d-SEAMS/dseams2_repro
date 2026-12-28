#!/bin/bash
#SBATCH --job-name=seams-zen5-teams
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=24
#SBATCH --mem=2G
#SBATCH --time=00:20:00
#SBATCH --output=run-%j.out
# Time bench_ozaki with one and with eight threads on eight cores of which the
# job holds both hardware threads. Four engines:
#   off, v060, latest  v2.19.1 without rgsafemath, with 0.6.0 and with 0.9.0
#   v2200              v2.20.0 as released, with 0.9.0
# The builds come from the rules prepare_sources and build_arm of
# workflow/rgsafemath_proof.smk.
# Usage: sbatch run_eight_threads.sbatch OUT, from the root of the repository
set -euo pipefail
shopt -s inherit_errexit
root=$SLURM_SUBMIT_DIR
cd "$root"
mkdir -p "$1"
out=$(cd "$1" && pwd)
here=$(cd "${CORE_USE_DIR:-$1}" && pwd)
modules=(
  GCC/15.2.0 Eigen/3.4.1-GCCcore-15.2.0 Meson/1.10.2-GCCcore-15.2.0
  Ninja/1.13.2-GCCcore-15.2.0 Rust/1.95.0-GCCcore-15.2.0 CMake/4.4.5-GCCcore-15.2.0
  pkgconf/2.5.1-GCCcore-15.2.0 Catch2/3.14.0-GCCcore-15.2.0
)
python=$(command -v python3)
export FPATH="${FPATH:-}"
eval "$(.tools/bin/eb-local dev --pure --strict "${modules[@]}")"
unset OMP_PROC_BIND OMP_PLACES OMP_WAIT_POLICY OMP_NUM_THREADS GOMP_CPU_AFFINITY || true

echo "=== MACHINE ==="
grep -m 1 'model name' /proc/cpuinfo | sed 's/.*: //'
uname -r
echo "hardware threads of the job: $(grep Cpus_allowed_list /proc/self/status | cut -f 2)"
echo "governor: $(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2> /dev/null || echo unknown)"
cpus=$("$python" "$here/core_use.py" pick 8 10)
echo "hardware threads of the runs: $cpus"

build() {
  case $1 in
    v2200) echo "$root/build-v2.20.0/latest" ;;
    *) echo "$root/build-v2.19.1/$1" ;;
  esac
}

echo "=== PLACES, eight threads, not timed ==="
for arm in latest v2200; do
  cd "$(build "$arm")/src"
  echo "$arm: $(git log -1 --format='%H %s')"
  OMP_NUM_THREADS=8 OMP_PROC_BIND=close OMP_PLACES=threads \
    OMP_DISPLAY_ENV=TRUE OMP_DISPLAY_AFFINITY=TRUE \
    OMP_AFFINITY_FORMAT='thread %n of %N on cpu %A' \
    "$python" "$here/core_use.py" run "$cpus" /dev/null "places_$arm" -- \
    ../build/tests/bench_ozaki /dev/null > "$out/places-$arm.txt" 2>&1
  grep -E "_OPENMP|OMP_(DYNAMIC|NUM_THREADS|PROC_BIND|PLACES|WAIT_POLICY)" "$out/places-$arm.txt" || true
  grep -E '^thread' "$out/places-$arm.txt" | sort | uniq -c || true
done

echo "=== RUNS ==="
record="$out/core_use.jsonl"
: > "$record"
for threads in 1 8; do
  mask=$cpus
  if [ "$threads" -eq 1 ]; then
    mask=${cpus%%,*}
  fi
  for round in 1 2 3 4; do
    arms=(off v060 latest v2200)
    if [ $((round % 2)) -eq 0 ]; then
      arms=(v2200 latest v060 off)
    fi
    for arm in "${arms[@]}"; do
      cd "$(build "$arm")/src"
      name="${arm}_t${threads}_r${round}"
      OMP_NUM_THREADS=$threads OMP_PROC_BIND=close OMP_PLACES=threads \
        "$python" "$here/core_use.py" run "$mask" "$record" "$name" -- \
        ../build/tests/bench_ozaki "$out/$name.json"
    done
  done
done
echo "=== DONE ==="
