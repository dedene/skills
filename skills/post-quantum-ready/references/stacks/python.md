# Python

Scope: CPython apps and services (Django, Flask, FastAPI, workers); `ssl`, pyca/cryptography, JWT/JOSE libraries.

## Detect
- Runtime pin: `.python-version`, `.tool-versions`, `pyproject.toml` `requires-python`, `runtime.txt`, `FROM python:` in Dockerfiles.
- Locked packages: `uv.lock`, `poetry.lock`, `Pipfile.lock`, `requirements*.txt`, `pdm.lock`. Look for `cryptography`, `pyopenssl`, `PyJWT`, `authlib`, `python-jose`, `jwcrypto`, `paramiko`, `asyncssh`, `requests`/`urllib3`, `httpx`, `aiohttp`, `psycopg`, `asyncpg`, `pymongo`, `redis`.

## Measure
- `python -c "import ssl, sys; print(sys.version); print(ssl.OPENSSL_VERSION)"`: the OpenSSL that `ssl` is linked against. This decides TLS defaults, not the Python version.
- `python -c "import cryptography; print(cryptography.__version__)"` and `python -c "from cryptography.hazmat.backends.openssl.backend import backend; print(backend.openssl_version_text())"`: pyca wheels bundle their own OpenSSL, which can differ from `ssl`'s.
- In containers, run the same commands with `docker run --rm <image> python -c ...` on an image already present.
- Python 3.15+: after a test handshake, `SSLSocket.group()` returns the negotiated group.

## Primary sources
- https://docs.python.org/3/whatsnew/ (search `ssl`, `set_groups`, OpenSSL requirements); https://docs.python.org/3/library/ssl.html
- https://cryptography.io/en/latest/changelog/ (search `ML-KEM`, `ML-DSA`, `SLH-DSA`, `wheels to be compiled with OpenSSL`)
- PyJWT / authlib / jwcrypto changelogs: does the exact version support `ML-DSA-*` / `AKP` (RFC 9964)? As of this writing PyJWT's changelog does not mention them.
- Distro or image release notes for the OpenSSL version a system Python links against.

## Crypto-use grep patterns
```
# TLS overrides
set_ecdh_curve\(|set_groups\(|set_ciphers\(|OP_NO_TLSv1_3|maximum_version|verify_mode\s*=\s*ssl\.CERT_NONE|check_hostname\s*=\s*False|verify\s*=\s*False
# Asymmetric keys
rsa\.generate_private_key|ec\.generate_private_key|ed25519|x25519|load_pem_private_key|RSA\.generate|from Crypto\.PublicKey
# JWT / JOSE
jwt\.(encode|decode)\(|algorithms\s*=|RS256|ES256|EdDSA|JsonWebKey|jwk
# Encryption at rest / KEM-shaped code
Fernet|AESGCM|ChaCha20Poly1305|OAEP|hybrid|encapsulate|mlkem|mldsa
# Legacy hashes and pre-standard names
hashlib\.(md5|sha1)\(|kyber|dilithium|sphincs|pqcrypto|oqs
```

## Known pitfalls
- `ctx.set_ecdh_curve("prime256v1")` narrows key exchange to one classical curve on a server context, which removes the PQ hybrid.
- Two OpenSSLs in one process: `ssl` may link a distro OpenSSL 3.0 while pyca/cryptography bundles 3.5+/4.x. Measure both.
- Before 48.0, pyca/cryptography ML-KEM/ML-DSA only worked against AWS-LC/BoringSSL builds, not the official wheels.
- `verify=False` / `CERT_NONE` added "to make a handshake work" hides the real failure. Treat it as a finding.
- Pure-Python PQ packages (`kyber-py`, `dilithium-py`) are educational, not production.

## Safe change patterns
- Prefer upgrading the image or Python build so `ssl` links OpenSSL 3.5+ over code changes.
- Delete narrowing `set_ecdh_curve` calls. On 3.15+, if a list is required, use `set_groups("X25519MLKEM768:X25519:...")` and keep a classical fallback.
- Guard PQ primitives with an availability check (`ImportError`/`UnsupportedAlgorithm`) and a test that fails loudly when the backend lacks them.
- Leave HS256 JWTs, Django/Flask signing (HMAC), and argon2/bcrypt password hashing alone.

## Stable facts
- Python 3.15.0 was released 9 Oct 2026 and adds `SSLContext.set_groups()`, `get_groups()` and `SSLSocket.group()`; `set_groups` takes the OpenSSL group-list format — https://docs.python.org/3.15/library/ssl.html, https://www.python.org/downloads/release/python-3150/ (verified 2026-12-11)
- pyca/cryptography 47.0.0 (2026-04-24) added ML-KEM/ML-DSA for AWS-LC/BoringSSL builds only; 48.0.0 (2026-05-04) enabled them with OpenSSL 3.5+, including official wheels; 49.0.0 added X.509 signing/loading with ML-DSA; 50.0.0 permits ML-DSA in X.509 verification by default; 51.0.0 (2026-12-01) adds `ssh-mldsa44-ed25519` keys and wheels with OpenSSL 4.1.1; no SLH-DSA through 51.x — https://cryptography.io/en/latest/changelog/ (verified 2026-12-11)
