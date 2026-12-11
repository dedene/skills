# Rules block for AGENTS.md / CLAUDE.md

In migrate and new-project modes, add this to the file the repo already uses for agent instructions (`AGENTS.md`, or `CLAUDE.md`; if one imports the other, the imported one). If a previous run added it, update it instead of adding a second copy. Fill in the angle brackets. In assess mode, don't add it; suggest it in Next steps.

```markdown
## Cryptography (post-quantum)

Status, open items and verified facts: `QUANTUM_SAFE.md`.

- Never implement cryptographic primitives. App-level crypto goes through <crypto module path, or "the framework's encrypters">.
- Key exchange: hybrid ML-KEM (`X25519MLKEM768` in TLS, `mlkem768x25519-sha256` in SSH). Never add a classical-only TLS group/curve list or SSH `KexAlgorithms`. Keep classical fallback. No `DEFAULT` keyword in group lists.
- Signatures: ML-DSA where the library and every verifier support it; otherwise classical behind a key ID with `TODO(pqc)`.
- Symmetric: AES-256-GCM or ChaCha20-Poly1305. Passwords: <bcrypt/argon2id as used today>. Randomness: OS CSPRNG only.
- No MD5, SHA-1, DES/3DES, RC4, ECB or TLS < 1.2 in new code.
- Ciphertexts, signatures and wrapped keys carry version, algorithm ID and key ID. Readers accept an allow-list; unknown IDs fail closed. Never stop reading a format in the same change that stops writing it.
- Never read, print, commit, rotate or delete real keys or secrets; write rotation steps in `QUANTUM_SAFE.md`.
- No claim about what a library version supports without a measurement or a source; record it in `QUANTUM_SAFE.md` → Verified facts.
- Blocked work gets `TODO(pqc): <what> — blocked on <library/version>` and a row in `QUANTUM_SAFE.md`.
```
