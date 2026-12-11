# JavaScript / Node.js

Scope: Node.js servers and CLIs, their TLS clients/servers, `node:crypto` and WebCrypto, JWT/JOSE libraries; brief notes on browsers, Bun, Deno and edge runtimes.

## Detect

- `package.json` (`engines.node`, deps: `jose`, `jsonwebtoken`, `node-jose`, `@peculiar/webcrypto`, `node-forge`, `@noble/post-quantum`, `undici`, `axios`, `got`, `node-fetch`, `pg`, `mysql2`, `ioredis`, `redis`, `mongodb`, `ssh2`, `@aws-sdk/*`), and lockfiles `package-lock.json`, `pnpm-lock.yaml`, `yarn.lock`, `bun.lock(b)`, `deno.json`/`deno.lock`.
- `.nvmrc`, `.node-version`, `.tool-versions`, `mise.toml`, Volta config in `package.json`.
- `Dockerfile*`: `FROM node:<ver>-<distro>`, `apt-get install nodejs` (distro Node often links the **system** OpenSSL), `oven/bun`, `denoland/deno`.
- Edge/serverless: `wrangler.toml`, `vercel.json`, `netlify.toml`, `serverless.yml`, Lambda runtime `nodejs20.x|22.x|24.x` in IaC.

## Measure

```sh
node -p 'process.version + " openssl=" + process.versions.openssl'
docker run --rm <image> node -p 'process.versions.openssl'
node -p 'require("tls").DEFAULT_ECDH_CURVE'   # "auto" = OpenSSL defaults
node -p 'require("crypto").getCurves().length; require("tls").getCiphers().length'
```

Negotiated group for a real outbound handshake:

```sh
node -e 'const s=require("tls").connect(443,process.argv[1],{servername:process.argv[1]},()=>{console.log(s.getProtocol(),JSON.stringify(s.getEphemeralKeyInfo()));s.end()})' example.com
# expect: TLSv1.3 {"type":"TLSGroup","name":"X25519MLKEM768"}
```

PQ primitives available in this exact binary (depends on Node version **and** the linked OpenSSL >= 3.5):

```sh
node -e 'const c=require("crypto");for(const t of ["ml-kem-768","ml-dsa-65","slh-dsa-sha2-128s"]){try{c.generateKeyPairSync(t);console.log(t,"ok")}catch(e){console.log(t,e.code||e.message)}}'
node -e 'console.log(typeof SubtleCrypto.supports==="function" && SubtleCrypto.supports("encapsulateKey","ML-KEM-768","AES-GCM"))'
```

## Primary sources

- Node release index with the bundled OpenSSL per release: https://nodejs.org/dist/index.json (field `openssl`).
- Release posts: https://nodejs.org/en/blog/release/v24.5.0, https://nodejs.org/en/blog/release/v22.20.0, and security releases https://nodejs.org/en/blog/vulnerability/.
- API docs with per-feature history: https://nodejs.org/docs/latest-v24.x/api/crypto.html, https://nodejs.org/docs/latest-v24.x/api/webcrypto.html, https://nodejs.org/docs/latest-v24.x/api/tls.html (`ecdhCurve`, `getEphemeralKeyInfo`). Swap `v24.x` for the project's major. Machine-readable: replace `.html` with `.json`.
- Migration notes: https://nodejs.org/en/blog/migrations/v22-to-v24 (OpenSSL security level changes).
- jose (panva): https://github.com/panva/jose/blob/main/CHANGELOG.md. Search `ML-DSA`, `AKP`.
- jsonwebtoken: https://github.com/auth0/node-jsonwebtoken. Question: any ML-DSA support? (No sign of it as of 9.0.3.)
- Bun: https://bun.sh/docs/runtime/nodejs-apis and release notes. Question: does Bun's BoringSSL offer `X25519MLKEM768` by default, and does `node:crypto` expose ML-KEM/ML-DSA?
- Deno: https://docs.deno.com/ and release notes. Questions: TLS stack (rustls) PQ default for `fetch`/`Deno.connectTls`; WebCrypto ML-KEM/ML-DSA?
- Edge (Cloudflare Workers, Vercel, Lambda@Edge): the platform terminates TLS. Research the platform's PQ status, not the JS code; see `infra/cloud-and-cdn.md`.
- Browsers: https://chromestatus.com (search "ML-KEM", "X25519MLKEM768", "WebCrypto ML-DSA") and Firefox/Safari release notes.

## Crypto-use grep patterns

TLS overrides:

```
ecdhCurve|DEFAULT_ECDH_CURVE|minVersion|maxVersion|secureProtocol|ciphers:|honorCipherOrder|rejectUnauthorized:\s*false|NODE_TLS_REJECT_UNAUTHORIZED|--tls-|--openssl-config|OPENSSL_CONF|new https?\.Agent|new Agent\(|createSecureContext
```

Asymmetric keys and signatures:

```
generateKeyPair(Sync)?\(\s*['"](rsa|ec|ed25519|x25519|dsa|dh)|createSign|createVerify|crypto\.(sign|verify)\(|publicEncrypt|privateDecrypt|diffieHellman|createECDH|createDiffieHellman|subtle\.(sign|verify|generateKey|deriveBits|deriveKey|importKey)|RSASSA|RSA-OAEP|RSA-PSS|ECDSA|ECDH|node-forge|pki\.rsa
```

JWT/JOSE:

```
jwt\.(sign|verify)|algorithms:\s*\[|algorithm:\s*['"](RS|PS|ES|Ed)|jwtVerify|SignJWT|createRemoteJWKSet|importJWK|importSPKI|importPKCS8|kid
```

