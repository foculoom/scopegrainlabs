#!/bin/sh
# Build the clean Lab 002 source archives from the committed tree at HEAD.
# Only lab002/ is archived: no .git, no .github, no tools. Usage:
#   tools/make-archive-lab002.sh v0.1.0 ./out-dir
set -eu
version=${1:?version label such as v0.1.0 required}
out=${2:?output directory required}
if [ -e "$out" ]; then
  printf '%s\n' "Choose a new directory; already exists: $out" >&2
  exit 2
fi
git rev-parse --git-dir >/dev/null
mkdir -p "$out"
name=lab002-code-search-$version
# HEAD:lab002 is a tree, so pin file times to the commit time for stable archives.
mtime=$(git log -1 --format=%cI HEAD)
git archive --format=tar.gz --mtime="$mtime" --prefix="$name/" -o "$out/$name.tar.gz" HEAD:lab002
git archive --format=zip --mtime="$mtime" --prefix="$name/" -o "$out/$name.zip" HEAD:lab002
(
  cd "$out"
  sha256sum "$name.zip" "$name.tar.gz" >SHA256SUMS
  sha256sum -c SHA256SUMS
)
