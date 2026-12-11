# Inventory: classify findings and check what detection can't see

## Contents
- Sources of findings
- Classifying a finding
- Priority
- Manual checklist
- Findings table

## Sources of findings

1. `detect_stack.py` output: components, pinned TLS/SSH settings, key-material paths.
2. Your measurements (linked OpenSSL, image contents, handshakes).
3. The grep patterns in the stack and infra recipes, run with `rg` against the repo.
4. The manual checklist below, for crypto that text search can't see.

Every candidate gets opened and confirmed before it becomes a finding. Settings flagged `test-code` usually belong in tests and are not production findings; mention them only if tests are meant to mirror production config.

## Classifying a finding

| Field | Values |
|---|---|
| Category | key exchange · key wrapping / data at rest · signature (short-lived) · signature (long-lived) · protocol config · broken today · dependency only · fine as is |
| Protects | what data or trust, in plain words |
| Secrecy lifetime | how long disclosure would still hurt: session, months, years, decades |
| Exposure | public internet · networks you don't control · internal network · local only |
| Controls both ends | us · us + shipped clients (apps, SDKs, CLIs) · third party |
| PQ support | available now (with evidence) · after upgrade to X · not available · unverified |
| Decision | already PQ · migrate now · hybrid · make agile + `TODO(pqc)` · fine as is (reason) · outside the repo |

### "Fine as is" — say so, don't invent work

- Password hashing: bcrypt, scrypt, argon2id, PBKDF2 with a sane work factor.
- HMAC-SHA-256 (webhook signatures, signed cookies, Rails `MessageVerifier`), HS256/HS384/HS512 JWTs with a long random secret.
- AES-128/256-GCM, ChaCha20-Poly1305 for data; symmetric KMS keys.
- SHA-256 inside fixed protocols (git, AWS SigV4, TLS cipher suites) and non-security hashes (cache keys, ETags).
- TOTP (rotp, pyotp): HMAC-based.
- Public WebPKI server certificates on RSA/ECDSA: no public PQ alternative exists yet; note it, don't change it.

### "Already post-quantum" — prove it

A component counts as already PQ only with evidence: a handshake that negotiated `X25519MLKEM768`, or a measured version plus a primary source saying that version negotiates it by default and no override in the repo turns it off.

## Priority

Rank by **secrecy lifetime × exposure**, confidentiality before authenticity:

1. Key exchange protecting long-lived secrets over networks you don't control (harvest now, decrypt later).
2. Data at rest whose keys are wrapped or agreed with RSA/ECDH (envelope encryption, ECIES, sealed boxes, PGP, JWE).
3. Broken today, quantum aside: MD5/SHA-1 for security, DES/3DES/RC4, ECB, SSLv3/TLS 1.0/1.1. Fix while you're here.
4. Long-lived signatures: roots and CAs, firmware and update keys, signed documents and audit logs that must verify for years.
5. Short-lived signatures and tokens: TLS server auth, JWT access tokens, session signing. Forgery needs a quantum computer at the moment of use, so these come last.

Within one category, rank 256-bit curves (X25519, P-256, Ed25519) and RSA-2048 above P-384/P-521 and RSA-3072+ (see `standards-and-deadlines.md`).

## Manual checklist

**Transport**
- [ ] Every TLS endpoint and client: runtime, reverse proxy, ingress, load balancer, CDN, service mesh, DB/cache/queue clients, SMTP, LDAP, gRPC, outbound webhooks and APIs.
- [ ] Code or config that sets groups, curves, ciphers or protocol versions (they override PQ defaults).
- [ ] The crypto library each base image actually ships (measure).
- [ ] Internal hops: edge → app, app → database, app → cache, app → object storage. "Internal" traffic still crosses networks you may not control (cloud provider, colocation, cross-region).
- [ ] SSH: deploy tooling (Capistrano, Ansible), bastions, SFTP integrations, CI runners, git over SSH.
- [ ] VPN / IPsec / WireGuard: document what they use.

**Data**
- [ ] Encrypted columns and files, backups, exports; how their keys are protected.
- [ ] End-to-end or client-side encryption: highest priority if present.
- [ ] Tokens that carry secrets (JWE with `RSA-OAEP*` or `ECDH-ES*`).

**Signatures and identity**
- [ ] JWT/JWS issuance and verification, JWKS endpoints, `alg` values in config, external IdPs.
- [ ] Signed URLs (CloudFront RSA key pairs, GCS V4 RSA; S3 presigned URLs are HMAC and fine).
- [ ] Internal CA, mTLS, cert-manager issuers, SPIFFE.
- [ ] Code, package, container, release and firmware signing; license keys.
- [ ] WebAuthn/passkeys and SAML: the authenticator or IdP decides; document.

**Other**
- [ ] Non-cryptographic randomness used for tokens, IDs or nonces.
- [ ] Algorithm names in env defaults, Helm values, Terraform (`ssl_policy`, `key_spec`), and customer-facing docs or contracts that promise specific algorithms.
- [ ] Clients you ship (mobile, desktop, IoT) that pin TLS configs or certificates and update slowly.
- [ ] Private-key files committed to the repo (from `key_material`): report the path and whether git tracks it (`git ls-files <path>`), never the contents.

## Findings table

| # | Location | What | Category | Lifetime | Exposure | Evidence | Decision | Status |
|---|---|---|---|---|---|---|---|---|
| 1 | `deploy/nginx.conf:18` | `ssl_ecdh_curve X25519:prime256v1;` overrides the PQ default | protocol config | session | internet | ledger #3 (nginx links OpenSSL 3.5.4, measured) | migrate now: add `X25519MLKEM768` first | planned |
| 2 | `app/models/oauth_signing_key.rb:20` | RS256 access tokens, 1 h, `kid` + alg allow-list present | signature (short) | hours | internet | ledger #7 (`jwt` 2.10.3 has no ML-DSA, primary) | agile already; `TODO(pqc)` | blocked |
