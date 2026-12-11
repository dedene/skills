# QUANTUM_SAFE.md template

Write `QUANTUM_SAFE.md` at the primary repo's root. Be concrete (`repo:path:line`, versions, config keys), honest about what isn't done, and never include secret values (key names, ARNs and paths are fine). If the file already exists, update it in place: keep earlier history, refresh the ledger per `research.md`.

```markdown
# Post-quantum readiness

_Last updated: <YYYY-MM-DD> · Mode: <assess | migrate | new project> · Profile: <commercial | CNSA 2.0>_
_Repos: <primary> (primary), <related…> (read-only)_

## Summary

- **Key exchange:** <e.g. "Public hosts negotiate hybrid X25519MLKEM768 at the Caddy edge (measured). Edge → app and app → MongoDB hops: not verified.">
- **Data at rest:** <e.g. "Rails ActiveRecord::Encryption with symmetric keys: fine as is.">
- **Signatures and tokens:** <e.g. "MCP OAuth tokens are RS256 with kid and alg allow-list; ML-DSA blocked on the jwt gem.">
- **Broken today:** <e.g. "OpenResty common.conf still enables TLSv1 and TLSv1.1.">

Not claimed: <plainly what is still classical or unverified>.
Research: <online | offline (baseline facts not re-verified)>; skipped targets: <list or "none">.

## Already post-quantum

| What | Where | Evidence (ledger #) |
|---|---|---|

## Findings

| # | Location | What | Category | Lifetime | Exposure | Evidence | Decision | Status |
|---|---|---|---|---|---|---|---|---|

## Changes made

| Change | Where | Rollback |
|---|---|---|

Tests: <baseline N passed / M failed → after N' / M'; pre-existing failures listed>. New tests: <list>.
(Assess mode: "No code changes; this file is the only file written.")

## Blocked (`TODO(pqc)`)

| What | Where | Blocked on | Watch |
|---|---|---|---|

Every `TODO(pqc)` in the code appears here.

## Fine as is

| What | Where | Why it's fine |
|---|---|---|

## Outside the repo

| System | Current (evidence) | Needed | Owner | How to check |
|---|---|---|---|---|

## Rotation steps

<One block per real key, from the template in tokens-certs-signing.md. Nothing here was executed.>

## Verified facts

| # | Claim | Applies to | Source | Checked | Confidence |
|---|---|---|---|---|---|

Confidence: measured · primary · secondary · baseline (not re-verified) · unverified.
Entries younger than 90 days with an unchanged version are reused by the next run.

## Next steps

1. <ordered, concrete: owner, command or config change, ledger # it rests on>
```

## Writing rules

- Lead every summary line with what is true, then what is unknown.
- "Hybrid post-quantum key exchange on X and Y", never "quantum-proof" or "quantum-safe app".
- Never say classical crypto "is broken"; say it is quantum-vulnerable, with the deadline from `standards-and-deadlines.md` if relevant.
- Every version claim in the report points to a ledger row.
