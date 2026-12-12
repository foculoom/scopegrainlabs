# Lab 001: Post-quantum TLS and cryptographic agility

Version 0.1.1. MIT licensed (see LICENSE).

This lab shows whether TLS 1.3 negotiated the configured key agreement, verified
a test server's identity, and rejected incompatible requirements for the expected
reason. The server and client run on loopback only. It uses OpenSSL, no custom
cryptography, no production certificate trust, no account, no cloud service and
no Compose. The test container runs with Docker networking disabled.

## Quick smoke test

### From source (verified path)

Needs a usable Docker engine for Linux amd64 or arm64 containers. The build
downloads the pinned base image and three pinned APK files; the run is offline.

```sh
docker build --pull --no-cache -t lab-001:0.1.1 .
docker run --rm --network none --cap-drop ALL --security-opt no-new-privileges lab-001:0.1.1
```

Expected: ten lines, `T01 PASS (X25519)` through `T10 PASS (version_rejected)`,
and exit status 0.

### Published image (once a release exists)

Pin by digest, not by tag. The digest for each release is in its GitHub Release
notes. No image has been published yet; until the first `lab001-v*` tag runs,
use the source path above.

```sh
docker run --rm --network none --cap-drop ALL --security-opt no-new-privileges \
  ghcr.io/foculoom/scopegrainlabs/lab001@sha256:<digest-from-release-notes>
```

To check the build provenance of that digest with the GitHub CLI:

```sh
gh attestation verify oci://ghcr.io/foculoom/scopegrainlabs/lab001@sha256:<digest-from-release-notes> \
  --repo foculoom/scopegrainlabs
```

### One command verifier

`scripts/verify-docker.sh` rebuilds the image, runs it without network,
checks the exit status, copies the evidence into a new directory and compares
the result table with the checked-in reference using `cmp`:

```sh
./scripts/verify-docker.sh ./docker-results-fresh
```

On success it prints `All 10 Docker case results match the reference: ./docker-results-fresh`.
The output directory must not exist. The script tags the image `lab-001:0.1.1`,
replaces any existing image with that tag, and leaves the new one behind. On a
machine where that tag matters, use a disposable Docker context.

### Keep the raw evidence from a plain run

```sh
name=$(docker create --network none --cap-drop ALL --security-opt no-new-privileges lab-001:0.1.1)
docker start -a "$name"
docker cp "$name:/tmp/lab-results" ./docker-results
docker rm "$name"
cmp results/native-amd64/test-results.tsv docker-results/test-results.tsv
```

`cmp` printing nothing means the table is byte-identical to the reference.
Runtime environments, certificates, ports and raw error prefixes can differ;
the result table is the semantic evidence that is compared.

## Pinned dependencies

| Input | Exact value |
| --- | --- |
| Base image | `docker.io/library/alpine:3.24.2@sha256:294b683cb724975bec92580e1e685676bd4b50bda910ddb8c51d4cabeaec77e6` |
| Package repository | `https://dl-cdn.alpinelinux.org/alpine/v3.24/main` |
| OpenSSL packages | `libcrypto3`, `libssl3`, `openssl`, each `3.5.10-r0` |
| Package hashes | SHA-256 per architecture in `apk-sha256.txt` (aarch64 and x86_64) |
| Required OpenSSL version | `OpenSSL 3.5.10`, enforced by `scripts/run-tests.sh` |
| TLS | 1.3, cipher suite `TLS_AES_128_GCM_SHA256`, signature `ecdsa_secp256r1_sha256` |
| Groups | `X25519`, `X25519MLKEM768` (policy files in `policies/`) |

The installer checks each APK against `apk-sha256.txt`, runs `apk verify`
(Alpine signatures stay on), and then installs with `--no-network`. The same
values are in `versions.env`. Only the build step touches the network.

## Tests and why they matter

| Test | Server mode | Client or trust | Expected evidence |
| --- | --- | --- | --- |
| T01 | Classical | Classical | X25519 and correct identity |
| T02 | Hybrid required | Hybrid | X25519MLKEM768 and correct identity |
| T03 | Hybrid preferred | Hybrid only | X25519MLKEM768 and correct identity |
| T04 | Hybrid preferred | Classical only | X25519; compatible does not mean enforced |
| T05 | Hybrid required | Classical only | Specific no-shared-group failure |
| T06 | Classical | Hybrid only | Specific no-shared-group failure |
| T07 | Hybrid required | Wrong authenticated DNS name, same SNI | Hostname validation failure |
| T08 | Hybrid required | Correct name, separate untrusted CA | Trust validation failure |
| T09 | Hybrid required | Hybrid, known ECDSA leaf | Hybrid key agreement and classical ECDSA handshake signature; an explicit repeat of the T02 configuration |
| T10 | TLS 1.3 required | TLS 1.2 only | Specific protocol-version alert |

