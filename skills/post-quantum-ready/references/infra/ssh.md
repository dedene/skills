# SSH

Scope: SSH key exchange and signatures: OpenSSH servers and clients (deploy hosts, bastions, Git over SSH, SFTP), `sshd_config`/`ssh_config` pinning, and SSH client libraries inside apps and tooling (net-ssh/Capistrano, paramiko/Fabric/Ansible, `golang.org/x/crypto/ssh`, russh, JSch, SSH.NET).

Key exchange matters most: a recorded SSH session can be decrypted later if the kex was classical. OpenSSH 10.0+ already prefers the hybrid `mlkem768x25519-sha256` by default, so most findings are old versions or pinned `KexAlgorithms` lines. Signatures (host and user keys) only need to resist forgery at connection time, so they are a later, optional phase. **Never generate, rotate, or delete user or host keys from the skill.**

## Detect

- Config: `sshd_config`, `sshd_config.d/*.conf`, `ssh_config`, `.ssh/config` snippets checked into repos, Ansible `templates/sshd_config.j2`, cloud-init `ssh_*` keys, Packer/Dockerfiles that `sed` sshd settings.
- Versions: Dockerfile/OS base (`debian:bookworm` → OpenSSH 9.2, `trixie` → 10.0), `apt-get install openssh-*`, Alpine/Ubuntu release, macOS for developer clients.
- Libraries in lockfiles: `net-ssh`, `net-scp`, `net-sftp`, `capistrano`, `sshkit`, `ed25519`, `bcrypt_pbkdf` (Ruby); `paramiko`, `fabric`, `asyncssh`, `ansible-core` (Python); `golang.org/x/crypto` (Go, check the version in `go.mod`); `ssh2`, `node-ssh` (Node); `russh` (Rust); `com.github.mwiede:jsch`, `sshd-core` (JVM); `SSH.NET` (.NET); `phpseclib`.
- Git over SSH: `git@` remotes, CI deploy keys, Argo CD/Flux SSH repo URLs, Gitea/GitLab/Forgejo self-hosted SSH servers (each with its own SSH implementation).
- Key files: report path and label only (`-----BEGIN OPENSSH PRIVATE KEY-----`, `ssh-ed25519 AAAA...` public lines). Never print contents.

## Measure

Local and read-only. Commands that connect to a real host need the bundled approval.

```sh
ssh -V                                   # client version
sshd -V 2>&1 | head -1                   # newer OpenSSH only; else: dpkg -s openssh-server | grep Version
ssh -Q kex                               # kex methods this client supports
ssh -Q key-sig                           # signature algorithms (look for ssh-mldsa44-ed25519)
ssh -G <host> | grep -i -E '^(kexalgorithms|hostkeyalgorithms|pubkeyacceptedalgorithms|warnweakcrypto)'   # effective client config, no connection
sudo sshd -T 2>/dev/null | grep -i -E '^(kexalgorithms|hostkeyalgorithms|warnweakcrypto)'                  # effective server config, no connection
docker run --rm <image> sh -c 'ssh -V; ssh -Q kex'
go list -m golang.org/x/crypto           # Go modules
python -c 'import paramiko; print(paramiko.__version__)'
gem list net-ssh
```

- Negotiated kex (approval, against a host you own): `ssh -vv -o BatchMode=yes <host> exit 2>&1 | grep -E 'kex: algorithm|host key algorithm'`. Since OpenSSH 10.1 the client also warns when the kex is not post-quantum.
- Server view without connecting out: with OpenSSH 10.6+, `WarnWeakCrypto` makes sshd log clients that use non-PQ kex. Grep the logs for it if the user shares them.

## Primary sources

- OpenSSH release notes: https://www.openssh.com/releasenotes.html. Search "mlkem", "post-quantum", "mldsa", "WarnWeakCrypto", "KexAlgorithms".
- Man pages for the measured version: `ssh_config(5)`, `sshd_config(5)` (list syntax with `+`, `-`, `^` prefixes; defaults list), https://man.openbsd.org/.
- RFC 10042 (ML-KEM hybrid SSH kex): https://www.rfc-editor.org/rfc/rfc10042.
- Distro versions: https://packages.debian.org/ (openssh-server), Ubuntu Launchpad, Alpine packages. Backports can change the answer.
- Libraries: paramiko changelog https://www.paramiko.org/changelog.html; Go x/crypto history (`ssh.KeyExchangeMLKEM768X25519`), proposal https://github.com/golang/go/issues/76281; net-ssh https://github.com/net-ssh/net-ssh (CHANGES.txt, PR #1005, `net-ssh-ext`); russh, JSch (mwiede), Apache MINA SSHD, SSH.NET, phpseclib changelogs.
- Open questions to research per run: Has net-ssh released ML-KEM kex, and does it need `net-ssh-ext` or a Ruby `openssl` gem with ML-KEM? Which libssh version (used by many tools) supports `mlkem768x25519-sha256`? Does the Git host (GitHub, GitLab, self-hosted) offer it? Do `mlkem768nistp256-sha256` / `mlkem1024nistp384-sha384` exist in the detected implementation (needed for FIPS/CNSA profiles)?

## Crypto-use grep patterns

Kex and algorithm pinning:

```
^\s*(KexAlgorithms|HostKeyAlgorithms|PubkeyAcceptedAlgorithms|PubkeyAcceptedKeyTypes|CASignatureAlgorithms|Ciphers|MACs)\b
^\s*WarnWeakCrypto\b
mlkem768x25519-sha256|mlkem768nistp256-sha256|mlkem1024nistp384-sha384|sntrup761x25519-sha512
curve25519-sha256|diffie-hellman-group(14|16|18)-sha(256|512)|ecdh-sha2-nistp
```

Library configuration:

