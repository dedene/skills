# Kubernetes

Scope: TLS inside and at the edge of a Kubernetes cluster: ingress controllers, Gateway API implementations, service meshes, cert-manager, and control-plane TLS (kube-apiserver, etcd, kubelet). Also covers how to find these in Helm and Kustomize repos.

Most Kubernetes components are Go binaries, and Go 1.24+ offers `X25519MLKEM768` by default. So the control plane is often already hybrid. The gaps are usually in the ingress controller (nginx/OpenSSL-based) and in service-mesh mTLS.

## Detect

- Manifests: `*.yaml` with `kind: Ingress|IngressClass|Gateway|GatewayClass|HTTPRoute|TLSRoute|Certificate|Issuer|ClusterIssuer|TLSOption|ClientTrafficPolicy|BackendTLSPolicy|PeerAuthentication|DestinationRule`.
- Helm: `Chart.yaml` (`dependencies:` naming `ingress-nginx`, `traefik`, `cert-manager`, `istiod`, `linkerd-control-plane`, `gateway-helm`), `values*.yaml`, `Chart.lock` (locked chart versions). Charts pin an `appVersion` and image tags.
- Kustomize: `kustomization.yaml` (`resources:`, `images:` overrides with `newTag:`), `helmCharts:` blocks.
- GitOps: Argo CD `Application`, Flux `HelmRelease` (chart `version:`).
- ConfigMaps: `ingress-nginx-controller` (`ssl-ecdh-curve`, `ssl-protocols`), Istio `meshConfig` (`tlsDefaults.ecdhCurves`), Traefik static/dynamic config.
- Cluster version hints: Terraform `kubernetes_version` / `cluster_version`, `kind`/`k3d` configs, managed-cluster definitions (EKS/GKE/AKS). Managed control planes are outside the repo; record them as such.

## Measure

Read-only `kubectl` against a real cluster needs the bundled approval. Without approval, measure from the repo and local images only.

```sh
kubectl version -o json                       # client and server gitVersion + goVersion
kubectl get nodes -o wide                     # kubelet versions, OS image, container runtime
kubectl get pods -A -l app.kubernetes.io/name=ingress-nginx
kubectl get pods -A -o jsonpath='{range .items[*]}{.metadata.namespace}{"\t"}{range .spec.containers[*]}{.image}{" "}{end}{"\n"}{end}' | sort -u
kubectl -n ingress-nginx get configmap ingress-nginx-controller -o yaml | grep -E 'ssl-(ecdh-curve|protocols|ciphers)'
kubectl get tlsoptions.traefik.io -A -o yaml | grep -n -A6 curvePreferences
kubectl get clienttrafficpolicies.gateway.envoyproxy.io -A -o yaml | grep -n -A6 -i ecdhCurves
kubectl -n istio-system get configmap istio -o yaml | grep -n -A6 -E 'tlsDefaults|ecdhCurves'
kubectl get certificates.cert-manager.io -A -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.privateKey.algorithm}{"\t"}{.spec.privateKey.size}{"\n"}{end}'
helm list -A                                  # chart and app versions as deployed
docker run --rm <controller-image> nginx -V 2>&1 | grep -i ssl   # local image only
```

- Go binaries: `go version -m <binary>` on a local copy, or the `goVersion` from `kubectl version`. For etcd: `etcd --version` prints its Go version.
- Live handshake checks (approval): `check_tls.sh <ingress-host>:443` and `check_tls.sh <apiserver>:6443`.

## Primary sources

- PQC in Kubernetes (Go 1.24, v1.33 behaviour, version-skew downgrade): https://kubernetes.io/blog/2025/07/18/pqc-in-k8s/.
- Kubernetes release notes / `go.mod` per minor version, to map the cluster version to a Go version: https://github.com/kubernetes/kubernetes/blob/release-1.XX/go.mod.
- ingress-nginx retirement: https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/ and the Gateway API migration guide (ingress2gateway).
- Traefik TLS options: https://doc.traefik.io/traefik/reference/routing-configuration/http/tls/tls-options/.
- Envoy TLS overview: https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/security/ssl. Envoy Gateway `ClientTrafficPolicy` / `BackendTLSPolicy` docs. Research: which Envoy version the detected Envoy Gateway / Contour / Emissary release embeds.
- Istio PQC update: https://istio.io/latest/blog/2026/pqc-update/; mesh config reference: https://istio.io/latest/docs/reference/config/istio.mesh.v1alpha1/.
- Linkerd 2.19 announcement: https://linkerd.io/2025/10/31/announcing-linkerd-2.19/.
- cert-manager releases and PQ guide: https://github.com/cert-manager/cert-manager/releases. Research whether ML-DSA support has reached a stable release, and which issuers support it.
- Open questions to research per run: which OpenSSL the deployed ingress-nginx or F5 NGINX Ingress image links; whether the managed control plane (EKS/GKE/AKS) runs a Kubernetes version built with Go 1.24+.

## Crypto-use grep patterns

Ingress and gateway TLS overrides:

```
ssl-ecdh-curve|ssl-protocols|ssl-ciphers
nginx\.ingress\.kubernetes\.io/(ssl-|proxy-ssl-|backend-protocol)
curvePreferences|minVersion:\s*VersionTLS1[0-2]
ecdh_?[Cc]urves|ecdhCurves
tlsDefaults|COMPLIANCE_POLICY|cipherSuites
```

Mesh mTLS:

```
kind:\s*(PeerAuthentication|DestinationRule|MeshConfig|Server|ServerAuthorization)
mode:\s*(STRICT|PERMISSIVE|DISABLE)
config\.linkerd\.io/|linkerd\.io/inject
```

cert-manager and keys:

