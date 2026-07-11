# Q1 Execution Roadmap

## Start here

Yes, complete the eight required steps, but use the gated order in this
document. Do not begin large-scale evaluation or manuscript rewriting before the
authoritative AnonCreds and FROST paths work end to end.

The immediate sequence is:

```text
freeze and archive historical evidence
  -> fix the contribution and threat model
  -> provision a research-grade external FROST deployment
  -> bind FROST to revocation authorization
  -> create fresh revocable AnonCreds data
  -> replace evaluation runners
  -> run experiments
  -> rewrite paper
  -> external review
```

Each phase has an exit gate. Do not proceed when that gate fails.

## Phase 0 — Protect the workspace and historical evidence

### Goal

Preserve old results without allowing them to be confused with Q1 evidence.

### Steps

1. Review the current dirty worktree:

   ```powershell
   git status --short
   git diff --check
   ```

2. Do not restore or overwrite unrelated user changes, including the already
   deleted proposal PDFs and untracked thesis material.
3. Keep populated `k8s-secrets.yaml`, signer shares, wallet keys, and test
   identities out of Git.
4. Use `archive/legacy-pre-q1/` for old generated reports and UAT documents.
5. Keep legacy source code temporarily when manifests or baseline comparisons
   still depend on it. “Historical” does not mean “safe to delete.”
6. Create a dedicated branch/commit after reviewing the changes manually.

### Exit gate

- Historical outputs are under `archive/legacy-pre-q1/`.
- No secret or signer share is present in the archive.
- `git diff --check` passes.
- Current source and deployment files have not been moved accidentally.

## Phase 1 — Freeze the scientific contribution

### Goal

Prevent the paper from becoming an unfocused collection of SSI, blockchain,
ZKP, threshold, audit, and post-quantum claims.

### Steps

1. Use this working research question:

   > Can a multi-authority revocation workflow provide atomic, auditable status
   > transitions without adding correlatable material to native AnonCreds
   > presentations?

2. Define the principal contribution as:

   - a canonical governance-authorized status transition;
   - native AnonCreds non-revocation verification;
   - one genuine FROST signature authorizing the mutation;
   - privacy-minimized transparency evidence; and
   - formal and empirical evaluation of safety/privacy/availability trade-offs.

3. Define adversaries:

   - fewer than `t` corrupted FROST participants;
   - malicious or compromised governance validators;
   - colluding relying parties;
   - compromised gateway or public-log reader;
   - replaying network adversary; and
   - separately, a global traffic observer.

4. Freeze allowed and prohibited claims using
   `docs/Q1_UPGRADE_SUMMARY.md` and `docs/cryptographic-upgrade.md`.
5. Do not include zk-STARK or post-quantum implementation in this paper. Record
   end-to-end PQ migration as future work.

### Deliverable

Create a one-page contribution memo containing the research question, three to
five contributions, threat model, assumptions, and exclusions. Reuse it when
rewriting the abstract and introduction.

### Exit gate

Every proposed experiment maps to a contribution or threat-model claim. Remove
experiments that do not answer the research question.

## Phase 2 — Provision the external FROST research deployment

### Goal

Produce one Ed25519-compatible group signature using a real threshold of
independent signer workloads, without implementing threshold cryptography in the
Node.js services.

### Important implementation boundary

Use Zcash Foundation FROST 3.x as the cryptographic library. The ZF
`frost-tools`/`frostd` project is explicitly a demo/reference tool and its
coordinator/participant programs are marked WIP. It may be used to learn the
protocol or create a clearly labelled lab baseline, but not as evidence of a
production-ready custody system.

For the paper's research deployment, either:

1. use a reviewed external signer product/service that exposes arbitrary-message
   FROST Ed25519 signing and lifecycle operations; or
2. commission/review a thin signer service that directly uses ZF FROST for DKG,
   signing, refresh, and repair while implementing only authenticated transport,
   policy, storage, and orchestration.

Do not write curve arithmetic, Shamir sharing, nonce generation, signature-share
verification, or aggregation yourself.

### Topology

For a 3-of-5 experiment:

```text
signer-1  separate identity and storage
signer-2  separate identity and storage
signer-3  separate identity and storage
signer-4  separate identity and storage
signer-5  separate identity and storage
coordinator/relay  no secret share
gateway  pinned group public key only
```

