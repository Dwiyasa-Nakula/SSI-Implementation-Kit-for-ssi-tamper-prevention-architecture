# SSI Dashboard

React dashboard and FastAPI Backend-for-Frontend for the SSI proof-of-concept.

## Backend

From the `Frontend` directory:

```powershell
pip install -r ssi-dashboard/requirements.txt

# Must match JWT_SECRET in the deployed ssi-secrets Secret.
$env:GOV_JWT_SECRET="<JWT_SECRET>"

# PoC-only validator simulator. Disable for production.
$env:ENABLE_DEV_VALIDATOR_SIGNING="true"

uvicorn src.ssi_gateway:app --host 0.0.0.0 --port 8888 --reload
```

The backend expects the service port-forwards documented in
`../DEMO_GUIDE.md`.

## Frontend

From `Frontend/ssi-dashboard`:

```powershell
npm install
npm run dev
```

Open `http://localhost:5173`.

## Governance Revocation

`Propose Revoke` creates an idempotent governance proposal. The accumulator is
unchanged until three unique Ed25519 validator approvals are accepted.

The V1–V5 controls are a local simulator backed by the development keys in the
repository root. They demonstrate the 3-of-5 flow but are not a production key
management design.

Run the integration check after the services are ready:

```powershell
$env:GOV_JWT_SECRET="<JWT_SECRET>"
python ..\..\test\test_governance_uat.py
```
