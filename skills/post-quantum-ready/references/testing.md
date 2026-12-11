# Testing and verification

## Contents
- Baseline
- Tests for every crypto change
- TLS checks
- SSH checks
- Size and compatibility checks
- Rollout monitoring

## Baseline

Before the first change, run the project's test command (CI config is the best source: `.github/workflows`, `Makefile`, `package.json` scripts, `bin/rails test` / `bundle exec rspec`, `go test ./...`). Record totals and the names of tests already failing. After each change, compare; the run is green when no previously passing test fails.

If the suite needs service containers or takes long, ask before running it (it's in the assess-mode approval bundle). No tests around a crypto path you will change → write characterization tests first.

## Tests for every crypto change

- **Round trip:** encrypt→decrypt, encapsulate→decapsulate, sign→verify with the new algorithm.
- **Old data still works:** a fixture made by the **old** code (throwaway test key, committed under a fixtures path) still decrypts or verifies through the new path.
- **Fail closed:** unknown algorithm ID, disallowed algorithm, wrong key ID → error, never fallback.
- **Tamper:** flipped bit in ciphertext, tag, KEM ciphertext, header/AAD or signature → fails.
- **New outputs carry the new ID.**
- **Capability check:** startup or test fails clearly if the runtime lacks the algorithm, so an old image can't silently downgrade.
- **Size:** outputs fit the column, header, cookie or message they go into.

Never commit real keys. Test keys are generated in the test or committed as clearly labelled fixtures.

## TLS checks

```bash
bash <skill-dir>/scripts/check_tls.sh example.com                       # public endpoint, port 443
bash <skill-dir>/scripts/check_tls.sh localhost:8443                    # local dev server
bash <skill-dir>/scripts/check_tls.sh db.internal --starttls postgres   # STARTTLS protocols: postgres mysql smtp imap ldap
bash <skill-dir>/scripts/check_tls.sh example.com --profile cnsa        # test SecP384r1MLKEM1024 instead
```

It reports the group the server picks for the local OpenSSL's default offer, whether a PQ-only offer succeeds, and whether a classical-only client still connects. Target after migration: PQ offer succeeds and classical still succeeds (exit 0). It needs OpenSSL 3.5+ locally and exits 2 with instructions otherwise. Live handshakes against real hosts need the user's approval in assess mode.

Manual equivalent:

```bash
openssl s_client -connect host:443 -servername host -groups X25519MLKEM768 -brief </dev/null
# look for: Negotiated TLS1.3 group: X25519MLKEM768
```

Browsers: Chrome DevTools → Security panel shows the key exchange for the page.

### Measuring without touching real hosts

When live handshakes aren't approved, a loopback test inside images that are already local still gives `measured` evidence:

```bash
docker run --rm --pull=never --network none -v "$PWD/conf:/conf:ro" <terminator-image> sh -c '<start the server with the repo config and a throwaway cert>; openssl s_client -connect 127.0.0.1:443 -groups X25519MLKEM768 -brief </dev/null'
```

Run it with the repo's config before and after a change. Record which image tag you used; a different flavour of the same tag (alpine vs bookworm) can link a different OpenSSL, so say so in the ledger. Never mount real keys; generate the throwaway cert inside the container.

## SSH checks

```bash
ssh -v -o BatchMode=yes user@host exit 2>&1 | grep 'kex: algorithm'   # needs approval: live host
ssh -Q kex                                                              # local client support
sshd -t -f path/to/sshd_config                                          # syntax check of a repo config
```

## Size and compatibility checks

- **DB columns** that hold keys, signatures or ciphertext headers: `VARCHAR(255)` won't fit ML-DSA or ML-KEM outputs. Write the widening migration; the user runs it.
- **HTTP:** cookies (~4 KB each), proxy header buffers, signed URL lengths.
- **Messages:** queue and gRPC size limits, JWTs in query strings.
- **Handshake size:** a PQ ClientHello is larger (over 1 KB more) and may span packets; some middleboxes and old servers mishandle that. If one peer fails only with PQ, keep the fallback and document the peer; don't remove PQ globally.
- **Performance:** ML-KEM and ML-DSA are fast. SLH-DSA signing is slow; keep it off hot paths.

## Rollout monitoring

PQ changes fail in production in ways tests don't show (middleboxes, old clients). Recommend, in the report:

- Log the negotiated group where the terminator can (nginx `$ssl_curve`, Caddy access logs with TLS fields, ALB connection logs, Go `ConnectionState().CurveID`) and watch the share of hybrid handshakes.
- Canary first: one instance, one region or a percentage of traffic, then widen.
- Watch handshake error rates and client mix for a few days before removing anything classical.