The three policy files are three server launch configurations. This does not
claim an in-place production reload or policy ordering across TLS
implementations. The runner checks reported protocol, group, signature and
verified peer name. For both no-shared-group cases it checks the client alert
and the server's reason. A timeout, crash, generic connection failure or wrong
reason is not a pass. The CA, leaf private keys and the independently generated
untrusted CA are created at runtime, never installed in a system store, and
removed at exit.

## Expected output and failure cases

A passing run prints one line per case and exits 0. The reference table is
`results/native-amd64/test-results.tsv` (ten rows plus a header). Raw handshake
excerpts for each case are in `results/native-amd64/handshakes/`. Passing
evidence by case:

- T02 and T09: `Negotiated TLS1.3 group: X25519MLKEM768` with `Verification: OK`,
  `Verified peername: lab.test` and an ECDSA P-256 signature. Hybrid key
  agreement with classical authentication.
- T04: X25519 only (classical compatibility).
- T05 and T06: client `alert handshake failure` plus a server message about no
  suitable key share.
- T07: `verify error:num=62:hostname mismatch`.
- T08: `verify error:num=20:unable to get local issuer certificate`.
- T10: `tlsv1 alert protocol version` (alert 70).

Things that fail on purpose, and what they mean:

- **A case does not match its expectation:** the runner stops with a nonzero
  status and writes no `test-results.tsv`. A partial table is never produced.
- **Results directory not empty:** `run-tests.sh` exits 2 and
  `verify-docker.sh` exits 2, so stale PASS data cannot pass as fresh.
- **OpenSSL is not 3.5.10:** exit 2 before any test.
- **APK hash or signature mismatch:** the image build fails. Do not disable
  checks; see troubleshooting.
- **`cmp` reports a difference:** the new table differs from the reference.
  Treat it as a failure and read the raw handshake files in the new directory.
- **Docker CLI or engine missing:** `verify-docker.sh` exits 2 and says so.

## Verification scope

What has actually been run, and what has not:

- **Native, not Docker (x86-64 Linux, Dec 2026):** the unchanged runner, using
  the pinned Alpine OpenSSL 3.5.10 binaries and musl loader outside Docker,
  passed all ten cases repeatedly. Tables were byte-identical to the reference.
  The reference table was produced this way. This is not a Docker run.
- **Docker, native linux/arm64:** Docker Desktop 4.102.0 (Engine 29.10.1) on an
  Apple Silicon Mac, `desktop-linux` builder, ran `scripts/verify-docker.sh`:
  exit 0, 10 of 10 PASS, `cmp` identical to the reference. Image platform
  `linux/arm64`, network mode `none`.
- **Docker, emulated linux/amd64:** the same host and script with
  `DOCKER_DEFAULT_PLATFORM=linux/amd64`: exit 0, 10 of 10 PASS, `cmp` identical.
  This is emulation on Apple Silicon, not native x86-64.
- **Not yet verified:** a native x86-64 Docker engine, a run on an independent
  third-party Docker host, and a published image. The release workflow runs the
  same verifier on native amd64 and arm64 runners and checks the published
  digest on both, but no tag has run it yet. Until the first release, do not
  read this repository as evidence for those cases.

## Assumptions and limitations

See [LIMITATIONS.md](LIMITATIONS.md). In short: this is behavioral evidence for
one OpenSSL release and one configuration on loopback. It is not a proof of
ML-KEM security, not a FIPS validation, not a latency measurement, and not an
interoperability test against older clients, middleboxes or other TLS
libraries. A client limited to X25519 simulates an old client's offer; it is not
one. Package availability is external: pinned hashes enforce identity, not
availability. Refresh pins deliberately instead of floating tags.

## Troubleshooting

- **Build cannot fetch a pinned APK:** check reachability of Docker Hub and the
  Alpine CDN, and the exact architecture. If a historical package is retired,
  preserve verified copies from an authorized archive or publish a reviewed new
  pin. Do not turn off TLS, SHA verification or APK signature checking.
- **Missing group or unexpected output:** check the recorded OpenSSL version
  and provider. Do not infer selection from a configured groups list or a cipher.
- **Server did not become ready:** check that localhost sockets are allowed and
  rerun if a local process occupied the generated port.
- **Unexpected trust failure:** check the local clock and certificate SAN and
  CA. Do not turn off hostname or trust verification to make it pass.
- **No Docker engine:** with a verified OpenSSL 3.5.10 and POSIX shell tools
  including `timeout`, you can run the tests natively. Do not call that a
  Docker run:

  ```sh
  OPENSSL_BIN=/absolute/path/to/openssl ./scripts/run-tests.sh ./native-results
  ```

## Other files

- `migration-evidence-template.csv`: a blank evidence sheet for recording a
  real migration inventory against the same fields.
- `REFERENCES.md`: standards and upstream sources.
- `results/alpine-amd64-manifest.json`: the registry manifest that the pinned
  base image digest resolved to when the pins were chosen.