For meaningful independence, place signers across at least three administrative
or failure domains. Five replicas controlled by one service account and one
shared volume do not demonstrate distributed custody.

### DKG ceremony checklist

1. Pin the ZF FROST version and dependency lockfile.
2. Build reproducible signer images and record their digests.
3. Generate a distinct authenticated transport identity for each participant.
4. Configure mutually authenticated, encrypted channels.
5. Allocate one encrypted, access-controlled store per participant.
6. Agree out of band on participant identities, `t=3`, `n=5`, ciphersuite,
   session ID, and software digest.
7. Run the library's DKG; do not use trusted-dealer generation for the final
   research result.
8. Each participant compares the common public-key package hash out of band.
9. Export only the group public key and public-key package.
10. Assign an immutable key ID, for example
    `revocation-authorization-2026-q3`.
11. Sign known test messages with multiple valid three-signer subsets.
12. Confirm that two signers cannot produce a valid signature.
13. Store a sanitized ceremony record in the experiment artifacts.

### Required signer API

The current gateway adapter expects:

```http
POST /v1/sign
Content-Type: application/json
```

```json
{
  "key_id": "revocation-authorization-2026-q3",
  "request_id": "random UUID",
  "purpose": "ssi-revocation-authorization-v1",
  "message_b64": "base64 of exact canonical bytes"
}
```

and:

```json
{
  "key_id": "revocation-authorization-2026-q3",
  "key_epoch": 1,
  "signature_b64": "base64 of 64-byte Ed25519 signature",
  "participants": 3
}
```

The application must verify the signature under the pinned group key and ignore
`participants` as cryptographic evidence.

### Configure the gateway

1. Export the PEM group public key.
2. Encode it:

   ```powershell
   $groupKeyB64 = [Convert]::ToBase64String(
     [IO.File]::ReadAllBytes((Resolve-Path .\frost-group-public.pem))
   )
   ```

3. Populate local `k8s-secrets.yaml`:

   ```yaml
   stringData:
     FROST_SIGNER_URL: "https://<signer-endpoint>"
     FROST_KEY_ID: "revocation-authorization-2026-q3"
     FROST_GROUP_PUBLIC_KEY_B64: "<encoded PEM>"
   ```

4. Apply the secret without displaying it in logs:

   ```powershell
   kubectl apply -f k8s-secrets.yaml
   kubectl rollout restart deployment/verification-gateway -n ssi-network
   kubectl rollout status deployment/verification-gateway -n ssi-network
   ```

5. Run adapter tests:

   ```powershell
   Set-Location src/verification-gateway
   npm test
   ```

### Exit gate

- Real DKG completed.
- Exactly `t` participants sign successfully and `t-1` fail.
- Gateway validates the group signature with no fallback.
- No workload or backup contains more than one live share.
- DKG and known-answer evidence is preserved without secret data.

## Phase 3 — Move FROST to canonical revocation authorization

### Goal

Make genuine threshold authorization protect the paper's main operation:
credential revocation. Signing result tokens alone is not the strongest novelty.

### Canonical authorization object

Define one versioned object, for example:

```json
{
  "type": "SSI_REVOCATION_AUTHORIZATION",
  "version": 1,
  "proposal_id": "UUID",
  "rev_reg_id": "AnonCreds revocation registry ID",
  "cred_rev_id_commitment": "domain-separated commitment",
  "action": "REVOKE",
  "previous_status_root": "resolved prior accumulator/root",
  "policy_version": "governance-3-of-5-v1",
  "frost_key_id": "revocation-authorization-2026-q3",
  "issued_at": 0,
  "expires_at": 0
}
```

Do not invent an ambiguous JSON signing format. Select and document one
canonical serialization, domain separation string, field set, encoding, and
maximum size. Add golden test vectors.

### Implementation sequence

1. Governance collects and verifies policy approvals.
2. Governance freezes the proposal payload and resolves the expected previous
   status root.
3. Governance serializes the canonical authorization object.
4. Governance asks the external FROST group to sign the exact bytes.
5. Governance verifies the returned group signature locally.
6. The execution request to the issuer contains the authorization object and
   signature.
