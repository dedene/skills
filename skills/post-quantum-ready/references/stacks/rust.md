# Rust

Scope: Rust services and CLIs; rustls (aws-lc-rs / ring providers), native-tls/openssl crates, RustCrypto.

## Detect
- `rust-toolchain(.toml)`, `Cargo.toml` `rust-version`, `FROM rust:` stages.
- `Cargo.lock`: `rustls`, `aws-lc-rs`, `aws-lc-sys`, `aws-lc-fips-sys`, `ring`, `tokio-rustls`, `hyper-rustls`, `reqwest` (features `rustls-tls*` vs `native-tls`), `native-tls`, `openssl`/`openssl-sys`, `ml-kem`, `ml-dsa`, `slh-dsa`, `x-wing`, `jsonwebtoken`, `josekit`, `russh`, `ssh2`.
- `Cargo.toml` feature flags: `default-features = false`, `features = ["ring"]`, `prefer-post-quantum`, `fips`.

## Measure
- `cargo tree -i rustls -e features` and `cargo tree -i ring`: which provider is actually compiled in, and who pulls it.
- `cargo tree -i openssl-sys` plus `docker run --rm <image> openssl version` when the openssl crate links the system library.
- A test client against a local endpoint that logs `ClientConnection::negotiated_key_exchange_group()` (rustls), when a test harness exists.

## Primary sources
- https://github.com/rustls/rustls/releases (search `post-quantum`, `X25519MLKEM768`, `prefer-post-quantum`, `ring`)
- https://docs.rs/rustls/latest/rustls/ (crypto providers, `manual::_06_fips`)
- https://github.com/aws/aws-lc-rs releases; https://crates.io/crates/ml-kem and RustCrypto/KEMs, RustCrypto/signatures repos
- Questions: does the reqwest/hyper version in use default to aws-lc-rs or ring? Does `jsonwebtoken`/`josekit` support RFC 9964?

## Crypto-use grep patterns
```
# TLS overrides
with_kx_groups|kx_groups|dangerous\(\)|ServerCertVerifier|danger_accept_invalid_certs|with_safe_default_protocol_versions|crypto::ring::default_provider
# Asymmetric keys
RsaPrivateKey|SigningKey|EcdsaKeyPair|Ed25519KeyPair|x25519_dalek|p256::|ml_kem::|ml_dsa::
# JWT / JOSE
Algorithm::(RS|ES|PS|EdDSA)|EncodingKey::from_(rsa|ec)|DecodingKey
# Encryption at rest
aes_gcm|chacha20poly1305|rsa::Oaep|hpke|x_wing
# Legacy / pre-standard
md5::|sha1::|Sha1|pqcrypto|oqs::|kyber|dilithium
```

## Known pitfalls
- The *ring* provider has no PQ key exchange. Any crate that installs `ring::default_provider()` or enables only `ring` silently drops PQ.
- `default-features = false` on rustls before 0.23.48 also dropped the `prefer-post-quantum` default feature.
- Two TLS stacks in one binary (rustls via one crate, OpenSSL via another) is common; each needs its own measurement.
- Custom `kx_groups` lists replace provider defaults.
- rustls 0.23.46 fixed GHSA-w44r-93j7-qv28, where a forged ServerHello could make later ClientHellos send only an X25519 share.

## Safe change patterns
- Use the aws-lc-rs provider (rustls default) and update rustls to a current 0.23.x. Remove explicit ring selection where a dependency allows it.
- If you set `kx_groups`, keep `X25519MLKEM768` first and a classical fallback.
- For app-level KEMs, prefer a reviewed hybrid (X-Wing, HPKE with ML-KEM) from aws-lc-rs or RustCrypto behind a versioned envelope. RustCrypto crates have no third-party audit listed on crates.io; note that in the report.

## Stable facts
- rustls 0.23.27 added `prefer-post-quantum` to default features ("Prefer post-quantum key exchange algorithms by default") — https://github.com/rustls/rustls/releases/tag/v%2F0.23.27 (verified 2026-12-11)
- rustls 0.23.48 (3 Dec 2026): the aws-lc-rs provider prefers `X25519MLKEM768` regardless of crate features; P-384 is now preferred over X25519/P-256 among classical groups; `crypto::ring::default_provider()` is deprecated because *ring* lacks PQ — https://github.com/rustls/rustls/releases (verified 2026-12-11)
- rustls 0.23.44 enables ML-DSA certificate support by default in the aws-lc-rs provider (private PKI only) — same URL (verified 2026-12-11)
- RustCrypto `ml-kem` latest stable is 0.3.7 (2026-12-09), MSRV 1.87, no audit listed on crates.io — https://crates.io/crates/ml-kem (verified 2026-12-11)
