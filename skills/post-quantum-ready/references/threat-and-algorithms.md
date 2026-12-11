# Threat model and algorithms

Slow-moving reference. Sizes and identifiers below were checked against the FIPS and RFC texts on 2026-12-11. Version support for specific products is not here; research it per project.

## Contents
- What a quantum computer threatens
- Harvest now, decrypt later vs. forgery
- Recommended choices (commercial and CNSA 2.0 profiles)
- Parameter sets and sizes
- TLS group identifiers
- SSH key exchange and key names
- JOSE/COSE, X.509, OpenPGP identifiers
- What NOT to change
- Obsolete pre-standard names

## What a quantum computer threatens

A cryptanalytically relevant quantum computer (CRQC) running **Shor's algorithm** would solve factoring and discrete logarithms efficiently. Larger classical keys don't help. **Grover's algorithm** only gives a square-root speedup on brute-force search, so symmetric keys and hashes keep a large margin.

| Primitive | Effect of a CRQC | What to do |
|---|---|---|
| RSA (any size), finite-field DH, DSA, MQV | Shor | Replace or hybridize |
| ECDH, ECDSA (P-256/384/521), EdDSA (Ed25519/Ed448), X25519/X448, ECIES | Shor | Replace or hybridize |
| AES-128 | Grover; still Category 1 in NIST's system; not deprecated for that reason | Keep; prefer AES-256 for new long-lived data and CNSA |
| AES-192/256, ChaCha20-Poly1305 | Ample margin | Keep |
| SHA-256/384/512, SHA-3, HMAC, HKDF | Ample margin | Keep |
| MD5, SHA-1, DES, 3DES, RC4 | Weak classically (not a quantum issue) | Remove from security uses |
| bcrypt, scrypt, argon2id, PBKDF2 | Not a quantum issue | Keep |

NIST IR 8547 (final) says symmetric primitives with at least 128 bits of classical security are believed to meet at least Category 1; its 112-bit symmetric standards are disallowed in 2030 (that is SP 800-131A housekeeping, not Shor). Source: https://nvlpubs.nist.gov/nistpubs/ir/2026/NIST.IR.8547.pdf (verified 2026-12-11).

Never describe classical crypto as "broken" in a report. RSA and ECC remain secure against classical attackers; the issue is a future CRQC and data recorded today.

## Harvest now, decrypt later vs. forgery

- **Confidentiality** (TLS/SSH key exchange, key transport, encryption to a public key, wrapped data keys) is exposed today: traffic and ciphertext can be recorded now and decrypted later. Fix first.
- **Authenticity** (signatures, certificates, tokens) can only be forged once a CRQC exists. Recorded signatures leak nothing. Long-lived trust anchors (roots, firmware keys, archived signatures, code signing) still need early planning because they are slow to replace.

## Recommended choices

The skill uses **commercial** unless the user asks for CNSA or the repo shows regulated/government signals (then ask first).

| Use | Commercial (default) | CNSA 2.0 profile |
|---|---|---|
| TLS 1.3 key exchange | `X25519MLKEM768` hybrid, keep `X25519` fallback | `SecP384r1MLKEM1024` or pure ML-KEM-1024 |
| SSH key exchange | `mlkem768x25519-sha256` | `mlkem1024nistp384-sha384` (RFC 10042); check product support |
| App-level KEM | ML-KEM-768 in a reviewed hybrid (X-Wing, HPKE with ML-KEM) | ML-KEM-1024 |
| Signatures | ML-DSA-65 (hedged/randomized signing, library default) | ML-DSA-87 |
| Long-lived roots, firmware | SLH-DSA (e.g. SHA2-128s) or ML-DSA-87 | LMS/XMSS (stateful; HSM-managed state only) |
| Symmetric | AES-256-GCM, ChaCha20-Poly1305 | AES-256 |
| Hash / MAC / KDF | SHA-256+ / HMAC-SHA-256 / HKDF-SHA-256 | SHA-384/512, HMAC-SHA-384, HKDF-SHA-384 |
| Passwords | argon2id (or existing bcrypt/scrypt) | unchanged |

