# Data at rest

## Contents
- What is actually vulnerable
- Target design
- Key management services: research prompts
- Re-encryption job spec
- Backups, exports, logs

## What is actually vulnerable

AES is not the problem. The question is how the **AES key** is protected.

| Key protection | Quantum status |
|---|---|
| Symmetric KMS / HSM key, AES key wrap | Fine. Keep it. |
| Derived from a password with argon2id/scrypt/PBKDF2 | Fine (password strength is the limit) |
| Rails `ActiveRecord::Encryption`, `MessageEncryptor`, Django/Laravel encrypters with a symmetric master key | Fine. Check the key isn't committed. |
| Wrapped with RSA-OAEP / RSA-PKCS1, in code or via an asymmetric KMS `Encrypt` | **Vulnerable** (harvest now, decrypt later) |
| Agreed via ECDH / X25519 / ECIES / libsodium `crypto_box` / sealed boxes / PGP / JWE `ECDH-ES` | **Vulnerable** |
| AES-128 data key | Fine today; AES-256 for new writes and long-lived data |

If the app already uses symmetric envelope encryption, data at rest may need **no change**. Say so instead of inventing work.

## Target design

```
DEK  = random_bytes(32)                       # AES-256, per record / file / tenant
blob = v2 | aes256gcm | key_id | nonce | AES-256-GCM(DEK, plaintext, aad = header || table || row_id || field)
wrapped_DEK = symmetric KMS Encrypt(DEK)      # preferred
           or hybrid KEM seal(DEK, recipient)  # when a party outside the KMS must decrypt
```

- Bind the record identity into the AAD so a ciphertext can't be moved to another row.
- Store algorithm, key ID and version with each record.
- Readers accept old and new formats; writers use the new one.

## Key management services: research prompts

Provider support moves fast; research the account's actual provider and region (`research.md`). Questions per provider:

- Does it offer ML-KEM or hybrid key types for encryption, and ML-DSA / SLH-DSA for signing? GA or preview? Which regions?
- Do its API endpoints negotiate hybrid PQ TLS, and does the **SDK version in the lockfile** offer it (some SDKs only with a specific HTTP client or CRT build)?
- Are any keys in IaC asymmetric `RSA_*` / `ECC_*` used for **encryption**? Those are findings. Symmetric keys are fine.

Changing IaC is allowed only when the user asked for infrastructure changes. Otherwise document the change. Proposing a new key is fine; **never schedule deletion of an existing key**.

## Re-encryption job spec

Write and test the job; never run it against real data. It must be:

- **Idempotent and resumable:** select records whose algorithm/version is old, process in batches, checkpoint per batch.
- **Safe under concurrency:** decrypt old → encrypt new → verify read → write, in a transaction or with optimistic locking.
- **Dry-run capable:** count and sample without writing.
- **Rate limited and observable:** progress, error counts, no plaintext in logs.
- **Separate from key retirement:** old keys are disabled (not deleted) only after the job reports zero old records and backups using them have aged out.

Document in the report how to dry-run, run and monitor it.

## Backups, exports, logs

- Backups encrypted to RSA or PGP public keys are prime harvest-now targets. List them with the steps to move backup encryption to symmetric keys or a PQ-capable tool.
- Partner exports: who encrypts, with what? Usually outside the repo; document.
- Sensitive data in logs matters more than the algorithm protecting those logs.
