#!/bin/sh
# The target is always loopback and cannot be overridden.
set -eu
umask 077
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
out=${1:-./results}
mkdir -p "$out"
out=$(CDPATH= cd -- "$out" && pwd)
# Refuse to write into a prior results directory; a failed rerun must not
# leave an old PASS table indistinguishable from the latest attempt.
if [ -n "$(ls -A "$out")" ]; then
  printf '%s\n' "Refusing nonempty results directory: $out" >&2
  exit 2
fi
mkdir "$out/handshakes"
o=${OPENSSL_BIN:-openssl}
version=$("$o" version)
case "$version" in
  'OpenSSL 3.5.10 '*) mode=locked ;;
  *) printf '%s\n' "OpenSSL 3.5.10 required: got $version" >&2; exit 2 ;;
esac
command -v timeout >/dev/null || { printf '%s\n' 'A compatible timeout command is required.' >&2; exit 2; }
work=$(mktemp -d)
server_pid=
cleanup() {
  if [ -n "$server_pid" ]; then kill "$server_pid" 2>/dev/null || :; wait "$server_pid" 2>/dev/null || :; fi
  rm -rf "$work"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM HUP
groups=$("$o" list -tls1_3 -tls-groups)
printf '%s\n' "$groups" | grep -qi 'X25519MLKEM768'
cert_log="$work/cert.log"
if ! "$root/scripts/generate-certificates.sh" "$work" >"$cert_log" 2>&1; then cat "$cert_log" >&2; exit 2; fi
{
  printf 'lab_version=0.1.1\ntool_version=%s\nversion_mode=%s\narchitecture=%s\n' "$version" "$mode" "$(uname -m)"
  printf 'runtime_label=%s\nhost_scope=127.0.0.1\n' "${LAB_RUNTIME_LABEL:-native}"
  printf '%s\n' "$groups"
  "$o" x509 -in "$work/server.pem" -noout -subject -issuer -ext subjectAltName,extendedKeyUsage
  cat "$cert_log"
  if command -v apk >/dev/null; then apk info -v openssl libcrypto3 libssl3; fi
} >"$out/environment.txt"
staged="$work/results.tsv"
printf 'test\tserver_policy\tclient_offer\tprotocol\texpected\tobserved\tidentity\tsignature\texit_code\tresult\n' >"$staged"
expect_log() { grep -Eiq "$1" "$2"; }
policy() {
  IFS= read -r value < "$root/policies/$1.conf"
  case "$value" in X25519|X25519MLKEM768|X25519MLKEM768:X25519) printf '%s\n' "$value";; *) return 2;; esac
}
case_run() {
  id=$1; p=$2; offer=$3; versionflag=$4; trust=$5; hostname=$6; want=$7
  sg=$(policy "$p")
  port=$((22000 + $$ % 20000))
  serv="$work/server.log"
  "$o" s_server -accept "127.0.0.1:$port" -tls1_3 -groups "$sg" \
      -ciphersuites TLS_AES_128_GCM_SHA256 -cert "$work/server.pem" -key "$work/server.key" \
      -no_ticket -no_cache -www </dev/null >"$serv" 2>&1 &
  server_pid=$!
  n=0
  until grep -q '^ACCEPT' "$serv"; do
    if ! kill -0 "$server_pid" 2>/dev/null || [ "$n" -ge 60 ]; then
      printf '%s: server did not become ready\n' "$id" >&2; cat "$serv" >&2; exit 2
    fi
    n=$((n+1)); sleep 0.05
  done
  log="$out/handshakes/$id.txt"
  raw="$work/client.log"
  rc=0
  printf 'GET / HTTP/1.0\r\n\r\n' | timeout 8 "$o" s_client -connect "127.0.0.1:$port" \
     "$versionflag" -groups "$offer" -ciphersuites TLS_AES_128_GCM_SHA256 -sigalgs ecdsa_secp256r1_sha256 -servername lab.test \
     -verify_hostname "$hostname" -verify_return_error -no-CApath -no-CAstore \
     -CAfile "$work/$trust.pem" -brief -ign_eof >"$raw" 2>&1 || rc=$?
  kill -0 "$server_pid" 2>/dev/null || { printf '%s: server exited unexpectedly\n' "$id" >&2; exit 2; }
  kill "$server_pid" 2>/dev/null || :; wait "$server_pid" 2>/dev/null || :; server_pid=
  # Keep handshake observations only; diagnostic HTTP bodies may contain session data.
  awk '/^HTTP\//{exit} {print}' "$raw" >"$log"
  [ "$rc" -ne 124 ] || { printf '%s: timeout is not an expected rejection\n' "$id" >&2; exit 2; }
  observed=unclassified; identity=not_verified; sig=none
  case "$want" in
    X25519|X25519MLKEM768)
      [ "$rc" -eq 0 ] &&
      expect_log '^Protocol version: TLSv1\.3$' "$log" &&
      expect_log '^Ciphersuite: TLS_AES_128_GCM_SHA256$' "$log" &&
      expect_log '^(Peer Temp Key|Negotiated TLS1\.3 group): '"$want"'(,.*)?$' "$log" &&
      expect_log '^Verification: OK$' "$log" &&
      expect_log '^Verified peername: lab\.test$' "$log" &&
      expect_log '^Signature type: (ecdsa_secp256r1_sha256|ECDSA)$' "$log" &&
      expect_log '^Hash used: SHA256$' "$log" || { cat "$log" >&2; exit 1; }
      observed=$want; identity=verified; sig=ECDSA_P256_SHA256
      ;;
    no_shared_group|wrong_hostname|untrusted_ca|version_rejected)
      [ "$rc" -eq 1 ] && ! expect_log '^CONNECTION ESTABLISHED$' "$log" || { cat "$log" >&2; exit 1; }
      case "$want" in
        no_shared_group)
          expect_log 'alert handshake failure' "$log" &&
          expect_log 'no suitable (key share|groups?)|no shared (group|key share)' "$serv" ||
          { cat "$log" "$serv" >&2; exit 1; }
          ;;
        wrong_hostname) expect_log 'verify error:num=62:hostname mismatch' "$log" || { cat "$log" >&2; exit 1; };;
        untrusted_ca) expect_log 'verify error:num=20:unable to get local issuer certificate' "$log" || { cat "$log" >&2; exit 1; };;
        version_rejected) expect_log 'alert protocol version' "$log" || { cat "$log" >&2; exit 1; };;
      esac
      observed=$want
      ;;
    *) exit 2 ;;
  esac
  if [ "$want" = no_shared_group ]; then grep -Ei 'no suitable (key share|groups?)|no shared (group|key share)' "$serv" >>"$log"; fi
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\tPASS\n' "$id" "$p" "$offer" "$versionflag" "$want" "$observed" "$identity" "$sig" "$rc" >>"$staged"
  printf '%s %s (%s)\n' "$id" PASS "$observed"
}
c=X25519; h=X25519MLKEM768
case_run T01 classical "$c" -tls1_3 ca lab.test X25519
case_run T02 hybrid-required "$h" -tls1_3 ca lab.test X25519MLKEM768
case_run T03 hybrid-preferred "$h" -tls1_3 ca lab.test X25519MLKEM768
case_run T04 hybrid-preferred "$c" -tls1_3 ca lab.test X25519
case_run T05 hybrid-required "$c" -tls1_3 ca lab.test no_shared_group
case_run T06 classical "$h" -tls1_3 ca lab.test no_shared_group
case_run T07 hybrid-required "$h" -tls1_3 ca wrong.test wrong_hostname
case_run T08 hybrid-required "$h" -tls1_3 untrusted lab.test untrusted_ca
case_run T09 hybrid-required "$h" -tls1_3 ca lab.test X25519MLKEM768
case_run T10 hybrid-required "$c" -tls1_2 ca lab.test version_rejected
# Eleven lines, including TSV header; final file exists only on complete execution.
cp "$staged" "$out/test-results.tsv"
