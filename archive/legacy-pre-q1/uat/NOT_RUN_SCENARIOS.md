# How To Execute The 6 NOT-RUN UAT Scenarios

> **Historical notice:** this document describes the retired custom
> accumulator/ZKP evaluation path. In particular, UAT-PRV-02 does not establish
> unlinkability because the legacy proof exposes stable credential-derived
> fields. Do not use these scenarios as evidence for the upgraded AnonCreds and
> FROST architecture. Follow `evaluation_guide.md`; retain this file only to
> explain which historical scenarios were not executed.

This document explains, step by step, how to execute the six UAT scenarios that
were marked **NOT RUN** in `UAT_RESULTS_2026-06-24.md`. They are all non-critical
UI / edge-case scenarios that were out of scope for the code-fix re-test, but are
required for a 100% complete UAT sign-off.

The six scenarios are:

| # | ID | Priority | What it tests |
|---|---|---|---|
| 1 | UAT-ENV-03 | High | Loss of a supporting service is detected and surfaced |
| 2 | UAT-CON-02 | High | An invalid / tampered invitation is rejected |
| 3 | UAT-CRED-04 | Medium | UI blocks issuance when a required field is empty |
| 4 | UAT-CRED-05 | Medium | Repeated issuance clicks do not create duplicate credentials |
| 5 | UAT-PRV-02 | High | Two VPs from the same credential with different nonces are unlinkable |
| 6 | UAT-VER-06 | High | Holder rejecting / timing out a proof request produces no token |

Each scenario below has: **goal**, **preconditions**, **manual steps** (with the
exact endpoints/clicks), **expected result**, and **how the automated runner
covers it** (see `test/run_uat_all.py`).

---

## 0. Shared preconditions (do once before any scenario)

1. Cluster up, 23/23 pods Ready in namespace `ssi-network`.
2. These port-forwards active (each in its own terminal or background task):

   ```
   kubectl port-forward svc/accumulator-service   8080:8080 -n ssi-network
   kubectl port-forward svc/governance-service    3000:3000 -n ssi-network
   kubectl port-forward svc/verification-gateway  4000:4000 -n ssi-network
   kubectl port-forward svc/verification-gateway  8021:8021 -n ssi-network   # verifier ACA-Py admin
   kubectl port-forward svc/verification-gateway  8031:8031 -n ssi-network   # holder   ACA-Py admin
   kubectl port-forward svc/von-network           8000:8000 -n ssi-network
   kubectl port-forward svc/rekor                 3100:3000 -n ssi-network
   ```
3. Dashboard running: `http://localhost:5173` (HTTP 200).
4. BFF running locally in Anaconda:
   ```
   cd Frontend\ssi-dashboard\src
   uvicorn ssi_gateway:app --host 0.0.0.0 --port 8888 --reload
   ```
   Health: `http://localhost:8888/health` → HTTP 200.
5. A connected Holder wallet that already holds Alice Smith's degree credential
   (created during the prior UAT — connection id and cred_def_id are reused).

> **Tip:** `test/run_uat_all.py` sets up port-forwards is NOT something it does —
> start the port-forwards and the BFF yourself, then run the script. The script
> only drives HTTP calls.

---

## 1. UAT-ENV-03 — Supporting service loss is detected

**Priority:** High
**Goal:** When a supporting service goes down, the dashboard / BFF reports it as
unhealthy and surfaces the outage (no silent failure).

### Manual steps
1. Confirm baseline health is all-green:
   ```
   curl -s http://localhost:8888/health
   ```
   Expect JSON where every service `up: true`.
2. Scale the accumulator service down to 0 replicas:
   ```
   kubectl scale deploy/accumulator-service --replicas=0 -n ssi-network
   ```
3. Wait ~20 seconds (the BFF health loop polls every 15 s), then re-check:
   ```
   curl -s http://localhost:8888/health
   ```
4. Open the dashboard `http://localhost:5173` — the Live Events / health panel
   should show the accumulator as down/red without a manual refresh.

### Expected result
- BFF `/health` reports accumulator `up: false`.
- Dashboard reflects the outage automatically (via the `/ws` `service_health`
  events).
- No 500 / unhandled error in the BFF; other services stay `up: true`.

### Restore
```
kubectl scale deploy/accumulator-service --replicas=1 -n ssi-network
```
Wait until `/health` is all-green again.

### Automated coverage
`run_uat_all.py::test_uat_env_03` performs steps 1–3 against `/health` only
(no dashboard UI assertion). It scales the deployment to 0, polls `/health` until
the accumulator flips to `up: false`, asserts, then restores replicas to 1.
The dashboard visual assertion (step 4) must be done by a human.

---

## 2. UAT-CON-02 — Invalid / tampered invitation is rejected