```
kex:\s*\[|:kex\s*=>|append_all_supported_algorithms
disabled_algorithms|get_security_options\(\)\.kex|preferred_kex
KeyExchanges:|ssh\.Config\{|ssh\.KeyExchange\w+
HostKeyCallback:\s*ssh\.InsecureIgnoreHostKey|StrictHostKeyChecking\s*(=|\s)\s*no|verify_host_key:\s*:never|AutoAddPolicy
```

Keys (labels only):

```
-----BEGIN (OPENSSH|RSA|DSA|EC) PRIVATE KEY-----
^(ssh-(rsa|dss|ed25519|mldsa44-ed25519)|ecdsa-sha2-nistp\d+|sk-ssh-ed25519@openssh\.com)\s
```

## Known pitfalls

- **Hardening guides pin classical kex.** A `KexAlgorithms curve25519-sha256,...` line copied from an older guide or ssh-audit run removes ML-KEM even on OpenSSH 10.x. The same goes for explicit `KeyExchanges` in Go x/crypto/ssh and `kex:` arrays in net-ssh.
- **Both ends must support it.** bookworm's OpenSSH 9.2 has only `sntrup761x25519-sha512` (a PQ hybrid, but not the NIST ML-KEM one). A 10.x client to a 9.2 server negotiates sntrup761, and to anything older, classical. Report sntrup761 as "PQ hybrid (non-NIST)", not as classical.
- **App libraries lag OpenSSH.** Capistrano deploys go through net-ssh, Ansible through paramiko or the system `ssh` binary, Go tools through x/crypto/ssh. Each needs its own version check.
- **Old Go modules.** x/crypto/ssh ML-KEM needs a new enough `golang.org/x/crypto` and Go 1.24+ (it uses `crypto/mlkem`).
- **Never weaken host verification** (`StrictHostKeyChecking no`, `InsecureIgnoreHostKey`, `AutoAddPolicy`) to get a connection through after a change.
- **Experimental ML-DSA names changed.** OpenSSH 10.4's experimental composite signature had an `@openssh.com` name; 10.6 dropped the suffix, so keys made with the experimental version must be regenerated. Don't build on pre-10.6 PQ host keys.
- **ML-DSA keys are not a kex fix.** Rotating to `ssh-mldsa44-ed25519` does nothing for harvest-now-decrypt-later. Do the kex first; signatures can wait until clients broadly support them.
- **Large key exchange messages.** Hybrid kex adds about 1–2 KB. Rarely an issue, but old middleboxes or embedded SSH servers (network gear, appliances) may misbehave. Keep classical fallback for them and record a `TODO(pqc)`.

## Safe change patterns

- Prefer upgrading OpenSSH (or the base image) over editing config: 10.0+ defaults are already hybrid-first.
- If a `KexAlgorithms` line must stay, put `mlkem768x25519-sha256` first and keep `sntrup761x25519-sha512` and `curve25519-sha256` for older peers. Alternatively, prepend with the `^` syntax if the measured version's man page supports it. Validate with `sshd -t` before any reload; never restart sshd remotely without the user, because a broken config can lock everyone out.
- Libraries: bump the library, then remove custom kex lists or add the ML-KEM method in front; keep classical fallback; test against both an OpenSSH 10.x and an older server.
- Host keys: adding an `ssh-mldsa44-ed25519` host key *alongside* existing keys is an optional later step for 10.6+ fleets. Propose it, don't do it. Never touch user keys or `authorized_keys`.
- Leave `WarnWeakCrypto` at its default (on). It is the cheapest fleet-wide signal for classical kex.

## Stable facts

- OpenSSH 9.9 (2024-09-19) added `mlkem768x25519-sha256`, available by default; 9.0 (2022-04-08) made `sntrup761x25519-sha512@openssh.com` the default — https://www.openssh.com/releasenotes.html (verified 2026-12-11)
- OpenSSH 10.0 (2025-04-09) uses `mlkem768x25519-sha256` by default for key agreement — https://www.openssh.com/releasenotes.html (verified 2026-12-11)
- OpenSSH 10.1 (2025-10-06): ssh warns when a non-post-quantum kex is negotiated, controlled by `WarnWeakCrypto` (default on); 10.6 adds `WarnWeakCrypto` to sshd, logging clients using non-PQ kex — https://www.openssh.com/releasenotes.html (verified 2026-12-11)
- OpenSSH 10.6 (2026-10-06) enables `ssh-mldsa44-ed25519` (experimental `@openssh.com` keys from 10.4 must be regenerated); 10.6p2 (2026-11-05) also allows it as a CA signature algorithm — https://www.openssh.com/releasenotes.html (verified 2026-12-11)
- RFC 10042 (Aug 2026) defines `mlkem768nistp256-sha256`, `mlkem1024nistp384-sha384`, `mlkem768x25519-sha256` — https://www.rfc-editor.org/rfc/rfc10042 (verified 2026-12-11)
- Debian openssh-server: bookworm 9.2p1, bookworm-backports 10.0p1, trixie 10.0p1, forky 10.6p2 — https://packages.debian.org/search?keywords=openssh-server&searchon=names&exact=1&suite=all&section=all (verified 2026-12-11)
- paramiko 5.1.0 (2026-10-17) adds `mlkem768x25519-sha256`, enabled automatically and preferred when `cryptography` exposes ML-KEM (OpenSSL 3.5+, AWS-LC, or BoringSSL) — https://www.paramiko.org/changelog.html (verified 2026-12-11)
- `golang.org/x/crypto/ssh` supports `mlkem768x25519-sha256` from v0.38.0, enabled by default unless `KeyExchanges` is set without it — https://github.com/golang/go/issues/76281 (secondary: maintainer comment seen via search excerpt, re-verify)
