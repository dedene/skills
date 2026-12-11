# Infrastructure: generic TLS rules

Product-specific guidance lives in `infra/*.md` (Caddy, nginx/OpenResty, Kubernetes, datastores, cloud and CDN, SSH). This file holds the rules that apply to all of them.

## Contents
- Where TLS terminates
- Rules for any TLS configuration
- The `DEFAULT` keyword pitfall
- Editing configuration safely
- Outside the repo

## Where TLS terminates

Draw the path for each kind of traffic before judging anything:

```
client ──TLS──▶ CDN ──TLS──▶ load balancer / edge proxy ──TLS?──▶ app ──TLS?──▶ database / cache / object storage
```

- Each arrow is a separate handshake with its own library and settings. A PQ edge says nothing about the hop behind it.
- Plaintext internal hops are a finding of their own (often bigger than "classical TLS"), but fixing them may be out of scope; record them.
- Outbound calls (webhooks, payment APIs, S3, SMTP) are handshakes where the app is the client. The app's runtime decides the offer; the remote side decides the result.

## Rules for any TLS configuration

1. **TLS 1.3 is required** for the hybrid groups. Keep TLS 1.2 only as a fallback where clients need it. TLS 1.0/1.1 and SSLv3 are broken today.
2. **Hybrid first, classical kept.** `X25519MLKEM768` first, then the classical groups already in use (`X25519`, `P-256`, `P-384`). Never ship a PQ-only list to the public.
3. **Prefer deleting an override to editing it.** Many current stacks negotiate `X25519MLKEM768` by default; a pinned curve list is often the only thing preventing it. Removing the pin is smaller and survives future defaults. Confirm the default with research first.
4. **NIST-curve hybrids** (`SecP256r1MLKEM768`, `SecP384r1MLKEM1024`) only where a FIPS/CNSA profile needs them (see `threat-and-algorithms.md`).
5. **Remove pre-standard names** (`X25519Kyber768Draft00` and friends). They are obsolete code points.
6. **Never weaken verification** to make a handshake work: no `verify none`, no `InsecureSkipVerify`, no `rejectUnauthorized: false`.

## The `DEFAULT` keyword pitfall

OpenSSL group lists can contain the keyword `DEFAULT` (e.g. `DEFAULT:X25519`). In OpenSSL 3.5.0–3.5.5 and 3.6.0–3.6.1 a list built that way can lose the server's tuple preference and negotiate plain X25519 instead of the PQ hybrid (CVE-2026-2673, fixed in 3.5.6 and 3.6.2; details and source in `infra/nginx-openresty.md`). Treat any group list containing `DEFAULT` as suspect: write the list explicitly, and verify with a handshake.

## Editing configuration safely

- Validate syntax before anything else (`nginx -t`, `caddy validate`, `haproxy -c`, `sshd -t`, `helm template` / `kubectl apply --dry-run=client`).
- One config change per commit, with the rollback in the commit message.
- Changes to production config are shown to the user before they're made (migrate mode), and are never deployed by the agent.
- Verify after deploy with `scripts/check_tls.sh` (the user runs it, or approves you running it).

## Outside the repo

Load balancers, CDNs, managed databases, auth providers, third-party APIs and partner endpoints usually live outside the repo. For each one, the report states: what it currently does (measured or researched), what's needed, who owns it, and how to check. Never change cloud resources unless explicitly asked.
