# Swift / Apple platforms

Scope: iOS, iPadOS, macOS, tvOS, watchOS and visionOS apps, plus server-side Swift (SwiftNIO, Vapor, Hummingbird) on Linux. Covers URLSession/Network.framework TLS, CryptoKit and swift-crypto, Keychain/Secure Enclave, App Transport Security.

## Detect

- `*.xcodeproj/project.pbxproj`: `IPHONEOS_DEPLOYMENT_TARGET`, `MACOSX_DEPLOYMENT_TARGET`, `TVOS_/WATCHOS_/XROS_DEPLOYMENT_TARGET` (the **minimum OS** decides which APIs and TLS defaults every user gets). Also `*.xcconfig`, `Package.swift` `platforms:`, `Podfile` `platform :ios`.
- `Package.swift`, `Package.resolved`: `swift-crypto`, `swift-nio`, `swift-nio-ssl`, `swift-certificates`, `async-http-client`, `vapor`, `hummingbird`, `jwt-kit`, `swift-jwt`, `grpc-swift`; CocoaPods/Carthage lockfiles for `OpenSSL-Universal`, `CryptoSwift`, `Alamofire`, `TrustKit`.
- `Info.plist`: `NSAppTransportSecurity` (`NSAllowsArbitraryLoads`, `NSExceptionDomains`, `NSExceptionRequiresForwardSecrecy`, `NSExceptionMinimumTLSVersion`), `NSPinnedDomains`.
- `.swift-version`, CI `xcode-version`/`DEVELOPER_DIR`, `Dockerfile` `FROM swift:<ver>` for server-side Swift on Linux.

## Measure

```sh
xcodebuild -version; swift --version
plutil -p path/to/Info.plist | grep -A20 NSAppTransportSecurity
grep -rE '(IPHONEOS|MACOSX|TVOS|WATCHOS|XROS)_DEPLOYMENT_TARGET' --include=project.pbxproj . | sort -u
grep -A3 -E '"identity" : "swift-(crypto|nio-ssl)"' Package.resolved
```

What a 26+ Apple client actually negotiates with your server (macOS Tahoe 26+):

```sh
nscurl --tls-diagnostics https://api.example.com
# look for: "Negotiated TLS key exchange group (name): X25519MLKEM768"
```

Server-side Swift on Linux (SwiftNIO uses its vendored BoringSSL, not the system OpenSSL):

```sh
openssl s_client -connect api.example.com:443 -groups X25519MLKEM768 </dev/null 2>&1 | grep -iE 'group|Protocol'
```

## Primary sources

- Apple Platform Security, TLS: https://support.apple.com/guide/security/tls-security-sec100a75d12/web
- Quantum-secure cryptography in Apple OSes: https://support.apple.com/guide/security/quantum-secure-cryptography-apple-devices-secc7c82e533/web
- Prepare your network for quantum-secure TLS: https://support.apple.com/en-us/122756
- CryptoKit docs (availability badges): https://developer.apple.com/documentation/cryptokit/mlkem768, `.../mldsa65`, `.../xwingmlkem768x25519`, `.../secureenclave`, `.../hpke/ciphersuite`. The page is JS-rendered; for scripts, fetch `https://developer.apple.com/tutorials/data/documentation/cryptokit/<type>.json` and read `metadata.platforms`.
- WWDC25 "Get ahead with quantum-secure cryptography" (developer.apple.com/videos). Use it for intent and APIs; confirm details in the docs.
- Network.framework: https://developer.apple.com/documentation/network/sec_protocol_options. Question: is there a supported API to change TLS key-exchange groups, and does the app have any reason to?
- swift-crypto releases: https://github.com/apple/swift-crypto/releases. Check that the version pinned in `Package.resolved` has `MLKEM768`/`MLDSA65`/X-Wing, and its CVE fixes (e.g. CVE-2026-28815, X-Wing HPKE, fixed in 4.3.1).
- swift-nio-ssl: https://github.com/apple/swift-nio-ssl/releases and `Sources/NIOSSL/TLSConfiguration.swift` (`curves`). Question: which release first ships BoringSSL with `X25519MLKEM768` in its default groups?
- JWT: https://github.com/vapor/jwt-kit. Question: ML-DSA support in the pinned version?

