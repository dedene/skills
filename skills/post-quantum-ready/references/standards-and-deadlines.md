# Standards and deadlines

What the standards say and which dates apply, as checked on 2026-12-11. Use this to explain *why* and *by when*; don't use it to claim a product supports something. Policy moves: re-check anything you quote in a report if it is older than 90 days.

Confidence labels: **primary** = read in the issuing body's own document; **snippet** = issuing body's document seen only through search results (direct fetch blocked); **secondary** = third-party summary, re-verify before relying on it.

## Contents
- NIST algorithm standards
- NIST IR 8547 (transition timeline)
- US federal policy: EO 14412, OMB M-26-15
- NSA CNSA 2.0 and the December 2026 advisory
- December 2026 joint statement
- EU coordinated roadmap
- RFCs to know
- EU and national guidance: what to check

## NIST algorithm standards

- **FIPS 203** (ML-KEM), **FIPS 204** (ML-DSA), **FIPS 205** (SLH-DSA): final, 13 Aug 2024. FIPS 203 has a noted erratum to be fixed in a future revision (CSRC planning note, 17 Nov 2025). — https://csrc.nist.gov/pubs/fips/203/final (primary, verified 2026-12-11; 204/205 share the date, re-verify on their CSRC pages)
- A FIPS for FN-DSA (from Falcon) and a FIPS for HQC-KEM are "under development" per IR 8547 final. Not yet usable as standards. — IR 8547 PDF below (primary, verified 2026-12-11)

## NIST IR 8547 (transition timeline)

*Transition to Post-Quantum Cryptography Standards*, final, 27 Oct 2026 (replaces the Nov 2024 draft). — https://csrc.nist.gov/pubs/ir/8547/final, https://nvlpubs.nist.gov/nistpubs/ir/2026/NIST.IR.8547.pdf (primary, verified 2026-12-11)

- **Signatures (Table 2):** ECDSA (≥ 112-bit strength), EdDSA (≥ 128-bit), RSA (≥ 112-bit): **deprecated after 2030, disallowed after 2035.**
- **Key establishment:** DH and MQV (SP 800-56A, finite-field and elliptic-curve) and RSA key transport/agreement (SP 800-56B), all at ≥ 112-bit strength: **deprecated after 2030, disallowed after 2035.**
- So *all* quantum-vulnerable public-key algorithms at every approved strength follow the same 2030/2035 schedule. The 2024 draft's split (112-bit algorithms such as RSA-2048 deprecated earlier, 128-bit later) is **not** in the final. Never report "IR 8547 only deprecates 112-bit algorithms".
- The final explicitly replaces SP 800-57's earlier plan to disallow 112-bit public-key schemes on 1 Jan 2031.
- "Deprecated" means use is still allowed while migrating. High-value assets and high-impact federal systems face the earlier EO 14412 / M-26-15 dates.
- Symmetric: approved primitives with ≥ 128-bit classical security are believed to meet at least Category 1; the few 112-bit symmetric standards are disallowed in 2030. SHA-1 is disallowed in FIPS-validated modules after 2030.
- Hybrid key establishment and dual signatures are permitted; NIST expects hybrids to be temporary.
- TLS is named an early priority. SP 800-52 will be revised to cover PQ and hybrid key exchange.

## US federal policy: EO 14412, OMB M-26-15

As cited in IR 8547 final (primary, verified 2026-12-11):

- **EO 14412**, "Securing the Nation Against Advanced Cryptographic Attacks", 22 Jun 2026. — https://www.govinfo.gov/app/details/DCPD-202600417
- **OMB M-26-15**, "Execution of the Migration to Post-Quantum Cryptography", 24 Jun 2026. — https://www.whitehouse.gov/wp-content/uploads/2026/06/M-26-15-Execution-of-the-Migration-to-Post-Quantum-Cryptography.pdf
- Federal high-value assets and high-impact systems (plus systems with data expected to stay mission-sensitive in 2030): PQ **key establishment by 31 Dec 2030**, PQ **signatures by 31 Dec 2031**.
- Agencies must support **TLS 1.3 by 2 Jan 2030** (EO 14306 and M-26-15).
- NSM-10's overall 2035 target for completing federal migration stays in place.

