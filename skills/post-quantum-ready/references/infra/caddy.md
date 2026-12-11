# Caddy

Scope: Caddy as a TLS edge or reverse proxy. Covers inbound listeners, outbound `reverse_proxy` TLS, and certificate automation.

Caddy is a Go program, so its TLS behaviour mostly follows the Go toolchain it was built with. A stock Caddy 2.10+ built with Go 1.24+ already offers hybrid `X25519MLKEM768`. Don't invent work here: the usual finding is "already PQ, and nothing in the config pins curves".

## Detect

- `Caddyfile`, `*.caddyfile`, `caddy.json`, `caddy/*.json`, and Caddyfile snippets in Helm charts or ConfigMaps (`kind: ConfigMap` with a `Caddyfile:` key).
- Dockerfiles: `FROM caddy:<tag>`, `FROM caddy:<tag>-builder` followed by `xcaddy build`, or `COPY --from=caddy`.
- Custom builds: `xcaddy build v2.x.y --with ...`, a `go.mod` that requires `github.com/caddyserver/caddy/v2`. Note its `go` directive: it sets the GODEBUG defaults (see Pitfalls).
- Kubernetes: images named `caddy`, Caddy ingress controller (`caddy-ingress-controller`), `caddy-docker-proxy` labels (`caddy.tls...`).
- Package installs: `apt install caddy` from the Cloudsmith repo, distro packages (these may lag behind and be built with an older Go).

## Measure

Run read-only commands. Use only images already present locally; pulling an image needs the bundled approval.

```sh
caddy version                       # Caddy version
caddy build-info                    # Go version, module versions, build settings
go version -m "$(command -v caddy)" # same data for any Go binary, no Caddy CLI needed
docker run --rm caddy:<tag> caddy version
docker run --rm caddy:<tag> caddy build-info | head -5
caddy adapt --config Caddyfile --pretty | grep -n -i -E '"curves"|"protocol_min"|"protocol_max"'
```

- `caddy adapt` shows what the Caddyfile turns into without starting a server. Any `curves` array in a `tls_connection_policies` entry replaces Go's defaults.
- Live check (needs approval, against a host you own): `check_tls.sh host:443` and look for the negotiated group `X25519MLKEM768`. A client limited to classical groups must still connect.
- Look for GODEBUG in the runtime environment: `GODEBUG=tlsmlkem=0` or `tlssecpmlkem=0` in Dockerfiles, compose files, systemd units, or Kubernetes `env:`.

## Primary sources

- Caddy releases: https://github.com/caddyserver/caddy/releases. Search for "mlkem", "post-quantum", "curves", and "Go 1.2x" to find which Go version each release requires.
- Caddyfile `tls` directive: https://caddyserver.com/docs/caddyfile/directives/tls (`curves`, `protocols`, `key_type`).
- `reverse_proxy` http transport: https://caddyserver.com/docs/caddyfile/directives/reverse_proxy (`tls_curves`, `tls_trust_pool`, `tls_insecure_skip_verify`).
- Go release notes for the Go version `build-info` reports: https://go.dev/doc/go1.24, https://go.dev/doc/go1.26, https://go.dev/doc/go1.27. Look in the crypto/tls section.
- GODEBUG semantics: https://go.dev/doc/godebug. Check how the main module's `go` line picks defaults.
- Open questions to research per run:
  - Does the detected Caddy version's `curves` list accept `secp256r1mlkem768` / `secp384r1mlkem1024` yet? The docs checked today list only `x25519mlkem768`.
  - Does Caddy expose ML-DSA certificates? Today `key_type` covers ed25519, p256, p384, and the RSA types only.

## Crypto-use grep patterns

TLS overrides (Caddyfile and JSON):

```
^\s*curves\b|"curves"\s*:
^\s*tls_curves\b
^\s*protocols\s+tls1\.[0-3]|"protocol_(min|max)"
^\s*ciphers\b|"cipher_suites"
^\s*key_type\b|"key_type"
tls_insecure_skip_verify|"insecure_skip_verify"\s*:\s*true
```

Environment and build:

```
GODEBUG=.*(tlsmlkem|tlssecpmlkem|tlsmlkemonly)
^godebug\b|//go:debug\s+tls
xcaddy build|caddyserver/caddy/v2
FROM\s+caddy(:|@|\s)
```