**Priority:** High
**Goal:** A connection invitation that has been tampered with (modified bytes) or
that is malformed must NOT produce an active connection.

### Manual steps
1. Get a valid invitation from the Issuer (BFF wraps ACA-Py):
   ```
   curl -s http://localhost:8888/issuer/connections
   ```
   Or generate a fresh one via the Issuer admin (`/out-of-band/create-invitation`
   on port 8001). Copy the full invitation URL / JSON.
2. Tamper with it — change one character inside the base64 `~eyJ...` service
   block, or truncate it.
3. Attempt to receive it on the Holder agent:
   ```
   curl -s -X POST http://localhost:8031/out-of-band/receive-invitation \
        -H 'Content-Type: application/json' \
        -d '<tampered-invitation-json>'
   ```
4. Inspect the response and the Holder connection list:
   ```
   curl -s http://localhost:8031/connections
   ```

### Expected result
- ACA-Py returns an HTTP 4xx (400 / 422) with a decode / validation error.
- No new connection reaches `active`; the tampered invitation does not appear as
  a completed connection.
- The existing Issuer–Holder connection is unaffected.

### Automated coverage
`run_uat_all.py::test_uat_con_02` POSTs a deliberately malformed invitation
(`{"type":"https://didcomm.org/out-of-band/1.1/invitation","services":"NOT-JSON"}`)
to the holder admin and asserts a 4xx response with no new active connection.

---

## 3. UAT-CRED-04 — UI blocks issuance with a missing required field

**Priority:** Medium
**Goal:** The issuance form must prevent submission when a required attribute
(e.g. `name`) is empty.

### Manual steps
1. Open the dashboard → Issuer → "Issue Credential" form.
2. Fill the form but **leave `name` empty**; fill `degree`, `university`, `gpa`,
   `date_issued`.
3. Click **Issue**.

### Expected result
- The browser/UI shows a validation error ("name is required") and the request
  is **not** sent.
- No credential offer is created (check `http://localhost:8888/issuer/issued` —
  no new `cred_ex_id` appears).

### Notes
This is a **frontend validation** scenario. The BFF/ACA-Py will also reject an
empty attribute at the API level, but the UAT intent is the UI guardrail.

### Automated coverage
`run_uat_all.py::test_uat_cred_04` calls the BFF `/issuer/issue` endpoint with an
empty `name` attribute and asserts a 4xx (the API-level guardrail). The pure
browser form-validation must be checked manually by clicking through the UI.

---

## 4. UAT-CRED-05 — Repeated issuance clicks do not duplicate credentials

**Priority:** Medium
**Goal:** Clicking "Issue" multiple times rapidly must not create duplicate
credentials in the holder wallet or duplicate entries in the accumulator.

### Manual steps
1. Note the current accumulator member count:
   ```
   curl -s http://localhost:8888/accumulator/state | python -c "import sys,json;print(json.load(sys.stdin)['member_count'])"
   ```
2. On the dashboard, click **Issue** 3 times rapidly for the **same** attributes
   (same name/degree/etc.).
3. Check the holder wallet and accumulator again:
   ```
   curl -s http://localhost:8888/holder/credentials   # count credentials
   curl -s http://localhost:8888/accumulator/state     # member_count
   curl -s http://localhost:8888/issuer/issued         # exchange records
   ```

### Expected result
- Only **one** new credential is stored in the holder wallet (the duplicates are
  suppressed, either by the UI disabling the button after first click, or by
  idempotency at the issuer/accumulator layer).
- `member_count` increases by exactly 1.
- Only one `cred_ex_id` with the given attributes.

### Automated coverage
`run_uat_all.py::test_uat_cred_05` fires 3 concurrent identical `/issuer/issue`
calls and asserts that exactly one new credential/accumulator member results.
(With the current non-idempotent ACA-Py send-offer, the realistic pass criterion
is "the UI disables the button" — the script documents the API behaviour and
flags if more than one accumulator add succeeds.)

---

## 5. UAT-PRV-02 — Two VPs from one credential with different nonces are unlinkable

**Priority:** High
**Goal:** Building two Verifiable Presentations from the **same** credential but
with **different nonces** must yield different commitments / proof hashes, so the
two presentations cannot be correlated by a verifier.

### Manual steps
1. Pick a credential hash for an active (non-revoked) credential held by Alice.
   You can derive it from a `cred_ex_id` using the BFF's `_make_hash` (sha256 of
   the cred_ex_id), or use the accumulator `/accumulator/export` to list members.
