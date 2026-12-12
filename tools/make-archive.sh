#!/bin/sh
# Build the clean Lab 001 source archives from the committed tree at HEAD.
# Only lab001/ is archived: no .git, no .github, no tools. Usage:
#   tools/make-archive.sh v0.1.1 ./out-dir
set -eu
version=${1:?version label such as v0.1.1 required}
out=${2:?output directory required}
if [ -e "$out" ]; then
  printf '%s\n' "Choose a new directory; already exists: $out" >&2
  exit 2
fi
git rev-parse --git-dir >/dev/null
mkdir -p "$out"
name=lab001-pqc-tls-$version
# HEAD:lab001 is a tree, so pin file times to the commit time for stable archives.
mtime=$(git log -1 --format=%cI HEAD)
git archive --format=tar.gz --mtime="$mtime" --prefix="$name/" -o "$out/$name.tar.gz" HEAD:lab001
git archive --format=zip --mtime="$mtime" --prefix="$name/" -o "$out/$name.zip" HEAD:lab001
(
  cd "$out"
  sha256sum "$name.zip" "$name.tar.gz" >SHA256SUMS
  sha256sum -c SHA256SUMS
)
