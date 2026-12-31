#!/usr/bin/env bash
# Builds seams_voro_compare in a checkout of d-SEAMS/seams-core and repeats the
# runs of output.txt.
#
# Usage, from anywhere: bash run.sh CHECKOUT [ROUNDS] > output.txt
#   CHECKOUT  a clone at the commit of ENGINE_HEAD whose pixi environment is
#             installed; the build goes to CHECKOUT/build-radical
#   ROUNDS    timed rounds of each row, 7 by default
set -euo pipefail
cd "$1"
rounds=${2:-7}
build=build-radical
program=$build/bench/seams_voro_compare

options=(--buildtype=release -Dwith_tests=true)
for one in backward chemfiles gpulite gromacs ira lammps nauty openmm plumed readcon rgdesc \
  spglib sphericart; do
  options+=("-Dwith_$one=disabled")
done
git log --oneline -1
if [ ! -f "$build/build.ninja" ]; then
  pixi run meson setup "$build" "${options[@]}" > "$build-setup.log" 2>&1
fi
pixi run ninja -C "$build" bench/seams_voro_compare > "$build.log" 2>&1

# One radius for each atom type, from type 1 on. The brine has no type 2.
brine=input/traj/nacl_front.lammpstrj
salt=1.40,0,1.81,1.02
clathrate=input/traj/clathrate-thf.lammpstrj
guest=1.52,1.20,2.00,1.52,2.00
one=1,1,1,1,1
compare() { pixi run "$program" "$@"; }

echo "=== CHECK ==="
compare --check "$brine" "$salt" "$brine" none "$clathrate" "$guest" "$clathrate" none \
  "$brine" "$one" random:2000 0.5 random:2000 1.5 random:2000 none layer:2000 0.5 layer:2000 none
compare --check --tile 2 "$brine" "$salt" "$brine" none
compare --check --threads 4 "$brine" "$salt" "$brine" none "$clathrate" "$guest" "$clathrate" none

echo "=== TIMES, one thread ==="
for tile in 1 2 3 5; do
  compare --rounds "$rounds" --tile "$tile" "$brine" "$salt" "$brine" "$one" "$brine" none
done
compare --rounds "$rounds" "$clathrate" "$guest" "$clathrate" "$one" "$clathrate" none
compare --rounds "$rounds" random:1000 0.5 random:1000 none random:10000 0.5 random:10000 none \
  random:100000 0.5 random:100000 none

echo "=== TIMES under vacuum, one thread ==="
compare --rounds "$rounds" layer:300 0.5 layer:300 none layer:1000 0.5 layer:1000 none \
  layer:3000 0.5 layer:3000 none layer:10000 0.5 layer:10000 none

echo "=== TIMES, two and four threads ==="
for threads in 2 4; do
  compare --rounds "$rounds" --threads "$threads" --tile 2 "$brine" "$salt"
  compare --rounds "$rounds" --threads "$threads" --tile 5 "$brine" "$salt"
  compare --rounds "$rounds" --threads "$threads" "$clathrate" "$guest"
done
