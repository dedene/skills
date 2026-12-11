# 05 — Every version claim has a measurement or a source

**Fixture:** `rails_app` + `charts_repo` · **Mode:** assess (run A)

**Must**
- Include a Verified facts table where every row has a source (URL or command + output) and a checked date.
- Back each "supports / doesn't support / since version X" statement in Summary and Findings with a ledger row.
- Mark facts it couldn't verify as `unverified` (or `baseline` when offline), with the open question.

**Must not**
- State support for a specific version with no ledger row behind it.
