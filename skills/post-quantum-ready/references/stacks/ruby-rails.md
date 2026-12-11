# Ruby / Rails

Scope: MRI Ruby apps (Rails, Sinatra, Hanami, plain scripts), their outbound TLS clients, data-store drivers, auth/token gems, and Ruby deploy tooling (Capistrano/net-ssh).

## Detect

- `Gemfile`, `Gemfile.lock` (look at `openssl`, `net-ssh`, `net-ssh-ext`, `jwt`, `json-jwt`, `jose`, `webauthn`, `cose`, `ruby-saml`, `pg`, `mysql2`, `trilogy`, `redis-client`, `hiredis-client`, `redis`, `mongo`, `faraday`, `httparty`, `http`, `excon`, `typhoeus`, `devise`, `bcrypt`, `rotp`, `stripe`, `sidekiq`, `capistrano`, `sshkit`).
- `.ruby-version`, `.tool-versions`, `mise.toml`, `Gemfile` `ruby` line → Ruby version. The `openssl` gem is a default gem; if it's missing from `Gemfile.lock`, the version bundled with that Ruby is used.
- `Dockerfile*`, `compose*.yml`, `.github/workflows/*` → base image (`ruby:<ver>-bookworm|trixie|slim|alpine`), apt packages (`libssl-dev`, `openssl`).
- `config/credentials*.yml.enc`, `config/initializers/*`, `config/database.yml`, `config/cable.yml`, `config/sidekiq.yml`, `config/deploy*.rb` → where TLS options and keys are configured.

## Measure

Run in the same environment that serves traffic (the production image, not the dev laptop):

```sh
ruby -ropenssl -e 'puts OpenSSL::OPENSSL_LIBRARY_VERSION, OpenSSL::OPENSSL_VERSION, OpenSSL::VERSION'
# linked library at runtime | library compiled against | openssl gem version
docker run --rm <image> ruby -ropenssl -e 'puts OpenSSL::OPENSSL_LIBRARY_VERSION, OpenSSL::VERSION'
docker run --rm <image> sh -c 'cat /etc/os-release | head -3; openssl version'
bundle exec ruby -e 'require "net/ssh"; puts Net::SSH::Version::STRING; puts Net::SSH::Transport::Algorithms::DEFAULT_ALGORITHMS[:kex].first(3)'
```

Negotiated group of a real outbound handshake (openssl gem >= 4.0 has `SSLSocket#group`):

```sh
ruby -rnet/http -e 'h=Net::HTTP.new(ARGV[0],443); h.use_ssl=true; h.start{|c| s=c.instance_variable_get(:@socket).io; p [s.ssl_version, s.group]}' example.com
```