7. A verification boundary immediately before ACA-Py execution checks:

   - signature and pinned key ID;
   - purpose/domain;
   - expiry;
   - proposal idempotency;
   - action and registry binding; and
   - expected previous status root.

8. Only then call ACA-Py `/revocation/revoke`.
9. Publish the new status entry.
10. Append privacy-minimized transition evidence to the transparency log.
11. Mark the proposal `FINALIZED` only after status and audit confirmation.

### State machine

```text
PENDING
  -> POLICY_APPROVED
  -> THRESHOLD_AUTHORIZED
  -> STATUS_PUBLISHED
  -> AUDIT_COMMITTED
  -> FINALIZED
```

Any failure must remain retryable without permitting a second status mutation.

### Required tests

- changed field after signing;
- wrong registry or credential commitment;
- expired authorization;
- old key ID;
- wrong previous root;
- replayed proposal;
- concurrent final approvals;
- signer timeout;
- ACA-Py timeout after publication; and
- audit failure after status publication.

### Exit gate

No revocation mutation is possible through the evaluated service boundary
without a valid FROST group authorization, and retry/recovery tests preserve
at-most-once mutation.

## Phase 4 — Create fresh revocation-enabled AnonCreds test data

### Goal

Remove all dependence on credentials created for the legacy custom accumulator.

### Steps

1. Start from a clean, versioned evaluation namespace and wallet dataset.
2. Open the issuer ACA-Py Swagger/OpenAPI page and confirm the exact endpoints
   supported by the pinned ACA-Py image. Do not copy payloads from another
   version without checking its schema.
3. Create a new schema with:

   - several selectively disclosed attributes;
   - at least two integer attributes for predicates; and
   - synthetic values only.

4. Create a credential definition with revocation support enabled.
5. Create and publish the corresponding revocation registry definition and
   initial status entry.
6. Confirm tails/status artifacts are resolvable by holders and verifiers.
7. Issue credentials to at least 100 distinct synthetic holder records for
   functional/security work.
8. Create larger, separately versioned datasets for scaling and unlinkability.
9. Store ground-truth holder/credential labels only in protected evaluation
   metadata.
10. Run one manual lifecycle:

    ```text
    issue -> store -> present current non-revocation proof -> verify
    -> govern revocation -> publish -> attempt post-revocation proof -> reject
    ```

11. Export only sanitized identifiers and dataset manifests for reproducibility.

### Exit gate

- Every evaluated credential has a real `rev_reg_id` and `cred_rev_id`.
- Current non-revocation presentation passes.
- Post-revocation presentation fails.
- The custom accumulator is not queried by the authoritative verifier.

## Phase 5 — Replace the legacy evaluation runners

### Goal

Generate evidence for the upgraded system instead of reusing historical PASS
records.

### Keep legacy runners frozen

Do not silently edit old result files into the new schema. Keep legacy runners
available only for a labelled baseline until replacements are complete.

### Create new runners

Recommended layout:

```text
Eval/q1/
  common.py
  manifest.py
  evaluate_anoncreds.py
  evaluate_governance.py
  evaluate_frost.py
  evaluate_performance.py
  evaluate_unlinkability.py
  evaluate_audit.py
  evaluate_recovery.py
  analyze_results.py
  requirements.txt
```

Every runner must:

- obtain endpoints and credentials from environment variables;
- refuse default development secrets;
- write to a unique run directory;
- record commit, configuration hash, environment, seed, and timestamps;
- preserve failed and timed-out trials;
- distinguish `MEASURED`, `PARTIAL`, `NOT_RUN`, and `HISTORICAL`; and
- avoid placing PII or signer secrets in results.

### Unit-test the runners

Use fixtures for:

- malformed ACA-Py responses;
- revoked and non-revoked presentations;
- wrong FROST key and signature;
- partial signer outage;
- duplicate proposal execution; and
- classifier train/test holder separation.

### Exit gate

Each paper table is generated from a versioned raw-result schema, and every
metric can be traced to individual trials.

## Phase 6 — Execute the Q1 evaluation

Follow `evaluation_guide.md` in this order:

1. E0 code/configuration validation.
2. E1 native AnonCreds correctness/status.
3. E2 governance safety and atomicity.
4. E3 FROST lifecycle.
5. E4 performance/scalability.
6. E5 10,000-presentation unlinkability experiment.
7. E6 audit privacy/consistency.
8. E7 availability/recovery.
9. E8 manual compliance mapping.

