"""
Integration check for UAT-REV-01 through UAT-REV-03.

Prerequisites:
  - Accumulator port-forwarded to localhost:8080
  - Governance Service port-forwarded to localhost:3000
  - GOV_ADMIN_TOKEN or GOV_JWT_SECRET exported locally
  - API keys match the deployed Kubernetes secrets

Run:
  python test/test_governance_uat.py
"""

import base64
import hashlib
import hmac
import json
import os
import time
from pathlib import Path

import requests
from cryptography.hazmat.primitives import serialization


ACC_URL = os.getenv("ACC_URL", "http://localhost:8080")
GOV_URL = os.getenv("GOV_URL", "http://localhost:3000")
ACC_API_KEY = os.getenv(
    "ACC_API_KEY",
    "/zWgZdpBePIBiBbxVftRw6HjIyMFFb/u1tkpYqzxUiY=",
)
ROOT = Path(__file__).resolve().parents[1]
KEYS_FILE = Path(os.getenv("VALIDATOR_PRIVATE_KEYS_FILE", ROOT / "keys.json"))


def base64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def admin_token() -> str:
    configured = os.getenv("GOV_ADMIN_TOKEN")
    if configured:
        return configured

    secret = os.getenv("GOV_JWT_SECRET")
    if not secret:
        raise RuntimeError("Set GOV_ADMIN_TOKEN or GOV_JWT_SECRET")

    now = int(time.time())
    header = base64url(b'{"alg":"HS256","typ":"JWT"}')
    payload = base64url(json.dumps({
        "role": "admin",
        "username": "uat-runner",
        "iat": now,
        "exp": now + 600,
    }, separators=(",", ":")).encode())
    unsigned = f"{header}.{payload}"
    signature = base64url(
        hmac.new(secret.encode(), unsigned.encode(), hashlib.sha256).digest()
    )
    return f"{unsigned}.{signature}"


ADMIN_HEADERS = {
    "Authorization": f"Bearer {admin_token()}",
    "Content-Type": "application/json",
}
ACC_HEADERS = {
    "x-api-key": ACC_API_KEY,
    "Content-Type": "application/json",
}


def request(method: str, url: str, **kwargs):
    response = requests.request(method, url, timeout=15, **kwargs)
    try:
        body = response.json()
    except Exception:
        body = response.text
    if response.status_code >= 400:
        raise AssertionError(f"{method} {url} -> {response.status_code}: {body}")
    return response.status_code, body


def state():
    _, body = request("GET", f"{ACC_URL}/accumulator/state")
    return body


def sign(validator_id: str, message: str) -> str:
    raw = KEYS_FILE.read_bytes()
    keys = None
    for encoding in ("utf-8-sig", "utf-16"):
        try:
            keys = json.loads(raw.decode(encoding))
            break
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
    if keys is None:
        raise RuntimeError(f"Unsupported validator key JSON encoding: {KEYS_FILE}")
    private_key = serialization.load_pem_private_key(
        keys[validator_id]["priv"].encode(),
        password=None,
    )
    return base64.b64encode(private_key.sign(message.encode())).decode()


def approve(proposal: dict, validator_id: str):
    _, body = request(
        "POST",
        f"{GOV_URL}/proposals/{proposal['id']}/approve",
        json={
            "validatorId": validator_id,
            "signature": sign(validator_id, proposal["signingMessage"]),
        },
    )
    return body


def main():
    suffix = str(time.time_ns())
    credential_hash = hashlib.sha256(f"uat-revocation-{suffix}".encode()).hexdigest()
    idempotency_key = f"uat-revocation-{suffix}"

    _, health = request("GET", f"{GOV_URL}/health")
    assert health["threshold"] == 3
    assert health["validators"] >= 5

    request(
        "POST",
        f"{ACC_URL}/accumulator/add",
        headers=ACC_HEADERS,
        json={"cred_hash": credential_hash, "issuer_id": "uat-issuer"},
    )
    before = state()

    _, proposal = request(
        "POST",
        f"{GOV_URL}/proposals",
        headers=ADMIN_HEADERS,
        json={
            "action": "REVOKE_CREDENTIAL",
            "idempotencyKey": idempotency_key,
            "payload": {
                "cred_hash": credential_hash,
                "cred_ex_id": f"uat-{suffix}",
                "issuer_id": "uat-issuer",
                "reason": "UAT quorum test",
            },
        },
    )
    assert proposal["status"] == "PENDING"

    proposal = approve(proposal, "validator_1")
    proposal = approve(proposal, "validator_2")
    after_two = state()
    assert proposal["status"] == "PENDING"
    assert len(proposal["approvals"]) == 2
    assert after_two["epoch"] == before["epoch"]
    assert after_two["member_count"] == before["member_count"]
    print("PASS UAT-REV-01/02: two votes leave proposal pending and state unchanged")

    proposal = approve(proposal, "validator_3")
    after_three = state()
    assert proposal["status"] == "EXECUTED"
    assert len(proposal["approvals"]) == 3
    assert after_three["epoch"] == before["epoch"] + 1
    assert after_three["member_count"] == before["member_count"] - 1
    print("PASS UAT-REV-03: third unique vote executes exactly one revocation")

    _, replay = request(
        "POST",
        f"{GOV_URL}/proposals",
        headers=ADMIN_HEADERS,
        json={
            "action": "REVOKE_CREDENTIAL",
            "idempotencyKey": idempotency_key,
            "payload": {
                "cred_hash": credential_hash,
                "cred_ex_id": f"uat-{suffix}",
                "issuer_id": "uat-issuer",
                "reason": "UAT quorum test",
            },
        },
    )
    after_replay = state()
    assert replay["id"] == proposal["id"]
    assert replay["idempotentReplay"] is True
    assert after_replay["epoch"] == after_three["epoch"]
    print("PASS idempotency: repeated submission reuses proposal without re-execution")


if __name__ == "__main__":
    main()
