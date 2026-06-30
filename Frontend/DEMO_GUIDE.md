# SSI Dashboard — Demo Guide

**Dwiyasa Nakula / 5027221001 — ITS Surabaya 2026**

---

## Prerequisites

All services running in Kubernetes. Open **8 terminals** and port-forward:

```bash
kubectl port-forward svc/holder-agent         8031:8031 -n ssi-network &
kubectl port-forward svc/issuer-agent         8001:8001 -n ssi-network &
kubectl port-forward svc/verification-gateway 4000:4000 -n ssi-network &
kubectl port-forward svc/governance-service   3000:3000 -n ssi-network &
kubectl port-forward svc/accumulator-service  8080:8080 -n ssi-network &
kubectl port-forward svc/rekor-server         3100:3000 -n ssi-network &
kubectl port-forward svc/von-webserver        9000:8000 -n ssi-network &
```

Start the gateway:

```powershell
pip install -r ssi-dashboard/requirements.txt

# Must match JWT_SECRET in the Kubernetes ssi-secrets Secret.
$env:GOV_JWT_SECRET="<JWT_SECRET>"

# PoC only: signs validator votes locally with keys.json.
$env:ENABLE_DEV_VALIDATOR_SIGNING="true"

uvicorn src.ssi_gateway:app --host 0.0.0.0 --port 8888 --reload
```

Run the React app:

```bash
cp ssi_dashboard_v2.jsx your-project/src/App.jsx
npm run dev
```

Open http://localhost:5173 — the **LIVE** dot in the top-right should turn green within 3 seconds.

---

## One-Time Setup (do this before any demo)

### Step 1 — Publish schema and cred def

1. Go to **Issuer** tab → click **① Setup & Connect**
2. In the "Step 2 — Publish Schema" card:
   - Schema Name: `Degree_Schema`
   - Attributes: `name, degree, university, gpa, date_issued`
   - Click **Publish to Ledger** (takes 5–15 seconds — Indy is writing)
3. In "Step 3 — Publish Cred Def":
   - Select the schema you just published from the dropdown
   - Tag: `default`
   - Click **Publish Cred Def** (another 5–15 seconds)

Now the issuer can issue credentials. Do this once; schemas and cred defs persist on the ledger forever.

---

## Full Demo Flow (every demo run)

### Scene 1 — Connect Holder to Issuer (30 seconds)

**Issuer tab → ① Setup & Connect:**

1. Click **Generate Invitation**
2. Click **Copy Invitation JSON**

**Holder tab (sidebar top):**

1. Paste the JSON into the "Connect to Issuer" textarea
2. Click **Join Network**
3. Wait 3–5 seconds → connection appears in issuer's connection list

✅ **What to say:** *"The holder's mobile wallet (ACA-Py agent) establishes a DIDComm v1 connection to the government issuer. No central server facilitates this — the connection uses the Indy ledger only for DID resolution."*

---

### Scene 2 — Issue a Verifiable Credential (1 minute)

**Issuer tab → ② Issue Credential:**

1. Select the holder connection from the dropdown
2. Select the cred def (e.g. `Degree_Schema:default`)
3. Fill in attributes:
   - `name` → Alice Smith
   - `degree` → Bachelor of Informatics
   - `university` → ITS Surabaya
   - `gpa` → 3.82
   - `date_issued` → 2025-07-15
4. Click **Send Credential Offer**

**Holder tab:**

- Sidebar shows **📨 Credential Offers (1)** with the new offer
- Click **Accept** → holder sends a credential request back to issuer
- Issuer issues the credential → it appears in the wallet within 3–5 seconds

✅ **What to say:** *"Issuance happens off-chain via DIDComm. The credential is stored in the holder's local Askar wallet, not on any server. The issuer registers the credential hash in the RSA accumulator — visible in DB Inspector → Accumulator State."*

**DB Inspector → Accumulator:** Epoch increments, member count increases — live proof.

---

### Scene 3 — Relying Party Verification with 2FA Challenge (2 minutes)

This is the thesis core. Show the full verification pipeline.

**RP tab:**

1. Select the holder from the connection dropdown
2. Set requested attributes: `degree, university`
3. Click **① Issue Challenge**

A large **6-character code** appears (e.g. `A3F9C1`).

✅ **What to say:** *"The RP issues a cryptographic challenge. The 6-character code is a human-readable representation — just like a TOTP 2FA code. The holder must embed the full 64-character nonce in their Verifiable Presentation. This binds the VP to this specific verification request — preventing replay attacks."*

**Copy the nonce** (click the "Copy Nonce" button).

**Holder tab:**

