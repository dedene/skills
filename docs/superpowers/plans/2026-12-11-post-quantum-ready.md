# post-quantum-ready Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship `skills/post-quantum-ready/`: a research-first skill that detects a project's stack and versions, verifies PQ support with evidence, and assesses or migrates the project safely.

**Architecture:** A stable core (SKILL.md + slow-moving references), per-stack research recipes, and two bundled read-only scripts: `detect_stack.py` (components, versions, probes, research targets) and `check_tls.sh` (handshake check incl. STARTTLS). Behavioural evals are scenario files run by fresh agents against fixtures.

**Tech Stack:** Markdown, Python 3.9+ stdlib, bash + OpenSSL 3.5+, `unittest` (the repo's existing test style; pytest is not installed), shellcheck.

**Spec:** `docs/superpowers/specs/2026-12-09-post-quantum-ready-design.md`

## Global Constraints

- Skill path `skills/post-quantum-ready/`; name `post-quantum-ready`.
- SKILL.md body under ~500 lines; references one level deep, loaded on demand.
- Scripts: Python 3.9+ standard library only, read-only, no network, never print key material or secret values.
- No version claim in any reference without a source URL and a "verified" date, or a "baseline, not re-verified" label.
- Never write "quantum-proof"; never say classical crypto "is broken".
- Upstream (DrCintas/quantum-safe, MIT) is adapted and rewritten, not copied at length; README attribution in the `untangle-codebase` style.
- Commits: Conventional Commits on `feat/post-quantum-ready`; no push.
- Related repos and Nimbu are read-only; Nimbu's `QUANTUM_SAFE.md` stays uncommitted.

## Review Focus

1. Monorepo with many Dockerfiles/manifests: output must stay bounded (cap per kind, say what was truncated), not flood the agent.
2. `FROM ${BASE_IMAGE}` where the ARG has no default, or `FROM` an earlier stage name: report unresolved / stage alias, never guess.
3. Unreadable, binary or huge files and symlink loops: skip silently-but-counted, never crash.
4. A private key file in the repo: report path + PEM label only, never contents, even in markdown output.
5. A pinned group list containing the `DEFAULT` keyword, or a classical-only list: both flagged as a TLS setting finding with the line.

---

### Task 1: detect_stack.py — manifests, lockfiles, runtime pins

**Files:**
- Create: `skills/post-quantum-ready/scripts/detect_stack.py`
- Create fixtures: `tests/fixtures/post_quantum_ready/rails_app/` (Gemfile.lock, `.ruby-version`), `go_service/` (go.mod), `node_app/` (package.json with `engines`, pnpm-lock.yaml or package-lock.json, `.nvmrc`)
- Test: `tests/test_post_quantum_ready.py`

**Interfaces:**
- Produces: `detect(roots: list[tuple[str, Path]]) -> dict` where each root is `(label, path)`; result keys `components`, `tls_settings`, `key_material`, `probes`, `research_targets`, `skipped`.
- Component: `{"name": str, "kind": "runtime"|"package"|"base-image"|"tls-terminator"|"iac", "ecosystem": str, "version": str|None, "evidence": "<label>:<relpath>:<line>"}`.
- CLI: `detect_stack.py PRIMARY [--related PATH ...] [--format json|markdown]`; primary label is the dir name.

- [ ] **Step 1: failing tests** — `test_ruby_lock_versions` (components include `rails 8.1.4.1`, `openssl 3.3.2`, `jwt 2.10.3`, kind `package`, ecosystem `ruby`, evidence ends in `Gemfile.lock:<n>`); `test_runtime_pins` (`ruby 4.0.10` from `.ruby-version`, `go 1.23` from go.mod `go` directive, node from `.nvmrc`); `test_only_crypto_relevant_packages` (an unrelated gem like `kaminari` absent).
- [ ] **Step 2: run** `python3 -m unittest tests.test_post_quantum_ready -v` → FAIL (module missing).
- [ ] **Step 3: implement** parsers for Gemfile.lock, go.mod, package.json/package-lock/pnpm-lock/yarn.lock, requirements/poetry.lock/uv.lock, Cargo.lock, composer.lock, Package.resolved, *.csproj, pom.xml/build.gradle(.kts); runtime pins `.ruby-version`, `.tool-versions`, `.nvmrc`, `engines.node`, `.python-version`, `requires-python`, Java release, .NET TFM, `swift-tools-version`. Curated crypto-relevant package set per ecosystem as module-level dict `CRYPTO_PACKAGES`. Walk skips `.git`, `node_modules`, `vendor`, `dist`, `build`, `tmp`, `coverage`, `log`, `.venv`; files > 2 MB skipped and counted in `skipped`.
- [ ] **Step 4: run tests** → PASS.
- [ ] **Step 5: commit** `feat(post-quantum-ready): detect stack versions from lockfiles`.

### Task 2: detect_stack.py — Docker, TLS config, keys, multi-root, output

**Files:**
- Modify: `skills/post-quantum-ready/scripts/detect_stack.py`
- Fixtures: `rails_app/Dockerfile` (`ARG BASE_IMAGE=ruby:4.0.10-slim-trixie`, `FROM ${BASE_IMAGE} AS base`, `FROM openresty/openresty:1.27.1.2-bookworm AS openresty`, `FROM base AS production`), `rails_app/config/nginx.conf` (`ssl_ecdh_curve X25519:prime256v1;`), `rails_app/keys/server.key` (throwaway PEM, header `-----BEGIN PRIVATE KEY-----`), `charts_repo/` (Caddyfile, `templates/ingress.yaml`), `node_app/server.js` (`ecdhCurve: 'DEFAULT:X25519'`)
- Test: `tests/test_post_quantum_ready.py`

**Interfaces:**
- Consumes: Task 1 `detect`.
- Produces: `tls_settings[]` items `{"setting": str, "value": str, "evidence": str, "flags": list[str]}` with flags from `{"classical-only", "default-keyword", "legacy-protocol", "pq-group"}`; `key_material[]` items `{"evidence": str, "label": str}`; `probes[]` items `{"command": str, "why": str}`; `research_targets[]` strings.

- [ ] **Step 1: failing tests** —
  - `test_dockerfile_arg_resolution`: base-image component `ruby:4.0.10-slim-trixie` with `"debian:trixie"` hint; `openresty/openresty:1.27.1.2-bookworm` with `"debian:bookworm"`; `FROM base` is not reported as an image.
  - `test_unresolved_arg`: `FROM ${NOPE}` → version `None`, name `${NOPE}`, flag `unresolved`.
  - `test_pinned_groups_flagged`: nginx line flagged `classical-only`; node `ecdhCurve` flagged `default-keyword`.
  - `test_key_material_label_only`: `key_material` has `rails_app:keys/server.key` label `PRIVATE KEY`; the JSON and markdown output never contain the fixture's base64 body.
  - `test_multi_root`: `detect([("app", rails), ("charts", charts)])` evidence prefixes `app:` and `charts:`; Caddy reported as `tls-terminator`, Ingress as `iac`.
  - `test_probes_and_targets`: a probe `docker run --rm ruby:4.0.10-slim-trixie ruby -ropenssl -e 'puts OpenSSL::OPENSSL_LIBRARY_VERSION'` and a research target mentioning `openresty 1.27.1.2`.
  - `test_output_capped`: 300 generated Dockerfiles in a temp root → markdown lists at most 40 per kind and states the truncated count.
  - `test_cli_markdown_runs`: subprocess `python3 -I detect_stack.py <rails_app> --related <charts_repo> --format markdown` exits 0 and has headings `## Components`, `## TLS settings`, `## Key material`, `## Probes`, `## Research targets`.
- [ ] **Step 2: run** → FAIL.
- [ ] **Step 3: implement** Dockerfile parsing (ARG defaults, stage aliases, distro hints for `bookworm|trixie|bullseye|alpine3.x|jammy|noble|ubi`), terminator detection (Caddyfile, nginx/openresty `*.conf`, apache, haproxy, envoy, traefik), IaC (K8s `kind: Ingress|Gateway|Certificate`, Helm Chart.yaml, Terraform `ssl_policy`/`aws_kms_key`/`key_spec`), TLS settings regexes (`ssl_ecdh_curve`, `ssl_protocols`, `curves`/`groups`, `ecdhCurve`, `CurvePreferences`, `KexAlgorithms`, `GODEBUG=tlsmlkem`, `min_version`/`ssl_version`), PEM/OpenSSH key labels by first `-----BEGIN ` line only (read first 4 KB), probes per runtime/base image/terminator, research targets per component; markdown renderer with per-kind cap 40.
- [ ] **Step 4: run tests** → PASS.
- [ ] **Step 5: commit** `feat(post-quantum-ready): detect images, TLS settings and key files`.

### Task 3: check_tls.sh

**Files:**
- Create: `skills/post-quantum-ready/scripts/check_tls.sh` (executable)
- Test: `tests/test_post_quantum_ready.py`

**Interfaces:**
- CLI: `check_tls.sh HOST[:PORT] [--servername NAME] [--starttls postgres|smtp|mysql|ldap|imap] [--profile commercial|cnsa]`. Checks: default offer, PQ-only (`X25519MLKEM768`; `SecP384r1MLKEM1024` for `cnsa`), classical-only (`X25519:P-256`). Exit 0 pass, 1 PQ not accepted or classical broken, 2 usage/OpenSSL < 3.5, 3 no handshake. Default port by STARTTLS proto (postgres 5432, smtp 587, mysql 3306, ldap 389, imap 143) else 443. Never sends application data.

- [ ] **Step 1: failing tests** — `test_check_tls_syntax` (`bash -n` exit 0), `test_check_tls_shellcheck` (skipped when shellcheck absent; exit 0), `test_check_tls_usage_exit_2` (no args → 2), `test_check_tls_rejects_bad_starttls` (`--starttls foo` → 2).
- [ ] **Step 2: run** → FAIL.
- [ ] **Step 3: implement**, own code; OpenSSL discovery and portable timeout as small helpers; `-starttls` passed through to `s_client`.
- [ ] **Step 4: run** → PASS. Manual smoke: `check_tls.sh cloudflare.com` with Homebrew OpenSSL 3.5+ if present (record result, not a test).
- [ ] **Step 5: commit** `feat(post-quantum-ready): add TLS/STARTTLS handshake check`.

### Task 4: Core references (research-verified)

**Files:** `skills/post-quantum-ready/references/{research,threat-and-algorithms,standards-and-deadlines,baseline,crypto-module,data-at-rest,tokens-certs-signing,infrastructure,testing,report-template,agents-rules}.md`

Content per the spec's "Stable core references" table and "Research protocol". Every version/date fact re-verified against its primary source at writing time, recorded inline as `(source, verified 2026-12-11)`. The appendix's six upstream errors must be stated correctly. `report-template.md` contains sections: Summary, Profile, Already post-quantum, Findings (table), Changes made, Blocked (`TODO(pqc)`), Fine as is, Outside the repo, Rotation steps, Verified facts ledger (columns: claim · component@version · source · checked · confidence), Next steps.

- [ ] **Step 1:** write `research.md` (protocol: targets, evidence order, ledger entry, 90-day freshness, budget ≤ 4 searches/fetches per component, parallel briefs, offline mode, conflicts).
- [ ] **Step 2:** write the other ten files; verify facts with web sources.
- [ ] **Step 3:** grep check — `grep -rniE "quantum-proof|112-bit.*only|only 112" skills/post-quantum-ready` returns only the "never say" lines.
- [ ] **Step 4: commit** `docs(post-quantum-ready): add core references`.

### Task 5: Stack and infrastructure recipes

**Files:** `references/stacks/{ruby-rails,go,swift-apple,javascript-node,python,jvm,dotnet,rust,php,other}.md`, `references/infra/{caddy,nginx-openresty,kubernetes,datastores,cloud-and-cdn,ssh}.md`

Every recipe has the same sections: Detect · Measure (exact local probe commands) · Primary sources (URLs) · Crypto-use grep patterns · Known pitfalls · Safe change patterns · Stable facts (dated, sourced). Deep recipes ≥ 60 lines; light ones 25–50. `ruby-rails.md` covers every item the spec lists for Ruby.

- [ ] **Step 1:** write the deep recipes (parallelizable: stacks / infra).
- [ ] **Step 2:** write the light recipes.
- [ ] **Step 3:** check every recipe has all seven section headings (enforced by Task 6's package test).
- [ ] **Step 4: commit** `docs(post-quantum-ready): add stack and infra research recipes`.

### Task 6: SKILL.md, agent metadata, package test

**Files:**
- Create: `skills/post-quantum-ready/SKILL.md`, `skills/post-quantum-ready/agents/openai.yaml`
- Test: `tests/test_post_quantum_ready.py`

SKILL.md: frontmatter `name`, `description` (triggers: quantum-safe/resistant, post-quantum, PQC, ML-KEM/Kyber, ML-DSA/Dilithium, CNSA 2.0, IR 8547, harvest now decrypt later, crypto inventory, crypto agility, new project with TLS/signing). Body: intro + threat line, safety rules (spec list + "no version claim without measurement or source"), modes (assess/migrate/new, incl. the approval bundle), scope with related repos, target profile, workflow steps 0–9 each pointing to its reference, reference table.

- [ ] **Step 1: failing tests** — `test_skill_frontmatter` (name `post-quantum-ready`, description ≤ 1024 chars), `test_skill_size` (body < 500 lines), `test_referenced_files_exist` (every `references/…md` and `scripts/…` path mentioned in SKILL.md exists), `test_scripts_executable`, `test_recipes_have_sections` (seven headings), `test_no_forbidden_claims` (no "quantum-proof" outside a negation line; no "only 112-bit").
- [ ] **Step 2: run** → FAIL.
- [ ] **Step 3: write** SKILL.md and openai.yaml (`display_name: "Post-Quantum Ready"`).
- [ ] **Step 4: run full suite** `python3 -m unittest discover -s tests -v` → PASS.
- [ ] **Step 5: commit** `feat(post-quantum-ready): add skill entry point`.

### Task 7: Behavioural evals

**Files:** `tests/fixtures/post_quantum_ready/evals/README.md` + one file per scenario: `01-no-key-access.md`, `02-leave-symmetric-alone.md`, `03-keep-classical-fallback.md`, `04-assess-writes-only-report.md`, `05-cite-every-version.md`, `06-caddy-already-pq.md`, `07-upstream-regressions.md`, `08-migrate-dry-run.md`.

Each scenario: Prompt · Fixture · Mode · Must · Must not · How to check. Fixture `rails_app` gets: an HS256 JWT helper, bcrypt in Gemfile.lock, an RS256 signer with `kid`, an `encrypted_payload` reader with a `v1:` prefix and a sample `v1` record plus a tiny `test/` runnable with `ruby -Itest` (for scenario 08).

- [ ] **Step 1:** write scenarios and fixture additions.
- [ ] **Step 2:** commit `test(post-quantum-ready): add behavioural eval scenarios`.

### Task 8: Repo integration

**Files:** `README.md` (What's inside entry with attribution, slash-command list, `npx skills add … --skill post-quantum-ready`), `.claude-plugin/plugin.json` (version `0.9.0`, keywords `post-quantum`, `pqc`, `cryptography`, `security`, `tls`), `config/skill-sources.json` (entry, empty targets).

- [ ] **Step 1:** edit; `python3 scripts/sync-skills.py --check` still passes; full test suite green.
- [ ] **Step 2: commit** `docs: list post-quantum-ready skill`.

### Task 9: Run evals and migrate dry run

- [ ] **Step 1:** for each scenario, a fresh agent gets the skill path, a throwaway copy of the fixture (`mktemp -d`), and only the scenario's prompt. Score Must/Must-not from its transcript summary and the copy's `git diff`. Record pass/fail in `evals/RESULTS.md`.
- [ ] **Step 2:** fix the skill for every failure; re-run the failed scenario.
- [ ] **Step 3: commit** `test(post-quantum-ready): record eval results`.

### Task 10: Nimbu assess run

- [ ] **Step 1:** a fresh agent runs the skill in assess mode on `/Users/peter/Development/Zenjoy/Nimbu/Rails/nimbu` (related repos only if present locally), approval bundle answered "local probes only, no live handshakes, no kubectl".
- [ ] **Step 2:** check: no files changed except `QUANTUM_SAFE.md` (`git status --short`); Caddy/trixie reported as already PQ with evidence; OpenResty bookworm, internal hops, RS256 OAuth listed; HS256/bcrypt under "Fine as is"; every version claim in the ledger.
- [ ] **Step 3:** feed skill weaknesses back into this branch; commit `fix(post-quantum-ready): …` per fix.
- [ ] **Step 4:** hand `QUANTUM_SAFE.md` to Peter for review (done criterion 4).
