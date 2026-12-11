# Datastores: PostgreSQL, MySQL/MariaDB, MongoDB, Redis/Valkey

Scope: TLS between apps and databases/caches (server side and client driver side), managed database services, and encryption at rest including client-side field encryption.

Two questions per datastore. (1) **In transit:** does the server's linked TLS library offer a hybrid group, does its config pin a classical list, and does the client driver offer the hybrid too? Both ends must agree. (2) **At rest:** AES data encryption is fine. The question is how the data keys are wrapped (RSA vs. symmetric KMS key) and how the app reaches the KMS.

## Detect

- Docker/compose/Helm: `image: postgres:<tag>`, `mysql:`, `mariadb:`, `mongo:`, `redis:`, `valkey/valkey:`, `bitnami/*`; tag suffixes reveal the base (`-bookworm`, `-trixie`, `-alpine`).
- Server config: `postgresql.conf`, `pg_hba.conf` (`hostssl`), `my.cnf`/`mysqld.cnf`, `mongod.conf` (`net.tls`), `redis.conf`/`valkey.conf` (`tls-*`), `OPENSSL_CONF` env.
- Client config: `config/database.yml`, `mongoid.yml`, `DATABASE_URL`/`REDIS_URL`/`MONGODB_URI` patterns in `.env.example`, `settings.py`, `application.yml`, `knexfile`, Prisma `schema.prisma`.
- Drivers in lockfiles: `pg`, `mysql2`, `trilogy`, `mongo`/`mongoid`, `redis`/`redis-client`/`hiredis`; `psycopg`, `asyncpg`, `pymongo`, `redis-py`; `pgx`, `go-redis`, `mongo-go-driver`; `node-postgres`, `mysql2`, `mongodb`, `ioredis`; JDBC drivers.
- Managed services in IaC: `aws_db_instance`, `aws_rds_cluster`, `aws_elasticache_*`, `mongodbatlas_*`, `google_sql_database_instance`, `azurerm_postgresql_*`. These live **outside the repo**: record them, don't measure them.

## Measure

Local containers only, unless the user approves a live check.

```sh
docker run --rm postgres:<tag> sh -c 'postgres --version; openssl version; ldd "$(command -v postgres)" | grep -E "libssl|libcrypto"'
psql -XAt -c 'SHOW server_version' -c 'SHOW ssl_library' -c 'SHOW ssl_groups'   # PG < 18: SHOW ssl_ecdh_curve
mysql -e "SHOW VARIABLES LIKE 'version'; SHOW VARIABLES LIKE '%tls%'; SHOW STATUS LIKE 'Tls_key_exchange_algorithm'"
mongod --version                       # Build Info includes "openssl": running / compiled
mongosh --quiet --eval 'db.adminCommand({buildInfo:1}).openssl'
docker run --rm redis:<tag> sh -c 'redis-server --version; openssl version 2>/dev/null; ldd "$(command -v redis-server)" | grep ssl'
valkey-cli CONFIG GET 'tls-*'          # or redis-cli; shows tls-groups/tls-protocols if supported
```

- Handshake checks (approval): `check_tls.sh db-host:5432 --starttls postgres`, `check_tls.sh db-host:3306 --starttls mysql`. MongoDB and Redis/Valkey use direct TLS, so use `check_tls.sh host:27017` / `host:6380`.
- Client side: measure the app runtime's TLS library (see the stack recipe: Ruby `OpenSSL::OPENSSL_LIBRARY_VERSION`, Go version, Node `process.versions.openssl`, Python `ssl.OPENSSL_VERSION`). libpq-based drivers (`pg`, `psycopg`) use the libpq/OpenSSL in the app image.
- A running server keeps the library it loaded at start. After an OpenSSL upgrade, measure only after a restart.

## Primary sources

- PostgreSQL connection settings: https://www.postgresql.org/docs/current/runtime-config-connection.html (`ssl_groups`, `ssl_min_protocol_version`); release notes for the detected major version. Research: does the detected PG version accept `X25519MLKEM768` in `ssl_groups`? Is there a libpq client-side groups option?
- MySQL PQC: https://dev.mysql.com/doc/refman/26.7/en/post-quantum-crytpography-ssl.html; release notes of the detected series. Research whether 8.4 LTS / 9.x community builds have any PQ path.
- MariaDB: https://mariadb.com/kb/ (search "ssl", "TLS groups", "ML-KEM"). Unverified today, so treat it as an open question.
- MongoDB TLS: https://www.mongodb.com/docs/manual/core/security-transport-encryption/ and `net.tls` options. Research: does the detected version expose a groups setting? Which TLS library do the Windows/macOS builds use?
- Redis TLS: https://github.com/redis/redis/blob/unstable/TLS.md and release notes (search `tls-groups`). Valkey: https://valkey.io/blog/secure-your-clients-with-pqc/ and Valkey release notes.
- Client-side encryption: MongoDB CSFLE / Queryable Encryption docs (KMS providers, key vault). Research which KMS provider and CMK type the project uses.
- Managed services: AWS RDS/Aurora/ElastiCache TLS docs, MongoDB Atlas docs, Google Cloud SQL docs. Research whether the provider's endpoint negotiates a hybrid group. See `cloud-and-cdn.md`.

## Crypto-use grep patterns

Transport settings:

```
\bssl_groups\b|\bssl_ecdh_curve\b|\bssl_min_protocol_version\b
\btls_kex\b|\bforce_pqc\b|\buse_pqc_sign\b|\btls_version\b|\bssl_cipher\b
\btls-(groups|protocols|ciphers|ciphersuites|port)\b
net\.tls|tlsMode|requireTLS|disabledProtocols|opensslCipherConfig
```

