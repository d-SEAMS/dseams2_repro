#!/usr/bin/env bash
# Profile the landing Voronoi tip on one pinned core and one thread.
set -euo pipefail

root=$(cd "$(dirname "$0")/.." && pwd)
engine=${VORONOI_ENGINE:-$root/sources/seams-voronoi}
traj=${VORONOI_TRAJ:-$root/sources/voronoi-traj}
out=${VORONOI_PROFILE_OUT:-$root/results/reference/voronoi-profile-fae2f161}
export PATH="${HOME}/.pixi/bin:${PATH}"
unset LD_LIBRARY_PATH

python3 "$root/scripts/stage_voronoi_engine.py" --dest "$engine"
python3 "$root/scripts/seed_voronoi_wraps.py" --engine "$engine"
if [[ ! -d "$traj" ]]; then
  mkdir -p "$traj"
  pixi run --manifest-path "$root/pixi.toml" python3 "$engine/input/fetch.py" \
    dump-320.lammpstrj dump-6-320-310.lammpstrj dump-bcc.lammpstrj \
    --output-dir "$traj"
fi
pixi run --manifest-path "$root/pixi.toml" python3 \
  "$root/scripts/profile_voronoi_tip.py" \
  --engine "$engine" --traj "$traj" --out "$out"
echo "profiled $(git -C "$engine" rev-parse HEAD)"
