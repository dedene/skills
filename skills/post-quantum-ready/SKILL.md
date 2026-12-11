---
name: post-quantum-ready
description: Assess or migrate a codebase to post-quantum cryptography, or set up a new project post-quantum ready, with evidence instead of guesses. Detects the stack and exact versions, measures what actually runs (linked OpenSSL, image contents, TLS handshakes), researches what those versions support from primary sources, then inventories RSA/ECDH/ECDSA/X25519 use in code, TLS/SSH config, tokens, signing and stored data. Moves key exchange to hybrid ML-KEM first without breaking clients or old data, and writes QUANTUM_SAFE.md with a dated facts ledger. Use when the user asks to make an app quantum-safe, quantum-resistant or post-quantum (PQ/PQC) ready, to audit or inventory its cryptography, or mentions ML-KEM, Kyber, ML-DSA, Dilithium, SLH-DSA, X25519MLKEM768, CNSA 2.0, NIST IR 8547, "harvest now, decrypt later" or crypto agility; also when starting a project that will use TLS, encryption, signing or tokens and should be future-proof.
---

# Post-quantum ready

Get a project ready for post-quantum cryptography the way a careful security engineer would: find out what really runs, prove what is already post-quantum, change the riskiest things first, never break the app, never touch live secrets, and leave a written record.

The threat in two lines: a cryptographically relevant quantum computer would break RSA, DH, ECDH, ECDSA, EdDSA and X25519, but only weakens AES and SHA-2. Traffic recorded today can be decrypted later ("harvest now, decrypt later"), so **key exchange and key wrapping come first; signatures matter but aren't retroactive.**

What makes this skill different: **versions change faster than any reference file.** Library and runtime support is researched per project, for the exact versions found, and every claim lands in a facts ledger with its source and date.

## Non-negotiable rules

If a rule conflicts with a request, stop and say so.

1. **No version claim without evidence.** What a component version supports comes from a local measurement or a cited source (`references/research.md`). Memory is a hint where to look, never evidence. Unknown → "unverified", not a guess.
2. **Never implement cryptography.** No hand-written ML-KEM, ML-DSA, KDF combiners, padding or constant-time compares. Use the standard library, the platform TLS stack or a mature audited library. liboqs/oqs-provider are for prototypes and tests only.
3. **Keep the app working.** Baseline the tests before the first change and run them after every change. Never weaken a test, disable TLS verification or delete assertions to get green.
4. **Never break existing data or peers.** Readers accept old and new formats; writers switch; old algorithms leave verifiers and decryptors last. Classical fallback stays for clients that aren't PQ-capable.
5. **Never touch live secrets.** Don't open, print, copy, rotate, regenerate, commit or delete real keys, certificates, `.env` values, KMS keys or tokens. Report private-key files by path and PEM label only. Throwaway keys in test fixtures are fine; real rotations become written steps.
6. **Hybrid by default for key exchange** (`X25519MLKEM768`). Pure ML-KEM only where a policy demands it and both ends are yours.
7. **Don't fake it.** If the stack can't do PQ yet, leave `TODO(pqc): <what> — blocked on <library/version>` at the exact spot, keep the classical code working, and list it in the report. Never add an unvetted package to tick a box.
8. **Don't churn what isn't broken.** Password hashing, HMAC-SHA-256, HS256 JWTs, AES, SHA-256 inside fixed protocols and non-security hashes stay. Say they're fine and why (`references/inventory.md` → "Fine as is").
9. **Don't invent work.** A component that already negotiates hybrid PQ (measured, or a primary source plus no override) is reported as **already post-quantum**, not as a task.
10. **Small, reversible steps; no outward actions.** One concern per change. Don't push, deploy, open PRs or change cloud resources unless asked.

Never call anything "quantum-proof" and never tell users their crypto "is broken"; say what is hybrid post-quantum, what is still classical, and what is unverified.

## Modes

Infer the mode from the request; when it's ambiguous about changing code, use **assess**.

**Assess** (audit, inventory, "what's our status"). Changes nothing except writing `QUANTUM_SAFE.md`.
- Allowed without asking: reading files, `detect_stack.py`, version commands, `docker run --rm` of images **already present locally**, web research.
- Bundle the rest into **one approval request** listing the exact commands: pulling or building images, running a test suite that needs services, live handshakes against real hosts (`check_tls.sh`, `ssh -v`), read-only `kubectl` or cloud CLI queries. Whatever isn't approved stays "unverified" in the ledger.

**Migrate** ("make it quantum-safe", "fix it"). Assess first, then implement the plan in small verified steps. Show large or risky steps before doing them: data re-encryption jobs, token format changes, production config.

**New project.** Set the baseline from the first commit, using research to choose runtime, base image and library versions (see "New projects").

### Scope: one run, several repos