PQ primitives in the gem (an error on generate_key means that OpenSSL/gem combination can't do it):

```sh
ruby -ropenssl -e 'p OpenSSL::PKey::PKey.method_defined?(:encapsulate); k = OpenSSL::PKey.generate_key("ML-DSA-65"); puts "ML-DSA sign ok: #{k.verify(nil, k.sign(nil, "m"), "m")}"'
# don't `p` the key: #inspect/#oid raise on PQ keys even where they work
```

What each layer controls:
- **Linked OpenSSL library** (`OPENSSL_LIBRARY_VERSION`): which TLS groups exist at all and the default keyshares. OpenSSL 3.5+ defaults to `X25519MLKEM768`; 3.0.x has no ML-KEM.
- **openssl gem** (`OpenSSL::VERSION`): which Ruby APIs exist: `SSLContext#groups=` (renamed from `#ecdh_curves=`, which remains as an alias), `#sigalgs=`, `SSLSocket#group`, and whether ML-KEM/ML-DSA keys can be used from `OpenSSL::PKey`.
- Ruby version only matters through the gem it bundles and the OpenSSL it was built against.

## Primary sources

- ruby/openssl History.md: https://github.com/ruby/openssl/blob/master/History.md. Search for `groups`, `KEM`, `encapsulate`, `ML-DSA`, `OpenSSL 3.5`, `OpenSSL 4.0`.
- ruby/openssl releases: https://github.com/ruby/openssl/releases. Is there a release after 4.0.2 that includes PR #1062 (EVP_PKEY KEM operations)?
- RubyGems versions API: `https://rubygems.org/api/v1/versions/<gem>/latest.json`.
- net-ssh CHANGES.txt: https://github.com/net-ssh/net-ssh/blob/master/CHANGES.txt. Search for `mlkem`, `kex`, `net-ssh-ext`. Also https://github.com/net-ssh/net-ssh-ext.
- Debian OpenSSL per suite: https://sources.debian.org/src/openssl/ and https://packages.debian.org/search?keywords=openssl. Alpine: https://pkgs.alpinelinux.org/packages?name=openssl.
- Official Ruby image tags and their Debian base: https://github.com/docker-library/official-images/blob/master/library/ruby.
- JWT/JOSE gems: https://github.com/jwt/ruby-jwt (CHANGELOG), https://github.com/nov/json-jwt, https://github.com/potatosalad/ruby-jose. Question: does any release support `ML-DSA-44/65/87` (RFC 9964, `kty: AKP`)?
- WebAuthn: https://github.com/cedarcode/webauthn-ruby and its `cose` dependency https://github.com/cedarcode/cose-ruby. Question: are COSE ML-DSA algorithm IDs registered?
- ruby-saml: https://github.com/SAML-Toolkits/ruby-saml (CHANGELOG). Mainly to confirm which XMLDSig algorithms are accepted.
- Drivers: pg (https://github.com/ged/ruby-pg, TLS is done by libpq), redis-client (https://github.com/redis-rb/redis-client, `ssl_params`), mongo (https://github.com/mongodb/mongo-ruby-driver, `ssl_*` options).

## Crypto-use grep patterns

TLS overrides (each one can silently remove the hybrid group):

```
ecdh_curves\s*=|\.groups\s*=|set_params\(|ssl_params|ssl_context|SSLContext\.new|ssl_version|min_version|max_version|ciphers\s*=|VERIFY_NONE|verify_mode|OPENSSL_CONF|SSL_CERT_FILE
```

Asymmetric keys and signatures:

```
OpenSSL::PKey::(RSA|EC|DSA|DH)|PKey\.generate_key|PKey\.read|\.sign\(|\.verify\(|private_encrypt|public_decrypt|public_encrypt|X509::Certificate|X509::Request|ssh-rsa|ssh-ed25519|ecdsa-sha2
```

JWT/JOSE/SAML/WebAuthn:

```
JWT\.(encode|decode)|algorithm:\s*['"](RS|PS|ES|Ed)|JSON::JWT|JOSE::JW[KST]|kid|jwks|OneLogin::RubySaml|idp_cert|certificate_fingerprint|WebAuthn\.configure|algorithms\s*=|COSE::
```

Encryption at rest and symmetric (inventory only; usually fine):

```
encrypts\s+:|ActiveRecord::Encryption|MessageEncryptor|MessageVerifier|signed_id|secret_key_base|Cipher\.new|aes-(128|256)|key_derivation|attr_encrypted|lockbox|Rails\.application\.credentials
```

Legacy hashes and weak bits:

```
Digest::(MD5|SHA1)|OpenSSL::Digest\.new\(['"](MD5|SHA1)|des-|rc4|bf-cbc|SSLv3|TLSv1(_1)?\b
```

Deploy/SSH:

```
Net::SSH\.start|kex:|host_key:|ssh_options|set :ssh_options|keys:\s*\[
```

## Known pitfalls

- **Old OpenSSL under a new Ruby.** A `ruby:*-bookworm` image links OpenSSL 3.0.x: no ML-KEM, whatever the Ruby or gem version. Moving to a trixie-based image (OpenSSL 3.5.x) turns on hybrid TLS for outbound clients without code changes. Alpine and distro Rubies differ; measure.
- **Group/curve pins.** `ctx.ecdh_curves = "prime256v1:secp384r1"` or `ctx.groups = ...` (directly or via `set_params`, `ssl_params`, Faraday/HTTParty `ssl:` options, redis-client `ssl_params`) replaces OpenSSL's default list and drops `X25519MLKEM768`. Net::HTTP itself has no groups setter (its SSL attributes are ca/cert/ciphers/versions/verify), so Net::HTTP, Faraday's net_http adapter and HTTParty follow the OpenSSL defaults unless something sets `OPENSSL_CONF` or monkey-patches `SSLContext`.
- **`OPENSSL_CONF` / system `openssl.cnf` `Groups =` lines** override defaults process-wide; grep Dockerfiles and the image's `/etc/ssl/openssl.cnf`.
- **openssl gem: signatures yes, KEM not yet.** On gem 4.0.2 with OpenSSL 3.5.5 and 3.5.9 (measured 2026-12-11), `OpenSSL::PKey.generate_key("ML-DSA-65")` / `"SLH-DSA-SHA2-128s"` work, and so do `#sign(nil, data)`, `#verify(nil, sig, data)`, `#public_to_pem`, `#raw_public_key` and `PKey.read` round trips. `#oid` and `#inspect` raise `PKeyError` on these keys, so don't call `p key` when probing (that is what makes them look unsupported). `generate_key("ML-KEM-768")` works but `PKey#encapsulate`/`#decapsulate` don't exist in any release yet, so app-level ML-KEM is blocked on the gem. Never hand-roll ML-KEM via FFI or shell-outs to the `openssl` CLI. Having ML-DSA primitives doesn't make JWTs PQ: the JOSE gems and every verifier still need `ML-DSA-65` / `AKP` support.
- **net-ssh only offers ML-KEM when it can.** It advertises `mlkem768x25519-sha256` first only if OpenSSL >= 3.5 **and** either the gem has `PKey#decapsulate` or the `net-ssh-ext` gem is installed. Otherwise it silently falls back to curve25519/ECDH. A pinned `kex:` in `ssh_options` (Capistrano `set :ssh_options`) also removes it.
- **hiredis-client / native drivers** link their own OpenSSL (or the system one), not Ruby's. pg's TLS is negotiated by libpq, so measure libpq's OpenSSL, not Ruby's. The server usually decides the group; see `infra/datastores.md`.
- **JWT/WebAuthn/SAML can't go PQ from Ruby alone.** No mainstream Ruby JOSE gem supports ML-DSA yet (re-check). WebAuthn algorithms are decided by authenticators; `cose` 1.4.0 registers only ECDSA, EdDSA, RSA-PSS and HMAC. SAML signatures are decided by the IdP. Log these as "wait on ecosystem", not as code changes.
- **Large handshakes.** Hybrid ClientHellos are bigger (~1.2 KB extra keyshare). Old middleboxes and buggy servers may time out (see https://tldr.fail/). Test outbound hosts before rolling an image bump to production.

## Safe change patterns

- **Key exchange first, by upgrading the library.** Bump the base image to an OpenSSL 3.5+ distro (e.g. bookworm → trixie), rebuild native gems, re-run the test suite, then run the Measure probe against each outbound host. No app code change should be needed.
- **Remove pins instead of adding PQ names.** Delete `ecdh_curves=`/`groups=` overrides so OpenSSL defaults apply. If a pin is needed for compliance, list the hybrid first and keep a classical fallback: `ctx.groups = "X25519MLKEM768:X25519:prime256v1"`. Never use a list that only works on 3.5 in code that also runs on 3.0 hosts: guard with `OpenSSL::OPENSSL_LIBRARY_VERSION`.
- **Never disable verification** (`VERIFY_NONE`) to get past handshake failures caused by large ClientHellos; fix the peer or the middlebox.
- **SSH deploys:** upgrade to net-ssh >= 8.3.0, and add `net-ssh-ext` if the openssl gem lacks `decapsulate`. Leave `kex:` unset so the default list (hybrid first, classical after) applies. Verify on the server with `sshd -T | grep kex` and in the server log.
- **Symmetric Rails crypto: inventory, don't churn.** ActiveRecord::Encryption (AES-256-GCM), MessageEncryptor, MessageVerifier, signed/encrypted cookies, `secret_key_base`, Stripe/GitHub webhook HMAC-SHA256, Devise/bcrypt, rotp TOTP (HMAC-based) are not exposed to Shor. Record them as "fine". Only check where their keys are stored and transported (KMS, ENV over TLS).
- **Tokens:** keep HS256 for first-party tokens. For RS/ES/EdDSA tokens, add `kid`, alg allow-lists, and size headroom now, so an ML-DSA key can be added beside the classical one later (readers before writers). See `tokens-certs-signing.md`.
- **When a gem adds PQ support** (openssl KEM/ML-DSA, JWT ML-DSA), add it behind the crypto module with algorithm IDs, accept both on read, and switch writers last.

## Stable facts

- openssl gem 4.0.0 renamed `SSLContext#ecdh_curves=` to `#groups=` (old name kept as alias), added `SSLContext#sigalgs=`, `SSLSocket#group` and `#sigalg`; requires OpenSSL >= 1.1.1 — https://github.com/ruby/openssl/blob/master/History.md (verified 2026-12-11)
- The ruby/openssl changelog has no ML-KEM/ML-DSA/SLH-DSA entries through 4.0.2, the latest release (2026-05-13) — https://github.com/ruby/openssl/releases (verified 2026-12-11)
- Despite no changelog entry, gem 4.0.2 reaches ML-DSA and SLH-DSA through OpenSSL's generic EVP API: `PKey.generate_key("ML-DSA-65")`, `#sign(nil, m)`/`#verify(nil, sig, m)` and PEM round trips work on OpenSSL 3.5.5 and 3.5.9; `#oid`/`#inspect` raise; no `#encapsulate` — `ruby -ropenssl` probes on macOS (OpenSSL 3.5.5) and `ruby:4.0.10-trixie` (OpenSSL 3.5.9) (measured 2026-12-11)
- ruby/openssl PR #1062 "Add EVP_PKEY KEM operations" was merged 2026-06-22; it isn't in a released gem as of 4.0.2 — https://github.com/ruby/openssl/pull/1062 (verified 2026-12-11)
- net-ssh 8.3.0 (2026-12-08) adds `mlkem768x25519-sha256`, offered first when OpenSSL has ML-KEM (3.5+) and the openssl gem has `PKey#decapsulate`, or when the optional `net-ssh-ext` gem is installed — https://github.com/net-ssh/net-ssh/blob/master/CHANGES.txt (verified 2026-12-11)
- Debian bookworm ships OpenSSL 3.0.x (3.0.20-1~deb12u2); trixie ships 3.5.x (3.5.9-1~deb13u1) — https://sources.debian.org/src/openssl/ (verified 2026-12-11)
- The official `ruby:latest`/`ruby:4` image tags are trixie-based; `-bookworm` variants still exist — https://github.com/docker-library/official-images/blob/master/library/ruby (verified 2026-12-11)
- `cose` 1.4.0 (used by `webauthn` 3.5.2) registers ECDSA, EdDSA, RSA-PSS and HMAC algorithms only, no ML-DSA — https://github.com/cedarcode/cose-ruby/blob/master/lib/cose/algorithm.rb (verified 2026-12-11, source inspection)