Notes:
- `X25519MLKEM768` is the right commercial default but is **not** CNSA 2.0 compliant: CNSA 2.0 uses ML-KEM-1024 and, among curves, only P-384. See `standards-and-deadlines.md`.
- Don't adopt ML-KEM-512 for new work. FN-DSA (Falcon) and HQC are not yet final FIPS standards (IR 8547 says both are "under development"); don't adopt them yet.
- Hybrid signatures (composite ML-DSA, RFC 10073) are for X.509 settings that want a hedge; they aren't needed for most app tokens.

## Parameter sets and sizes (bytes)

**ML-KEM (FIPS 203, Table 3)** — https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.203.pdf (verified 2026-12-11)

| Set | Category | Encapsulation key | Decapsulation key | Ciphertext | Shared secret |
|---|---|---|---|---|---|
| ML-KEM-512 | 1 | 800 | 1632 | 768 | 32 |
| ML-KEM-768 | 3 | 1184 | 2400 | 1088 | 32 |
| ML-KEM-1024 | 5 | 1568 | 3168 | 1568 | 32 |

Many libraries also store the decapsulation key as the 64-byte seed `(d, z)`. Prefer the seed form when the library allows it.

**ML-DSA (FIPS 204, Table 2)** — https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.204.pdf (verified 2026-12-11)

| Set | Category | Public key | Private key (expanded) | Signature |
|---|---|---|---|---|
| ML-DSA-44 | 2 | 1312 | 2560 | 2420 |
| ML-DSA-65 | 3 | 1952 | 4032 | 3309 |
| ML-DSA-87 | 5 | 2592 | 4896 | 4627 |

Private keys can be stored as a 32-byte seed (RFC 9964 requires the seed form for JOSE/COSE `AKP` keys). ML-DSA takes an optional context string (≤ 255 bytes); fix one per purpose.

**SLH-DSA (FIPS 205, Table 2)** — https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.205.pdf (verified 2026-12-11). SHA2 and SHAKE variants have equal sizes.

| Set | Category | Public key | Signature |
|---|---|---|---|
| SLH-DSA-*-128s | 1 | 32 | 7 856 |
| SLH-DSA-*-128f | 1 | 32 | 17 088 |
| SLH-DSA-*-192s | 3 | 48 | 16 224 |
| SLH-DSA-*-192f | 3 | 48 | 35 664 |
| SLH-DSA-*-256s | 5 | 64 | 29 792 |
| SLH-DSA-*-256f | 5 | 64 | 49 856 |

For comparison: Ed25519 signature 64 B, public key 32 B; RSA-2048 signature 256 B. Expect headers, cookies, JWTs, certificates and DB columns to grow 10–100×.

## TLS group identifiers

RFC 10024 (Aug 2026, Proposed Standard) — https://www.rfc-editor.org/rfc/rfc10024 (verified 2026-12-11)

| Group | Codepoint | IANA Recommended | Client share | Server share | Order inside the share |
|---|---|---|---|---|---|
| `X25519MLKEM768` | 0x11EC (4588) | Y | 1216 | 1120 | ML-KEM first, then X25519 |
| `SecP256r1MLKEM768` | 0x11EB (4587) | N | 1249 | 1153 | P-256 first, then ML-KEM |
| `SecP384r1MLKEM1024` | 0x11ED (4589) | N | 1665 | 1665 | P-384 first, then ML-KEM |

