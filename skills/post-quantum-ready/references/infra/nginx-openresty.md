# nginx and OpenResty

Scope: nginx and OpenResty as a TLS edge, origin, or reverse proxy: server-side TLS, upstream (`proxy_ssl_*`) TLS, and Lua cosocket TLS.

nginx implements no key exchange of its own. PQ support is decided by the **OpenSSL it is linked against at runtime**, plus any group list in the config. nginx's default `ssl_ecdh_curve auto` uses OpenSSL's built-in list. So with OpenSSL 3.5+ and no override, hybrid `X25519MLKEM768` is already on.

## Detect

- Config: `nginx.conf`, `conf.d/*.conf`, `sites-*/*`, `*.conf` under `nginx/`, `openresty/`, `conf/`; templates (`*.conf.template`, `*.conf.j2`, `*.conf.erb`); Helm values and ConfigMaps that embed nginx config.
- Dockerfiles: `FROM nginx:<tag>`, `FROM nginxinc/nginx-unprivileged`, `FROM openresty/openresty:<tag>` (the tag suffix names the base distro: `-bookworm`, `-trixie`, `-alpine`, `-jammy`, `-noble`...), `apt-get install nginx|openresty`, `--with-openssl=` source builds.
- Base distro: `FROM debian:bookworm|trixie`, `-slim` variants, Ubuntu/Alpine releases. For nginx from distro packages, the distro decides the OpenSSL version.
- Related: Kubernetes ingress-nginx (see `kubernetes.md`), F5 NGINX Ingress, Kong/APISIX (both OpenResty-based, often with their own OpenSSL build).

## Measure

```sh
nginx -V 2>&1 | grep -i -E 'openssl|boringssl|libressl|aws-lc'
openresty -V 2>&1 | grep -i openssl
docker run --rm <image> nginx -V 2>&1 | grep -i ssl
docker run --rm <image> sh -c 'openssl version; ls /usr/local/openresty/openssl3* 2>/dev/null'
docker inspect --format '{{json .Config.Labels}}' <image>   # docker-openresty sets resty_openssl_* labels
docker run --rm <image> cat /etc/os-release | grep VERSION_CODENAME
nginx -T 2>/dev/null | grep -n -E 'ssl_ecdh_curve|ssl_conf_command|ssl_protocols|proxy_ssl_'
```

- `nginx -V` prints "built with OpenSSL X" and, if it differs, "running with OpenSSL Y". **The running version is the one that counts.**
- OpenResty usually bundles its own OpenSSL (e.g. `/usr/local/openresty/openssl3`), so the system `openssl version` can be misleading. Trust `openresty -V`.
- `nginx -T` dumps the merged config, including includes, without changing anything.
- Live check (needs approval): `check_tls.sh host:443`. To see what clients negotiate in production, add `$ssl_curve` (nginx 1.21.5+, OpenSSL 3.0+) to a log format. That is a proposed change, not a measurement step.

## Primary sources

- nginx SSL module: https://nginx.org/en/docs/http/ngx_http_ssl_module.html (`ssl_ecdh_curve`, `ssl_conf_command`, `$ssl_curve`); upstream TLS: https://nginx.org/en/docs/http/ngx_http_proxy_module.html (`proxy_ssl_*`; check per version whether a group/curve directive exists for upstreams); stream module equivalents.
- nginx changes: https://nginx.org/en/CHANGES. Search "curve", "groups", "OpenSSL 3.5", "ML-KEM".
- OpenResty announcements: https://openresty.org/en/ann-<version>.html and changelogs. Each says which OpenSSL version is bundled. Docker images: https://github.com/openresty/docker-openresty (CHANGELOG lists OpenSSL bumps per image revision).
- OpenSSL: https://openssl-library.org/news/openssl-3.5-notes/ and the 3.6/4.x notes; vulnerabilities: https://openssl-library.org/news/vulnerabilities/; group list syntax (tuples, keyshare markers): `SSL_CTX_set1_groups_list` in https://docs.openssl.org/3.5/man3/.
- Debian package versions: https://packages.debian.org/search?keywords=openssl&searchon=names&exact=1&suite=all&section=all.
- Open questions to research per run: Does the bundled OpenSSL of the exact OpenResty release/image revision contain the CVE-2026-2673 fix? Does a vendor build (Kong, APISIX, nginx Plus) link OpenSSL 3.5+ or another library?

## Crypto-use grep patterns

Group and protocol overrides:

```
\bssl_ecdh_curve\b
\bssl_conf_command\s+(Groups|Curves|Ciphersuites|MinProtocol)
\bssl_protocols\b
\bssl_ciphers\b
^\s*(Groups|Curves)\s*=
\bDEFAULT\b.*(MLKEM|X25519|prime256v1|secp)
```

Upstream TLS:

```
\bproxy_ssl_(protocols|ciphers|conf_command|verify|trusted_certificate|server_name)\b
\b(grpc|uwsgi)_ssl_\w+
\blua_ssl_(protocols|verify_depth|trusted_certificate)\b
ssl_verify\s*=\s*false|:sslhandshake\([^)]*false
```

Certificates and keys (paths only):

```
\bssl_certificate(_key)?\b
\bssl_stapling\b|\bssl_trusted_certificate\b
```

