# .NET

Scope: ASP.NET Core, worker services, `System.Security.Cryptography`, `SslStream`/`HttpClient`, Kestrel.

## Detect
- Target framework: `<TargetFramework>` in `*.csproj`/`Directory.Build.props` (e.g. `net10.0`), `global.json` SDK pin, `FROM mcr.microsoft.com/dotnet/aspnet:` tags.
- Packages: `packages.lock.json`, `Directory.Packages.props`. Look for `BouncyCastle.Cryptography`, `Portable.BouncyCastle`, `System.IdentityModel.Tokens.Jwt`, `Microsoft.IdentityModel.*`, `jose-jwt`, `SSH.NET`, `Npgsql`, `MongoDB.Driver`, `StackExchange.Redis`.

## Measure
- `dotnet --info` (runtime, RID, OS) and `dotnet --list-runtimes`.
- On Linux the crypto and TLS come from the system OpenSSL: `docker run --rm <image> openssl version`, or `ldconfig -p | grep libssl` inside the image.
- Feature probe in a scratch console app or test: `MLKem.IsSupported`, `MLDsa.IsSupported`, `SlhDsa.IsSupported`. The answer depends on the host OS, not the package.
- Windows: OS build (`winver`/`[Environment]::OSVersion`). PQC in CNG depends on the Windows release.

## Primary sources
- https://learn.microsoft.com/en-us/dotnet/core/whats-new/dotnet-10/libraries (PQC section) and the API pages for `MLKem`, `MLDsa`, `SlhDsa`, `CompositeMLDsa`.
- https://github.com/dotnet/runtime issues/PRs (search `MLKem`, `TLS key share`, `X25519MLKEM768`, `SslStream groups`).
- Questions to answer: does `SslStream` on Linux inherit OpenSSL 3.5's default groups, or does .NET set its own list? Does Windows SChannel on the target OS build negotiate hybrid groups? Is macOS supported (Network.framework/Apple CryptoKit)? Does `System.IdentityModel.Tokens.Jwt` support RFC 9964?

## Crypto-use grep patterns
```
# TLS overrides
SslProtocols\.|ServerCertificateCustomValidationCallback|RemoteCertificateValidationCallback|=>\s*true|CipherSuitesPolicy|EnabledSslProtocols
# Asymmetric keys
RSA\.Create|ECDsa\.Create|ECDiffieHellman|RSACryptoServiceProvider|MLKem\.|MLDsa\.|SlhDsa\.|CompositeMLDsa
# JWT / JOSE
SecurityAlgorithms\.(RsaSha|EcdsaSha)|RS256|ES256|SigningCredentials|JsonWebKey
# Encryption at rest
DataProtection|ProtectKeysWith(Certificate|AzureKeyVault)|RSAEncryptionPadding|Aes\.Create|AesGcm
# Legacy hashes
MD5\.Create|SHA1\.Create|SHA1Managed|TripleDES|DES\.Create
```

## Known pitfalls
- PQC APIs compile everywhere but `IsSupported` is false on hosts without OpenSSL 3.5+ or PQC-capable CNG. Code must branch on it.
- `MLDsa`, `SlhDsa`, `CompositeMLDsa` are `[Experimental]` (`SYSLIB5006`) in .NET 10. Suppressing the diagnostic is a decision to record.
- .NET 10 `CompositeMLDsa` implements draft-08 of the composite draft. Treat as not interoperable with RFC 10073 until verified.
- ASP.NET Core Data Protection keys protected with an RSA certificate are a quantum-vulnerable wrapper around symmetric keys.
- A `ServerCertificateCustomValidationCallback` returning `true` disables verification.

## Safe change patterns
- Get PQ TLS by upgrading the base image/OS (OpenSSL 3.5+), then measure the negotiated group. Don't hand-roll group lists.
- Wrap PQ use in a small crypto module that checks `IsSupported` and fails closed with a clear message.
- Keep RS256/ES256 tokens until both issuer and every verifier support an RFC 9964 alg. Add `kid`-based dual validation first.

## Stable facts
- .NET 10 adds `MLKem` (FIPS 203), `MLDsa` (FIPS 204), `SlhDsa` (FIPS 205) and `CompositeMLDsa`; available where the system crypto library is OpenSSL 3.5+ or Windows CNG with PQC; `MLDsa`/`SlhDsa`/`CompositeMLDsa` are `[Experimental]` under `SYSLIB5006`; composite follows draft-ietf-lamps-pq-composite-sigs draft 8 — https://learn.microsoft.com/en-us/dotnet/core/whats-new/dotnet-10/libraries (verified 2026-12-11)
- .NET 10 client-side TLS 1.3 on macOS is opt-in via `System.Net.Security.UseNetworkFramework` — same URL (verified 2026-12-11)
