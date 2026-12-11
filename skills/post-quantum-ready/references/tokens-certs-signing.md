# Tokens, certificates and signing

## Contents
- Principles
- JWT / JOSE / OIDC
- X.509, internal PKI, mTLS, WebPKI
- Code, release and firmware signing
- SSH keys
- PGP, S/MIME, SAML, WebAuthn
- Rotation steps template

## Principles

- **Signatures aren't broken retroactively.** Forgery needs a quantum computer when the signature is checked. Prioritise what must verify for years (roots, firmware, archives, audit logs) and what updates slowly (devices, mobile apps).
- **Verify both, sign new.** Verifiers learn the new algorithm first; signers switch after; the old algorithm leaves verifiers last.
- **One key, one algorithm, one purpose.** Rotation means a new key ID with the new algorithm, published alongside the old.
- **Never touch real signing keys.** Generate keys only in test fixtures. For production, write the steps.

## JWT / JOSE / OIDC

| `alg` | Status | Action |
|---|---|---|
| `HS256` / `HS384` / `HS512` | Fine with a long random secret | Keep. Check the secret's source and length without printing it. |
| `RS*`, `PS*`, `ES*`, `EdDSA` | Quantum-vulnerable signatures | Make agile now; ML-DSA when the library **and every verifier** support it |
| `none` | Broken today | Remove |
| JWE `RSA-OAEP*`, `RSA1_5`, `ECDH-ES*` | Confidentiality exposed to harvest now, decrypt later | High priority if payloads are sensitive |

ML-DSA for JOSE/COSE is standardised (`ML-DSA-44/65/87`, key type `AKP`; see `standards-and-deadlines.md`). Library support is the gate: research the installed JOSE/JWT library version.

For tokens **your service issues and verifies**:

1. Every token has a `kid`; verifiers pick key and algorithm from a trusted key set by `kid`, with an explicit **algorithm allow-list per key** (never trust the token's `alg` header alone).
2. Keys are published via JWKS or config that can hold several algorithms at once.
3. Library supports ML-DSA: add the new key to verifiers → deploy → switch the signer → keep the old key until every old token has expired → remove it.
4. Library doesn't: `TODO(pqc)` at signer and verifier, and a report line naming the library and what to watch. Never write your own JWS code.
5. **Size:** an ML-DSA-65 signature is 3,309 bytes (about 4.4 KB as base64url). Check cookie limits (~4 KB), proxy header buffers, and logs that capture headers. Opaque session IDs with server-side lookup are small and already fine.

Tokens from **external IdPs** (Auth0, Okta, Entra ID, Cognito, Google, Keycloak): the provider decides. Make sure the verifier reads `kid`/JWKS dynamically, and list it under "Outside the repo".

## X.509, internal PKI, mTLS, WebPKI

- **Public WebPKI certificates:** stay RSA/ECDSA. Browsers don't accept PQ server certificates for the public web yet, and the WebPKI direction (Merkle Tree Certificates and similar) is still settling; research the current state before saying more. Hybrid key exchange already protects confidentiality. Note it; don't change it.
- **Internal CA / mTLS / mesh** (cert-manager, Vault PKI, step-ca, SPIRE, Istio, Linkerd): if both ends are yours and every component verifies ML-DSA chains (research each one's version), plan a parallel hierarchy: new root and intermediates, trust bundles with both roots, re-issue leaves, then retire the old root. Roots are long-lived, so they come first among signatures.
- PQ certificate chains are several KB larger; check embedded clients and proxies that buffer handshakes.
- Never commit CA private keys. Never replace trust stores in the repo unless asked.

## Code, release and firmware signing

- **Firmware, boot and long-lived update keys:** the highest signature priority. Options: SLH-DSA, or LMS/XMSS only with an HSM that manages the state (reusing state is a total break; never keep it in files that backups can restore). Shipping a PQ public key in devices now, while still signing classically, keeps the switch possible.
- **Packages, containers, release artifacts** (GPG, minisign, cosign/Sigstore, Authenticode, Apple/Android signing): the platform decides. Document; don't change signing infrastructure unasked.
- **Signatures you control** (license keys, outgoing webhook signatures that use asymmetric keys, signed documents, audit-log chains): move to ML-DSA-65 through the crypto module with dual verification.

## SSH keys

- Key exchange is the urgent part; see `infra/ssh.md`.
- PQ host and user key types exist in recent OpenSSH (research the exact version and name); other implementations (GitHub, GitLab, Go `x/crypto/ssh`, Paramiko, `net-ssh`, network gear) may not accept them yet. New key types are **added alongside** existing keys, never replacing them. Write the steps; don't generate or rotate anyone's keys.
- `ssh-rsa` (SHA-1) and `ssh-dss` are broken today.

## PGP, S/MIME, SAML, WebAuthn

- **PGP / S/MIME encryption** of stored or archived data is exposed to harvest now, decrypt later. PQC OpenPGP exists as a standard; research whether the implementation in use (GnuPG, Sequoia, OpenPGP.js, GopenPGP) supports it.
- **SAML:** XML-DSig, usually RSA, chosen by the IdP. Document.
- **WebAuthn/passkeys:** the authenticator decides (ES256/EdDSA/RS256). Make sure the library accepts a configurable algorithm list; document.

## Rotation steps template

For each real key the migration touches, write this in `QUANTUM_SAFE.md`. Don't perform it.

```
### Rotate <key name> (<purpose>) from <old alg> to <new alg>
Owner: <team>   Lives in: <KMS ARN / Vault path / secret name, never the value>
1. Generate the new key in <KMS/HSM/tool> with spec <...>; record its key ID.
2. Publish the new public key to verifiers (<JWKS / trust bundle / config>) next to the old one. Deploy.
3. Confirm every verifier accepts it (<test or metric>).
4. Switch the signer/encryptor to the new key ID via <config key>. Deploy.
5. Wait for <max lifetime of artifacts made with the old key> (+ backup retention for encryption keys).
6. Remove the old public key from verifiers; disable (don't delete) the old private key.
7. After <retention>, delete per policy.
Rollback: point <config key> back to the old key ID (it stays enabled until step 6).
```