Certificates and keys (report paths only, never open key files):

```
\btls\s+\S+\.(pem|crt)\s+\S+\.(pem|key)
on_demand|ask\s+https?://
```

## Known pitfalls

- **A custom `curves` list switches off the defaults.** `curves x25519 secp256r1` means no ML-KEM at all. The same applies to `tls_curves` on a `reverse_proxy` transport.
- **Caddy's curve names lag behind Go.** With Go 1.26+, the defaults also include `SecP256r1MLKEM768` and `SecP384r1MLKEM1024`. The Caddyfile `curves` list only lets you name `x25519mlkem768` (per docs checked 2026-12-11), so setting `curves` drops the NIST hybrids too. Leaving `curves` out is usually the best PQ configuration.
- **Old Go in a custom build.** `xcaddy` uses whatever Go is installed in the builder stage. A `golang:1.23` builder gives a Caddy without `X25519MLKEM768`. Check `build-info`, not the Caddy tag.
- **The `go` line in a wrapper module.** If you embed Caddy in your own Go module, a `go 1.23` directive keeps 1.23-era GODEBUG defaults (`tlsmlkem=0`) even on a newer toolchain.
- **TLS 1.2-only policies.** Hybrid groups exist only in TLS 1.3. `protocols tls1.2 tls1.2` disables them silently.
- **Upstream hops.** `reverse_proxy https://backend` is a TLS client. It gets PQ only if the backend offers a hybrid group. An OpenResty or app server behind Caddy on bookworm (OpenSSL 3.0) negotiates classical. Record the edge and the origin hop as separate findings.
- **Middleboxes.** A hybrid ClientHello is about 1 KB larger. Old proxies or firewalls between Caddy and upstreams can stall on it. Go 1.24 documents `tlsmlkem=0` as the escape hatch; treat it as temporary and add `TODO(pqc)`.
- **On-demand TLS** (`on_demand`, `ask`) affects certificate issuance, not key exchange. Certificates stay classical (ECDSA/RSA) because public CAs issue no PQ WebPKI certificates yet. That is expected, not a finding to fix.

## Safe change patterns

- Prefer **deleting** a `curves` / `tls_curves` line over editing it. Go's defaults are hybrid-first with classical fallback.
- If a list must stay (compliance), put `x25519mlkem768` first and keep `x25519` and `secp256r1` for classical clients.
- Upgrade Caddy by bumping the image tag or the `xcaddy` version **and** the builder's Go version together. Then re-run `caddy build-info` in the built image.
- Never add `tls_insecure_skip_verify` to work around an upstream handshake issue. Fix the upstream, or keep the classical fallback.
- Validate before shipping: `caddy validate --config <file>` (or `caddy adapt`) in CI or locally.
- PQ-only (`curves x25519mlkem768` + `protocols tls1.3`) is a policy choice for internal hops whose clients you control. Never do it on a public edge without asking.

## Stable facts

- Caddy v2.10.0 release notes: "Caddy now supports the standardized `x25519mlkem768` cryptographic group by default"; from then on Caddy supports only the latest minor Go version — https://github.com/caddyserver/caddy/releases/tag/v2.10.0 (verified 2026-12-11)
- Caddyfile `tls` → `curves` accepts `x25519mlkem768` (PQC), `x25519`, `secp256r1`, `secp384r1`, `secp521r1`; docs say "It is recommended to not change the defaults" — https://caddyserver.com/docs/caddyfile/directives/tls (verified 2026-12-11)
- `reverse_proxy` http transport has `tls_curves`, with the same five values, for upstream connections — https://caddyserver.com/docs/caddyfile/directives/reverse_proxy (verified 2026-12-11)
- Go 1.24: `X25519MLKEM768` on by default when `Config.CurvePreferences` is nil; `GODEBUG=tlsmlkem=0` reverts; the order of `CurvePreferences` is ignored — https://go.dev/doc/go1.24 (verified 2026-12-11)
- Go 1.26: `SecP256r1MLKEM768` and `SecP384r1MLKEM1024` on by default; `tlssecpmlkem=0` disables them — https://go.dev/doc/go1.26 (verified 2026-12-11)
