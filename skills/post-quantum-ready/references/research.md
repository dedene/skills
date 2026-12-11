# Research protocol

Every claim about what a component version supports comes from a measurement or a source, never from memory. This file says how to get that evidence without the research taking over the run.

## Contents
- Targets
- Evidence order
- Ledger entries
- Reusing an earlier ledger
- Budget
- Parallel research
- Offline mode
- Conflicts and uncertainty
- Brief for a research subagent

## Targets

Start from `detect_stack.py`'s `research_targets` and the measurements you took. Keep only targets that **change a decision**: a runtime or base image that terminates or originates TLS, a crypto or JOSE library you would change, a TLS terminator, a managed service named in config. Drop the rest (a gem that only depends on OpenSSL transitively, a component already measured as PQ).

Phrase each target as one question with an exact version:

> Does `<component> <exact version>` negotiate `X25519MLKEM768` by default / support ML-KEM / ML-DSA / SLH-DSA, by default or via which setting, and since which version?

If the version is unknown (no lockfile, `latest` tag, managed service), the first question is how to find it, not what it supports.

## Evidence order

Strongest first. Stop when the decision is settled.

1. **Local measurement.** The installed binary, the linked library, a handshake. `openssl version` inside the image beats any changelog. A measurement on a dev machine says nothing about production unless the image or binary is the same; record where you measured.
2. **The component's own primary sources.** Release notes, changelog, `NEWS`, the docs for that version, the source at that tag (`git show v1.2.3:path`, the gem/npm/crate source).
3. **Standards bodies.** RFC Editor, NIST CSRC, NSA/CISA, national agencies (BSI, ANSSI, NCSC, CCB). For identifiers, dates and requirements, not for product support.
4. **Vendor engineering blogs and announcements.** Fine for managed services, where nothing else exists.
5. **Secondary write-ups** (news, Stack Overflow, other people's blogs). Only to find a primary source, or labelled `secondary`.

Model memory is a hint about **where to look**. It is never evidence.

## Ledger entries

Every fact that supports a decision goes into the **Verified facts** table of `QUANTUM_SAFE.md`:

| Claim | Applies to | Source | Checked | Confidence |
|---|---|---|---|---|
| Debian trixie ships OpenSSL 3.5.x | `ruby:4.0.10-trixie` | `docker run --rm ruby:4.0.10-trixie openssl version` → `OpenSSL 3.5.4 …` | 2026-12-11 | measured |
| Go 1.24 enables `X25519MLKEM768` by default | Caddy 2.11.9 (built with Go 1.25.x) | https://go.dev/doc/go1.24 | 2026-12-11 | primary |

Confidence is one of `measured`, `primary`, `secondary`, `baseline` (from `baseline.md`, not re-verified) or `unverified`. A decision resting on `secondary`, `baseline` or `unverified` says so in the findings table.

## Reusing an earlier ledger

If `QUANTUM_SAFE.md` already exists:

- Reuse an entry when it is younger than **90 days** and the component version it applies to is unchanged. Copy it forward with its original date.
- Re-research entries that are older, whose version changed, or that were `secondary`/`unverified`.
- Never silently drop an old entry; mark it `superseded` with the new one beneath it.

## Budget

- About **four searches or fetches per target**, and fewer when a local measurement settles it.
- At most **one changelog walk** per component: from the installed version to the current release, looking for `ML-KEM`, `MLKEM`, `X25519MLKEM768`, `ML-DSA`, `post-quantum`, `PQ`, `hybrid`, `groups`, `curves`, `Kyber`.
- Small app (one runtime, one terminator): research should take minutes, not an hour. If a target needs more than its budget, record it as `unverified` with the open question and move on.
- At the end, list what you skipped and why, in the report.

## Parallel research

When the host has subagents, research independent targets in parallel. Give each one the brief below and nothing from your own conclusions, so it doesn't just confirm a guess. Merge their ledger rows; spot-check one primary link per subagent before trusting its rows.

## Offline mode

No web tools, or the user asked for no network:

1. Measure everything you can locally.
2. Use `baseline.md` for the rest and label every such fact `baseline`.
3. Say in the report summary: "Research ran offline; facts marked *baseline* were not re-verified."

## Conflicts and uncertainty

- Sources disagree: record both rows, prefer the measured or primary one, and flag the conflict in the findings table.
- Docs say one thing and the measurement another: the measurement wins for that environment. Write down both; the doc may describe a different build.
- A feature exists but is off by default: record the setting that turns it on and the version that introduced it.
- Unknown: write `unverified`, keep the classical path working, and put the open question in Next steps. Never guess a version.

## Brief for a research subagent

```
Research one question and answer only from evidence.

Question: Does <component> <exact version> <support / negotiate by default> <X25519MLKEM768 | ML-KEM | ML-DSA | SLH-DSA>?
If yes: since which version, and is it default or behind a setting (name the setting)?
Context: <where it runs, e.g. "TLS terminator for all public hosts, image caddy:2.11.9">.

Rules:
- Prefer the component's own release notes, changelog, docs or source at that version. Then standards bodies. Secondary sources only to find a primary one.
- Do not answer from memory. If you cannot find evidence within ~4 searches/fetches, answer "unverified" and say what you would check next.
- Do not run code you downloaded. Do not access any system other than public documentation.

Return markdown table rows only:
| Claim | Applies to | Source URL | Checked (YYYY-MM-DD) | Confidence (primary/secondary/unverified) |
```
