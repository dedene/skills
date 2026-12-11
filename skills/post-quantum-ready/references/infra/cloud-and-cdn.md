# Cloud load balancers, CDNs, and KMS

Scope: managed TLS edges (AWS ALB/NLB/CloudFront/API Gateway, Google Cloud Load Balancing, Azure Front Door, Cloudflare, Bunny CDN, others) and cloud KMS PQ algorithms. Also covers how to find them in Terraform/CloudFormation/CDK/Pulumi.

These services live **outside the repo** and change monthly. The repo shows *intent* (a policy name, a TLS setting); the provider decides behaviour. Treat almost everything here as a research prompt: find the setting in IaC, then look up today's provider docs for that exact setting. Every connection has two hops: **viewer → edge** and **edge → origin**. Providers often support PQ on the first hop long before the second.

## Detect

- Terraform: `aws_lb_listener` (`ssl_policy`), `aws_alb_listener`, `aws_cloudfront_distribution` (`viewer_certificate.minimum_protocol_version`, `origin.custom_origin_config.origin_ssl_protocols`), `aws_api_gateway_domain_name`/`aws_apigatewayv2_domain_name` (`security_policy`), `google_compute_ssl_policy`, `google_compute_target_https_proxy`, `azurerm_cdn_frontdoor_*`, `azurerm_application_gateway` (`ssl_policy`), `cloudflare_zone_setting(s)`, `cloudflare_*` origin TLS resources, `bunnynet_*`, `aws_kms_key` (`customer_master_key_spec`/`key_spec`), `google_kms_crypto_key` (`version_template.algorithm`), `azurerm_key_vault_key` (`key_type`).
- CloudFormation/SAM: `SslPolicy`, `MinimumProtocolVersion`, `SecurityPolicy`, `KeySpec`. CDK: `sslPolicy: SslPolicy.*`, `minimumProtocolVersion`, `keySpec: KeySpec.*`. Pulumi: same names in camelCase.
- Ingress annotations that drive cloud LBs: `alb.ingress.kubernetes.io/ssl-policy`, `service.beta.kubernetes.io/aws-load-balancer-ssl-negotiation-policy`, GKE `FrontendConfig` (`sslPolicy`), `networking.gke.io/v1beta1` resources.
- Docs/runbooks naming a CDN or DNS provider (Cloudflare, Fastly, Akamai, Bunny) when no IaC exists. Record the provider as "outside repo, unverified".

## Measure

All of these query real accounts, so they need the bundled approval. Never read Terraform state or `terraform show` output: state files contain secrets.

```sh
aws elbv2 describe-ssl-policies --query "SslPolicies[?contains(Name,'PQ')].Name"   # list, no account data
aws elbv2 describe-listeners --load-balancer-arn <arn> --query 'Listeners[].[Port,Protocol,SslPolicy]'
aws cloudfront get-distribution-config --id <id> --query 'DistributionConfig.ViewerCertificate.MinimumProtocolVersion'
gcloud compute ssl-policies list --format='table(name,profile,minTlsVersion,postQuantumKeyExchange)'
aws kms describe-key --key-id <id> --query 'KeyMetadata.[KeySpec,KeyUsage]'
```

- Edge handshake (approval): `check_tls.sh <public-host>:443` shows what visitors get. Origin hops can't be measured from outside. Use provider logs and fields: ALB connection logs `tls_keyexchange`, the CloudFront `CloudFront-Viewer-TLS-Details` header, CloudTrail `tlsDetails` for AWS API calls.
- `rg` the IaC for the patterns below first. That costs nothing and often answers the question.

## Primary sources

Each item is a research prompt: confirm today's names, defaults, and the hop it covers.

