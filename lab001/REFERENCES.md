- [OpenSSL 3.5 documentation](https://docs.openssl.org/3.5/man3/SSL_CONF_cmd/)
  and [3.5 release notes](https://openssl-library.org/news/openssl-3.5-notes/).
- [OpenSSL GitHub upstream 3.5.10 release](https://github.com/openssl/openssl/releases/tag/openssl-3.5.10).
  Its tarball asset metadata reports SHA-256
  809c73022dfbda5dc7c6c6908cb838d59cbbace61c02f4e6b5cbf0b3c456ca03.
  This is provenance context only; this lab installs Alpine's prebuilt signed
  packages and does not build the upstream tarball.
- [Official Alpine image tag metadata](https://hub.docker.com/v2/repositories/library/alpine/tags/3.24.2)
  and [Alpine package index](https://pkgs.alpinelinux.org/packages?name=openssl&branch=v3.24).
  versions.env and apk-sha256.txt record the actual inputs.
- [RFC 9846 TLS 1.3](https://datatracker.ietf.org/doc/html/rfc9846),
  [RFC 9954 hybrid framework](https://datatracker.ietf.org/doc/html/rfc9954),
  [RFC 10024 hybrid groups](https://datatracker.ietf.org/doc/html/rfc10024).
- [FIPS 203 ML-KEM](https://csrc.nist.gov/pubs/fips/203/final),
  [FIPS 204 ML-DSA](https://csrc.nist.gov/pubs/fips/204/final),
  [FIPS 205 SLH-DSA](https://csrc.nist.gov/pubs/fips/205/final).
- [NIST crypto-agility guidance](https://csrc.nist.gov/pubs/cswp/39/upd1/considerations-for-achieving-crypto-agility/final).