Encryption at rest / symmetric (inventory; usually fine):

```
createCipheriv|createDecipheriv|aes-(128|256)-(gcm|cbc|ctr)|chacha20|scrypt|pbkdf2|argon2|bcrypt|createHmac|AES-GCM|wrapKey|unwrapKey
```

Legacy:

```
createHash\(['"](md5|sha1)['"]|des-|rc4|TLSv1(_1)?_method|SSLv3
```

## Known pitfalls

- **Node 20 and older bundle OpenSSL 3.0** (no ML-KEM). Node 22 got 3.5 only at 22.20.0; Node 24 at 24.5.0. A `node:22` image pinned to an older patch has no hybrid TLS.
- **Distro or custom builds** (`apt install nodejs`, RHEL/Alpine packages, `--shared-openssl`) use the system OpenSSL, whatever the Node version. Always read `process.versions.openssl` in the production image.
- **`ecdhCurve` overrides** (`ecdhCurve: 'prime256v1'`, `'P-256:P-384'`) on servers, agents, or DB/Redis client `tls:` options replace the TLSv1.3 group list and drop the hybrid. `'auto'` keeps OpenSSL defaults. `OPENSSL_CONF`/`--openssl-config` with a `Groups` line does the same process-wide.
- **Most PQ in Node is "Active development" (Stability 1.1).** WebCrypto ML-KEM/ML-DSA, `encapsulate`/`decapsulate` and raw key formats can still change. Wrap them behind the crypto module; don't spread direct calls.
- **PKCS#8 seed-less ML-DSA/ML-KEM keys stopped importing in 24.15.0** (WebCrypto). Store the seed form, or test imports on every Node bump.
- **Node 22.20.0 pinned OpenSSL security level 1** to avoid breaking users on the 3.5 bump; 24.x uses level 2. Moving 22 → 24 can reject short RSA/DH keys. That's unrelated to PQ, but it shows up in the same upgrade.
- **Browsers/edge:** the JS has no control over TLS groups; the browser or platform decides. Don't add client-side PQ "encryption" to compensate; fix the TLS terminator.
- **Large ClientHello** with the hybrid share can break old middleboxes and servers (https://tldr.fail/). Probe outbound hosts after upgrading.

## Safe change patterns

- **Key exchange: upgrade Node, not code.** Move to a Node line and patch that bundles OpenSSL 3.5+ (22.20+, 24.5+, 26.x), then run the handshake probe against every outbound host and the app's own TLS listener.
- **Remove `ecdhCurve` pins** or rewrite them hybrid-first with a classical fallback: `ecdhCurve: 'X25519MLKEM768:X25519:P-256'`. Guard on `process.versions.openssl` if the same code ships to older runtimes, since an unknown group name throws at context creation.
- **Never set `rejectUnauthorized: false`** or `NODE_TLS_REJECT_UNAUTHORIZED=0` to work around handshake failures.
- **JWT:** keep HS256 for first-party tokens. For asymmetric tokens, use `jose` (supports ML-DSA identifiers, RFC 9964, since 6.1.0) behind an alg allow-list. Publish the ML-DSA key in JWKS beside the classical one, upgrade verifiers first, signers last, and check header/token size limits (ML-DSA-65 signatures are ~3.3 KB).
- **App-level KEM/signatures** (only when the design needs them): use `node:crypto` ML-KEM/ML-DSA via the crypto module with algorithm IDs, feature-detect at startup, and fall back to (or combine with) classical where interop requires it. Mark custom combiners `SECURITY-REVIEW(pqc)`.
- **Symmetric stays:** AES-GCM, ChaCha20-Poly1305, HMAC, scrypt/argon2/bcrypt need no change.

## Stable facts

- Node 22.20.0 LTS (2025-09-24) bundles OpenSSL 3.5.2; earlier 22.x bundled 3.0.x — https://nodejs.org/en/blog/release/v22.20.0 (verified 2026-12-11)
- Node 24.5.0 (2025-07-31) is the first 24.x release distributed with OpenSSL 3.5 (3.5.1) — https://nodejs.org/en/blog/release/v24.5.0 (verified 2026-12-11)
- As of 2026-12-07 the latest 26.x, 24.x and 22.x releases bundle OpenSSL 3.5.10; Node 20's last release (20.20.2) bundles 3.0.19 — https://nodejs.org/dist/index.json (verified 2026-12-11)
- `node:crypto`: ML-DSA keys/signing added in 24.6.0, ML-KEM keys and `crypto.encapsulate`/`decapsulate` in 24.7.0, SLH-DSA in 24.8.0; PQ key types are footnoted as requiring OpenSSL 3.5 — https://nodejs.org/docs/latest-v24.x/api/crypto.html (verified 2026-12-11)
- WebCrypto: ML-KEM, ML-DSA and ChaCha20-Poly1305 added in 24.7.0, hybrid KEMs (`MLKEM768-X25519`, `MLKEM768-P256`, `MLKEM1024-P384`) in 24.22.0; marked Stability 1.1; no SLH-DSA in WebCrypto — https://nodejs.org/docs/latest-v24.x/api/webcrypto.html (verified 2026-12-11)
- TLS `ecdhCurve` sets the supported ECDH curves for TLS 1.2 and below and the supported groups for TLS 1.3 — https://nodejs.org/docs/latest-v24.x/api/tls.html (verified 2026-12-11)
- `jose` 6.1.0 (2025-08-27) added the ML-DSA JOSE algorithm identifiers — https://github.com/panva/jose/blob/main/CHANGELOG.md (verified 2026-12-11)
