# UAT Execution Results — 23 June 2026

## Decision

**REJECTED / NOT ACCEPTED**

The deployment is operational and the primary issuance, presentation, and
3-of-5 governance flows execute. Acceptance criteria are not met because:

1. a revoked credential can still generate a proof that verifies as valid;
2. a verified presentation does not produce a threshold token;
3. the successful verification is not appended to Rekor;
4. not all manual UAT scenarios have been executed, so the required 90% pass
   rate cannot yet be established.

## Environment

- Kubernetes context: `docker-desktop`
- Namespace: `ssi-network`
- Pods ready: 23 of 23
- Dashboard: `http://localhost:5173` — HTTP 200
- Dashboard BFF: `http://localhost:8888/health` — HTTP 200, two WebSocket connections
- Issuer, Holder, Verification Gateway, Governance, Accumulator, VON, and
  Rekor health endpoints — HTTP 200
- Governance: threshold 3, validators 5, Redis ready
- Public Issuer DID: `Ke2LJcBJPnkwsQ8SGaRnXQ`

## Automated Suite Results

| Suite | Result |
|---|---|
| Governance UAT REV-01 to REV-03 | PASS |
| Governance proposal idempotency | PASS |
| Accumulator/ZKP/security/performance suite | 20 PASS, 0 FAIL |
| Dashboard issuance path | PASS; accumulator epoch 49 to 50 and members 25 to 26 |
| Actual Holder–Verifier dashboard path | Presentation verified, token missing |

Performance results:

| Operation | Average | P95 |
|---|---:|---:|
| Accumulator ADD | 56.5 ms | 161.9 ms |
| ZKP proof creation | 58.8 ms | 84.0 ms |
| ZKP proof verification | 147.8 ms | 204.9 ms |
| Membership witness | 89.2 ms | 157.8 ms |

## UAT Scenario Results

| ID | Status | Actual result |
|---|---|---|
| UAT-ENV-01 | PASS | Dashboard HTTP 200; BFF healthy with two WebSocket connections. |
| UAT-ENV-02 | PASS | All primary service health endpoints returned HTTP 200. |
| UAT-ENV-03 | NOT RUN | Requires intentionally stopping a supporting service. |
| UAT-ISS-01 | PASS | Public DID created, posted, and returned by Issuer wallet. |
| UAT-ISS-02 | PASS | Schema published to VON ledger. |
| UAT-ISS-03 | PASS | Credential definition published successfully. |
| UAT-CON-01 | PASS | Issuer–Holder and Verifier–Holder connections reached active state. |
| UAT-CON-02 | NOT RUN | Invalid invitation case not executed. |
| UAT-CRED-01 | PASS | Holder received the credential offer. |
| UAT-CRED-02 | PASS | Credential stored in Holder wallet with expected attributes. |
| UAT-CRED-03 | PASS | Dashboard issuance increased accumulator epoch and member count by one. |
| UAT-CRED-04 | NOT RUN | Missing-field UI validation not executed. |
| UAT-CRED-05 | NOT RUN | Repeated UI-click/idempotency case not executed. |
| UAT-HLD-01 | PASS | Holder wallet contained Alice Smith degree credential. |
| UAT-ZKP-01 | PASS | Non-membership proof creation and verification passed. |
| UAT-ZKP-02 | PASS | Satisfied predicate proof passed in backend suite. |
| UAT-ZKP-03 | PASS | Unsatisfied predicate proof was rejected. |
| UAT-PRV-01 | BLOCKED | Presentation verified, but BFF result returned an empty `presentation` object, so disclosed attributes could not be evidenced. |
| UAT-PRV-02 | NOT RUN | Correlation test using two presentations was not executed. |
| UAT-VER-01 | PASS | 64-character nonce and 6-character challenge code generated. |
| UAT-VER-02 | PASS | Proof request appeared in Holder wallet. |
| UAT-VER-03 | PASS | Holder submitted the presentation. |
| UAT-VER-04 | PASS | ACA-Py result was `state=done`, `verified=true`. |
| UAT-VER-05 | FAIL | Threshold token was null and token endpoint returned HTTP 404. |
| UAT-VER-06 | NOT RUN | Holder rejection/timeout case not executed. |
| UAT-SEC-01 | PASS | Reused nonce was rejected as replay. |
| UAT-SEC-02 | PASS | Modified proof hash produced `valid=false`. |
| UAT-SEC-03 | PASS | Accumulator mutation without API key returned HTTP 401. |
| UAT-SEC-04 | PASS | Governance proposal with fake JWT returned HTTP 403. |
| UAT-SEC-05 | PASS | Old-epoch proof produced `valid=false`, `epoch_valid=false`. |
| UAT-SEC-06 | PASS | Duplicate accumulator ADD returned HTTP 409. |
| UAT-REV-01 | PASS | Proposal remained pending before quorum. |
| UAT-REV-02 | PASS | Two votes left epoch and member count unchanged. |
| UAT-REV-03 | PASS | Third unique vote executed one revocation and incremented epoch. |
| UAT-REV-04 | FAIL | Revoked credential generated a proof that verified with `valid=true`. |
| UAT-REV-05 | PASS | Duplicate validator vote returned HTTP 409. |
| UAT-REV-06 | FAIL | Missing credential left accumulator unchanged, but governance returned HTTP 200 with `EXECUTION_FAILED` instead of a not-found response. |
| UAT-REV-07 | PASS | Validators 3, 4, and 5 reached quorum without validators 1 and 2. |
| UAT-AUD-01 | PASS | ADD and REVOKE entries appeared in ordered accumulator log tail. |
| UAT-AUD-02 | FAIL | Rekor tree size remained zero after a successful verification. |
| UAT-AUD-03 | PASS | Accumulator epochs were monotonically increasing. |
| UAT-FRD-01 | PASS | Rapid revocation generated a `RAPID_REVOCATION` alert. |
| UAT-LIVE-01 | NOT RUN | Full event-order verification in the browser was not executed. |