Run at least these separated environments:

- local laptop/development baseline;
- higher-resource PC/server baseline; and
- multi-node k3s deployment with documented network topology.

Do not average environments into one result. Use at least five independent
process/deployment runs and report confidence intervals.

### Exit gate

- Raw artifacts are immutable and hashed.
- Predeclared acceptance criteria are applied consistently.
- Failed trials remain present.
- Every result in a paper table has a run ID and source artifact.

## Phase 7 — Rewrite the manuscript and paper

### Rewrite order

1. Threat model and assumptions.
2. Protocol and state machine.
3. Security/refinement argument.
4. Implementation boundary and adopted libraries.
5. Evaluation methodology.
6. Results and limitations.
7. Related work and novelty comparison.
8. Introduction and contributions.
9. Abstract.
10. Conclusion.

Do not update the abstract first; it should summarize the final measured paper.

### Mandatory manuscript corrections

- Replace custom-ZKP descriptions with native AnonCreds.
- Separate signed k-of-n governance from genuine FROST.
- Remove all old performance numbers from upgraded tables.
- Replace absolute “all attacks mitigated” language with scoped findings.
- Replace compliance percentages with requirement-by-requirement evidence.
- Report global traffic analysis and post-quantum security as limitations.
- Include negative and failed results.
- Make code/data availability and artifact versions explicit.

### Exit gate

An independent reader can map every abstract/conclusion claim to a theorem,
test, table, or documented limitation.

## Phase 8 — External review and submission readiness

### Required reviews

1. Cryptographic integration review:

   - canonical bytes and domain separation;
   - key pinning and rotation;
   - nonce/session handling;
   - FROST API and signature verification;
   - DKG/refresh/repair assumptions.

2. Distributed-systems review:

   - state machine;
   - locking/idempotency;
   - retry after partial failure;
   - root/version races;
   - audit/status consistency.

3. Privacy review:

   - transcript fields;
   - token and audit minimization;
   - retention;
   - classifier methodology;
   - traffic limitations.

4. Reproducibility review:

   - clean deployment from templates;
   - rerun sample experiment;
   - verify raw-to-table pipeline;
   - scan published artifact for secrets.

### Final submission checklist

- target journal scope and current quartile verified;
- paper follows journal length/data policies;
- novelty is compared directly with the closest recent schemes;
- artifact has a stable release/tag and integrity hashes;
- ethics/privacy statement included;
- conflicts and funding declared;
- no unsupported production, compliance, PQ, or global-unlinkability claim;
- all co-authors approve the final claims and artifact.

## Suggested work schedule

This is an indicative research schedule, not a guarantee.

| Weeks | Work |
|---|---|
| 1–2 | Phase 1, signer design/review, dataset plan |
| 3–5 | FROST deployment and DKG/lifecycle tests |
| 5–7 | Revocation authorization boundary and state machine |
| 7–8 | Fresh AnonCreds dataset and end-to-end lifecycle |
| 8–10 | New evaluation runners |
| 10–12 | Three-environment experiments and analysis |
| 12–14 | Manuscript rewrite and external review |

If the signer deployment or revocation state machine is not ready, narrow the
paper rather than simulating the missing mechanism.

## What to do today

1. Read `docs/Q1_UPGRADE_SUMMARY.md` and freeze the research question.
2. Decide who will operate the five independent FROST participants.
3. Decide whether the paper uses a reviewed external signer service or a
   reviewed thin service based directly on ZF FROST.
4. Create the DKG ceremony template and signer threat model.
5. Do not run the legacy evaluation suite for new paper results.
6. Start Phase 2 only after signer ownership, storage, authenticated transport,
   and review responsibility are assigned.

## References

- ZF FROST library: <https://github.com/ZcashFoundation/frost>
- ZF FROST guide: <https://frost.zfnd.org/>
- ZF frost-tools demo: <https://github.com/ZcashFoundation/frost-tools>
- RFC 9591: <https://www.rfc-editor.org/rfc/rfc9591>
- AnonCreds specification: <https://hyperledger.github.io/anoncreds-spec/>
- Local evaluation procedure: `evaluation_guide.md`
- Security design: `docs/cryptographic-upgrade.md`
