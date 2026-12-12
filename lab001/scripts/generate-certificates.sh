#!/bin/sh
set -eu
umask 077
cd "${1:?private work directory required}"
o=${OPENSSL_BIN:-openssl}
for name in ca untrusted; do
    "$o" req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -sha256 -noenc -days 2 \
        -subj "/CN=Lab 001 $name" -addext "basicConstraints=critical,CA:TRUE,pathlen:0" \
        -addext "keyUsage=critical,keyCertSign,cRLSign" -keyout "$name.key" -out "$name.pem"
done
"$o" req -new -newkey ec -pkeyopt ec_paramgen_curve:P-256 -noenc -sha256 \
    -subj '/CN=lab.test' -keyout server.key -out server.csr
printf '%s\n' 'subjectAltName=DNS:lab.test' 'basicConstraints=critical,CA:FALSE' \
    'keyUsage=critical,digitalSignature' 'extendedKeyUsage=serverAuth' > leaf.ext
"$o" x509 -req -in server.csr -CA ca.pem -CAkey ca.key -CAcreateserial \
    -days 2 -sha256 -extfile leaf.ext -out server.pem
"$o" verify -no-CApath -no-CAstore -CAfile ca.pem -verify_hostname lab.test server.pem