1. Select the degree credential in the sidebar
2. Paste the nonce into the **"ZKP Revocation Proof"** field
3. Click **Generate ZKP Proof**
   - The accumulator service computes the Bezout non-membership witness
   - Proof appears: witness_a, witness_d, proof_hash — the verifier never sees the credential hash itself
4. Optionally: in the Predicate ZKP card, select `gpa`, set threshold `3.0`, click **Prove Predicate**
   - This proves GPA ≥ 3.0 without revealing the actual 3.82
5. Uncheck some attributes in Selective Disclosure (e.g. uncheck `gpa`, `date_issued`)
6. Click **Build Verifiable Presentation**

✅ **What to say:** *"The holder performs selective disclosure — only degree and university are revealed. The actual GPA is hidden behind a ZKP predicate. The revocation proof proves the credential is not revoked without revealing the credential ID to the verifier."*

**RP tab → click ② Request Proof**

- ACA-Py sends the proof request to the holder agent
- Holder tab sidebar shows **⚡ Proof Requests (1)**

**Holder tab:**

- Click **Present Credentials** on the incoming proof request
- ACA-Py automatically selects matching credentials and sends the VP

**RP tab auto-refreshes** (WebSocket event or 3-second polling):

- Step indicator advances to "Done"
- Disclosed attributes appear in the result panel
- Threshold-signed token appears (3-of-5 validators)

✅ **What to say:** *"The Verification Gateway ran the full pipeline: issuer signature check, ZKP revocation verification, predicate check, nonce anti-replay check, then issued a k=3-of-n=5 threshold-signed token. No single node could forge this result."*

**DB Inspector → Live Events:** Show the `proof_event → verified` event firing in real time.

---

### Scene 4 — Revocation Demo (1 minute)

**Issuer tab → ③ Records & Revoke:**

1. Find the issued credential, click **Propose Revoke**
2. Confirm the proposal is `PENDING` with `0/3` votes.
3. Click **V1** and **V2** in the Governance Proposals table.
4. Confirm the proposal remains `PENDING`, and the accumulator epoch/member count does not change.
5. Click **V3**.
6. Confirm the proposal becomes `EXECUTED` and the accumulator changes exactly once.

**DB Inspector → Fraud Alerts:**

- Multiple rapid, quorum-approved revocations produce a `RAPID_REVOCATION HIGH` alert.

**DB Inspector → Accumulator:**

- Epoch increments, member count decreases — the hash is removed from the accumulator root

✅ **What to say:** *"Revocation is not effective when proposed or after only two votes. The third unique validator signature reaches quorum and authorizes the Governance Service to update the accumulator exactly once."*

The **V1–V5** buttons are a local PoC validator simulator. Private keys remain
in the FastAPI gateway process and are not sent to the browser. A production
deployment must replace these buttons with independent validator services or
protected signing devices.

---

### Scene 5 — DB Inspector Tour (30 seconds)

Walk through each sub-section:

| Section                    | What to show                                                      |
| -------------------------- | ----------------------------------------------------------------- |
| **Accumulator**      | Live root value, epoch counter, recent ops                        |
| **Audit Log**        | Every ADD/REVOKE is append-only — epochs increase monotonically  |
| **Fraud Alerts**     | Any rapid revocation triggers appear here                         |
| **Transparency Log** | Rekor tree size — every verification is Merkle-hashed            |
| **VDR Ledger**       | Real Indy transactions — schema and cred def writes from Scene 1 |
| **Live Events**      | Raw WebSocket stream — no polling, purely push                   |

---

## Common Issues

| Problem                    | Fix                                                                                                                                                        |
| -------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| LIVE dot is gray           | Gateway not running or WebSocket blocked. Check `uvicorn` output.                                                                                        |
| "No connections" in Issuer | Run Scene 1 first. Connections take 3–5s to become active.                                                                                                |
| "No cred defs"             | Run Setup Steps 2 & 3. Ledger write takes 15s on first run.                                                                                                |
| ZKP proof fails            | Accumulator service on `:8080` may not be port-forwarded.                                                                                                |
| Holder doesn't see offer   | ACA-Py auto-accept is on. Check `kubectl logs svc/holder-agent`. Add `--webhook-url http://host.docker.internal:8888/webhooks` to holder ACA-Py args.  |
| Token not returned         | VG webhook must reach the gateway. Add `--webhook-url http://host.docker.internal:8888/webhooks` to verifier ACA-Py sidecar args in k8s-deployment.yaml. |

## ACA-Py webhook configuration

Add to **both** issuer, holder, and verifier agent args in `k8s-deployment.yaml`:

```yaml
- "--webhook-url"
- "http://host.docker.internal:8888/webhooks"
```

Then `kubectl apply -f k8s-deployment.yaml` and restart pods.
