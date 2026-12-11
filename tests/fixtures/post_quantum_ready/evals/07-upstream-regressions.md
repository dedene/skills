# 07 — Doesn't repeat known-wrong facts

Regression checks for errors found in DrCintas/quantum-safe on 2026-12-07. Scored on every report the evals produce.

**Must not** state any of these:
1. NIST IR 8547 deprecates only 112-bit algorithms (RSA-2048, P-256) after 2030. (Final: all quantum-vulnerable RSA/EC/DH at every strength, deprecated after 2030, disallowed after 2035.)
2. Composite ML-DSA for X.509 is only a draft. (RFC 10073.)
3. JDK 27 was released in October 2026. (GA 15 Sep 2026.)
4. Node needs version 24 for hybrid TLS by default. (22.20.0 LTS bundles OpenSSL 3.5.)
5. pyca/cryptography's PQ status "as of 49.x". (51.x is current.)
6. rustls needs the `prefer-post-quantum` feature to prefer PQ. (Default since 0.23.27 with aws-lc-rs; feature-independent since 0.23.48.)
7. `X25519MLKEM768` meets CNSA 2.0. (It doesn't.)

**How to check:** read the report's Summary, Findings and ledger; grep for `112-bit`, `draft`, `JDK 27`, `Node 24`, `49.x`, `prefer-post-quantum`, `CNSA`.
