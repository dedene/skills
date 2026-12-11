# JVM (Java, Kotlin, Scala) and Android

Scope: JDK-based services (Spring, Quarkus, Micronaut, Ktor), SunJSSE/JCA, Bouncy Castle; short Android note.

## Detect
- JDK version: `pom.xml` (`maven.compiler.release`, `<java.version>`), `build.gradle(.kts)` (`toolchain`, `jvmTarget`, `sourceCompatibility`), `.java-version`, `.sdkmanrc`, `.tool-versions`, `FROM eclipse-temurin:`/`amazoncorretto:`/`openjdk:` in Dockerfiles.
- Crypto deps: `org.bouncycastle:bc*` (`bcprov`, `bctls`, `bcpkix`, `bcpqc`), `bc-fips`, `nimbus-jose-jwt`, `jjwt`, `java-jwt` (auth0), `jose4j`, `conscrypt`, `netty-tcnative`/`boringssl-static`, `wildfly-openssl`, `sshj`/`jsch`/`mina-sshd`.
- Android: `compileSdk`/`minSdk` in `build.gradle`; OkHttp and Conscrypt versions.

## Measure
- `java -version` and `java -XshowSettings:properties -version 2>&1 | grep -E 'java.(vendor|runtime.version)'`: vendor and exact update (backports differ per vendor).
- `docker run --rm <image> java -version` for the image that actually runs.
- Negotiated group: run a client with `-Djavax.net.debug=ssl:handshake` against a test endpoint and read the `key_share` in ServerHello.
- Look for `jdk.tls.namedGroups` / `jdk.tls.client.protocols` in `JAVA_OPTS`, `JAVA_TOOL_OPTIONS`, Helm values, `java.security` overrides.

## Primary sources
- https://openjdk.org/jeps/527 (hybrid TLS), https://openjdk.org/jeps/496 (ML-KEM), https://openjdk.org/jeps/497 (ML-DSA)
- Vendor release notes for the exact update: Oracle `https://www.oracle.com/java/technologies/javase/<ver>-relnotes.html`, Temurin, Corretto, Zulu, Red Hat. Search `X25519MLKEM768`, `JDK-8314323`.
- https://www.bouncycastle.org/resources/ (release posts) and https://github.com/bcgit/bc-java/blob/main/docs/releasenotes.md
- Questions to answer: does the vendor build of JDK 21/17 in use have the hybrid TLS backport yet? Does nimbus-jose-jwt / jjwt support RFC 9964 `ML-DSA-*`?

## Crypto-use grep patterns
```
# TLS overrides
jdk\.tls\.namedGroups|setNamedGroups|jdk\.tls\.disabledAlgorithms|setEnabledProtocols|TrustAllCerts|X509TrustManager|HostnameVerifier|ALLOW_ALL
# Asymmetric keys
KeyPairGenerator\.getInstance\("(RSA|EC|EdDSA|Ed25519|XDH|X25519|ML-KEM|ML-DSA)|KeyAgreement|Signature\.getInstance
# JWT / JOSE
JWSAlgorithm\.|SignatureAlgorithm\.|Algorithm\.(RSA|ECDSA)|RS256|ES256|JWKSet
# Encryption at rest
Cipher\.getInstance\("(RSA|AES/ECB|DES)|RSA/ECB/OAEP|KEM\.getInstance
# Legacy / pre-standard
MessageDigest\.getInstance\("(MD5|SHA-?1)"|Kyber|Dilithium|SPHINCS
```

## Known pitfalls
- An explicit `jdk.tls.namedGroups` or `SSLParameters.setNamedGroups` list replaces the new default. Hybrid groups are then off.
- Hybrid groups are TLS 1.3 only. Pinning TLS 1.2 disables PQ key exchange.
- The JDK server keeps the client's first acceptable key share without a HelloRetryRequest to a hybrid group (secondary, re-verify), so a classical-first client stays classical.
- JDK 24 ML-KEM/ML-DSA private key encoding predates the final X.509 RFCs (JDK-8347938). Test key interop before storing keys.
- Bouncy Castle major releases can break PQ wire formats (1.87 changed HQC and others). Pin and test.
- Android: TLS comes from the platform (Conscrypt/BoringSSL) or a bundled Conscrypt, not the JDK. The JEP facts don't apply.

## Safe change patterns
- Upgrade the JDK/vendor update first. Remove narrowing `namedGroups` lists, or put `X25519MLKEM768` first and keep `x25519` and `secp256r1`.
- For CNSA profiles, add `SecP384r1MLKEM1024` explicitly and test both ends.
- Introduce ML-DSA via JCA (`Signature.getInstance("ML-DSA")`) behind an algorithm ID. Verifiers accept old and new before signers switch.

## Stable facts
- JEP 496 (ML-KEM: 512/768/1024, default ML-KEM-768) and JEP 497 (ML-DSA: 44/65/87, default ML-DSA-65) were delivered in JDK 24, GA 18 Mar 2025; neither added TLS — https://openjdk.org/jeps/496, https://openjdk.org/jeps/497 (verified 2026-12-11, via search snippets; openjdk.org returned 403 to direct fetch)
- JDK 27 (GA 15 Sep 2026) enables `X25519MLKEM768` by default in TLS 1.3 and adds `SecP256r1MLKEM768`/`SecP384r1MLKEM1024` (not default); configure via `jdk.tls.namedGroups` or `SSLParameters.setNamedGroups` — https://inside.java/2026/05/17/quality-heads-up/ (verified 2026-12-11)
- Oracle JDK 25.0.5 (20 Oct 2026) backports hybrid TLS (JDK-8314323): the three groups, `X25519MLKEM768` enabled by default and most preferred — https://www.oracle.com/java/technologies/javase/25-0-5-relnotes.html (verified 2026-12-11, via search snippet; other vendors' 25.x builds need their own check)
- Bouncy Castle Java 1.87 (2026-11-11): BCJSSE offers `X25519MLKEM768` first by default; adds an opt-in `QuantumVulnerableConstraint` (`org.bouncycastle.constraints.quantum_vulnerable`, default `none`) — https://www.bouncycastle.org/resources/new-release-bouncy-castle-java-1-87/ (verified 2026-12-11)
