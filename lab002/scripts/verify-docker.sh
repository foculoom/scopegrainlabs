#!/bin/sh
# Rebuild, run unprivileged without network, compare the deterministic table.
# Usage: scripts/verify-docker.sh [--platform linux/amd64|linux/arm64] NEW_OUTPUT_DIR
set -eu
root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
platform=
if [ "${1:-}" = --platform ]; then
  platform=${2:?--platform needs a value}
  shift 2
fi
out=${1:-./docker-results}
if [ -e "$out" ]; then
  printf '%s\n' "Choose a new directory; already exists: $out" >&2
  exit 2
fi
command -v docker >/dev/null || { printf '%s\n' 'Docker CLI is not installed here.' >&2; exit 2; }
docker info --format '{{.ServerVersion}}' >/dev/null || { printf '%s\n' 'Docker engine unavailable.' >&2; exit 2; }
# Per run tag, removed on exit, so an existing image is never replaced.
tag=lab002-verify-$$
stage=$(mktemp -d)
cid=
cleanup() {
  [ -z "$cid" ] || docker rm -f "$cid" >/dev/null 2>&1 || :
  docker image rm -f "$tag" >/dev/null 2>&1 || :
  rm -rf "$stage"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM HUP
set -- --pull --no-cache -t "$tag"
[ -z "$platform" ] || set -- "$@" --platform "$platform"
docker build "$@" "$root"
user=$(docker image inspect --format '{{.Config.User}}' "$tag")
case "$user" in ''|root|0|0:*) printf 'Image runs as root: %s\n' "$user" >&2; exit 1 ;; esac
set -- --network none --cap-drop ALL --security-opt no-new-privileges
[ -z "$platform" ] || set -- "$@" --platform "$platform"
uid=$(docker run --rm "$@" --entrypoint id "$tag" -u)
[ "$uid" -ne 0 ] || { printf '%s\n' 'Container uid is 0' >&2; exit 1; }
cid=$(docker create "$@" "$tag")
[ "$(docker inspect --format '{{.HostConfig.NetworkMode}}' "$cid")" = none ]
docker start -a "$cid"
[ "$(docker inspect --format '{{.State.ExitCode}}' "$cid")" -eq 0 ]
docker cp "$cid:/tmp/lab-results/." "$stage"
run=$(find "$stage" -mindepth 1 -maxdepth 1 -name 'lab002-run-*')
if [ "$(printf '%s\n' "$run" | wc -l)" -ne 1 ] || [ ! -f "$run/test-results.tsv" ]; then
  printf '%s\n' 'Expected exactly one run directory with test-results.tsv' >&2
  exit 1
fi
cmp "$root/results/native-amd64/test-results.tsv" "$run/test-results.tsv"
# threshold-sweep.tsv: exact except cutoff (abs difference <= 1e-5). The
# comparator runs inside the image, so the host needs no Python; both files
# go in on stdin, separated by a line holding only the ASCII record separator.
sweep_check=$({ cat "$root/results/native-amd64/threshold-sweep.tsv"; printf '\036\n'; cat "$run/threshold-sweep.tsv"; } |
  docker run -i --rm "$@" --entrypoint python3 "$tag" -B /opt/lab002/scripts/compare_sweep.py --stdin) || {
  printf '%s\n' "$sweep_check" >&2
  exit 1
}
printf '%s\n' "$sweep_check"
# Informational only: per query top 5 lists, float scores excluded.
cut -f1-5 "$root/results/native-amd64/per-query.tsv" >"$stage/ref.cut"
cut -f1-5 "$run/per-query.tsv" >"$stage/run.cut"
rank_diff=$(diff "$stage/ref.cut" "$stage/run.cut" | grep -c '^[<>]' || :)
image_arch=$(docker image inspect --format '{{.Architecture}}' "$tag")
{
  docker version --format 'docker_client={{.Client.Version}} docker_server={{.Server.Version}}'
  docker image inspect --format 'image_id={{.Id}} platform={{.Os}}/{{.Architecture}} user={{.Config.User}}' "$tag"
  printf 'host_arch=%s image_arch=%s requested_platform=%s\n' "$(uname -m)" "$image_arch" "${platform:-default}"
  printf 'container_uid=%s network_mode=none\n' "$uid"
  printf '%s\n' 'compared_with=results/native-amd64 test-results.tsv=identical'
  printf '%s\n' "$sweep_check"
  printf 'per_query_top5_lines_differing=%s\n' "$rank_diff"
} >"$run/docker-runtime.txt"
mkdir "$out"
cp -R "$run"/. "$out/"
printf 'Docker test-results.tsv identical and threshold-sweep.tsv within tolerance of the reference (image %s, host %s): %s\n' "$image_arch" "$(uname -m)" "$out"
