# Go

Scope: Go services and CLIs using `crypto/tls`, `crypto/*`, `golang.org/x/crypto` (incl. `ssh`), JWT libraries, and common DB/HTTP clients built on `crypto/tls`.

## Detect

- `go.mod`: the `go` directive (language version, which also selects **GODEBUG defaults**), the `toolchain` line, `godebug` blocks, and requires: `golang.org/x/crypto`, `github.com/golang-jwt/jwt/v5`, `github.com/go-jose/go-jose/v4`, `github.com/lestrrat-go/jwx/v3`, `github.com/cloudflare/circl`, `github.com/jackc/pgx/v5`, `github.com/redis/go-redis/v9`, `go.mongodb.org/mongo-driver`.
- `go.sum` for exact module versions; `vendor/modules.txt` if vendored.
- `//go:debug` lines in `main` packages; `GODEBUG=` in Dockerfiles, k8s manifests, systemd units, CI.
- `Dockerfile*`: `FROM golang:<ver>` build stage (the toolchain decides crypto behavior; the runtime image only matters if cgo/BoringCrypto is used). `GOEXPERIMENT=boringcrypto`, `GOFIPS140`, `CGO_ENABLED`.

## Measure

```sh
go version                                   # local toolchain
go version -m ./path/to/binary | head -20    # toolchain + module versions + build settings baked into a binary
go version -m ./bin/app | grep -E 'GODEBUG|DefaultGODEBUG|GOEXPERIMENT|GOFIPS140|-tags'
go list -m golang.org/x/crypto github.com/golang-jwt/jwt/v5 2>/dev/null
go env GOTOOLCHAIN GOFIPS140
```

Negotiated group from a real handshake (prints `X25519MLKEM768` on success):

```sh
d=$(mktemp -d) && cat > "$d/main.go" <<'EOF'
package main
import ("crypto/tls";"fmt";"os")
func main(){c,err:=tls.Dial("tcp",os.Args[1]+":443",&tls.Config{});if err!=nil{panic(err)};fmt.Println(c.ConnectionState().Version==tls.VersionTLS13,c.ConnectionState().CurveID);c.Close()}
EOF
(cd "$d" && go run main.go example.com)
```

Running that probe with the project's own `tls.Config` construction (copy the helper) shows the effect of its `CurvePreferences`. For servers: `openssl s_client -connect host:443 -groups X25519MLKEM768 </dev/null 2>&1 | grep -i 'group'` (OpenSSL 3.5+ client), or `check_tls.sh`.

## Primary sources

- Release notes per version: https://go.dev/doc/go1.24, https://go.dev/doc/go1.26, https://go.dev/doc/go1.27 (and any newer `go1.NN`). Search `crypto/tls`, `crypto/mlkem`, `crypto/mldsa`, `crypto/hpke`, `GODEBUG`.
- GODEBUG history: https://go.dev/doc/godebug. Search `tlsmlkem`, `tlssecpmlkem`; it explains how the `go` line in `go.mod` selects defaults.
- Package docs: https://pkg.go.dev/crypto/tls (`CurveID`, `CurvePreferences`), https://pkg.go.dev/crypto/mlkem, https://pkg.go.dev/crypto/mldsa, https://pkg.go.dev/crypto/hpke.
- FIPS 140-3 module: https://go.dev/doc/security/fips140. Question: which PQ groups/algorithms are allowed under `fips140=on` / `only` for the project's Go version?
- x/crypto ssh: https://pkg.go.dev/golang.org/x/crypto/ssh and https://github.com/golang/crypto/blob/master/ssh/common.go (`defaultKexAlgos`). Which `x/crypto` tag first shipped `mlkem768x25519-sha256`?
- golang-jwt: https://github.com/golang-jwt/jwt/releases. Is ML-DSA (PR #561, merged to main 2026-12-04) in a tagged release yet? go-jose and lestrrat-go/jwx: check release notes for `ML-DSA` / `AKP`.
- Driver TLS: pgx, go-redis, mongo-driver accept a `*tls.Config`; research only if they set `CurvePreferences` themselves.

## Crypto-use grep patterns

TLS overrides:

```
CurvePreferences|tls\.CurveP(256|384|521)|tls\.X25519\b|MinVersion|MaxVersion|CipherSuites|InsecureSkipVerify|tlsmlkem|tlssecpmlkem|go:debug|GODEBUG|PreferServerCipherSuites|GetConfigForClient
```

Asymmetric keys and signatures:

```
rsa\.(GenerateKey|SignPKCS1v15|SignPSS|EncryptOAEP|DecryptOAEP|EncryptPKCS1v15)|ecdsa\.(GenerateKey|Sign|Verify)|ed25519\.|ecdh\.(P256|P384|X25519)|x509\.(CreateCertificate|ParsePKCS1|ParsePKCS8|MarshalPKCS8)|crypto/dsa|elliptic\.
```

PQ already in use (record as "already post-quantum"):

```
crypto/mlkem|crypto/mldsa|crypto/hpke|X25519MLKEM768|SecP256r1MLKEM768|SecP384r1MLKEM1024|MLKEM1024|cloudflare/circl/(kem|sign)
```

JWT/JOSE:

```
jwt\.SigningMethod(RS|PS|ES|EdDSA)|jwt\.WithValidMethods|ParseWithClaims|jose\.(RS|PS|ES|EdDSA)|jwk\.|kid
```

SSH:

```
ssh\.(Dial|NewClientConn|ClientConfig|ServerConfig)|KeyExchanges|HostKeyAlgorithms|InsecureIgnoreHostKey
```

Symmetric / legacy (inventory only):

```
aes\.NewCipher|cipher\.NewGCM|chacha20poly1305|hmac\.New|crypto/md5|crypto/sha1|crypto/des|crypto/rc4|bcrypt|argon2|scrypt
```

## Known pitfalls

- **`CurvePreferences` set ⇒ no PQ default.** Since Go 1.24 the hybrid is on only when `CurvePreferences` is nil. Any explicit list (often `[]tls.CurveID{tls.CurveP256, tls.X25519}` copied from old hardening guides) silently removes it. Order in the list is ignored since 1.24; only membership counts.
- **`go.mod` `go` line selects GODEBUG defaults.** A module whose `go` line is below 1.24 can build with a new toolchain and still get older defaults for some settings; check `go version -m` `DefaultGODEBUG` on the binary. Explicit `tlsmlkem=0` / `tlssecpmlkem=0` in `//go:debug`, `go.mod` `godebug`, or env turns hybrids off.
- **The build toolchain decides, not the runtime image.** A distroless or alpine runtime doesn't change crypto; the Go version that compiled the binary does. Rebuild to pick up changes.
- **cgo/BoringCrypto/FIPS builds** (`GOEXPERIMENT=boringcrypto`, `GOFIPS140`, `fips140=only`) can restrict available groups and algorithms. Measure the actual binary.
- **x/crypto/ssh**: a pinned `Config.KeyExchanges` (common in hardened code) drops `mlkem768x25519-sha256`. Old `x/crypto` versions don't have it at all.
- **ML-DSA in tokens/certs is new (Go 1.27).** Peers on other stacks may not verify it. Signatures are large (ML-DSA-65: 3309 bytes), so check header and cookie limits.
- **Large ClientHello** can trigger timeouts against buggy servers (https://tldr.fail/). The 1.24 notes name `tlsmlkem=0` as the escape hatch; prefer fixing or allow-listing the peer over turning it off globally.

## Safe change patterns

- **Upgrade the toolchain** (and the `go` line, deliberately) to get hybrid TLS by default (1.24+), NIST-curve hybrids (1.26+), ML-DSA (1.27+). Rebuild, run tests, run the handshake probe against outbound and inbound endpoints.
- **Delete `CurvePreferences`** unless there's a written reason. If one is needed, include the hybrids and keep a classical fallback: `[]tls.CurveID{tls.X25519MLKEM768, tls.X25519, tls.CurveP256}`; for CNSA-leaning profiles add `tls.SecP384r1MLKEM1024` (1.26+).
- **Per-peer workaround instead of global off:** if one legacy peer breaks, give that client its own `tls.Config` with an explicit classical list, comment it with the reason and a removal date, and keep the default elsewhere.
- **SSH:** update `golang.org/x/crypto`, leave `KeyExchanges` nil so the default list (ML-KEM hybrid first) applies; verify against an OpenSSH 10+ server.
- **App-level PQ:** prefer `crypto/hpke` with a PQ hybrid KEM (1.26+) over hand-combining `crypto/mlkem` with ECDH. If a custom combiner is unavoidable, isolate it in the crypto module and mark `SECURITY-REVIEW(pqc)`.
- **JWT:** keep HS256 for first-party tokens. For asymmetric ones, add `jwt.WithValidMethods` allow-lists and `kid` now. Adopt ML-DSA only once your JWT library ships it in a tagged release and all verifiers accept it (readers first, signers last).

## Stable facts

- Go 1.24: `X25519MLKEM768` supported and enabled by default when `Config.CurvePreferences` is nil; `GODEBUG tlsmlkem=0` reverts; `X25519Kyber768Draft00` removed; `CurvePreferences` order is ignored; new `crypto/mlkem` (ML-KEM-768/1024) — https://go.dev/doc/go1.24 (verified 2026-12-11)
- Go 1.26: hybrid `SecP256r1MLKEM768` and `SecP384r1MLKEM1024` enabled by default (disable via `CurvePreferences` or `tlssecpmlkem=0`); new `crypto/hpke` (RFC 9180) incl. PQ hybrid KEMs — https://go.dev/doc/go1.26 (verified 2026-12-11)
- Go 1.27 (Aug 2026): new `crypto/mldsa` (FIPS 204); `crypto/x509` supports ML-DSA keys and signatures; `crypto/tls` supports ML-DSA signatures in TLS 1.3 (`MLDSA44/65/87`); `MLKEM1024` key exchange can be enabled via `CurvePreferences`; explicit hybrids in `CurvePreferences` now override `tlsmlkem=0`/`tlssecpmlkem=0` — https://go.dev/doc/go1.27 (verified 2026-12-11)
- `golang.org/x/crypto/ssh` lists `mlkem768x25519-sha256` first in its default key exchanges (master; added 2025-04-11) — https://github.com/golang/crypto/blob/master/ssh/common.go (verified 2026-12-11)
- golang-jwt: ML-DSA signing methods (Go 1.27+) merged to main 2026-12-04 (PR #561) but not in the latest tag v5.4.0 (2026-11-30) — https://github.com/golang-jwt/jwt/releases (verified 2026-12-11)
- Official `golang:latest`/`golang:1` image tags point at 1.27.5; the Linux variant is trixie-based — https://github.com/docker-library/official-images/blob/master/library/golang (verified 2026-12-11)