These bind US federal agencies. For everyone else they are a signal of where vendors and procurement are heading.

## NSA CNSA 2.0 and the December 2026 advisory

**CNSA 2.0** (US National Security Systems) — NSA CNSA 2.0 FAQ, https://www.nsa.gov/Portals/75/documents/CNSA%20Suite%20documents%2009-2026/CSI_CNSA_2.0_FAQ_.pdf and v2.2 at https://media.defense.gov/2022/Sep/07/2003071836/-1/-1/0/CSI_CNSA_2.0__FAQ_v2.2.PDF (snippet, verified 2026-12-11; direct fetch returned 403)

- Algorithms: ML-KEM-1024, ML-DSA-87, LMS/XMSS for software/firmware signing, AES-256, SHA-384/512.
- Under CNSSP 15, **from 1 Jan 2027 new NSS acquisitions must be CNSA 2.0 compliant** unless otherwise noted; NSA expects new deployments to comply from that date.
- By 31 Dec 2030 equipment and services that can't support CNSA 2.0 are to be phased out; by 31 Dec 2031 CNSA 2.0 algorithms are mandated (unless otherwise noted).
- **`X25519MLKEM768` is not CNSA 2.0 compliant**: X25519 and ML-KEM-768 are both outside the suite. Of the RFC 10024 groups, only `SecP384r1MLKEM1024` uses CNSA parts on both sides; pure ML-KEM-1024 is the other option. (Derived from the algorithm list above; non-compliant is not the same as insecure.)

**NSA PP-26-4956**, "Immediate Actions to Push Toward Post-Quantum", v1.0, Dec 2026 — PDF https://media.defense.gov/2026/Dec/01/2004039413/-1/-1/0/CSA_Immediate_Actions_Push_Toward_PQC.PDF; press release https://www.nsa.gov/Press-Room/Press-Releases-Statements/Press-Release-View/Article/4662430/nsa-advises-immediate-transition-to-post-quantum-cryptography-to-protect-nation/ (secondary, re-verify; PDF returned 403)

- Audience: NSS, Department of War, Defense Industrial Base; shareable.
- Six actions in priority order: inventory cryptography; move TLS to 1.3 with PQ/hybrid key exchange (hybrids per RFC 10024); stand up PQ CAs and roots of trust; reissue certificates and re-sign software/firmware; enable PQ in products; triage and isolate what can't be upgraded.
- Interim classical choices (CNSA 1.0) where PQ isn't yet possible: RSA-3072+ or P-384. Reported to change no CNSA 2.0 dates.

## December 2026 joint statement

ONCD, NSA and CISA, "Joint Statement on Recent Advances in Cryptographic and Cybersecurity Capabilities", 2 Dec 2026. — https://www.whitehouse.gov/wp-content/uploads/2026/12/Encryption-Statement.pdf (primary, verified 2026-12-11)

- "American SI companies have disclosed discoveries that impact the security of some cryptography currently in use." Current assessment: these advances "do not present an immediate and widespread threat to that cryptography."
- Calls on industry and government to "expeditiously upgrade" infrastructure; references EO 14412.
- No algorithm names, no new deadlines. Use it to explain urgency, not to claim any algorithm is broken.

## EU coordinated roadmap

- Commission Recommendation (EU) 2024/1101 (11 Apr 2024) asked Member States for a coordinated PQC roadmap. — http://data.europa.eu/eli/reco/2024/1101/oj
- NIS Cooperation Group, *A Coordinated Implementation Roadmap for the Transition to Post-Quantum Cryptography*, published 23 Jun 2025 (page updated 3 Sep 2026). — https://digital-strategy.ec.europa.eu/en/library/coordinated-implementation-roadmap-transition-post-quantum-cryptography (primary for the date, verified 2026-12-11)
- Milestones (secondary, re-verify in the roadmap PDF): Member States start national transitions and first steps by **end of 2026**; high-risk use cases transitioned **no later than end of 2030**; as much as feasible (medium-risk) by **end of 2035**. Hybrid schemes recommended where suitable. An FAQ was published 15 Apr 2026 (secondary).

## RFCs to know

All checked on rfc-editor.org on 2026-12-11.

