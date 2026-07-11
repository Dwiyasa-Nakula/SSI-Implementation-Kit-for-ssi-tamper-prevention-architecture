# Q1 Upgrade Summary

## Purpose

This document summarizes the security redesign, why it was necessary, what was
changed in the repository, which claims are now defensible, and what remains to
be completed before submitting the work to a Q1 journal.

The central publication direction is:

> A privacy-preserving, governance-controlled credential-status architecture
> that combines mature AnonCreds non-revocation proofs, threshold-controlled
> operations, and privacy-minimized transparency auditing.

The work must be presented as a systems-security contribution. It does not
introduce a new accumulator, zero-knowledge proof, or threshold-signature
primitive.

## Why the redesign was required

The original proof-of-concept contained three claims that exceeded its actual
security properties.

| Original mechanism | Problem | Decision |
|---|---|---|
| Custom RSA accumulator and hash-based “ZKP” | The proof exposed stable hash-to-prime and deterministic Bezout values. The outer randomized hash did not prove knowledge of the committed credential and did not provide unlinkability. | Retain only as historical/shadow telemetry; use native AnonCreds status proofs as authoritative. |
| Bundled Ed25519 signatures with HMAC fallback | This was multisignature simulation, not a genuine threshold signature. A fallback silently reduced security. | Replace it with a fail-closed adapter to an external FROST Ed25519 signer group. |
| Unlinkability inferred from different nonces and commitments | Different randomized fields do not compensate for stable correlation fields, application identifiers, audit hashes, or network metadata. | Define an attacker model, minimize transcript data, and require classifier-based empirical evaluation. |

The redesign follows a strict rule: mature cryptographic implementations are
adopted, while the application implements policy, state transitions, validation,
and integration only.

## Architecture before and after

| Concern | Previous path | Upgraded path |
|---|---|---|
| Credential proof | ACA-Py proof plus separate custom proof | One native randomized AnonCreds presentation |
| Revocation proof | Custom RSA non-membership wrapper | Native AnonCreds CL-accumulator non-revocation proof |
| Predicate proof | Hash commitment labelled as a ZKP | Native AnonCreds predicate proof |
| Status publication | Custom accumulator was mandatory | ACA-Py/AnonCreds revocation registry is authoritative |
| Governance | Independent signed approvals | Still k-of-n authorization; must be distinguished from threshold cryptography |
| Verification token | HS256 JWT carrying multiple partial/synthetic signatures | Compact EdDSA JWS with one FROST group signature |
| Signer failure | Synthetic HMAC fallback | Token issuance fails closed |
| Audit content | Exchange ID and proof-derived hash | Random event ID, coarse time bucket, outcome, and policy version |
| Privacy claim | Random fields interpreted as unlinkability | Explicit transcript, application, endpoint, and global-observer models |

## Implemented repository changes

### Native AnonCreds status flow

- Proof requests now require an AnonCreds `non_revoked` interval whose `from`
  and `to` values are identical.
- The holder presentation builder distinguishes requested attributes from
  predicates and attaches the credential candidate's revocation timestamp.
- Before issuing a result token, the gateway reloads the authoritative ACA-Py
  exchange record and rejects presentations that lack a revocation registry and
  timestamp for every source credential.
- Governance publishes revocation through the issuer's ACA-Py endpoint.
- The legacy custom accumulator can run only as an explicitly enabled migration
  shadow. Its result is never accepted by the verifier.

Relevant files:

- `Frontend/ssi-dashboard/src/ssi_gateway.py`
- `src/governance-service/index.js`
- `src/verification-gateway/index.js`

### Genuine threshold-signature integration boundary

`src/verification-gateway/threshold_signer.js` now:

- constructs the exact compact-JWS signing input;
- calls `POST /v1/sign` on an external signer service;
- requires a configured key ID and pinned Ed25519 group public key;
- verifies the returned 64-byte signature locally;
- rejects wrong-key, malformed, or unavailable-signer responses; and
- contains no local signing, HMAC, synthetic, or single-node fallback.

The application does not implement FROST rounds, Shamir sharing, DKG, share
refresh, repair, or aggregation. Those operations must use the reviewed Zcash
Foundation FROST implementation in independently operated signer workloads.

Focused tests cover successful external signing, signer outage, pinned-key
enforcement, and omission of stable holder data.

### Unlinkability redesign

- Holder DID, issuer DID, schema ID, credential hash, revocation index, attribute
  names, accumulator witness, and proof transcript are excluded from result
  tokens.
- Tokens use a fresh `jti`, five-minute validity, session-local exchange ID, and
  relying-party audience.
- Public audit records no longer contain exchange IDs or deterministic hashes of
  proof transcripts.
- The legacy privacy evaluator now identifies stable `prime_x`, `witness_a`, and
  `witness_d` fields as linkability failures.
- Global traffic-analysis resistance is explicitly outside the implemented
  claim.

