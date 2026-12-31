#!/bin/bash
# List the checkouts that run_ab_xeon_gold.sbatch copies: name, git describe,
# commit, the revision its wrap names, and the changed files with the SHA-256
# of the difference. Usage: bash describe_sources.sh > sources.txt
set -euo pipefail
prepared="$HOME/dseams_work/v2182"
unpacked="$HOME/dseams_work/seams-core/subprojects"
wraps="$prepared/seams-core/subprojects"

list() {
  local name=$1 dir=$2 wanted=$3 changed
  if [ "$(git -C "$dir" rev-parse HEAD)" != "$(git -C "$dir" rev-parse "$wanted^{commit}")" ]; then
    echo "$name is not at $wanted" >&2
    exit 1
  fi
  if git -C "$dir" symbolic-ref -q HEAD > /dev/null; then
    git -C "$dir" checkout -q --detach
  fi
  changed=$(git -C "$dir" status --porcelain --untracked-files=no | awk '{ print $2 }' | paste -sd, -)
  if [ -n "$changed" ]; then
    changed="changed $changed $(git -C "$dir" diff | sha256sum | cut -c1-16)"
  else
    changed=clean
  fi
  echo "$name $(git -C "$dir" describe --tags --always) $(git -C "$dir" rev-parse HEAD) asked $wanted $changed"
}
revision() { sed -n 's/^revision *= *//p' "$wraps/$1.wrap" | sed -n 1p; }

list seams-core "$prepared/seams-core" v2.18.2
for name in linkcell rgsafemath; do
  list "$name" "$prepared/$name" "$(revision "$name")"
done
for name in gpulite minimage readcon-core readcon-db vesin; do
  list "$name" "$unpacked/$name" "$(revision "$name")"
done
patch=$wraps/packagefiles/rgsafemath-lock-053.patch
git -C "$prepared/rgsafemath" apply --reverse --check "$patch"
lines() { grep -cE '^[-+]($|[^-+])' || true; }
if [ "$(git -C "$prepared/rgsafemath" diff | lines)" != "$(lines < "$patch")" ]; then
  echo "rgsafemath has other changes than $(basename "$patch")" >&2
  exit 1
fi
echo "rgsafemath-lock-053.patch applied, nothing else changed in rgsafemath"