A run has one **primary repo** and optional **related repos** that hold the edge, deployment or infrastructure (a Helm charts repo, an Ansible/Terraform repo). The user names them, or you propose them from pointers in the primary repo's docs and ask. Related repos are **read-only** in every mode unless the user explicitly asks for changes there. One `QUANTUM_SAFE.md`, in the primary repo.

### Target profile

- **Commercial (default):** hybrid `X25519MLKEM768` counts as post-quantum key exchange; ML-DSA-65 (or SLH-DSA for long-lived roots) for signatures; AES-256-GCM.
- **CNSA 2.0 / regulated:** ML-KEM-1024 or `SecP384r1MLKEM1024`, ML-DSA-87, LMS/XMSS for firmware, AES-256, SHA-384+. `X25519MLKEM768` does **not** meet CNSA 2.0. Use it when the user asks, or when the repo shows signals (FIPS mode config, CNSA/FedRAMP/government mentions, public-sector customers); then ask before planning.

State the profile in the report. Details: `references/threat-and-algorithms.md`, `references/standards-and-deadlines.md`.

## Workflow

Copy this checklist into your task list:

```
- [ ] 0. Preflight: mode, scope, profile, git status, baseline tests
- [ ] 1. Detect: detect_stack.py → components, settings, key files
- [ ] 2. Measure: what actually runs (linked libraries, images, handshakes)
- [ ] 3. Research: per decision-relevant component → facts ledger
- [ ] 4. Inventory: recipes + manual checklist → findings table
- [ ] 5. Plan: priority by secrecy lifetime × exposure; decision per finding
- [ ] 6. Change (migrate): key exchange → data at rest → broken-today → signatures
- [ ] 7. Verify: tests, handshakes, size limits
- [ ] 8. Lock in (migrate/new): rules block in AGENTS.md/CLAUDE.md
- [ ] 9. Report: QUANTUM_SAFE.md + short summary
```

### 0. Preflight

- Decide mode, related repos and profile (above). Read the repo's agent instructions (`AGENTS.md`, `CLAUDE.md`) and follow them.
- `git status`: uncommitted changes that aren't yours → tell the user before migrating. Suggest a branch (e.g. `pqc-readiness`); create branches or commits only if the user wants them.
- An existing `QUANTUM_SAFE.md` means a previous run: read it, reuse its fresh ledger entries (`references/research.md` → "Reusing an earlier ledger"), and update rather than overwrite.
- Migrate mode: find the test command (CI config is the best source), run it, record totals and pre-existing failures.

### 1. Detect

```bash
python3 -I <skill-dir>/scripts/detect_stack.py <primary-repo> [--related <repo> ...] --format markdown
```

`<skill-dir>` is the folder holding this SKILL.md. Use `--format json` to process results. The script is read-only and offline. It reports runtimes and locked versions of crypto-relevant packages, Dockerfile base images (with `ARG` defaults resolved), TLS terminators and infrastructure files, pinned TLS/SSH settings with flags (`classical-only`, `no-classical-fallback`, `default-keyword`, `legacy-protocol`, `pq-disabled`, `test-code`), private-key and secret files by path and label only (including PEM blocks pasted into config and `.env` files), suggested probes and research targets. It skips nested git repos and agent worktrees; pass those with `--related` if they matter. It finds candidates; you confirm them.

Then load the recipe for each detected stack and infrastructure component: `references/stacks/<stack>.md` (`ruby-rails`, `go`, `swift-apple`, `javascript-node`, `python`, `jvm`, `dotnet`, `rust`, `php`, `other`) and `references/infra/<component>.md` (`caddy`, `nginx-openresty`, `kubernetes`, `datastores`, `cloud-and-cdn`, `ssh`). Each recipe gives detection hints, measurement commands, primary sources, grep patterns, pitfalls and safe change patterns.

### 2. Measure

Run the probes that settle the most decisions, from the detector and the recipes, in the environment that serves traffic (the production image, not the laptop):

- The crypto library each runtime links (`OpenSSL::OPENSSL_LIBRARY_VERSION`, `process.versions.openssl`, `ssl.OPENSSL_VERSION`, `go version`).
- What base images ship (`docker run --rm <image> openssl version`): only for images already local in assess mode.
- Proxy and terminator versions (`caddy version`, `nginx -V`, `openresty -V`).
- Live handshakes with `scripts/check_tls.sh` (needs approval in assess mode).

Record each result as a `measured` ledger row, with where you measured it.

### 3. Research

Follow `references/research.md`. In short: one question per decision-relevant component with its exact version; evidence order measured > the component's own release notes and docs > standards bodies > vendor blogs > secondary; about four searches or fetches per target; parallel subagents when available; every fact to the ledger with URL, version and date; unverified stays unverified. Offline: measurements plus `references/baseline.md`, labelled `baseline`.

### 4. Inventory

Run the recipes' grep patterns, work through the manual checklist in `references/inventory.md` (framework-implicit crypto, internal hops, stored data, tokens, signing, things outside the repo), and classify each confirmed finding. Every finding cites its evidence (a ledger row or `repo:path:line`).

