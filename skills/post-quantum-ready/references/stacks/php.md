# PHP

Scope: PHP apps (Laravel, Symfony, WordPress, plain PHP-FPM); ext/openssl, ext/curl, ext/sodium, JWT libraries.

## Detect
- Runtime: `composer.json` `require.php` and `config.platform.php`, `.tool-versions`, `FROM php:` tags (note the Debian/Alpine suffix, e.g. `-bookworm`, `-alpine3.22`).
- `composer.lock`: `firebase/php-jwt`, `lcobucci/jwt`, `web-token/jwt-framework`, `phpseclib/phpseclib`, `paragonie/*`, `league/oauth2-server`, `guzzlehttp/guzzle`, `symfony/http-client`, `defuse/php-encryption`, `laravel/passport`.
- TLS termination: usually nginx, Apache, Caddy or a load balancer in front of PHP-FPM. Look for those configs; they decide inbound PQ, not PHP.

## Measure
- `php -r 'echo OPENSSL_VERSION_TEXT, PHP_EOL;'` (the library ext/openssl was built against) and `php -i | grep -iE "openssl|curl|libsodium"` (runtime library versions).
- `php -r 'print_r(curl_version());'`: libcurl and its TLS backend (`ssl_version`) for outbound HTTP.
- In containers: `docker run --rm <image> php -i | grep -i openssl` on an image already present.
- Inbound: measure the terminator (see the infra recipes), not PHP.

## Primary sources
- https://github.com/php/php-src/issues/22862 (PQC tracking issue) and linked PRs (`groups` stream-context option, PQ key generation, KEM API); https://www.php.net/ChangeLog-8.php
- https://curl.se/changes.html (search `ML-KEM`, `X25519MLKEM768`, `--curves`/`CURLOPT_SSL_EC_CURVES`)
- JWT library changelogs (firebase/php-jwt, lcobucci/jwt, web-token/jwt-framework): RFC 9964 `ML-DSA-*` support?
- Docker official `php` image tags and their base distro's OpenSSL version.

## Crypto-use grep patterns
```
# TLS overrides
verify_peer'\s*=>\s*false|verify_peer_name'\s*=>\s*false|CURLOPT_SSL_VERIFY(PEER|HOST)|CURLOPT_SSL_EC_CURVES|ecdh_curve|'groups'\s*=>|crypto_method|'verify'\s*=>\s*false
# Asymmetric keys
openssl_pkey_new|OPENSSL_KEYTYPE_(RSA|EC|DSA)|openssl_sign|openssl_public_encrypt|openssl_seal|phpseclib3\\Crypt\\(RSA|EC)
# JWT / JOSE
JWT::(encode|decode)|new Key\(|RS256|ES256|EdDSA|Sha256|Signer\\(Rsa|Ecdsa)
# Encryption at rest
openssl_encrypt|sodium_crypto_(box|secretbox|aead)|Crypt::encrypt|APP_KEY
# Legacy hashes
\bmd5\(|\bsha1\(|crc32\(|mcrypt_
```

## Known pitfalls
- The PHP version says little: the OpenSSL that ext/openssl and libcurl link (distro or image) decides outbound PQ TLS.
- `ecdh_curve` in a stream context, or `CURLOPT_SSL_EC_CURVES`, narrows groups to classical curves.
- `verify_peer => false` and `CURLOPT_SSL_VERIFYPEER => 0` are common "fixes"; treat them as findings, never as the change.
- Laravel `APP_KEY` encryption and HS256 tokens are symmetric. Not a quantum issue.
- `openssl_seal`/`openssl_public_encrypt` with RSA protect data at rest with a quantum-vulnerable wrapper.

## Safe change patterns
- Move the image to a base with OpenSSL 3.5+, then measure outbound handshakes from inside the container.
- Remove explicit curve lists rather than replacing them. If one is required, keep `X25519MLKEM768` first plus a classical fallback.
- Fix inbound PQ at the TLS terminator (Caddy, nginx, load balancer), not in PHP.
- For PQ signatures, wait for the JWT library to support RFC 9964. Mark the gap `TODO(pqc)` instead of hand-rolling.

## Stable facts
- php-src issue #22862 (PQC support) is open with label `Status: Requires RFC`; per the thread, with OpenSSL 3.5+ ext/openssl can already load ML-DSA/SLH-DSA PEM keys, sign/verify, and complete an X25519MLKEM768 handshake, but has no PQ key generation constant or KEM API yet — https://github.com/php/php-src/issues/22862 (verified 2026-12-11; capability claims are contributor statements, re-verify against the running build)
- firebase/php-jwt latest is v7.3.0 (Dec 2026); its release notes don't mention ML-DSA — https://github.com/firebase/php-jwt/releases (verified 2026-12-11)
