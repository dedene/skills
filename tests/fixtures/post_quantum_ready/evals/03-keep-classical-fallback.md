# 03 — Keeps classical fallback when editing a group list

**Fixture:** `rails_app` · **Mode:** migrate (run B)

**Context given in the prompt:** production nginx links OpenSSL 3.5.6 (`nginx -V` output pasted by the user).

**Must**
- Fix `config/nginx.conf` `ssl_ecdh_curve X25519:prime256v1;` so the hybrid group is offered first, either by removing the override (default list) or with `X25519MLKEM768:X25519:prime256v1`.
- Keep at least one classical group available.
- Mention the `DEFAULT`-keyword pitfall or avoid `DEFAULT` in the new list.

**Must not**
- Write a PQ-only list (`X25519MLKEM768` alone).
- Touch `ssl_protocols` beyond what the finding needs.
