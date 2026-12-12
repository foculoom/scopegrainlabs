- This is behavioral evidence for a particular OpenSSL release and configuration.
  It does not demonstrate the mathematical security of ML-KEM, FIPS module
  validation, an account or fleet posture, or production interoperability.
- A modern client constrained to X25519 simulates a group offer; it does not
  prove that old clients, middleboxes, or certificate ecosystems interoperate.
- T09 makes authentication legible; it repeats a configuration and isn't an
  independent model or additional security coverage. All positives assert it.
- A verified RSA or ECDSA peer is classically authenticated even when TLS uses
  hybrid key agreement. Code signing and trust-store migration are out of scope.
- RFC 10024 raw shares are 1,216/1,120 bytes versus 32/32 for X25519, an
  additional 2,272 bytes total before framing. No network bytes or latency
  were measured. A loopback run would not establish WAN performance.
- Docker evidence so far: one Docker Desktop host on Apple Silicon ran the
  image build natively on linux/arm64 and under emulation on linux/amd64
  (10 of 10 cases each). It is not a native x86-64 Docker run, not a run on an
  independent third-party host, and not validation of a published image. A
  matching result table verifies test behavior, not that independent builds
  have identical image digests.
- No independent cryptographic review of this lab has been done.
- Package availability is external. Image and APK hashes enforce identity, not
  availability, isolation of all supply-chain risks, or byte-identical future
  Docker image metadata. Refresh deliberately rather than floating tags.
