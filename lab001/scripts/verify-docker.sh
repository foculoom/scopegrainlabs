#!/bin/sh
# Rebuild, run without network, check exit status and compare semantic evidence.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
out=${1:-./docker-results}
if [ -e "$out" ]; then
  printf '%s\n' "Choose a new directory; already exists: $out" >&2
  exit 2
fi
command -v docker >/dev/null || { printf '%s\n' 'Docker CLI is not installed here.' >&2; exit 2; }
docker info --format '{{.ServerVersion}}' >/dev/null || { printf '%s\n' 'Docker engine unavailable.' >&2; exit 2; }
stage=$(mktemp -d)
cid=
cleanup() {
  [ -z "$cid" ] || docker rm -f "$cid" >/dev/null 2>&1 || :
  rm -rf "$stage"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM HUP
tag=lab-001:0.1.1
docker build --pull --no-cache -t "$tag" "$root"
cid=$(docker create --network none --cap-drop ALL --security-opt no-new-privileges "$tag")
[ "$(docker inspect --format '{{.HostConfig.NetworkMode}}' "$cid")" = none ]
docker start -a "$cid"
[ "$(docker inspect --format '{{.State.ExitCode}}' "$cid")" -eq 0 ]
docker cp "$cid:/tmp/lab-results/." "$stage"
cmp "$root/results/native-amd64/test-results.tsv" "$stage/test-results.tsv"
{
  docker version --format 'docker_client={{.Client.Version}} docker_server={{.Server.Version}}'
  docker image inspect --format 'image_id={{.Id}} platform={{.Os}}/{{.Architecture}}' "$tag"
  printf '%s\n' 'network_mode=none' 'compared_with=results/native-amd64/test-results.tsv'
} >"$stage/docker-runtime.txt"
mkdir "$out"
cp -R "$stage"/. "$out/"
printf 'All 10 Docker case results match the reference: %s\n' "$out"
