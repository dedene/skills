# Offline baseline (dated 2026-12-11)

**Use only when research is impossible; label every fact taken from here "baseline, not re-verified".** Local measurement still beats this table. "PQ hybrid TLS by default" means `X25519MLKEM768` is offered/preferred without config, as long as nothing overrides the group list.

Confidence: **primary** = the component's own docs/release notes; **inferred** = follows from the linked library, no component-specific source; **open** = not verified, research before use.

| Component | PQ hybrid TLS by default from | Source | Verified |
|---|---|---|---|
| OpenSSL | 3.5.0 (8 Apr 2025): default key shares `X25519MLKEM768` + `X25519` | https://openssl-library.org/news/openssl-3.5-notes/ | 2026-12-11, primary |
| BoringSSL | open: reportedly on by default since a Jul 2026 commit; check the pinned commit's default group list | https://boringssl.googlesource.com/boringssl/ | open |
| AWS-LC | open: check release notes for default client groups | https://github.com/aws/aws-lc/releases | open |
| Go `crypto/tls` | 1.24, when `Config.CurvePreferences` is nil (`GODEBUG=tlsmlkem=0` turns it off) | https://go.dev/doc/go1.24 | 2026-12-11, primary |
| Node.js | 22.20.0 LTS (official builds bundle OpenSSL 3.5.2); 24.x from 24.5.0 (secondary) | https://nodejs.org/en/blog/release/v22.20.0 | 2026-12-11, primary for 22.20.0; inferred default via OpenSSL |
| JDK (SunJSSE) | 27 (GA 15 Sep 2026, JEP 527); Oracle JDK 25.0.5 backport (20 Oct 2026); 21/17 not yet | https://inside.java/2026/05/17/quality-heads-up/, https://www.oracle.com/java/technologies/javase/25-0-5-relnotes.html | 2026-12-11, primary (25.0.5 via snippet) |
| Bouncy Castle JSSE | 1.87 (11 Nov 2026) | https://www.bouncycastle.org/resources/new-release-bouncy-castle-java-1-87/ | 2026-12-11, primary |
| .NET `SslStream` | open: uses the OS stack (OpenSSL on Linux, SChannel on Windows, Apple on macOS); expect Linux to follow OpenSSL 3.5+, unverified | https://learn.microsoft.com/en-us/dotnet/core/whats-new/dotnet-10/libraries | open |
| rustls | 0.23.27 with default features and aws-lc-rs; 0.23.48 regardless of features; *ring* provider never | https://github.com/rustls/rustls/releases | 2026-12-11, primary |
| Python `ssl` | Python linked against OpenSSL ≥ 3.5 (check `ssl.OPENSSL_VERSION`) | https://docs.python.org/3/whatsnew/3.15.html | 2026-12-11, inferred |
| Ruby `openssl` | Ruby linked against OpenSSL ≥ 3.5 (check `OpenSSL::OPENSSL_LIBRARY_VERSION`) | — | inferred |
| Erlang/OTP `ssl` | 29.0 (28.3+ supports it, not preferred) | https://www.erlang.org/doc/apps/ssl/standards_compliance.html | 2026-12-11, primary |
| Caddy | 2.10.0 (21 Apr 2025), built with Go 1.24+; unless `curves` is set | https://github.com/caddyserver/caddy/releases/tag/v2.10.0 | 2026-12-11, primary via snippet |
| nginx / OpenResty | built against OpenSSL ≥ 3.5, unless `ssl_ecdh_curve` is set | — | inferred |
| OpenSSH (SSH, not TLS) | 10.0 (9 Apr 2025): `mlkem768x25519-sha256` default KEX | https://www.openssh.org/releasenotes.html | 2026-12-11, primary |

**Distribution OpenSSL** (system packages; images may differ, so measure):

| Distro release | OpenSSL | Source | Verified |
|---|---|---|---|
| Debian 13 trixie | 3.5.x (3.5.10-1~deb13u1) | https://packages.debian.org/search?keywords=openssl&searchon=names&exact=1&suite=all&section=all | 2026-12-11, primary |
| Debian 12 bookworm | 3.0.x (no PQ default) | same | 2026-12-11, primary |
| Ubuntu 26.04 resolute | 3.5.x (3.5.5-1ubuntu3.8) | https://launchpad.net/ubuntu/+source/openssl | 2026-12-11, primary |
| Ubuntu 24.04 noble | 3.0.x (no PQ default) | same | 2026-12-11, primary |
| Alpine 3.22 | 3.5.x (3.5.10-r0) | https://pkgs.alpinelinux.org/packages?name=openssl&branch=v3.22&repo=main&arch=x86_64 | 2026-12-11, primary |
| Alpine 3.21 | 3.3.x (no PQ default) | https://pkgs.alpinelinux.org/packages?name=openssl&branch=v3.21&repo=main&arch=x86_64 | 2026-12-11, primary |

Newer releases (Debian forky 3.6.x, Ubuntu 26.10 4.0.x, Alpine edge) also ship OpenSSL ≥ 3.5. Ubuntu 25.04/25.10 and Alpine 3.23+ were not checked.
