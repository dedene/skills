# Other stacks

Scope: C/C++ (OpenSSL, BoringSSL, AWS-LC), Flutter/Dart, React Native and Kotlin Multiplatform, Elixir/Erlang (OTP `ssl`), serverless and edge runtimes. Short pointers; research the exact version in each case.

## Detect
- C/C++: `CMakeLists.txt` (`find_package(OpenSSL)`), `meson.build`, `conanfile.*`, `vcpkg.json`, `configure.ac`, vendored `third_party/boringssl` or `aws-lc`, `-lssl -lcrypto` in Makefiles.
- Flutter/Dart: `pubspec.yaml`/`pubspec.lock` (`http`, `dio`, `cryptography`, `pointycastle`, `dart_jsonwebtoken`), Flutter SDK pin in `.fvmrc` or CI.
- React Native: `package.json` (`react-native`, `react-native-quick-crypto`, `expo-crypto`); KMP: `build.gradle.kts` with `kotlin("multiplatform")`, Ktor engine (`OkHttp`, `Darwin`, `CIO`).
- Elixir/Erlang: `mix.exs`/`mix.lock` (`:ssl` options, `mint`, `finch`, `hackney`, `joken`, `jose`), `rebar.config`, `.tool-versions` (`erlang`, `elixir`).
- Serverless/edge: `wrangler.toml` (Cloudflare Workers), `vercel.json`, `netlify.toml`, `serverless.yml`, SAM/CDK templates (Lambda runtime), `deno.json`, `bunfig.toml`.

## Measure
- C/C++: `openssl version -a` in the build/runtime image; `ldd <binary> | grep -E 'ssl|crypto'` to see what is linked; for static BoringSSL/AWS-LC, read the vendored commit or version file.
- Erlang: `erl -noshell -eval 'io:format("~s~n~p~n",[erlang:system_info(otp_release), crypto:info_lib()]), halt().'` and `ssl:versions()`.
- Dart: `dart --version`; Flutter: `flutter --version`. Mobile TLS often comes from the OS (Android Conscrypt, Apple Network.framework); test on a real device or emulator.
- Edge/serverless: the provider owns TLS termination. Measure with an external handshake check against the public hostname (needs approval), and read the runtime version from config.

## Primary sources
- OpenSSL: https://openssl-library.org/news/ (3.5+ notes, vulnerabilities, release strategy); BoringSSL: https://boringssl.googlesource.com/boringssl/ (search `ssl_key_share`, `kDefaultGroups`); AWS-LC: https://github.com/aws/aws-lc releases.
- Erlang/OTP: https://www.erlang.org/doc/apps/ssl/standards_compliance.html and ssl release notes; Elixir HTTP clients pass `:ssl` options through.
- Dart SDK changelog https://github.com/dart-lang/sdk/blob/main/CHANGELOG.md (search `BoringSSL`, `ML-KEM`); Android and Apple platform release notes for OS-level TLS.
- Provider docs: Cloudflare (post-quantum to origin and visitors), AWS Lambda/API Gateway/CloudFront security policies, Vercel/Netlify edge TLS, Deno and Bun release notes.
- Open questions: does BoringSSL/AWS-LC at the pinned commit offer `X25519MLKEM768` by default as a client? Does the edge provider use PQ to the origin, or only toward visitors?

## Crypto-use grep patterns
```
# C/C++ TLS overrides
SSL_CTX_set1_groups(_list)?|SSL_CTX_set1_curves|SSL_set1_groups|SSL_CTX_set_ecdh_auto|SSL_VERIFY_NONE|SSL_CTX_set_cipher_list|-groups\b
# Erlang/Elixir
supported_groups|verify:\s*:verify_none|verify_none|:ssl\.connect|transport_opts
# Dart / mobile
badCertificateCallback|SecurityContext|onBadCertificate|trustAllCerts|NSAllowsArbitraryLoads|network_security_config
# Asymmetric keys / JWT
EVP_PKEY_(RSA|EC|ED25519|X25519)|RSA_generate_key|EC_KEY_new|RS256|ES256|:public_key\.sign
# Legacy / pre-standard
MD5_|SHA1_|EVP_md5|EVP_sha1|Kyber|kyber768|oqs
```

## Known pitfalls
- C/C++: an explicit `SSL_CTX_set1_groups_list` removes OpenSSL 3.5's hybrid default. Group strings with `DEFAULT` can lose the server's preference on OpenSSL 3.5.0–3.5.5 and 3.6.0–3.6.1 (CVE-2026-2673, fixed in 3.5.6 and 3.6.2; source in `../infra/nginx-openresty.md`).
- Statically linked BoringSSL/AWS-LC means the OS OpenSSL is irrelevant. Read the vendored version.
- OTP 28 supports the hybrid groups (from 28.3) but does not prefer them; set `supported_groups` or move to OTP 29.
- Mobile: app-level TLS settings rarely matter; the OS version on the device decides. Pinning certificates/keys in the app can block future PQ certificates.
- Edge platforms: inbound PQ toward browsers may be on while the edge-to-origin hop is classical.

## Safe change patterns
- Prefer runtime/OS upgrades over code. Only add group lists when needed, with `X25519MLKEM768` first and a classical fallback.
- Erlang: add `{supported_groups, [x25519mlkem768, x25519, secp256r1, ...]}` on OTP 28.3+, behind tests; drop it once on OTP 29.
- Edge/serverless: record provider-owned hops as "outside the repo" with the provider doc URL. Don't change provider settings unasked.

## Stable facts
- Erlang/OTP ssl: `x25519mlkem768`, `secp256r1mlkem768`, `secp384r1mlkem1024` supported since OTP 28.3; `x25519mlkem768` is default since OTP 29.0; ML-DSA since 28.0, SLH-DSA since 28.3; PQC in TLS 1.3 only; composite ML-DSA not implemented — https://www.erlang.org/doc/apps/ssl/standards_compliance.html (verified 2026-12-11)
- OpenSSL 3.5.0 (8 Apr 2025) offers `X25519MLKEM768` and `X25519` key shares by default and adds ML-KEM, ML-DSA, SLH-DSA — https://openssl-library.org/news/openssl-3.5-notes/ (verified 2026-12-11)