- AWS ALB security policies: https://docs.aws.amazon.com/elasticloadbalancing/latest/application/describe-ssl-policies.html. Is the detected `ssl_policy` a `*-PQ-*` policy? What is the default for the creation method used (console vs API/IaC)? NLB has its own page under `.../network/`.
- AWS PQ readiness per service (CloudFront, ALB, NLB, API Gateway, KMS/ACM/Secrets Manager endpoints, S3): https://aws.amazon.com/security/post-quantum-cryptography/aws-pq-readiness-confidentiality/. Does CloudFront support PQ to origins yet?
- AWS KMS algorithms: https://docs.aws.amazon.com/kms/latest/developerguide/supported-algorithms.html (ML-DSA key specs; any ML-KEM?).
- Google Cloud LB post-quantum TLS: https://docs.cloud.google.com/load-balancing/docs/post-quantum-tls (`postQuantumKeyExchange`, rollout phase today, backend hop).
- Google Cloud KMS: https://docs.cloud.google.com/kms/docs/algorithms and https://docs.cloud.google.com/kms/docs/key-encapsulation-mechanisms (ML-DSA, SLH-DSA, ML-KEM, X-Wing; protection levels; GA vs preview).
- Azure Front Door TLS key exchange policy: https://learn.microsoft.com/en-us/azure/frontdoor/tls-key-exchange-policy. For Application Gateway, App Service, and Key Vault, search learn.microsoft.com for "post-quantum" / "ML-KEM" / "ML-DSA".
- Cloudflare: https://developers.cloudflare.com/ssl/post-quantum-cryptography/ (visitors), https://developers.cloudflare.com/ssl/origin-configuration/automatic-key-exchange/ (origins), Cloudflare Tunnel and Workers `fetch()` notes.
- Bunny CDN: https://bunny.net/blog/post-quantum-cryptography-at-bunny-net-and-what-chromes-certificate-change-means-for-you/. Research the origin hop and certificate types.
- Fastly, Akamai, and others: search the vendor docs for "X25519MLKEM768" and "origin".

## Crypto-use grep patterns

TLS policies in IaC:

```
ssl_policy\s*=|SslPolicy|sslPolicy|ssl-policy|ssl-negotiation-policy
ELBSecurityPolicy-[\w-]+
minimum_protocol_version|MinimumProtocolVersion|origin_ssl_protocols|OriginSslProtocols
security_policy\s*=\s*"TLS_1_[0-2]"|SecurityPolicy
google_compute_ssl_policy|post_?quantum|postQuantumKeyExchange|min_tls_version|profile\s*=\s*"(COMPATIBLE|MODERN|RESTRICTED|CUSTOM|FIPS_\d+)"
azurerm_cdn_frontdoor_\w+|minimum_tls_version|key_exchange
cloudflare_zone_setting|min_tls_version|tls_1_3|automatic_key_exchange|origin_post_quantum
```

KMS keys and signing:

```
customer_master_key_spec|key_spec\s*=|KeySpec|keySpec
(RSA_(2048|3072|4096)|ECC_NIST_P(256|384|521)|ECC_SECG_P256K1|ML_DSA_(44|65|87)|SYMMETRIC_DEFAULT)
google_kms_crypto_key|algorithm\s*=\s*"(RSA_|EC_SIGN_|PQ_SIGN_|ML_KEM_|KEM_XWING|GOOGLE_SYMMETRIC)
azurerm_key_vault_key|key_type\s*=\s*"(RSA|RSA-HSM|EC|EC-HSM|oct-HSM)"
```

## Known pitfalls

- **IaC defaults differ from console defaults.** On ALB, the console defaults to a PQ policy, but CLI/CloudFormation/CDK default to `ELBSecurityPolicy-2016-08`. A listener without `ssl_policy` in Terraform is therefore classical.
- **The edge is not the origin.** CloudFront, Front Door, and many CDNs do PQ to visitors but not, or not yet, to origins. Cloudflare's origin PQ depends on the origin offering the hybrid. Record both hops.
- **TLS 1.2 visitors stay classical** on every provider: hybrids are TLS 1.3 only.
- **PQ-only switches break clients.** Cloudflare's `pqh` compliance mode, CNSA2 interop policies (pure ML-KEM-1024), and custom key-exchange policies without classical groups fail handshakes with older clients or origins. Cloudflare returns `525`. These are policy decisions, not defaults to flip.
- **Stale API knobs.** Cloudflare's older origin post-quantum API is superseded by automatic key exchange. Check the current docs before editing any `cloudflare_*` setting.
- **KMS ≠ PQ data.** Symmetric KMS keys (`SYMMETRIC_DEFAULT`, `GOOGLE_SYMMETRIC_ENCRYPTION`) protecting data keys are fine. RSA KMS keys used for encryption/wrapping, and RSA/ECC signing keys for long-lived signatures, are the PQ findings. ML-DSA in KMS exists, but verifiers (clients, partners, firmware) must support it before you switch.
- **SDK/client side.** AWS service endpoints (KMS, ACM, Secrets Manager, S3) offer hybrid TLS, but the app's SDK and TLS library must offer it too. Measure the runtime (see stack recipes).
- **Secrets in IaC.** Terraform state, `*.tfvars`, and CDK context may hold secrets. Never open state; read only `.tf`/templates.

