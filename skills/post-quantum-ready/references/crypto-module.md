# Crypto agility: one module, self-describing outputs

Only needed when the app does its own cryptography (encrypts fields or files, signs things, wraps keys). An app whose only crypto is TLS gets its agility from config; skip this file.

## Contents
- Why
- Module shape
- Self-describing outputs
- Config: one writer, many readers
- Moving callers without changing behaviour
- Hybrid KEM when the library has none
- Anti-patterns

## Why

The PQ migration will not be the last algorithm change: parameter sets get raised, draft formats become RFCs and change on the way. When call sites pick their own algorithms, every change is a code hunt. When every stored artifact says which algorithm produced it, the writer changes by config and old data stays readable.

## Module shape

One module (`app/lib/crypto/`, `src/crypto/`, `internal/crypto`) that:

- is the **only** place importing primitives. A test or lint rule that fails on direct imports elsewhere is a cheap guard.
- exposes **intent**, never algorithm names: `seal`/`open` (encrypt to a recipient), `encrypt`/`decrypt` (symmetric under a managed key), `wrap_key`/`unwrap_key`, `sign`/`verify` (with a purpose string), plus `mac`, `random_bytes`, `hash_password`.
- takes keys by **key ID** from a keyring, not raw bytes passed around the app.
- delegates every primitive to a vetted library. The module is policy and glue, never an implementation.

Rails note: `ActiveRecord::Encryption`, `MessageEncryptor` and `MessageVerifier` are already symmetric and carry their own metadata; don't wrap them just for agility.

## Self-describing outputs

Every ciphertext, wrapped key, signature and stored public key carries:

1. a **format version** (the envelope layout can change),
2. an **algorithm ID** from a registry you own (`aes256gcm`, `mlkem768x25519+aes256gcm`, `mldsa65`, `rsaoaep256` for legacy),
3. a **key ID** (so rotation works).

Text layout that fits DB columns, headers and JSON:

```
v2.mlkem768x25519+aes256gcm.k2026-12.<b64url(kem_ct)>.<b64url(nonce)>.<b64url(ct||tag)>
```

Rules:
- Pass version, algorithm ID and key ID as AEAD associated data, so they can't be swapped.
- Never infer the algorithm from length, field name or context. Unknown ID → fail closed with a clear error.
- Legacy data without a header gets its implicit ID from **one** explicit rule ("column `secret_v1` is always `rsaoaep256`").
- Signatures cover `purpose || version || alg_id || key_id || message` (or use ML-DSA's context string), so a signature can't be replayed under another algorithm or purpose.

## Config: one writer, many readers

```yaml
crypto:
  write: { seal: mlkem768x25519+aes256gcm, sign: mldsa65, encrypt: aes256gcm }
  read_allow:
    seal: [mlkem768x25519+aes256gcm, rsaoaep256+aes256gcm]
    sign: [mldsa65, ed25519]
```

- Deploy readers that accept the new ID **before** any writer produces it, so a rolling deploy never writes data an old instance can't read.
- Removing a legacy ID from `read_allow` is a separate, later change, after data is migrated or expired.
- Config chooses among implemented IDs; it can't name arbitrary algorithms.

## Moving callers without changing behaviour

1. Characterization tests first: round trips, plus a fixture produced by today's code with a throwaway test key.
2. Move call sites behind the module **with today's algorithms**. Tests pass unchanged. Keep caller-facing signatures stable where you can (keys come from config or a keyring the module loads); if a signature must change, say which callers outside the repo break.
3. Teach readers the new ID. Tests prove old fixtures and new outputs both work.
4. Switch the writer by config. Tests prove new writes carry the new ID.
5. Re-encrypting or re-signing old data is a separate job (`data-at-rest.md`).

## Hybrid KEM when the library has none

Prefer, in order: a library hybrid (HPKE with an ML-KEM hybrid suite, X-Wing, a platform `MLKEM768-X25519` API) → pure ML-KEM-768 from a vetted library where policy allows → the combiner below. Research which of these the installed library offers before choosing.

If you must combine ML-KEM-768 and X25519 yourself, use only library primitives, mark the code `SECURITY-REVIEW(pqc): hybrid KEM combiner`, and list it in the report for human crypto review:

```
(ss_pq, ct_pq)   = MLKEM768.Encapsulate(pk_pq)
(eph_sk, eph_pk) = X25519.GenerateKey()
ss_ec            = X25519(eph_sk, pk_ec)          # reject an all-zero result
ss = HKDF-SHA-384(ikm = ss_pq || ss_ec, salt = "",
                  info = "<app>/hybrid-kem/mlkem768x25519/v1" || ct_pq || eph_pk || pk_pq || pk_ec,
                  len = 32)
send ct_pq || eph_pk
```

Bind both ciphertexts and both public keys into the KDF (the X-Wing shape). Use `ss` only as an AEAD key or as HKDF input for further keys. Test: round trip, tampered `ct_pq` fails, tampered `eph_pk` fails, wrong recipient fails.

## Anti-patterns

- Implementing a primitive, padding, KDF or constant-time compare yourself.
- Choosing the algorithm by output size.
- One global "crypto mode" flag that switches reading and writing together.
- Reusing a key across algorithms or purposes.
- Catching a decryption or verification error and carrying on.
