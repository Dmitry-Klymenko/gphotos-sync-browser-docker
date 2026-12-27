#!/bin/sh
# One scheduled job. Keep configuration outside the checkout.
set -eu
[ "$#" -eq 3 ] || { echo "Expected account, profile directory and backup root" >&2; exit 2; }
case "$1" in ''|[!a-zA-Z0-9]*|*[!a-zA-Z0-9_.-]*) exit 2;; esac
profile=$2
backup=$3
for path in "$profile" "$backup"; do
    case "$path" in /*) ;; *) exit 2;; esac
    [ -d "$path" ] && [ ! -L "$path" ] || exit 2
done
[ -d "$profile/Default" ] && [ -d "$backup/gphotos_objects" ] && [ -d "$backup/photos" ] || {
    echo "Missing authenticated profile or existing backup tree" >&2
    exit 2
}
: "${IMAGE_DIGEST:?Set IMAGE_DIGEST to the verified Docker Hub sha256 digest}"
printf '%s' "$IMAGE_DIGEST" | grep -Eq '^sha256:[0-9a-f]{64}$' && [ "${#IMAGE_DIGEST}" -eq 71 ] || exit 2
image="docker.io/dmitryklymenko/google-photos-backup-hardlinks@$IMAGE_DIGEST"
uid=${RUN_UID:?Set RUN_UID}
gid=${RUN_GID:?Set RUN_GID}
for id in "$uid" "$gid"; do
    case "$id" in *[!0-9]*) exit 2;; esac
    [ "$id" -gt 0 ] || exit 2
done
docker=${DOCKER:-docker}
"$docker" image inspect "$image" >/dev/null 2>&1 || "$docker" pull "$image"
name="google-photos-backup-$1"
set -- --rm --init --user "$uid:$gid" --shm-size=1g
if [ -n "${CHROMIUM_SECCOMP:-}" ]; then
    echo "cc3e61cabda6bbc1e53e54d27ba4d55a9d3be829b6dd1a596f4a7b31b1cc7849  $CHROMIUM_SECCOMP" | sha256sum -c -
    set -- "$@" --security-opt "seccomp=$CHROMIUM_SECCOMP"
fi
if [ "${PREFLIGHT_ONLY:-0}" = 1 ]; then
    html=$("$docker" run "$@" --network none --entrypoint timeout "$image" \
        30 chromium --headless --disable-gpu --user-data-dir=/tmp/browser --dump-dom about:blank)
    printf '%s' "$html" | grep -q '<html'
    echo 'Offline Chromium check passed'
    exit 0
fi
[ "${PREFLIGHT_ONLY:-0}" = 0 ] || exit 2
exec "$docker" run "$@" --name "$name" \
    --mount "type=bind,src=$profile,dst=/profile" \
    --mount "type=bind,src=$backup,dst=/backup" \
    -e "TZ=${TZ:-UTC}" -e "WORKER_COUNT=${WORKER_COUNT:-3}" \
    -e "SYNC_MAX_RETRIES=${SYNC_MAX_RETRIES:-3}" \
    "$image" sync