## Known pitfalls

- **A pinned curve list.** `ssl_ecdh_curve X25519:prime256v1:secp384r1` (common in Mozilla-generator configs and hardening guides) drops ML-KEM even on OpenSSL 3.5. So does `ssl_conf_command Groups ...` and a `Groups =` line in an `OPENSSL_CONF` file.
- **The `DEFAULT` keyword (CVE-2026-2673).** On OpenSSL 3.5.0–3.5.5 and 3.6.0–3.6.1, a server group list that interpolates `DEFAULT` loses its tuple structure. The server may then skip the HelloRetryRequest and settle on X25519 with a client that sent only a classical keyshare, even though both support `X25519MLKEM768`. It is fixed in 3.5.6 and 3.6.2. The built-in default list and fully explicit lists are not affected. Prefer `auto` or an explicit list over `DEFAULT:...`.
- **Debian bookworm vs trixie.** bookworm ships OpenSSL 3.0.x, which has no ML-KEM, so a distro nginx on bookworm cannot do PQ whatever the config says. trixie ships 3.5.x. A multi-stage build can mix them: e.g. a trixie app image behind a `-bookworm` OpenResty stage.
- **OpenResty's bundled OpenSSL lags or leads the distro.** OpenResty 1.27.1.2 bundled 3.4.1 (no ML-KEM). 1.29.2.1 moved to 3.5.5 and 1.31.1.1 to 3.5.6. Docker image revisions may bump OpenSSL separately from the OpenResty version. Always measure the image you actually run.
- **Built vs running OpenSSL.** A binary built against 3.0 but loading a 3.5 `libssl` at runtime (or the reverse) shows up in `nginx -V`. Report the running one. A process loads its libraries at start, so after a library upgrade the server needs a restart before it is measured.
- **Upstream hops stay classical.** `proxy_pass https://...` is an OpenSSL client. It offers OpenSSL's default groups, but the result depends on the upstream. Record edge and upstream as separate hops.
- **TLS 1.2 only.** `ssl_protocols TLSv1.2;` disables hybrids. nginx's default (since 1.23.4) is `TLSv1.2 TLSv1.3`.
- **Never "fix" an upstream by disabling verification** (`proxy_ssl_verify off`, `lua_ssl_verify_depth 0`, cosocket `sslhandshake(..., false)`).

## Safe change patterns

- Best fix: remove `ssl_ecdh_curve` (default `auto`) once OpenSSL is 3.5+. If a list must stay, write it explicitly with the hybrid first and classical groups after, e.g. `ssl_ecdh_curve X25519MLKEM768:X25519:prime256v1:secp384r1;`. Group names are accepted only if the linked OpenSSL knows them, so test with `nginx -t` in the target image.
- Upgrade the library first, then touch config. Moving the image from bookworm to trixie, or bumping OpenResty to a release with OpenSSL 3.5.6+, often needs no config change at all.
- Run `nginx -t` (or `openresty -t`) inside the built image after every change, then a handshake check that a classical-only client still connects.
- Keep `ssl_protocols TLSv1.2 TLSv1.3` on public edges unless the user decides otherwise. Hybrids apply to TLS 1.3 clients; TLS 1.2 clients keep working.
- Change one hop at a time (edge, then origin/upstream), each with its own check.

## Stable facts

- nginx `ssl_ecdh_curve` default is `auto`; `auto` "instructs nginx to use a list built into the OpenSSL library" (since 1.11.0); `ssl_protocols` default `TLSv1.2 TLSv1.3` (TLSv1.3 default since 1.23.4); `$ssl_curve` needs nginx 1.21.5+ and OpenSSL 3.0+ — https://nginx.org/en/docs/http/ngx_http_ssl_module.html (verified 2026-12-11)
- OpenSSL 3.5.0 added ML-KEM, ML-DSA, and SLH-DSA; default supported groups "include and prefer hybrid PQC KEM groups"; default keyshares are `X25519MLKEM768` and `X25519` — https://openssl-library.org/news/openssl-3.5-notes/ (verified 2026-12-11)
- CVE-2026-2673 (Low, 13 Mar 2026): TLS 1.3 server may choose an unexpected group when its group list uses `DEFAULT`; affects 3.5.0–3.5.5 and 3.6.0–3.6.1; fixed in 3.5.6 and 3.6.2; FIPS modules and 3.4 and older not affected — https://openssl-library.org/news/vulnerabilities-3.5/ (verified 2026-12-11)
- Debian openssl: bookworm 3.0.x (3.0.22-1~deb12u2 in security), trixie 3.5.x (3.5.10-1~deb13u1), forky 3.6.5 — https://packages.debian.org/search?keywords=openssl&searchon=names&exact=1&suite=all&section=all (verified 2026-12-11)
- OpenResty 1.29.2.1 upgraded bundled OpenSSL from 3.4.1 to 3.5.5 (nginx core 1.29.2) — https://openresty.org/en/ann-1029002001.html (verified 2026-12-11)
- OpenResty 1.31.1.1 bundles OpenSSL 3.5.6 (nginx core 1.31.1) — https://openresty.org/en/ann-1031001001.html (secondary: seen via search excerpt of the official page, re-verify)