| RFC | Date / status | One line |
|---|---|---|
| [10024](https://www.rfc-editor.org/rfc/rfc10024) | Aug 2026, Proposed Standard | ECDHE-MLKEM hybrid groups for TLS 1.3: `X25519MLKEM768` 0x11EC, `SecP256r1MLKEM768` 0x11EB, `SecP384r1MLKEM1024` 0x11ED |
| [9964](https://www.rfc-editor.org/info/rfc9964) | May 2026, Proposed Standard | ML-DSA in JOSE and COSE: `alg` `ML-DSA-44/65/87`, key type `AKP` |
| [10073](https://www.rfc-editor.org/info/rfc10073) | Nov 2026, Proposed Standard | Composite ML-DSA (with RSA, ECDSA, Ed25519, Ed448) for X.509 |
| [9881](https://www.rfc-editor.org/info/rfc9881) | Oct 2025, Proposed Standard | ML-DSA algorithm identifiers for X.509 certificates and CRLs |
| [9935](https://www.rfc-editor.org/info/rfc9935) | Mar 2026, Proposed Standard | ML-KEM algorithm identifiers for X.509 |
| [9909](https://www.rfc-editor.org/info/rfc9909) | Dec 2025, Proposed Standard | SLH-DSA algorithm identifiers for X.509 |
| [9980](https://www.rfc-editor.org/info/rfc9980) | Jun 2026, Proposed Standard | Post-quantum OpenPGP: ML-KEM and ML-DSA with ECC, SLH-DSA |
| [10042](https://www.rfc-editor.org/info/rfc10042) | Aug 2026, Informational | Hybrid ML-KEM SSH key exchange: `mlkem768x25519-sha256`, `mlkem768nistp256-sha256`, `mlkem1024nistp384-sha384` |

## EU and national guidance: what to check

Research targets, not facts. For each one that applies to the project's jurisdiction or sector, find the current document, its date, and the answer to the question.

| Source | Where to look | What to check |
|---|---|---|
| NIS2 (Directive (EU) 2022/2555) and national transpositions | EUR-Lex; national cyber agency | Does the entity fall in scope? Do national rules or the Art. 21 implementing acts name cryptography or PQ explicitly? Usually PQ enters via "state of the art" risk management, not a dated rule. |
| DORA (Regulation (EU) 2022/2554) | EUR-Lex; ESAs RTS on ICT risk management | Financial entities: RTS cryptography requirements (crypto policy, key lifecycle, "updated" crypto in response to cryptanalysis). Any PQ-specific supervisory guidance? |
| Germany, BSI | bsi.bund.de, TR-02102-1/-2/-3/-4 | Recommended PQ algorithms and parameter sets (BSI has favoured hybrids and higher parameter sets, e.g. ML-KEM-1024, FrodoKEM, Classic McEliece — re-verify); the Sep 2026 joint BMDS/BMI/BSI guideline reportedly adopting the EU dates (secondary). |
| France, ANSSI | cyber.gouv.fr | Position on hybrid-only vs. standalone PQ; dates when PQ becomes required for qualified products. |
| UK, NCSC | ncsc.gov.uk ("Timelines for migration to PQC") | Milestones (discovery, priority migration, completion; 2035 completion per secondary sources). Preferred parameter sets (ML-KEM-768 / ML-DSA-65). |
| Belgium, CCB | ccb.belgium.be, Safeonweb@work | Any published PQC guidance or NIS2 CyberFundamentals controls on cryptography; national roadmap status (due by end of 2026 under the EU roadmap). |
| Netherlands, NCSC-NL / AIVD | ncsc.nl, aivd.nl ("PQC migration handbook") | Migration handbook version and recommended steps. |
| Australia, ASD | cyber.gov.au, Information Security Manual (ISM) cryptography chapter | Date after which traditional asymmetric algorithms are no longer approved (secondary sources say end of 2030; re-verify) and approved PQ parameter sets. |
| Canada, CCCS | cyber.gc.ca (ITSM.40.001 / PQC roadmap) | Federal milestones and recommended parameter sets. |

When a sector regulator (finance, health, telecom) has its own guidance, prefer it over general agency guidance and cite both.