```
privateKey:\s*$|algorithm:\s*(RSA|ECDSA|Ed25519|MLDSA)
cert-manager\.io/private-key-(algorithm|size)
kind:\s*(Issuer|ClusterIssuer)
type:\s*kubernetes\.io/tls
```

Control plane:

```
--tls-cipher-suites|--tls-min-version|--tls-curve-preferences
tlsCipherSuites|tlsMinVersion
GODEBUG=.*tls(mlkem|secpmlkem)
```

## Known pitfalls

- **ingress-nginx is retired.** SIG Network retired it on 24 March 2026: no more releases or security fixes. Its `ssl-ecdh-curve` defaults to `auto` (OpenSSL's list), so PQ depends on the controller image's OpenSSL. A pinned `ssl-ecdh-curve` ConfigMap value drops ML-KEM. The durable fix is migrating to a maintained controller or Gateway API, which is a project-level decision: flag it rather than doing it silently.
- **Version skew downgrades silently.** Go 1.23 only had the draft `X25519Kyber768Draft00`, and Go 1.24 removed it. A v1.33+ client talking to a v1.32 API server has no hybrid group in common and falls back to classical.
- **Traefik `curvePreferences` replaces the Go defaults.** A classical-only list switches PQ off; Go ignores the list order anyway.
- **Istio mesh mTLS has no curve setting.** `meshConfig.tlsDefaults.ecdhCurves` covers gateways and external TLS only. `COMPLIANCE_POLICY=pqc` is experimental, TLS 1.3 + `X25519MLKEM768` only, with **no fallback**. It breaks peers that lack support. Never enable it as a "quick win".
- **Envoy defaults depend on the version.** Recent Envoy includes `X25519MLKEM768` in its default `ecdh_curves`. Older Envoy (and thus older Istio/Envoy Gateway/Contour) defaults to X25519 + P-256. An explicit `ecdh_curves` list overrides the default.
- **cert-manager ML-DSA is early.** ML-DSA keys only work with SelfSigned/CA issuers and are alpha behind a feature gate. Consumers (ingress, sidecars, JVMs, load balancers) often can't parse ML-DSA certificates yet. Certificate signatures are a later phase than key exchange; existing RSA/ECDSA `privateKey` settings are fine for now.
- **FIPS builds.** Go's `fips140=only` rejects X25519, and some FIPS images restrict groups. Check before assuming a hybrid group.
- **Secrets.** Never `kubectl get secret -o yaml` or print `tls.key`. Names and types only.

## Safe change patterns

- Edge first: make the ingress or gateway hybrid-capable (upgrade the image, remove classical-only pins), keep classical groups for old clients, then verify with `check_tls.sh`.
- In Helm, change `values.yaml` keys rather than rendered manifests, and run `helm template` / `kustomize build` locally to check the diff before proposing it.
- For meshes, upgrade to a version whose defaults include the hybrid, and set `ecdhCurves` with the hybrid first plus classical fallback for gateways. Hold back from PQ-only mesh policies until every peer is known to support them.
- For control-plane PQ, upgrade the cluster version (Go 1.24+ builds) and upgrade `kubectl`/client-go users alongside it to avoid skew downgrades.
- Leave cert-manager key algorithms alone unless the user asks for an internal-PKI ML-DSA pilot; if so, use a separate test Issuer and keep classical certificates in production.

## Stable facts

- Kubernetes v1.33 uses Go 1.24 and does not set `CurvePreferences`, so it supports `X25519MLKEM768` by default; v1.33 client ↔ v1.32 server has no common hybrid group — https://kubernetes.io/blog/2025/07/18/pqc-in-k8s/ (verified 2026-12-11)
- Ingress NGINX retirement announced 11 Nov 2025 (best-effort maintenance until March 2026) — https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/ (verified 2026-12-11); retirement date 24 Mar 2026 stated in the v1.36 sneak peek post — https://kubernetes.io/blog/2026/03/30/kubernetes-v1-36-sneak-peek/ (secondary: seen via search excerpt, re-verify)
- ingress-nginx ConfigMap `ssl-ecdh-curve` defaults to `"auto"` — https://kubernetes.github.io/ingress-nginx/user-guide/nginx-configuration/configmap/ (verified 2026-12-11)
- Traefik: without `curvePreferences`, Go defaults apply, including `X25519MLKEM768`, `SecP256r1MLKEM768`, `SecP384r1MLKEM1024`; setting it replaces the defaults; Traefik logs a warning for TLS options that don't restrict to TLS 1.3 + PQ — https://doc.traefik.io/traefik/reference/routing-configuration/http/tls/tls-options/ (verified 2026-12-11)
- Envoy (latest docs): `X25519MLKEM768` is in the default ECDH curves downstream and upstream, including FIPS builds; disable with `envoy.reloadable_features.pqc_default_ecdh_curves=false` or explicit `ecdh_curves` — https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/security/ssl (verified 2026-12-11)
- Istio (9 Dec 2026): 1.32+ supports the hybrid by default; `tlsDefaults.ecdhCurves` (1.26+) covers gateways, not mesh mTLS; `COMPLIANCE_POLICY=pqc` is experimental, hybrid-only, no fallback — https://istio.io/latest/blog/2026/pqc-update/ (verified 2026-12-11)
- Linkerd 2.19 (31 Oct 2025) uses ML-KEM-768 key exchange by default between meshed pods — https://linkerd.io/2025/10/31/announcing-linkerd-2.19/ (secondary: seen via search excerpt of the official post, re-verify)
- cert-manager: ML-DSA private keys are alpha behind the `MLDSAPrivateKeys` feature gate for SelfSigned and CA issuers, in the v1.22.0 pre-releases; the latest stable is v1.21.3 — https://github.com/cert-manager/cert-manager/releases (verified 2026-12-11 via `gh release`)
