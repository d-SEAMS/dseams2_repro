#!/usr/bin/env bash
# Run the Voronoi head-to-head from the seams-core landing tip.
# Measurements stay on one pinned core and one thread.
set -euo pipefail

root=$(cd "$(dirname "$0")/.." && pwd)
engine=${VORONOI_ENGINE:-$root/sources/seams-voronoi}
stamp=${VORONOI_STAMP:-2026-12-24-5f4250dc}
rounds=${VORONOI_ROUNDS:-6}
asv_rounds=${VORONOI_ASV_ROUNDS:-6}
core=${VORONOI_CORE:-0}
export PATH="${HOME}/.pixi/bin:${PATH}"
unset LD_LIBRARY_PATH

python3 "$root/scripts/stage_voronoi_engine.py" --dest "$engine"
# The landing pins are not all on the public remotes.
# Seed them from the landing bundles when those bundles are present.
python3 "$root/scripts/seed_voronoi_wraps.py" --engine "$engine"

shell_prefix=(pixi run --manifest-path "$root/pixi.toml")
cd "$engine"
"${shell_prefix[@]}" snakemake --cores 1 --snakefile Snakefile voronoi_campaign \
  --config \
  "voronoi_stamp=${stamp}" \
  "voronoi_rounds=${rounds}" \
  "voronoi_asv_rounds=${asv_rounds}" \
  "voronoi_core=${core}" \
  "voronoi_shell=pixi run --manifest-path ${root}/pixi.toml"

out=$root/results/reference/voronoi-h2h-5f4250dc
mkdir -p "$out/raw"
cp "data/voronoi-h2h/${stamp}.md" "$out/summary.md"
cp "data/voronoi-h2h/${stamp}.jsonl" "$out/samples.jsonl"
cp "data/voronoi-h2h/${stamp}-asv.txt" "$out/asv.txt"
if [[ -d "bbdir-voronoi/${stamp}/raw" ]]; then
  cp -a "bbdir-voronoi/${stamp}/raw/." "$out/raw/"
fi
git -C "$engine" rev-parse HEAD > "$out/ENGINE_HEAD"
git -C "$engine" rev-parse 'HEAD^{tree}' > "$out/ENGINE_TREE"
echo "recorded ${stamp}"