## Crypto-use grep patterns

TLS and transport overrides:

```
NSAllowsArbitraryLoads|NSExceptionDomains|NSExceptionMinimumTLSVersion|NSExceptionRequiresForwardSecrecy|NSPinnedDomains|sec_protocol_options_|tls_protocol_version|SSLCreateContext|SSLSetProtocolVersion|SecureTransport|kCFStreamSSL|didReceive challenge|serverTrust|SecTrustEvaluate|URLSessionDelegate|NIOTLSCurve|TLSConfiguration\.make|\.curves\s*=|certificateVerification\s*=\s*\.none
```

Asymmetric keys and signatures:

```
P256\.|P384\.|P521\.|Curve25519\.|SecKeyCreateRandomKey|SecKeyCreateSignature|SecKeyCreateEncryptedData|kSecAttrKeyTypeRSA|kSecAttrKeyTypeEC|kSecAttrTokenIDSecureEnclave|SecureEnclave\.P256|_RSA\.|RSA\.Signing|KeyAgreement|sharedSecretFromKeyAgreement
```

PQ already in use (record as "already post-quantum"):

```
MLKEM768|MLKEM1024|MLDSA65|MLDSA87|XWingMLKEM768X25519|SecureEnclave\.ML(KEM|DSA)|x25519_MLKEM768
```

JWT / tokens / pinning:

```
JWTSigner|JWTKeyCollection|\.rs256|\.es256|\.eddsa|kid|SecCertificateCopyKey|publicKeyHash|pin(ned)?(Key|Cert)
```

Symmetric (inventory; usually fine):

```
AES\.GCM|ChaChaPoly|HMAC<|SymmetricKey|HKDF|CC(Crypt|Hmac)|kCCAlgorithm(DES|3DES|RC4)|Insecure\.(MD5|SHA1)
```

## Known pitfalls

- **Clients on older OSes stay classical.** The hybrid ClientHello comes from the OS (iOS/macOS 26+), not the app. With a deployment target below 26, part of the user base keeps classical key exchange. The fix is on the server side and in the OS, not in app code.
- **SecureTransport and custom TLS stacks** (`SSLCreateContext`, OpenSSL-Universal pods, raw sockets) don't get the OS default. SecureTransport can't do TLS 1.3, so it can't do hybrid key exchange.
- **ATS exceptions** (`NSAllowsArbitraryLoads`, `NSExceptionMinimumTLSVersion: TLSv1.2`, forward-secrecy opt-outs) allow downgrades. They don't remove hybrid key exchange where the server supports it, but they hide weak endpoints. Inventory them.
- **Certificate/key pinning** survives a PQ key-exchange change, but it will break when servers move to new (eventually PQ or composite) certificates or keys. Pin to a set with backups and keep a rotation path.
- **Server can't handle large ClientHellos** (https://tldr.fail/): 26+ clients fail to connect to buggy servers, middleboxes or WAFs. Test with `nscurl` before users find it.
- **CryptoKit PQ types need 26.0+.** Using them in an app with an older deployment target requires `if #available(iOS 26, macOS 26, *)` plus a classical fallback, and a stored-format version so old clients aren't stranded. On Linux, use swift-crypto, which mirrors the API.
- **Secure Enclave PQ keys** are listed for iOS/iPadOS/macOS/Mac Catalyst 26.0, not tvOS/watchOS/visionOS. Check `SecureEnclave.isAvailable` and plan a software-key fallback.
- **SwiftNIO `TLSConfiguration.curves`** set explicitly (e.g. `[.secp256r1, .x25519]`) replaces BoringSSL's default list and drops the hybrid.

