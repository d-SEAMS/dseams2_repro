#!/bin/bash
#SBATCH --job-name=seams-zen5-teams
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=24
#SBATCH --mem=512M
#SBATCH --time=01:00:00
#SBATCH --output=run-%j.out
# Time bench_ozaki with one and with eight threads on cores of which the job
# holds both hardware threads. Four engines:
#   off, v060, latest  v2.19.1 without rgsafemath, with 0.6.0 and with 0.9.0
#   v2200              v2.20.0 as released, with 0.9.0
# The builds come from the rules prepare_sources and build_arm of
# workflow/rgsafemath_proof.smk. Slurm does not confine tasks outside its jobs,
# so core_use.py takes cores that they leave alone, measures how much they use
# them all the same, and repeats a run that they disturbed.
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
export OMP_PROC_BIND=close OMP_PLACES=threads

echo "=== MACHINE ==="
grep -m 1 'model name' /proc/cpuinfo | sed 's/.*: //'
uname -r
echo "hardware threads of the job: $(grep Cpus_allowed_list /proc/self/status | cut -f 2)"
echo "governor: $(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2> /dev/null || echo unknown)"

builds=(
  "off=$root/build-v2.19.1/off/src"
  "v060=$root/build-v2.19.1/v060/src"
  "latest=$root/build-v2.19.1/latest/src"
  "v2200=$root/build-v2.20.0/latest/src"
)

# Threads of a team spin for a moment when a loop ends, and the pool of the
# neighbour search runs on the same processors. With OMP_WAIT_POLICY=passive
# the team sleeps at once: the difference in "waited" is the time in which
# threads of the program wait for each other.
echo "=== PLACES, eight threads, not timed ==="
for build in "${builds[@]:2}"; do
  arm=${build%%=*}
  cd "${build#*=}"
  echo "$arm: $(git log -1 --format='%H %s')"
  for policy in default passive; do
    text=$out/places-$arm-$policy.txt
    wait_policy=()
    [ "$policy" = default ] || wait_policy=(OMP_WAIT_POLICY=PASSIVE)
    env "${wait_policy[@]}" OMP_NUM_THREADS=8 OMP_DISPLAY_ENV=TRUE OMP_DISPLAY_AFFINITY=TRUE \
      OMP_AFFINITY_FORMAT='thread %n of %N on cpu %A' \
      "$python" "$here/core_use.py" run 8 "$out/places.jsonl" "places_${arm}_$policy" -- \
      ../build/tests/bench_ozaki /dev/null > "$text" 2>&1
    grep -E "_OPENMP|OMP_(DYNAMIC|NUM_THREADS|PROC_BIND|PLACES|WAIT_POLICY)" "$text" || true
    grep -E '^thread' "$text" | sort | uniq -c || true
    tail -n 1 "$out/places.jsonl"
  done
done
cd "$root"

echo "=== RUNS ==="
"$python" "$here/core_use.py" rounds 8 "$out" 4 3000 -- "${builds[@]}"
echo "=== DONE ==="
