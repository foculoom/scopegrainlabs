#!/bin/sh
# Pull a published Lab 001 image by digest for one platform, run it without
# network, and compare its result table with the checked-in reference. Usage:
#   tools/verify-image.sh ghcr.io/foculoom/scopegrainlabs/lab001@sha256:... linux/arm64 lab001/results/native-amd64/test-results.tsv
set -eu
ref=${1:?image reference pinned by digest required}
platform=${2:?platform such as linux/amd64 required}
reference=${3:?reference test-results.tsv required}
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
cid=$(docker create --platform "$platform" --network none --cap-drop ALL --security-opt no-new-privileges "$ref")
[ "$(docker inspect --format '{{.HostConfig.NetworkMode}}' "$cid")" = none ]
docker start -a "$cid"
[ "$(docker inspect --format '{{.State.ExitCode}}' "$cid")" -eq 0 ]
docker cp "$cid:/tmp/lab-results/." "$stage"
cmp "$reference" "$stage/test-results.tsv"
printf 'platform=%s image=%s\n' "$platform" "$ref"
grep -E '^(tool_version|architecture|runtime_label)=' "$stage/environment.txt"
printf 'All 10 published-image results match the reference on %s\n' "$platform"