### Deployment configuration

The gateway now requires:

```text
FROST_SIGNER_URL
FROST_KEY_ID
FROST_GROUP_PUBLIC_KEY_B64
```

These settings replace `VG_THRESHOLD` and the former connection between token
signing and the governance service. Docker Compose and Kubernetes manifests have
been updated. `k8s-secrets.template.yaml` contains placeholders only.

Never commit populated secret manifests or signer shares.

### Documentation

- `docs/cryptographic-upgrade.md` defines the construction choices, formal
  refinement argument, attacker model, DKG/custody/refresh/rotation/recovery
  controls, empirical evaluation design, and production acceptance gate.
- `evaluation_guide.md` defines the operational Q1 evaluation procedure.
- `readme.md` and `readme-en.md` distinguish the authoritative and historical
  mechanisms.

## Claims that may be made

After the corresponding experiments pass, the paper may claim:

- credential signatures, predicates, and non-revocation are verified as one
  native AnonCreds presentation;
- status changes require the configured multi-authority governance policy;
- verification tokens carry one externally produced FROST group signature;
- the gateway cannot issue a valid token when the signer group is unavailable;
- result tokens and public audit records exclude the listed deterministic holder
  and credential identifiers;
- replayed challenges and expired tokens are rejected; and
- the evaluated system tolerates the signer and validator failures demonstrated
  by the reported experiments.

## Claims that must not be made

Do not claim:

- that the project invented or formally proved a new accumulator/ZKP;
- that the legacy Python proof is zero knowledge or unlinkable;
- that signed k-of-n governance approvals are themselves a threshold signature;
- production-grade FROST until a real DKG and independent signer deployment are
  evaluated;
- global traffic-analysis resistance;
- post-quantum security;
- complete W3C, eIDAS/EUDI, or PCTF compliance based only on endpoint probes;
- that every tested attack is universally mitigated; or
- that historical accumulator measurements evaluate the upgraded system.

## Post-quantum decision

The current paper should not add zk-STARK merely as a feature. AnonCreds CL-RSA,
FROST Ed25519, DID keys, transport authentication, and transparency-log
signatures are classical mechanisms. Replacing only the presentation proof
would not make the architecture post-quantum.

Post-quantum anonymous credentials require a separate end-to-end design covering
credential signatures, holder binding, selective disclosure, predicates,
revocation, DIDs, threshold authorization, and audit signatures. This is future
work and is substantial enough for a separate paper.

## Q1 novelty assessment

The integration alone is not sufficiently novel. The strongest defensible
systems contribution is the combination of:

1. a formally specified governance-controlled status transition;
2. native unlinkable AnonCreds status verification;
3. one genuine threshold group signature at the authorization boundary;
4. privacy-minimized, publicly auditable transition evidence; and
5. a reproducible evaluation of safety, availability, performance, and
   linkability trade-offs.

For the strongest version of the paper, FROST should authorize a canonical
revocation command, not only a verification-result token. The signed command
should bind the proposal, revocation registry, hidden or access-controlled
credential index, previous status root, action, policy version, key epoch, and
expiry. ACA-Py should accept the mutation only after verifying that group
signature.

## Completion status

| Work item | Status |
|---|---|
| Native AnonCreds request and presentation integration | Implemented; live rerun required |
| ACA-Py authoritative revocation path | Implemented; revocable credential dataset required |
| FROST fail-closed gateway adapter | Implemented and unit-tested |
| External FROST signer group and DKG | Not provisioned |
| Share refresh, removal, repair, and rotation drills | Not run |
| FROST authorization of revocation command | Recommended next architectural change |
| Updated threat model and security boundary | Documented |
| New end-to-end security evaluation | Not run |
| New performance evaluation | Not run |
| Large-sample unlinkability experiment | Not run |
| Global traffic resistance | Not implemented; explicit limitation |
| Manuscript and paper results updated | Not complete |

## Required next steps

1. Provision independent signer workloads and conduct a documented FROST DKG.
2. Move the FROST signature boundary to the canonical revocation authorization.
3. Create new revocation-enabled credential definitions and reissue test data.
4. Replace legacy evaluation scripts with AnonCreds/FROST-aware runners.
5. Execute the experiments in `evaluation_guide.md` in at least three deployment
   environments.
6. Preserve raw results, configurations, software digests, and failure logs.
7. Update the manuscript, tables, figures, abstract, and conclusions using only
   newly generated evidence.
8. Conduct an external cryptographic and deployment review before submission.

## Validation already performed

- Three threshold-adapter tests pass.
- Verification-gateway JavaScript syntax checks pass.
- Governance-service JavaScript syntax checks pass.
- Repository diff whitespace validation passes.
- Python compilation was not performed in the current environment because no
  Python interpreter was available.

This validation establishes code-level adapter behavior only. It is not a
substitute for the end-to-end evaluation and signer lifecycle evidence required
for publication.
