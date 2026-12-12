#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
. "$root/versions.env"
case "$(apk --print-arch)" in
  x86_64|aarch64) arch=$(apk --print-arch) ;;
  *) printf '%s\n' 'This release has package pins only for amd64 and arm64.' >&2; exit 2 ;;
esac
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
mkdir "$arch"
for part in libcrypto3 libssl3 openssl; do
  filename="$part-$APK_RELEASE.apk"
  if [ -n "${LAB_APK_CACHE:-}" ]; then cp "$LAB_APK_CACHE/$arch/$filename" "$arch/$filename"
  else wget -q -O "$arch/$filename" "$ALPINE_REPOSITORY/$arch/$filename"; fi
done
grep "  $arch/" "$root/apk-sha256.txt" > sums
test "$(wc -l < sums)" -eq 3
sha256sum -c sums
# The pinned base contains Alpine's trust keys. Do not disable APK verification.
apk verify "$arch"/*.apk
apk --no-network --force-non-repository add "$arch/libcrypto3-$APK_RELEASE.apk" \
  "$arch/libssl3-$APK_RELEASE.apk" "$arch/openssl-$APK_RELEASE.apk"
case "$(openssl version)" in 'OpenSSL 3.5.10 '*) ;; *) exit 2;; esac
