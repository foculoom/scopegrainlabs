#!/bin/sh
# Pull a published Lab 002 image by digest for one platform, run it unprivileged
# without network, and compare its tables with the checked-in reference. Usage:
#   tools/verify-image-lab002.sh ghcr.io/foculoom/scopegrainlabs/lab002@sha256:... linux/arm64 lab002/results/native-amd64
set -eu
ref=${1:?image reference pinned by digest required}
platform=${2:?platform such as linux/amd64 required}
refdir=${3:?reference results directory required}
case "$ref" in
  *@sha256:*) ;;
  *) printf '%s\n' "Image reference must be pinned by digest: $ref" >&2; exit 2 ;;
esac
command -v docker >/dev/null || { printf '%s\n' 'Docker CLI is not installed here.' >&2; exit 2; }
stage=$(mktemp -d)
cid=
cleanup() {
  [ -z "$cid" ] || docker rm -f "$cid" >/dev/null 2>&1 || :
  rm -rf "$stage"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM HUP
docker pull --platform "$platform" "$ref"
got=$(docker image inspect --format '{{.Os}}/{{.Architecture}}' "$ref")
[ "$got" = "$platform" ] || { printf 'Platform mismatch: wanted %s, image is %s\n' "$platform" "$got" >&2; exit 1; }
set -- --platform "$platform" --network none --cap-drop ALL --security-opt no-new-privileges
uid=$(docker run --rm "$@" --entrypoint id "$ref" -u)
[ "$uid" -ne 0 ] || { printf '%s\n' 'Container uid is 0' >&2; exit 1; }
cid=$(docker create "$@" "$ref")
[ "$(docker inspect --format '{{.HostConfig.NetworkMode}}' "$cid")" = none ]
docker start -a "$cid"
[ "$(docker inspect --format '{{.State.ExitCode}}' "$cid")" -eq 0 ]
docker cp "$cid:/tmp/lab-results/." "$stage"
run=$(find "$stage" -mindepth 1 -maxdepth 1 -name 'lab002-run-*')
if [ "$(printf '%s\n' "$run" | wc -l)" -ne 1 ] || [ ! -f "$run/test-results.tsv" ]; then
  printf '%s\n' 'Expected exactly one run directory with test-results.tsv' >&2
  exit 1
fi
cmp "$refdir/test-results.tsv" "$run/test-results.tsv"
{ cat "$refdir/threshold-sweep.tsv"; printf '\036\n'; cat "$run/threshold-sweep.tsv"; } |
  docker run -i --rm "$@" --entrypoint python3 "$ref" -B /opt/lab002/scripts/compare_sweep.py --stdin
printf 'platform=%s image=%s container_uid=%s\n' "$platform" "$ref" "$uid"
grep -E '^(lab_version|architecture|runtime_label)=' "$run/environment.txt"
printf 'Published image: test-results.tsv identical and threshold-sweep.tsv within tolerance on %s\n' "$platform"
