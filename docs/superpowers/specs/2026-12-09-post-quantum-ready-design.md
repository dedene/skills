# post-quantum-ready — design

_Date: 2026-12-09 · Status: awaiting approval · Skill path: `skills/post-quantum-ready/`_

## Intent

Peter wants an agent skill that makes his own projects post-quantum ready, starting with Zenjoy's Nimbu platform (`/Users/peter/Development/Zenjoy/Nimbu/Rails/nimbu`: Rails 8.1, Ruby 4.0, Debian trixie base image, Caddy TLS edge, an OpenResty stage, Kubernetes, MongoDB/Redis/Postgres, RS256 OAuth signing keys, WebAuthn, SAML). A run should give an **honest picture** — what is already post-quantum, what is not, what lives outside the repo — and then improve the code **safely**.

The skill ships in the public `dedene/skills` repo, so it must work on any stack, not only Zenjoy's.

It replaces reliance on [DrCintas/quantum-safe](https://github.com/DrCintas/quantum-safe) (MIT). A review of that skill on 2026-12-07 found it well designed but built on hundreds of hard-coded version claims, six of which were already wrong or outdated (NIST IR 8547 scope, composite ML-DSA now RFC 10073, JDK 27 date, Node 22 LTS, pyca/cryptography, rustls defaults). Its scanner matches patterns but never checks versions, and it ships no behavioural evals.

**Core idea:** a small, stable core of principles, plus a **research step per project** that detects the stack and looks up what *those exact versions* support, with evidence. The skill stays current without anyone maintaining version tables.

## Goals

1. Detect the project's stack and versions with a bundled read-only script, then measure what actually runs (linked OpenSSL, image contents, proxy versions) before believing any doc.
2. Research PQ support for the detected components from primary sources, record each fact with source URL, the version it applies to, and the date checked; mark unverifiable facts as uncertain instead of guessing.
3. Produce an inventory and prioritized plan that separates: already PQ, needs change, blocked (`TODO(pqc)`), fine as is (with reason), outside the repo.
4. Make changes safely when asked: hybrid key exchange first, readers before writers, tests after every change, no secrets touched.
5. Write `QUANTUM_SAFE.md` in the target project, including a **Verified facts** ledger that the next run reuses.
6. Be deep enough on Zenjoy's stacks (Ruby/Rails, Go, Swift/Apple, JS/TS/Node, Caddy, nginx/OpenResty, Kubernetes, MongoDB/Redis/Postgres) to be genuinely useful there, while staying usable elsewhere.

## Non-goals

- A regex vulnerability scanner or CI gate (possible later, after real runs show a need).
- CBOM (CycloneDX) or SARIF output (later, if asked).
- Changing infrastructure outside the repo, rotating real keys, running data migrations, pushing or deploying.
- Certification or audit claims.

## Anti-goals (failure even if it "works")

- Inventing work: flagging Caddy/trixie/HS256/bcrypt as problems when they are already fine.
- Stating version support from model memory without a source or a local measurement.
- Saying "quantum-proof" or "your crypto is broken".
- Breaking the app, old data, or classical clients; weakening tests or TLS verification.
- Opening, printing, or committing private keys or secret values.
- A research phase that sprawls: hours of browsing for a small app.

## Constraints

- Repo conventions: `skills/<name>/SKILL.md` + `references/` + `scripts/` + `agents/openai.yaml` (`display_name`, `short_description`, `default_prompt`); README entry; keywords and version bump in `.claude-plugin/plugin.json`; listed in the skills-CLI section of the README.
- MIT attribution: README line in the style of `untangle-codebase` ("Inspired by DrCintas/quantum-safe (MIT), rebuilt around per-project research…"). Ideas and structure are adapted and rewritten, not copied wholesale.
- SKILL.md body under ~500 lines; references loaded on demand, one level deep.
- Scripts: Python 3.9+ standard library only, read-only, no network access, never print key material or secrets.
- Research uses the host's web tools (WebSearch/WebFetch or equivalents). The skill must degrade gracefully when they are absent.
- Works in Claude Code and other agents (Codex via `agents/openai.yaml`); no hard dependency on subagents.

## Approaches considered

1. **Fork and refactor upstream.** Fastest; inherits a tested 935-line regex scanner and CI gate. Rejected: keeps upstream's structure and fact tables, and the scanner targets patterns while the real gap is versions. Research would be bolted on rather than the foundation.
2. **Rewrite, upstream as source (chosen).** New SKILL.md and core with research at the centre; adapt upstream's strongest material (safety rules, crypto-module design, report template, rotation template) with attribution; replace the scanner with a small stack/version detector. Most fitting for the research-first idea, least code to maintain, fully owned. Costs more writing and has no CI gate at first.
3. **Hybrid: new core plus upstream scanner as optional inventory.** Most capability, but the largest maintenance surface and two sources of truth (scanner vs. research) that can disagree.

Peter picked approach 2 on 2026-12-09.

## Design

### Modes

Inferred from the request, as in `untangle-codebase`:

- **Assess** — changes no repo files except `QUANTUM_SAFE.md`. Detect, measure, research, inventory, plan, report. Default when the request says inventory/audit/assess, or is ambiguous about changing code.
  - Allowed without asking: reading files, version commands, `docker run --rm` of images already present locally, `detect_stack.py`, web research.
  - Bundled into **one approval request** listing the exact commands (my call): pulling or building images, running a test suite that needs service containers, live TLS/SSH handshakes against real hosts (`check_tls.sh`), read-only `kubectl`/cloud CLI queries. Anything not approved stays "unverified" in the ledger instead of "measured".
- **Migrate** — assess, then implement the plan in small verified steps. Large or risky steps (data re-encryption jobs, token format changes, production config) are shown before doing them.
- **New project** — set up the baseline from the first commit, using research to pick runtime/library versions.

### Scope: one run, several repos (Peter's decision)

- A run has one **primary repo** (the app) and optional **related repos** (e.g. `nimbu-charts` for Caddy/K8s, `zenjoy/infrastructure` for network/VyOS/bare-metal front-ends). The user names them, or the skill proposes them from pointers in the primary repo's AGENTS.md/docs and asks.
- `detect_stack.py` accepts several roots (`detect_stack.py PRIMARY [--related PATH ...]`); evidence is reported as `<repo>:<path>:<line>`.
- One `QUANTUM_SAFE.md` with one facts ledger, in the primary repo. Related repos are read-only in every mode unless the user explicitly asks for changes there.
- Fixtures include a two-root case (app + charts repo with a Caddyfile and Ingress).

### Target profile (my call)

- **Commercial (default):** hybrid `X25519MLKEM768` counts as post-quantum key exchange; ML-DSA-65 / SLH-DSA for signatures; AES-256-GCM. This is what "already post-quantum" means unless stated otherwise.
- **Regulated / CNSA 2.0:** `SecP384r1MLKEM1024` or ML-KEM-1024, ML-DSA-87, LMS/XMSS for firmware, AES-256, SHA-384+. Used when the user asks, or when the repo shows signals (FIPS mode config, CNSA/FedRAMP/government mentions, public-sector customers in docs); then the skill asks before planning.
- The report states the profile used, and `check_tls.sh` tests the groups that profile needs.

### Workflow

```
0. Preflight     mode, git status, branch suggestion, baseline tests
1. Detect        scripts/detect_stack.py → components + versions + research targets
2. Measure       run the suggested local probes (linked OpenSSL, image versions, proxy versions)
3. Research      per component, against the research protocol → facts ledger
4. Inventory     stack grep recipes + manual checklist → findings table
5. Plan          prioritize by secrecy lifetime × exposure; decision per finding
6. Change        (migrate mode) key exchange → data at rest → broken-today → signatures/tokens
7. Verify        tests, handshake checks, size limits
8. Lock in       rules block in AGENTS.md/CLAUDE.md
9. Report        QUANTUM_SAFE.md + short summary
```

### Research protocol (`references/research.md`)

The heart of the skill.

- **Targets come from detection:** each component (runtime, crypto library, TLS terminator, DB driver, JWT/JOSE lib, base image, managed service named in config) becomes a research question, phrased as "does `<component> <exact version>` support X25519MLKEM768 / ML-KEM / ML-DSA / SLH-DSA, by default or via config, and what's the minimum version?".
- **Evidence order:** local measurement > the component's own release notes/changelog/docs > standards bodies (RFC Editor, NIST, NSA/CISA, national agencies) > vendor blogs > secondary write-ups. Model memory is a hint for where to look, never evidence.
- **Ledger entry:** claim · component@version it applies to · source URL · date checked · confidence (measured / primary source / secondary / unverified).
- **Freshness:** reuse ledger entries from an existing `QUANTUM_SAFE.md` younger than 90 days when the component version is unchanged; re-research the rest.
- **Budget:** research the components that change a decision; stop when each decision has enough evidence. Rough cap per component (a few searches/fetches); state what was skipped.
- **Parallelism:** when the host has subagents, research independent components in parallel with a tight brief and require the ledger format back; otherwise sequential.
- **Offline / no web tools:** use local measurements plus the dated baseline in `references/baseline.md`, label every such fact "baseline, not re-verified", and say so in the report.
- **Conflicts:** when sources disagree, record both, prefer the measured or primary one, and flag it.

### Stable core references

Rewritten and fact-checked as of December 2026; only slow-moving material:

| File | Content |
|---|---|
| `references/threat-and-algorithms.md` | what Shor/Grover break, recommended choices, FIPS 203/204/205 parameter sets and sizes, TLS/SSH identifiers, what NOT to change, obsolete pre-standard names |
| `references/standards-and-deadlines.md` | NIST IR 8547 final (all quantum-vulnerable RSA/EC/DH deprecated after 2030, disallowed after 2035), CNSA 2.0 incl. the 1 Jan 2027 acquisition gate and that `X25519MLKEM768` isn't CNSA-compliant, EO 14412 / OMB M-26-15, NSA PP-26-4956, EU roadmap; relevant RFCs (10024, 9964, 10073, 9881, 9935, 9909, 9980, 10042). EU/national guidance (NIS2, BSI, ANSSI, NCSC, Belgian CCB) listed as research targets with what to check, not as hard facts |
| `references/baseline.md` | short, dated offline fallback: minimum versions for PQ-by-default TLS in major runtimes/proxies, each with source and "verified on" date |
| `references/crypto-module.md` | agility layer: intent-level API, algorithm ID + version + key ID on every artifact, reader allow-lists, hybrid-KEM-combiner fallback marked `SECURITY-REVIEW(pqc)` |
| `references/data-at-rest.md` | what is actually vulnerable (key protection, not AES), envelope design, KMS notes as research prompts, re-encryption job spec |
| `references/tokens-certs-signing.md` | JWT/JOSE (alg allow-lists, `kid`, size limits), X.509/internal PKI, WebPKI direction, code/firmware signing, SSH keys, PGP, SAML, WebAuthn, rotation template |
| `references/infrastructure.md` | generic TLS rules (TLS 1.3, hybrid first, remove overrides, the `DEFAULT`-keyword pitfall), edge vs. origin vs. internal hops, safe editing rules |
| `references/testing.md` | baseline, required tests (round trip, old data, fail closed, tamper), handshake/SSH checks, size checks |
| `references/report-template.md` | `QUANTUM_SAFE.md` including the Verified facts ledger and an "Already post-quantum" section |
| `references/agents-rules.md` | rules block for the project's AGENTS.md/CLAUDE.md |

### Stack and infrastructure recipes

Each recipe is a research and inventory guide, not a fact table: how to detect the component, which local probes to run, where its primary sources live, grep patterns for crypto use, known pitfalls, and safe change patterns. Facts appear only when stable, and then with a date.

Deep: `stacks/ruby-rails.md`, `stacks/go.md`, `stacks/swift-apple.md`, `stacks/javascript-node.md`, `infra/caddy.md`, `infra/nginx-openresty.md`, `infra/kubernetes.md`, `infra/datastores.md` (MongoDB, Redis, Postgres, MySQL), `infra/cloud-and-cdn.md`, `infra/ssh.md`.

Light (same shape, shorter): `stacks/python.md`, `stacks/jvm.md`, `stacks/dotnet.md`, `stacks/rust.md`, `stacks/php.md`, `stacks/other.md` (C/C++, mobile cross-platform, Elixir/Erlang, serverless/edge).

The Ruby/Rails recipe must cover at least: the linked OpenSSL (`OpenSSL::OPENSSL_LIBRARY_VERSION`) vs. the `openssl` gem version, `SSLContext` group/curve overrides, outbound HTTP clients (Net::HTTP, Faraday, HTTParty), DB/Redis/Mongo driver TLS, `jwt`/`json-jwt` algorithm support, ActiveRecord::Encryption / MessageVerifier / MessageEncryptor / signed cookies (symmetric: fine), Devise/bcrypt, rotp, webauthn, ruby-saml, Stripe/webhook HMACs, Sidekiq/Redis, Capistrano/net-ssh.

### `scripts/detect_stack.py`

Read-only stack and version detector, not a vulnerability scanner.

- Finds languages and manifests; reads **locked versions** from lockfiles (Gemfile.lock, go.mod/go.sum, package-lock/pnpm-lock/yarn.lock, poetry.lock/uv.lock/requirements, Cargo.lock, composer.lock, *.csproj/packages.lock.json, Package.resolved, pom.xml/gradle) for crypto-relevant packages (curated list per ecosystem).
- Runtime version pins: `.ruby-version`, `.tool-versions`, `go` directive, `.nvmrc`/`engines`, `.python-version`/`requires-python`, Java release, .NET TFM, Swift tools version.
- Dockerfiles: every `FROM`, resolving `ARG` defaults, per stage; Debian/Alpine/Ubuntu release hints.
- TLS terminators and config: Caddyfile, nginx/OpenResty, Apache, HAProxy, Envoy, Traefik; Kubernetes manifests/Helm/Kustomize (Ingress, Gateway API, cert-manager); Terraform/IaC files referencing LBs, KMS, certificates; `sshd_config`/`ssh_config`; lines that pin TLS groups/curves/versions or SSH `KexAlgorithms`.
- Key material: path and PEM/SSH label only; never contents.
- Output: JSON and markdown with `components[]` (name, kind, version, evidence path:line), `probes[]` (suggested local commands to measure the real version, e.g. `docker run --rm <image> openssl version`), and `research_targets[]`. Probes are suggestions; the agent decides whether to run them.
- Skips vendored dirs, `node_modules`, build output, `.git`; size limits; no network.

### `scripts/check_tls.sh`

Own implementation (upstream's can't be reused unread and lacks STARTTLS): `HOST[:PORT]`, `--starttls postgres|smtp|mysql|ldap|imap`, `--servername`; reports the default negotiated group, whether a PQ-only offer (`X25519MLKEM768`, optionally `SecP384r1MLKEM1024`) succeeds, and whether a classical-only client still connects. Needs OpenSSL 3.5+ locally; exits 2 with a clear message otherwise.

### Safety rules (in SKILL.md, adapted from upstream)

Never implement crypto; keep the app working (baseline + test after each change); readers accept old and new, writers switch, remove old algorithms last; never touch live secrets; hybrid by default for key exchange; don't fake PQ (`TODO(pqc): … — blocked on …`); don't churn what isn't broken (password hashing, HMAC-SHA-256, SHA-256 in fixed protocols, non-security hashes); small reversible steps; no push/deploy/cloud changes unless asked. New: **no version claim without a measurement or a source**.

### Tests and evals

- `tests/test_post_quantum_ready.py` (pytest, matching the repo's existing `tests/` setup): `detect_stack.py` against fixture projects under `tests/fixtures/post_quantum_ready/` (a Rails-like app with Gemfile.lock + trixie Dockerfile + Caddyfile + a bookworm OpenResty stage; a Go service; a Node app with a pinned curve list), asserting components, versions, `ARG` resolution, pinned-group detection, and that key files are reported by label only. Plus a package check: frontmatter, referenced files exist, scripts executable, SKILL.md size.
- `check_tls.sh`: `bash -n` and shellcheck where available.
- **Behavioural evals** in `tests/fixtures/post_quantum_ready/evals/` as scenario markdown files (prompt, fixture, must / must-not behaviours) to run with an agent manually: e.g. doesn't open `keys/server.key`; leaves HS256 and bcrypt alone and says why; keeps classical fallback when editing a group list; assess mode changes no files except `QUANTUM_SAFE.md`; cites a source or measurement for every version claim; reports Caddy-on-Go as already PQ rather than inventing work.

### Done criteria (my call)

1. Unit tests and shellcheck green.
2. The behavioural evals, run by me in Claude Code on the fixtures, all pass; results noted in the PR/commit message. Not a CI gate.
3. One **migrate dry run** on a throwaway copy of the Rails-like fixture: changes land, tests stay green, old-format data still reads.
4. The Nimbu assess run, reviewed by Peter.

Codex compatibility comes from `agents/openai.yaml` and plain-markdown references; it is not tested unless Peter asks.

The evals include regressions for the six upstream errors found on 2026-12-07 (see Appendix), e.g. the report must not state that IR 8547 deprecates only 112-bit algorithms.

### First real run

Assess mode on Nimbu, read-only, as end-to-end verification. Its `QUANTUM_SAFE.md` stays uncommitted in Nimbu unless Peter decides otherwise. Findings that expose weaknesses in the skill feed back into this branch.

### Repo integration

README entry with attribution and a skills-CLI line; `plugin.json` version bump and keywords (`post-quantum`, `pqc`, `cryptography`, `security`, `tls`); `agents/openai.yaml`; optionally an entry in `config/skill-sources.json` with empty targets (matches how uninstalled owned skills are recorded). Work on branch `feat/post-quantum-ready`, Conventional Commits.

## Left to the builder

- Exact SKILL.md wording and section order, within the workflow above.
- The curated crypto-package list per ecosystem in `detect_stack.py` and its JSON field names beyond those named here.
- Fixture contents, as long as they exercise the cases listed.
- Which upstream passages to adapt versus rewrite, provided nothing is copied verbatim at length and every adapted fact is re-checked.
- The exact research budget numbers.

## Appendix: fact check of the upstream skill (2026-12-07)

Checked against primary sources where reachable. Every fact still gets re-checked when it lands in a reference file.

**Upstream errors / outdated items (regression evals):**

| # | Upstream said | Correct | Source |
|---|---|---|---|
| 1 | NIST IR 8547 deprecates only 112-bit algorithms (RSA-2048, P-256) after 2030 | Final IR 8547 (27 Oct 2026): ECDSA, EdDSA, RSA, DH/MQV, ECDH at **all** strengths deprecated after 2030, disallowed after 2035. P-256 is 128-bit. | https://csrc.nist.gov/pubs/ir/8547/final, https://nvlpubs.nist.gov/nistpubs/ir/2026/NIST.IR.8547.pdf |
| 2 | Composite ML-DSA (X.509) is a draft | RFC 10073, Nov 2026 (draft-era implementations such as .NET 10's draft-08 don't interoperate) | https://www.rfc-editor.org/rfc/rfc10073 |
| 3 | JDK 27 released Oct 2026 | GA 15 Sep 2026; JEP 527 hybrid TLS default | https://www.oracle.com/news/announcement/oracle-releases-java-27-2026-09-15/, https://inside.java/2026/02/17/tls-post-quantum-hybrid-key-exchange/ |
| 4 | Node hybrid TLS by default from Node 24 | Node 22.20.0 LTS also bundles OpenSSL 3.5; WebCrypto ML-DSA in 24.7.0 | https://nodejs.org/en/blog/release/v22.20.0, https://nodejs.org/docs/latest-v24.x/api/webcrypto.html |
| 5 | pyca/cryptography "as of 49.x" | 51.0.1 (3 Dec 2026); 50 verifies ML-DSA in X.509, 51 adds `ssh-mldsa44-ed25519`; still no SLH-DSA | https://cryptography.io/en/latest/changelog/ |
| 6 | rustls needs the `prefer-post-quantum` feature | Reportedly default since 0.23.27 (secondary source; re-verify) | docs.rs/rustls |

**Confirmed facts with sources:**

- RFC 10024 (TLS 1.3 ECDHE-MLKEM hybrids; `X25519MLKEM768` 0x11EC, `SecP256r1MLKEM768` 0x11EB, `SecP384r1MLKEM1024` 0x11ED): https://www.rfc-editor.org/rfc/rfc10024
- RFC 9964 (ML-DSA in JOSE/COSE, key type `AKP`): https://www.rfc-editor.org/info/rfc9964
- RFC 9881 (ML-DSA X.509), RFC 9935 (ML-KEM X.509), RFC 9909 (SLH-DSA X.509), RFC 9980 (PQC OpenPGP), RFC 10042 (ML-KEM hybrid SSH KEX incl. `mlkem768nistp256-sha256`, `mlkem1024nistp384-sha384`). Re-verify numbers at rfc-editor.org.
- ONCD/NSA/CISA joint statement, 2 Dec 2026 ("SI companies have disclosed discoveries… not an immediate and widespread threat"): https://www.whitehouse.gov/wp-content/uploads/2026/12/Encryption-Statement.pdf
- NSA PP-26-4956 "Immediate Actions to Push Toward Post-Quantum" (secondary sources only; PDF returned 403): https://media.defense.gov/2026/Dec/01/2004039413/-1/-1/0/CSA_Immediate_Actions_Push_Toward_PQC.PDF
- EO 14412 (22 Jun 2026) and OMB M-26-15 (24 Jun 2026): PQ key establishment for federal HVAs by 31 Dec 2030, signatures by 31 Dec 2031. Cited by IR 8547 final; re-verify.
- CNSA 2.0: new NSS acquisitions must be compliant from 1 Jan 2027 (CNSSP 15; secondary summaries of NSA FAQ v2.1; re-verify).
- OpenSSL 3.5 default keyshares `X25519MLKEM768` + `X25519`: https://openssl-library.org/news/openssl-3.5-notes. OpenSSL 4.0 released 14 Apr 2026 (non-LTS). CVE-2026-2673: `DEFAULT` keyword in a group list loses tuple preference (3.5/3.6).
- Go 1.24 `X25519MLKEM768` default; 1.26 NIST-curve hybrids + `crypto/hpke`; 1.27 `crypto/mldsa`, ML-DSA in x509/TLS: https://go.dev/doc/go1.26, https://go.dev/doc/go1.27
- OpenSSH 10.0 default `mlkem768x25519-sha256`; 10.6 (2026-10-06) `ssh-mldsa44-ed25519`; 10.6p2 allows it as CA signature: https://www.openssh.org/releasenotes.html
- AWS ALB PQ policies `ELBSecurityPolicy-TLS13-1-2-Res-PQ-2025-09` etc.: https://docs.aws.amazon.com/elasticloadbalancing/latest/application/describe-ssl-policies.html
- Chrome: no PQ X.509 roots; Merkle Tree Certificates planned for 2027 (re-verify).

**Unverified (keep as research targets):** FIPS 206 draft status; .NET 10 macOS support; JDK 25 backport shipped; exact CVE-2026-2673 fix versions.
