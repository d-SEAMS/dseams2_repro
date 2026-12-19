# Source this helper from a preparation job running with set -e.
# Each proof checkout belongs to one origin. A full commit ID works with
# git fetch even when it is not a branch tip or a release tag.
sync_repo() {
    local dir="$1" repo="$2" ref="$3" want
    mkdir -p "$(dirname "$dir")"
    if [ ! -e "$dir/.git" ]; then
        git clone --no-checkout --depth 1 -- "$repo" "$dir"
    elif [ "$(git -C "$dir" remote get-url origin)" != "$repo" ]; then
        printf 'Unexpected origin in %s\n' "$dir" >&2
        return 1
    elif ! git -C "$dir" diff --quiet HEAD --; then
        printf 'Tracked files changed in %s\n' "$dir" >&2
        return 1
    fi
    git -C "$dir" fetch --depth 1 --no-tags origin "$ref"
    want=$(git -C "$dir" rev-parse --verify 'FETCH_HEAD^{commit}')
    git -C "$dir" checkout --detach "$want"
    test "$(git -C "$dir" rev-parse HEAD)" = "$want"
}