## Defects

### DEF-UAT-001 — Revoked credential produces a valid proof

- UAT: UAT-REV-04
- Severity: **Severity 1 — Critical**
- Expected: a revoked credential cannot produce a valid verification result.
- Actual: after ADD and REVOKE, proof creation returned HTTP 200 and proof
  verification returned `valid=true` at epoch 49.
- Likely cause: the accumulator tracks active credentials and removes a
  credential during revocation, while the verifier treats non-membership as a
  non-revocation proof. The proof semantics are therefore inverted.

### DEF-UAT-002 — Verified presentation has no token or Rekor entry

- UAT: UAT-VER-05, UAT-AUD-02
- Severity: **Severity 2 — High**
- Exchange: `4f81b264-d9d3-497a-b9d7-a5e59f33079c`
- Expected: successful verification issues a threshold token and appends an
  audit entry.
- Actual: ACA-Py returned `verified=true`; BFF returned
  `threshold_token=null`; Gateway token endpoint returned HTTP 404; Rekor tree
  size remained zero.
- Cause: verifier-agent sends webhooks to
  `http://host.docker.internal:8888/webhooks`, but token issuance and Rekor
  append logic are implemented at the Verification Gateway webhook routes on
  port 4000. The BFF does not forward the webhook to that middleware.

### DEF-UAT-003 — Missing credential revocation uses success HTTP status

- UAT: UAT-REV-06
- Severity: **Severity 3 — Medium**
- Expected: not-found rejection.
- Actual: accumulator state remained unchanged, but the third approval returned
  HTTP 200 and proposal status `EXECUTION_FAILED` with
  `Not a member — cannot revoke`.

## Test Harness Notes

- `test/test_e2e.py` sends `/verify` without `connection_id`; the direct Gateway
  call therefore receives ACA-Py HTTP 422 and is converted to HTTP 500.
- The same file expects an Issuer exchange to remain `request-received`, while
  the deployed Issuer auto-issues and advances directly to `done`.
- The actual dashboard/BFF path was executed separately and reached
  `verified=true`.