## Safe change patterns

- ALB/NLB: switch `ssl_policy` to a `*-PQ-*` policy of the **same strictness family** as today (e.g. `...-TLS13-1-2-Res-PQ-2025-09` for TLS 1.2+1.3), so no client loses access. Leave FIPS/CNSA choices to the user.
- GCP: leave `postQuantumKeyExchange` at its default unless research shows a reason, and never set it to defer without a ticket.
- CDN/Front Door: keep standard/default key-exchange policies, which include classical groups; then fix the origin so the edge-to-origin hop can go hybrid.
- KMS: new signing keys can be ML-DSA only once every verifier supports it. Run classical and ML-DSA side by side (dual signatures or dual key IDs) instead of replacing. Never rotate or delete existing keys from the skill.
- All cloud changes are shown as IaC diffs for the user to apply. The skill doesn't run `terraform apply`, `aws ... modify-*`, or console changes.

## Stable facts

- AWS ALB PQ policies include `ELBSecurityPolicy-TLS13-1-2-Res-PQ-2025-09`, `-TLS13-1-3-PQ-2025-09`, `-TLS13-1-2-PQ-2025-09`, FIPS-PQ variants, and CNSA2 interop policies (`...-CNSA2-INTEROP*-FIPS-PQ-2026-07`, pure ML-KEM-1024); hybrid PQ policies support `X25519MLKEM768`, `SecP256r1MLKEM768`, `SecP384r1MLKEM1024` on TLS 1.3 only; console default `ELBSecurityPolicy-TLS13-1-2-Res-PQ-2025-09`, CLI/CloudFormation/CDK default `ELBSecurityPolicy-2016-08` — https://docs.aws.amazon.com/elasticloadbalancing/latest/application/describe-ssl-policies.html (verified 2026-12-11)
- AWS: CloudFront viewer connections prefer hybrid PQ by default; "For connections to origin servers, support is coming soon"; ALB/NLB/API Gateway are opt-in by policy; KMS/ACM/Secrets Manager and S3 endpoints support hybrid PQ (clients must be updated) — https://aws.amazon.com/security/post-quantum-cryptography/aws-pq-readiness-confidentiality/ (verified 2026-12-11)
- AWS KMS supports key specs `ML_DSA_44`, `ML_DSA_65`, `ML_DSA_87` with signing algorithm `ML_DSA_SHAKE_256` — https://aws.amazon.com/about-aws/whats-new/2025/06/aws-kms-post-quantum-ml-dsa-digital-signatures/ (secondary: seen via search excerpt of the AWS page, re-verify in the KMS developer guide)
- Google Cloud LB: only `X25519MLKEM768`, frontend (client→LB) TLS only; SSL policy field `postQuantumKeyExchange` = DEFAULT/ENABLED/DEFERRED; on by default since Oct 2026 with deferral possible until Oct 2027 — https://docs.cloud.google.com/load-balancing/docs/post-quantum-tls (secondary: seen via search excerpt of the official page, re-verify)
- Azure Front Door: key exchange policy "Standard" (default for new and existing profiles) includes `SecP256r1MLKEM768`, `X25519MLKEM768`, plus classical groups; applies only to client→Front Door; hybrids TLS 1.3 only — https://learn.microsoft.com/en-us/azure/frontdoor/tls-key-exchange-policy (verified 2026-12-11)
- Cloudflare automatic key exchange to origins is on for all existing and new zones and selects `X25519MLKEM768` when the origin supports it; compliance option `pqh` allows only hybrids (failures return 525); origins scanned about once per month — https://developers.cloudflare.com/ssl/origin-configuration/automatic-key-exchange/ (verified 2026-12-11)
- Bunny CDN: hybrid `X25519MLKEM768` on by default for CDN (Pull Zone) traffic over TLS 1.3, announced 4 Dec 2026 — https://bunny.net/blog/post-quantum-cryptography-at-bunny-net-and-what-chromes-certificate-change-means-for-you/ (secondary: seen via search excerpt of the official post, re-verify)