Weakened verification (findings, today and later):

```
sslmode=(disable|allow|prefer)\b
tlsInsecure|tlsAllowInvalid(Certificates|Hostnames)|ssl_cert_reqs\s*=\s*(ssl\.)?CERT_NONE
verify_mode.*VERIFY_NONE|rejectUnauthorized:\s*false|InsecureSkipVerify:\s*true
redis://[^\s"']+@[^\s"'/]+
```

Encryption at rest and key wrapping:

```
pgp_pub_(encrypt|decrypt)|pgp_sym_(encrypt|decrypt)|pgcrypto
autoEncryption|ClientEncryption|encryptedFields(Map)?|keyVaultNamespace|kmsProviders|bypassAutoEncryption
innodb_encrypt|keyring_\w+|default_table_encryption|data_encryption
kms_key_id|kmsKeyId|storage_encrypted|encryption_at_rest
```

## Known pitfalls

- **PostgreSQL pins classical groups by default.** The documented `ssl_groups` default is `X25519:prime256v1`. On OpenSSL 3.5, then, expect a classical handshake until `ssl_groups` explicitly includes the hybrid. Measure it, don't assume. Before 18.0 the setting was `ssl_ecdh_curve` with a single value; research whether a hybrid is possible there at all.
- **MySQL needs a new series.** PQ key exchange is documented for MySQL 26.7+ built with OpenSSL 3.5+, TLS 1.3 only. `force_pqc=ON` rejects classical clients, so treat it as a policy decision.
- **Images decide the library.** `postgres:<n>-bookworm` links OpenSSL 3.0 (no ML-KEM); `-trixie` links 3.5. The same applies to `redis`, `mongo`, and Bitnami images. Measure the tag that is deployed.
- **The client side counts too.** A hybrid-capable server and a client on OpenSSL 3.0, Go < 1.24, or a JDK without hybrid TLS still negotiate classical.
- **Valkey/Redis config pins.** `tls-groups` (Valkey 9.2.2+, Redis unstable) or a `Groups =` line in an `OPENSSL_CONF` file override OpenSSL's defaults. A classical list drops ML-KEM; the `DEFAULT` keyword hits CVE-2026-2673 on OpenSSL 3.5.0–3.5.5 and 3.6.0–3.6.1, fixed in 3.5.6 and 3.6.2 (see `nginx-openresty.md`).
- **No TLS at all is the bigger finding.** `sslmode=disable` or plaintext `redis://` across a network is a classical problem today. Report it first, separately from PQ.
- **pgcrypto `pgp_pub_*` is public-key (RSA/ElGamal) encryption at rest.** Data encrypted this way stays exposed to harvest-now-decrypt-later. `pgp_sym_*` (symmetric) is fine.
- **CSFLE / Queryable Encryption.** Field data uses AES-256 data keys; the data keys are wrapped by a customer master key in a KMS (AWS/GCP/Azure/KMIP/local). Symmetric KMS wrapping is fine. Check whether the CMK wrap is RSA-based and whether the KMS endpoint's TLS offers a hybrid. Never open the local master key file.
- **TDE / disk encryption** (InnoDB keyring, Atlas encryption at rest, RDS `storage_encrypted`) is AES under a KMS key. It is usually fine. The research question is the KMS key type and how keys are imported or wrapped.

## Safe change patterns

- Order: upgrade the server image/library → add the hybrid to the server's group list **with classical groups kept** → upgrade clients → verify with `check_tls.sh --starttls ...` from a classical client and a PQ client.
- PostgreSQL (once research confirms support): `ssl_groups = 'X25519MLKEM768:X25519:prime256v1'`, then reload, then check. Never remove `prime256v1`/`X25519` while unknown clients connect.
- Valkey/Redis: test with `CONFIG SET` at runtime first, persist in the config file only after clients pass, and keep the classical fallback.
- Don't flip `force_pqc`, `COMPLIANCE`-style flags, or TLS-1.3-only on shared databases without the user's decision and a client inventory.
- At rest: never re-encrypt data as a side effect. A move away from `pgp_pub_*` or RSA-wrapped keys is a planned job (readers accept old and new, writers switch, then backfill). See `data-at-rest.md`.
- Managed services: write findings and the provider question into `QUANTUM_SAFE.md`; don't change cloud settings.

## Stable facts

- PostgreSQL `ssl_groups` default is `X25519:prime256v1`; before 18.0 the setting was `ssl_ecdh_curve` and accepted only a single value; X25519 must be removed in OpenSSL FIPS mode — https://www.postgresql.org/docs/current/runtime-config-connection.html (verified 2026-12-11, PG 19 docs)
- MySQL PQC applies when built with OpenSSL 3.5.0+, TLS 1.3 only; `force_pqc` default OFF; `tls_kex` empty selects the default list (PQC-capable plus classical); `use_pqc_sign` off by default; negotiated group in status `Tls_key_exchange_algorithm` — https://dev.mysql.com/doc/refman/26.7/en/post-quantum-crytpography-ssl.html (verified 2026-12-11)
- Valkey: `tls-groups` is new in 9.2.2; older versions can use `OPENSSL_CONF` with `Groups =`; every official Valkey image 7.2 through unstable ships OpenSSL 3.5 — https://valkey.io/blog/secure-your-clients-with-pqc/ (verified 2026-12-11)
- Redis: `tls-groups` added on unstable (PR #15556, merged around Aug 2026) — https://github.com/redis/redis/issues/15625 (secondary, re-verify against a Redis release)
- MongoDB on Linux uses the system OpenSSL and has no groups setting, so it negotiates `X25519MLKEM768` with OpenSSL 3.5+ — https://goodtls.com/mongodb (secondary, re-verify in MongoDB docs)