2. Create two non-membership proofs with two different nonces:
   ```
   NONCE1=$(python -c "import secrets;print(secrets.token_hex(16))")
   NONCE2=$(python -c "import secrets;print(secrets.token_hex(16))")

   curl -s -X POST http://localhost:8080/zkp/create-non-membership-proof \
        -H 'Content-Type: application/json' \
        -d "{\"cred_hash\":\"$CRED_HASH\",\"nonce\":\"$NONCE1\"}"

   curl -s -X POST http://localhost:8080/zkp/create-non-membership-proof \
        -H 'Content-Type: application/json' \
        -d "{\"cred_hash\":\"$CRED_HASH\",\"nonce\":\"$NONCE2\"}"
   ```
3. Compare the `proof.commitment` and `proof.proof_hash` fields of the two
   results.

### Expected result
- Both proofs verify as valid (the credential is not revoked).
- `commitment` **differs** between the two (it binds the nonce).
- `proof_hash` **differs** between the two.
- Neither proof reveals the `cred_hash` to the verifier.
- Therefore the two presentations are **unlinkable**.

### Automated coverage
`run_uat_all.py::test_uat_prv_02` does exactly this: creates two proofs with two
random nonces for the same active credential hash, then asserts
`commitment1 != commitment2` and `proof_hash1 != proof_hash2`, and that neither
response contains the raw `cred_hash` string.

---

## 6. UAT-VER-06 — Holder rejects / times out a proof request → no token

**Priority:** High
**Goal:** If the Holder does **not** send a presentation (rejects or lets the
request time out), the verifier exchange must **not** reach `verified=true` and
**no threshold token** must be issued.

### Manual steps
1. Verifier issues a challenge and a proof request (as in UAT-VER-01/02):
   ```
   curl -s -X POST http://localhost:8888/verifier/challenge
   # → { "nonce": "...", "code": "XXXXXX", "expires_in": 300 }

   curl -s -X POST http://localhost:8888/verifier/request-proof \
        -H 'Content-Type: application/json' \
        -d '{"connection_id":"<verifier-holder-conn>","nonce":"<nonce>","requested_attributes":{"attr1_referent":{"name":"degree"}}}'
   # → { "presentation_exchange_id": "<ex_id>", ... }
   ```
2. **Do NOT send a presentation.** Either:
   - Let the challenge expire (wait > 300 s), or
   - Abandon the exchange on the holder side:
     ```
     curl -s -X DELETE http://localhost:8031/present-proof-2.0/records/<holder_pres_ex_id>
     ```
3. Poll the verifier result:
   ```
   curl -s http://localhost:8888/verifier/result/<ex_id>
   ```

### Expected result
- `state` never becomes `done` with `verified=true`; it stays at `request-sent`
  (or `done` with `verified=false`/`abandoned`).
- `threshold_token` is **null**.
- No Rekor entry is appended for this exchange (the VG only signs/appends on
  `verified=true`).
- Accumulator epoch does not change due to this exchange.

### Automated coverage
`run_uat_all.py::test_uat_ver_06` creates a challenge + proof request, then
**never** sends a presentation. It polls `/verifier/result/<ex_id>` for ~60 s and
asserts that `verified` never becomes `true` and `threshold_token` stays null. It
also checks that the Rekor tree size does not increase for this exchange.

---

## Quick reference — endpoints used

| Purpose | Method & URL |
|---|---|
| BFF health (all services) | `GET http://localhost:8888/health` |
| Accumulator state | `GET http://localhost:8888/accumulator/state` |
| Accumulator export (members/revoked) | `GET http://localhost:8888/accumulator/log` |
| Issuer connections | `GET http://localhost:8888/issuer/connections` |
| Issue credential | `POST http://localhost:8888/issuer/issue` |
| Issued records | `GET http://localhost:8888/issuer/issued` |
| Holder credentials | `GET http://localhost:8888/holder/credentials` |
| Holder proof requests (pending) | `GET http://localhost:8888/holder/proof-requests` |
| Holder send proof | `POST http://localhost:8888/holder/send-proof` |
| Verifier challenge | `POST http://localhost:8888/verifier/challenge` |
| Verifier request-proof | `POST http://localhost:8888/verifier/request-proof` |
| Verifier result + token | `GET http://localhost:8888/verifier/result/<ex_id>` |
| ZKP non-membership proof | `POST http://localhost:8080/zkp/create-non-membership-proof` |
| Rekor log | `GET http://localhost:3100/api/v1/log` |
| Holder ACA-Py admin (direct) | `http://localhost:8031` |
| Verifier ACA-Py admin (direct) | `http://localhost:8021` |

---

## Running everything at once

After the port-forwards and BFF are up, run:

```
C:\Users\dwiyasa\anaconda3\python.exe test\run_uat_all.py
```

This runs **all** UAT scenarios (the 35 that already passed + the 6 NOT RUN) in a
single pass and prints a per-scenario PASS/FAIL table plus a final summary. See
the script header for options (e.g. `--only not-run` to run just these six, or
`--skip-slow` to skip ENV-03 which scales a deployment).
