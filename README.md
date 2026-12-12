# Scope and Grain Labs

Small, reproducible engineering labs. Each lab lives in its own directory,
pins its inputs, runs offline, and ships the expected results next to the code.

| Lab | Title | Version | Directory |
| --- | --- | --- | --- |
| 001 | Post-quantum TLS and cryptographic agility with OpenSSL | 0.1.1 | [lab001](lab001/) |

## Lab 001 in one minute

Lab 001 starts a TLS 1.3 server and client on loopback and checks ten cases:
hybrid key agreement (X25519MLKEM768) with classical ECDSA authentication, a
classical fallback, and the specific failures you want when groups, hostnames,
trust roots or protocol versions do not match. It uses OpenSSL 3.5.10 from
pinned Alpine packages. No custom cryptography, accounts or cloud services.

Build and run from source (needs a Docker engine; build time needs internet):

```sh
cd lab001
docker build --pull --no-cache -t lab-001:0.1.1 .
docker run --rm --network none --cap-drop ALL --security-opt no-new-privileges lab-001:0.1.1
```

Expect ten lines ending in `PASS` and exit status 0. See
[lab001/README.md](lab001/README.md) for the published image, the one command
verifier, pinned versions, failure cases and the exact verification scope.

## Releases

A tag named `lab001-vX.Y.Z` runs
[.github/workflows/release-lab001.yml](.github/workflows/release-lab001.yml).
The workflow:

1. rebuilds the lab on native `linux/amd64` and `linux/arm64` runners and
   requires all ten cases to pass and the result table to match the reference;
2. publishes one multi-architecture image to
   `ghcr.io/foculoom/scopegrainlabs/lab001`, then records a build provenance
   attestation for the image digest;
3. pulls the published image by digest on both architectures and repeats the
   check against the same reference table;
4. creates a GitHub Release with a clean source archive (`.zip` and
   `.tar.gz`), `SHA256SUMS` and the image digest.

Nothing is published unless every earlier step passed. The digest in the release
notes is the identity to use; tags can move, digests cannot.

## Repository layout

- `lab001/`: the lab itself. This directory is the source archive.
- `tools/`: release helpers used by the workflow (not part of the archive).
- `.github/workflows/`: the tag-triggered release workflow.

## License

MIT, see [LICENSE](LICENSE). OpenSSL and the Alpine packages that the image
installs keep their own upstream licenses. This repository does not contain
their binaries.
