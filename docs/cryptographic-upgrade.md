# Cryptographic upgrade and assurance plan

Status: implementation migration. This document is normative for the upgraded
path. The legacy Python accumulator and its `zkp.py` wrapper are not a security
mechanism and MUST NOT be cited as evidence of zero knowledge, non-membership
soundness, or unlinkability.

## 1. Adopted constructions

### Credential proof and status

The authoritative credential and status protocol is AnonCreds v1 as implemented
by ACA-Py/AnonCreds. A verifier requests a native non-revocation proof using an
identical `from` and `to` timestamp. The holder creates the randomized
presentation locally and ACA-Py verifies the credential signature, predicates,
and CL-accumulator non-revocation proof as one transcript.

Normative references:

- [AnonCreds v1 specification](https://hyperledger.github.io/anoncreds-spec/)
- [ACA-Py AnonCreds proof validation](https://aca-py.org/1.0.1/features/AnoncredsProofValidation/)
- [Aries RFC 0441 present-proof best practices](https://github.com/hyperledger/aries-rfcs/tree/main/concepts/0441-present-proof-best-practices)

No credential hash or hash-to-prime value is sent to a separate verification
service. No custom commitment hash is described as a zero-knowledge proof.
Predicate proofs are native AnonCreds predicates, not the former hash wrapper.

### Verification-token signature

Verification tokens use FROST Ed25519 and contain one ordinary Ed25519-verifiable
group signature. The selected primitive is RFC 9591 as implemented by Zcash
Foundation FROST 3.x. Application code MUST NOT implement Shamir sharing, DKG,
nonce generation, signature-share aggregation, refresh, or share repair.

Normative references:

- [RFC 9591: FROST](https://www.rfc-editor.org/rfc/rfc9591)
- [ZF FROST implementation](https://github.com/ZcashFoundation/frost)
- [ZF FROST guide](https://frost.zfnd.org/)

The Node.js gateway only constructs the compact JWS signing input, calls an
independently deployed signer group, and verifies the returned signature against
a pinned group public key. It has no weak fallback. The signer interface is:

```json
POST /v1/sign
{
  "key_id": "verification-token-2026-q3",
  "request_id": "random UUID",
  "purpose": "ssi-verification-result-v1",
  "message_b64": "base64(JWS signing input)"
}
```

```json
200 OK
{
  "key_id": "verification-token-2026-q3",
  "key_epoch": 4,
  "signature_b64": "base64(64-byte Ed25519 signature)",
  "participants": 3
}
```

`participants` is operational telemetry and is not trusted by the verifier. A
valid group signature under the pinned public key is the cryptographic evidence.

## 2. Formal accumulator and non-revocation argument

The project adopts the construction and proof system specified by AnonCreds; it
does not claim a new accumulator theorem. The implementation assurance argument
is therefore a refinement argument from the application flow to the mature
construction.

Let `PP` be an AnonCreds credential definition and revocation-registry
definition, `RL_t` the published revocation state at time `t`, `C` a credential,
and `PR` a verifier request containing nonce `n` and interval `[t,t]`.
`Present(C, PR, RL_t; r)` produces a randomized presentation `pi`, and
`Verify(PP, PR, RL_t, pi)` is the AnonCreds verifier.

Required properties are:

1. Completeness: for an honestly issued, non-revoked credential and current
   witness, verification accepts except with negligible probability.
2. Status soundness: an adversary cannot produce an accepting presentation for
   a credential revoked in `RL_t`, except with negligible probability under the
   assumptions of the adopted AnonCreds construction.
3. Credential unforgeability: an accepting presentation implies knowledge of a
   valid issuer signature and the attributes needed to satisfy the request,
   except with negligible probability.
4. Transcript privacy: unrevealed attributes, the link secret, credential
   signature, and revocation index are not disclosed by the presentation.
5. Freshness: `n` is unique and unpredictable, `[t,t]` satisfies the verifier's
   maximum-age policy, and a presentation is accepted at most once.

Application refinement obligations:

- `PR.non_revoked.from == PR.non_revoked.to` and the timestamp is within policy.
- ACA-Py reports cryptographic verification success before a token is issued.
- Every credential used by this policy carries `rev_reg_id` and `timestamp`.
- Revocation is published by the issuer's ACA-Py endpoint only after governance
  authorization.
- The verifier checks raw-to-encoded attribute consistency as required by the
  AnonCreds specification.
- Revocation registry definitions, entries, and tails files are resolved from
  authenticated, integrity-protected sources.

If any obligation fails, the result is rejected; the custom accumulator cannot
override it. This is the proof boundary suitable for this implementation. A new
cryptographic reduction for the old `A^a * d^p = g` wrapper would be misleading
because that wrapper disclosed a stable `p` and did not prove knowledge of the
committed credential.

## 3. FROST key lifecycle

### DKG ceremony

1. Select `n` operators in separate administrative and failure domains, and a
   threshold `t` satisfying the documented corruption and availability model.
2. Pin one reviewed ZF FROST release and its dependency lockfile. Review the
   security-audit scope and all security-relevant changes since that audit.
3. Give each operator a mutually authenticated identity key and an authenticated,
   confidential channel. The coordinator is untrusted for key secrecy.
4. Run the library's DKG protocol. Never use a dealer-generated production key.
5. Each participant verifies the common public-key package and ceremony
   transcript hash out of band. Publish the group public key, `key_id`, threshold,
   participant roster, software digest, and activation time to the transparency
   log. Never publish secret packages.
6. Run known-answer signing and negative tests before activation.

### Custody

- One encrypted key package per participant; no pod, volume, backup, or operator
  may contain two live shares.
- Use a hardware-backed or confidential-computing keystore where supported.
  Encryption keys are non-exportable and released only after workload identity
  and measured-image verification.
- Signers authenticate the request origin and enforce purpose, audience, message
  size, rate, expiry, and an allow-listed `key_id` before producing round-one
  commitments.
- FROST signing nonces are generated by the library CSPRNG, never persisted,
  never reused, and zeroized. A participant crash after nonce commitment aborts
  that session; it does not resume with the old nonce.
- Logs contain session-random IDs, outcome, key epoch, and coarse timing only.
  They exclude shares, nonces, signature shares, credentials, DIDs, and JWS
  payloads.

### Refresh, rotation, and removal

Share refresh and key rotation are different operations:

- Scheduled refresh uses the library's DKG refresh functionality, keeps the
  group public key, increments `key_epoch`, atomically activates all new shares,
  and securely destroys old shares after a signed checkpoint.
- Participant removal uses the supported refresh/removal procedure. Because an
  old roster may remain capable of signing if old shares survive, removal also
  requires evidence of share destruction and may require full key rotation.
- Cryptographic rotation runs a new DKG and creates a new `key_id` and public
  key. Verifiers accept both keys only for a bounded overlap. Tokens are five
  minutes long, so the overlap SHOULD be no longer than the maximum token TTL
  plus clock skew.
- Compromise triggers immediate new-key DKG, revocation of the old `key_id`, and
  transparency-log publication. Refresh alone is not a response to suspected
  exfiltration.

### Recovery

- A lost share is repaired only with the library's Repairable Threshold Scheme
  and authenticated participation by the required operators.
- Repair output is delivered directly to the recovered participant's new
  hardware-backed keystore. Helpers erase repair material after confirmation.
- Recovery is followed by share refresh. If compromise rather than loss cannot
  be excluded, perform complete key rotation instead.
- Offline backups contain independently encrypted participant packages and are
  tested quarterly. Backups never reconstruct or escrow the group secret.

### Production acceptance gate

Token issuance is not production-ready until all of the following exist as
testable evidence: independent signer workloads, completed DKG transcript,
pinned group key, two-round signing interoperability, encrypted share custody,
refresh drill, participant-removal drill, lost-share recovery drill, old-key
rejection after rotation, nonce-reuse fault injection, quorum-loss behavior, and
an external review of deployment code. The repository gateway intentionally
fails to start without signer URL, key ID, and pinned public key.

## 4. Unlinkability design and attacker model

### Protected relation

For two honest presentations `pi_0` and `pi_1`, the adversary should not decide
whether they came from the same credential with materially greater success than
random guessing, except from information the user intentionally reveals or from
out-of-scope traffic metadata. This is presentation unlinkability, not anonymity
against all auxiliary information.

Adversaries considered:

- one or colluding relying parties retaining complete application transcripts;
- a compromised verification gateway and transparency-log reader;
- issuer-verifier collusion using issuance records and presentation contents;
- up to `t-1` FROST participants;
- passive network observers at one endpoint; and
- an active replaying or message-tampering network attacker.

The following are outside the cryptographic claim and reported separately:
malicious holder devices, correlation through attributes intentionally revealed,
endpoint compromise, and a global passive adversary observing timing, packet
sizes, source/destination addresses, and the public revocation-update schedule.

### Protocol rules

- Pairwise DIDComm relationships are used; no public holder DID appears in the
  presentation or result token.
- AnonCreds rerandomizes each presentation and hides the credential signature,
  link secret, unrevealed attributes, and revocation index.
- Each request has a 256-bit random challenge and a single-use record.
- Result tokens contain a fresh `jti`, a session-local exchange ID, coarse status
  time, and booleans only. They exclude holder DID, issuer DID, schema ID,
  attribute names, revocation index, accumulator witness, and proof transcript.
- Public audit records use random event IDs and hour buckets. They do not hash a
  presentation or exchange ID; a deterministic hash would itself be correlation
  material.
- Storage applies TTLs and data minimization. Cross-verifier analytics over
  connection IDs or raw transcripts are prohibited.

### Traffic analysis

Application-layer randomization does not defeat a global observer. Stronger
traffic-analysis resistance needs an anonymous transport or relay design,
message padding to fixed size classes, batching/mixing, cover traffic, delayed
audit publication, and independent ingress/egress trust domains. Those controls
have substantial latency and operational cost and are not implemented here.
The thesis and evaluation MUST label global traffic-analysis resistance as an
open limitation, not as a passed unlinkability property.

## 5. Evaluation protocol

### Formal/model checks

- Map every accepted application state to the AnonCreds verification preconditions
  above and prove fail-closed behavior for missing/stale status data.
- Model nonce consumption and token issuance as a state machine and check safety:
  one challenge leads to at most one accepted presentation and one token.
- Verify FROST signatures using an independent Ed25519 implementation and check
  that fewer than `t` participants cannot obtain a signature.

### Empirical unlinkability experiment

Generate at least 10,000 presentations, balanced between same-credential and
different-credential pairs, across multiple holders and relying parties. Strip
intentionally revealed attributes and train/test a classifier on separate
holders. Features are serialized field presence/length, identifiers, proof
elements, token fields, audit records, timing, and message sizes.

Report ROC-AUC with bootstrap 95% confidence intervals. The application-layer
acceptance criterion is an interval containing 0.5 and an upper bound no greater
than 0.55 after excluding explicit disclosures. Run ablations for presentation
only, presentation plus token, presentation plus audit, endpoint traffic, and
global traffic. The global-traffic result is descriptive and is expected to show
residual linkage until the transport controls above are deployed.

### Negative and lifecycle tests

- revoked credential at the requested timestamp;
- stale and future revocation timestamp;
- replayed presentation and challenge;
- stable-field scan across repeated presentations;
- signer outage and fewer-than-threshold availability;
- forged, malformed, wrong-key, old-key, and expired token;
- signer crash after round-one commitment;
- DKG complaint/invalid-share path;
- refresh with one offline participant;
- removed participant attempting to sign;
- repaired share followed by refresh; and
- compromise response with complete key rotation.

Existing measurements from the legacy custom proof are historical only. They
cannot be reused as evidence for the upgraded construction; performance,
security, privacy, and compliance results must be rerun end to end.