A ClientHello with an `X25519MLKEM768` share usually exceeds one packet; middleboxes or servers that mishandle large or split ClientHellos may stall (Go's notes point to https://tldr.fail/). Test handshakes after changes.

Product spellings vary (`X25519MLKEM768`, `x25519mlkem768`, `X25519_MLKEM768`). Match by codepoint when in doubt.

## SSH key exchange and key names

| Name | What | Spec / status |
|---|---|---|
| `mlkem768x25519-sha256` | ML-KEM-768 + X25519 | RFC 10042 (Aug 2026, Informational); OpenSSH default since 10.0 |
| `mlkem768nistp256-sha256` | ML-KEM-768 + P-256 | RFC 10042; offered by OpenSSH 10.5p1 (measured locally with `ssh -Q kex`, 2026-12-11) |
| `mlkem1024nistp384-sha384` | ML-KEM-1024 + P-384 | RFC 10042; check product support before relying on it |
| `sntrup761x25519-sha512` (`@openssh.com`) | Streamlined NTRU Prime + X25519 | Pre-ML-KEM OpenSSH hybrid; still offered in 10.5p1 (measured). Post-quantum, but not a NIST algorithm: acceptable to keep enabled, prefer ML-KEM for new config and for FIPS/CNSA |
| `ssh-mldsa44-ed25519` | Hybrid ML-DSA-44 + Ed25519 signature/key type | OpenSSH 10.4 experimental; enabled in 10.6; allowed as CA signature in 10.6p2 |

Sources: https://www.rfc-editor.org/info/rfc10042, https://www.openssh.org/releasenotes.html (verified 2026-12-11). OpenSSH 10.1 warns client-side on non-PQ key agreement (`WarnWeakCrypto`); 10.6 adds the option to `sshd_config`.

## JOSE/COSE, X.509, OpenPGP identifiers

- JOSE/COSE (RFC 9964, May 2026): `alg` `ML-DSA-44`/`ML-DSA-65`/`ML-DSA-87` (COSE -48/-49/-50), key type `AKP` (COSE 7), `priv` is the 32-byte seed — https://www.rfc-editor.org/info/rfc9964 (verified 2026-12-11)
- X.509: ML-DSA (RFC 9881), SLH-DSA (RFC 9909), ML-KEM (RFC 9935), composite ML-DSA (RFC 10073). Draft-era composite implementations do not interoperate with the RFC.
- OpenPGP: RFC 9980 (ML-KEM and ML-DSA hybrids with ECC, SLH-DSA standalone).

## What NOT to change

Looks like crypto to migrate, but changing it adds risk without quantum benefit:

- Password hashing: argon2id, scrypt, bcrypt, PBKDF2.
- HMAC-SHA-256 and HS256 JWTs with a ≥ 256-bit key; Rails/Django/Laravel signed cookies and message verifiers (HMAC).
- Symmetric encryption at rest with AES-GCM/ChaCha20 (but check how the *data key* is wrapped).
- SHA-256 inside fixed protocols: git object IDs, AWS SigV4, OAuth PKCE `S256`, webhook HMACs (Stripe, GitHub, Slack), SRI, container digests, lockfile integrity, TOTP (HMAC-SHA-1 in RFC 6238 is also fine).
- Non-security hashes: cache keys, ETags, dedup, sharding, corruption checksums. Changing them can invalidate caches or URLs.
- Third-party protocols you don't control (a provider's RSA-signed callbacks, a partner's SFTP host key). Document; don't change unilaterally.
- Public WebPKI server certificates: browsers don't accept PQ certificates from public CAs yet. Keep RSA/ECDSA; mark `TODO(pqc)`.
- Test vectors and fixtures that deliberately use classical algorithms.

## Obsolete pre-standard names

Replace on sight; they are not interoperable with the final standards:

- `X25519Kyber768Draft00` (0x6399) and `SecP256r1Kyber768Draft00` (0x639A): marked deprecated by RFC 10024. Go 1.24 removed `X25519Kyber768Draft00`.
- `Kyber512/768/1024`, `kyber*` → ML-KEM-512/768/1024.
- `Dilithium2/3/5` → ML-DSA-44/65/87.
- `SPHINCS+`/`sphincs*` → SLH-DSA.
- `Falcon` → FN-DSA once FIPS 206 is final; don't adopt before then.
- `ssh-mldsa44-ed25519@openssh.com` (10.4 experimental) → `ssh-mldsa44-ed25519`; keys from the experimental version must be regenerated.

Data signed or encrypted with draft algorithms needs a dual-read period and re-signing/re-encryption.
