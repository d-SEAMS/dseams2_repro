# Source this helper from a preparation job running with set -e.
# Each proof checkout belongs to one origin. A full commit ID works with
# git fetch even when it is not a branch tip or a release tag.
sync_repo() {
    local dir="$1" repo="$2" ref="$3" want
    local -a depth=()
    mkdir -p "$(dirname "$dir")"
    if [ ! -e "$dir/.git" ]; then
        git clone --no-checkout --depth 1 -- "$repo" "$dir"
    elif [ "$(git -C "$dir" remote get-url origin)" != "$(git -C "$dir" ls-remote --get-url "$repo")" ]; then
        printf 'Unexpected origin in %s\n' "$dir" >&2
        return 1
    elif ! git -C "$dir" diff --quiet HEAD --; then
        printf 'Tracked files changed in %s\n' "$dir" >&2
        return 1
    fi
    # A linked worktree shares the parent's history and shallow boundary.
    if [ "$(git -C "$dir" rev-parse --is-shallow-repository)" = true ]; then
        depth=(--depth 1)
    fi
    if [[ "$ref" =~ ^[0-9a-f]{40}$ ]] && git -C "$dir" cat-file -e "$ref^{commit}" 2>/dev/null; then
        want=$ref
    else
        git -C "$dir" fetch "${depth[@]}" --no-tags origin "$ref"
        want=$(git -C "$dir" rev-parse --verify 'FETCH_HEAD^{commit}')
    fi
    git -C "$dir" checkout --detach "$want"
    test "$(git -C "$dir" rev-parse HEAD)" = "$want"
}