## Safe change patterns

- **Key exchange: fix the server first.** Make your origins and CDNs accept `X25519MLKEM768` (see the infra recipes), then confirm with `nscurl --tls-diagnostics`. No app change is needed for URLSession/Network.framework clients on 26+.
- **Migrate SecureTransport/custom stacks to URLSession or Network.framework.** Remove ATS blanket exceptions; replace them with narrow, documented per-domain exceptions if still needed.
- **Never disable trust evaluation** (accept-all `URLAuthenticationChallenge` handlers, `.none` certificate verification) to work around handshake failures.
- **App-level PQ (E2E messaging, sealed blobs):** use HPKE with `XWingMLKEM768X25519_SHA256_AES_GCM_256` behind `#available`, include an algorithm/version byte in every envelope, keep the readers able to open old formats, and switch writers only after the clients that read them support it.
- **Signatures:** `MLDSA65`/`MLDSA87` are fine for app-internal signatures (e.g. signed config the app verifies). For JWTs/WebPKI, wait for the server stack and verifiers; add `kid` and size headroom now.
- **Keys at rest:** symmetric `SymmetricKey`/`AES.GCM`/Keychain items are fine. What matters is how keys are wrapped or exchanged (ECDH/RSA wrapping is quantum-exposed). Prefer hybrid KEM wrapping where a key is shared between devices.
- **Server-side Swift:** update swift-nio-ssl, leave `curves` nil, and verify with `openssl s_client -groups X25519MLKEM768`.

## Stable facts

- On iOS/iPadOS 26 and later, TLS 1.3 with `X25519MLKEM768` is enabled by default for URLSession and the Network APIs; SecureTransport clients can't use TLS 1.3 — https://support.apple.com/guide/security/tls-security-sec100a75d12/web (verified 2026-12-11)
- iOS 26, iPadOS 26, macOS Tahoe 26 and visionOS 26 send `X25519MLKEM768` in `supported_groups` with a key share; servers may pick it or another advertised group; `nscurl --tls-diagnostics` (macOS Tahoe 26+) shows the negotiated group; legacy servers that can't read large ClientHellos may fail — https://support.apple.com/en-us/122756 (verified 2026-12-11)
- CryptoKit `MLKEM768`, `MLKEM1024`, `MLDSA65`, `MLDSA87` and `XWingMLKEM768X25519` are available from iOS, iPadOS, Mac Catalyst, macOS, tvOS, visionOS and watchOS 26.0 — https://developer.apple.com/documentation/cryptokit/mlkem768 (verified 2026-12-11, via the docs JSON `metadata.platforms`)
- `SecureEnclave.MLKEM768`/`MLKEM1024`/`MLDSA65`/`MLDSA87` are listed for iOS, iPadOS, Mac Catalyst and macOS 26.0 — https://developer.apple.com/documentation/cryptokit/secureenclave (verified 2026-12-11)
- `HPKE.Ciphersuite.XWingMLKEM768X25519_SHA256_AES_GCM_256` is CryptoKit's post-quantum HPKE suite; X-Wing follows draft-connolly-cfrg-xwing-kem-06 — https://developer.apple.com/documentation/cryptokit/hpke/ciphersuite (verified 2026-12-11)
- ATS (NSURLSession/NSURLConnection/CFURL) requires TLS 1.2+ and forward-secret suites by default; certificates must be SHA-256+ with RSA ≥ 2048 or EC ≥ 256 — https://support.apple.com/guide/security/tls-security-sec100a75d12/web (verified 2026-12-11)
- swift-nio-ssl main: BoringSSL default groups are `X25519MLKEM768`, X25519, P-256, P-384; `NIOTLSCurve.x25519_MLKEM768` (0x11EC) exists; `TLSConfiguration.curves = nil` uses the built-in set — https://github.com/apple/swift-nio-ssl (verified 2026-12-11, source on main; pin the release)
