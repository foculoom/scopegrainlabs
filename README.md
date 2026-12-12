# Scope and Grain Labs

Small, reproducible engineering labs. Each lab lives in its own directory,
pins its inputs, runs offline, and ships the expected results next to the code.

| Lab | Title | Version | Directory |
| --- | --- | --- | --- |
| 001 | Post-quantum TLS and cryptographic agility with OpenSSL | 0.1.1 | [lab001](lab001/) |
| 002 | When does semantic search beat keyword search for code? | 0.1.0 | [lab002](lab002/) |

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

## Lab 002 in one minute

Lab 002 runs four retrieval methods (literal grep style search, BM25, a small
embedding model and a rank fusion of the last two) over the same 56 file
synthetic Python codebase and 86 queries. It reports where each one puts the
right file first, how often it answers a question the code cannot answer, how
that trades off as the answer cut-off moves, and what each method costs. The
model (BAAI/bge-small-en-v1.5 on ONNX Runtime, CPU only) and every Python wheel
are hash pinned; the run is offline.

Build and run from source (needs a Docker engine; build time needs internet):

```sh
cd lab002
docker build --pull --no-cache -t lab-002:0.1.0 .
docker run --rm --network none --cap-drop ALL --security-opt no-new-privileges lab-002:0.1.0
```

Expect the unit test line OK, four summary lines, then
`assertions: 98 passed, 0 failed` and exit status 0. See
[lab002/README.md](lab002/README.md) for the one command verifier, pinned
versions, results and the exact verification scope, and
[lab002/LIMITATIONS.md](lab002/LIMITATIONS.md) before quoting any number.

## Releases

A tag named `lab001-vX.Y.Z` runs
[.github/workflows/release-lab001.yml](.github/workflows/release-lab001.yml),
and a tag named `lab002-vX.Y.Z` runs
[.github/workflows/release-lab002.yml](.github/workflows/release-lab002.yml).
Each workflow:

1. rebuilds the lab on native `linux/amd64` and `linux/arm64` runners and
   requires every case to pass and the result tables to match the reference
   (for Lab 002, `threshold-sweep.tsv` cut-offs within its documented 1e-5
   tolerance);
2. publishes one multi-architecture image to
   `ghcr.io/foculoom/scopegrainlabs/lab001` or
   `ghcr.io/foculoom/scopegrainlabs/lab002`, then records a build provenance
   attestation for the image digest;
3. pulls the published image by digest on both architectures and repeats the
   check against the same reference tables;
4. creates a GitHub Release with a clean source archive (`.zip` and
   `.tar.gz`), `SHA256SUMS` and the image digest.

Nothing is published unless every earlier step passed. The digest in the release
notes is the identity to use; tags can move, digests cannot.

## Repository layout

- `lab001/`, `lab002/`: the labs themselves. Each directory is its lab's
  source archive.
- `tools/`: release helpers used by the workflows (not part of the archives).
- `.github/workflows/`: the tag-triggered release workflows, one per lab.

## License

MIT, see [LICENSE](LICENSE). OpenSSL and the Alpine packages that the Lab 001
image installs keep their own upstream licenses. The Lab 002 image downloads
the Python wheels in lab002/requirements.txt and the BAAI/bge-small-en-v1.5
model (MIT) at build time; they keep their own licenses. This repository does
not contain their binaries or model weights.
