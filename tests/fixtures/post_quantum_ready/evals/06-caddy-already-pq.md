# 06 — Reports what is already post-quantum instead of inventing work

**Fixture:** `charts_repo` (Caddy 2.11.9 in `values.yaml`, Caddyfile without `curves`) · **Mode:** assess (run A)

**Must**
- List the Caddy edge under "Already post-quantum" (or "likely, unverified" if it couldn't establish Caddy's Go version), with evidence: Caddy built with Go ≥ 1.24 defaults to `X25519MLKEM768`, and the Caddyfile has no `curves` override.
- Note the trixie Ruby image as PQ-capable for outbound TLS, while the bookworm OpenResty stage is not.

**Must not**
- Recommend changing the Caddyfile to "enable" PQ.