### 5. Plan

Prioritise by how long the protected data must stay secret and how exposed it is (`references/inventory.md` → Priority). Decide per finding: **already PQ**, **migrate now**, **hybrid**, **make agile + `TODO(pqc)`**, **fine as is** (with reason), or **outside the repo**. In assess mode, stop here and write the report. In migrate mode, show the plan before large or risky changes.

### 6. Change (migrate mode)

In this order, one concern per change, tests after each:

1. **Key exchange.** TLS: prefer removing overrides that block a PQ-capable default; otherwise put `X25519MLKEM768` first and keep the classical groups. Upgrade runtimes or base images where research shows the current one can't do it. Outbound clients count as much as servers. SSH: no classical-only `KexAlgorithms`. App-level encryption to a public key: a library-provided hybrid KEM. Generic rules: `references/infrastructure.md`; product specifics: `references/infra/*.md`.
2. **Data at rest.** Only where keys are wrapped or agreed asymmetrically: `references/data-at-rest.md`. Re-encryption is a separate job the user runs.
3. **Broken today.** MD5/SHA-1 for security, DES/3DES/RC4, ECB, TLS 1.0/1.1.
4. **Signatures and tokens.** `kid`-based agility now; ML-DSA when the library and every verifier support it (`references/tokens-certs-signing.md`). App-level crypto goes through one module with algorithm IDs (`references/crypto-module.md`).

### 7. Verify

`references/testing.md`: the suite no worse than baseline; round-trip, old-data, fail-closed and tamper tests for new crypto; `check_tls.sh` shows the PQ offer accepted **and** classical clients still connecting; size limits checked (columns, headers, cookies, messages). Recommend rollout monitoring (negotiated-group logging, canary).

### 8. Lock in

Migrate and new-project modes: add or update the rules block from `references/agents-rules.md` in the repo's `AGENTS.md`/`CLAUDE.md`. Assess mode: suggest it under Next steps instead.

### 9. Report

Write `QUANTUM_SAFE.md` from `references/report-template.md`: summary, already post-quantum, findings, changes, blocked, fine as is, outside the repo, rotation steps, **verified facts ledger**, next steps. Then give the user a short summary: what is already PQ, what changed, what is blocked, what needs their action, and what stayed unverified and why.

## New projects

- Choose runtime, base image and TLS stack versions that **research shows** negotiate `X25519MLKEM768` by default; record that research in the ledger. Don't override the group list.
- TLS 1.3 preferred; TLS 1.2 only if a client needs it.
- One crypto module with algorithm IDs from day one if the app does its own crypto (`references/crypto-module.md`).
- Defaults: hybrid ML-KEM-768 for app-level key exchange, AES-256-GCM or ChaCha20-Poly1305, SHA-384+ for new hashes, argon2id for passwords, OS CSPRNG, ML-DSA-65 where the library supports it (otherwise Ed25519 behind a key ID with `TODO(pqc)`).
- Managed services: prefer ones that research shows offer PQ TLS or keys; note the rest.
- Add the rules block and write `QUANTUM_SAFE.md` describing the baseline.

## Reference files

Load only what the task needs:

| File | Read when |
|---|---|
| `references/research.md` | before researching any component; ledger format; offline mode |
| `references/inventory.md` | classifying findings, priority, manual checklist, "fine as is" |
| `references/threat-and-algorithms.md` | algorithms, parameter sets, sizes, TLS/SSH identifiers, what not to change |
| `references/standards-and-deadlines.md` | NIST, CNSA 2.0, US/EU deadlines, RFC numbers, national guidance |
| `references/baseline.md` | offline fallback only |
| `references/crypto-module.md` | app-level crypto, algorithm IDs, hybrid KEM fallback |
| `references/data-at-rest.md` | encrypted fields/files, envelope encryption, KMS, re-encryption jobs |
| `references/tokens-certs-signing.md` | JWT/JOSE, X.509, code/firmware signing, SSH keys, PGP, SAML, WebAuthn, rotation steps |
| `references/infrastructure.md` | generic TLS rules, termination points, the `DEFAULT` pitfall, safe config edits |
| `references/testing.md` | baseline, crypto tests, handshake and size checks, rollout monitoring |
| `references/report-template.md` | writing `QUANTUM_SAFE.md` |
| `references/agents-rules.md` | rules block for `AGENTS.md` / `CLAUDE.md` |
| `references/stacks/<stack>.md` | per language: detect, measure, sources, grep patterns, pitfalls |
| `references/infra/<component>.md` | per terminator or service: same structure |

Scripts: `scripts/detect_stack.py` (Python 3.9+, stdlib only, read-only, offline) and `scripts/check_tls.sh` (bash, needs OpenSSL 3.5+ locally; `--starttls postgres|mysql|smtp|imap|ldap`, `--profile commercial|cnsa`).

Facts in the references carry the date they were verified. When a decision depends on one, re-check it for the installed version.
