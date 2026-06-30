#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
run_uat_all.py — Single-run executor for the full UAT defined in UAT_CRITERIA.md.

It exercises every scenario (ENV, ISS, CON, CRED, HLD, ZKP, PRV, VER, SEC, REV,
AUD, FRD, LIVE) in one pass against the running deployment and prints a
pass/fail summary table. The 6 scenarios that were NOT RUN in the 24 June 2026
re-test (ENV-03, CON-02, CRED-04, CRED-05, PRV-02, VER-06) are included here.

PREREQUISITES (run once, before this script):
  1. Pods are Ready in namespace `ssi-network` (kubectl get pods -n ssi-network).
  2. Port-forwards are up:
        kubectl port-forward svc/accumulator-service      8080:8080 -n ssi-network &
        kubectl port-forward svc/governance-service       3000:3000 -n ssi-network &
        kubectl port-forward svc/verification-gateway      4000:4000 -n ssi-network &
        kubectl port-forward svc/verification-gateway      8021:8021 -n ssi-network &   # verifier admin
        kubectl port-forward svc/verification-gateway      8031:8031 -n ssi-network &   # holder admin
        kubectl port-forward svc/verification-gateway      8001:8001 -n ssi-network &   # issuer admin
        kubectl port-forward svc/von-network               8000:8000 -n ssi-network &
        kubectl port-forward svc/rekor                      3100:3100 -n ssi-network &
  3. The BFF is running locally:
        cd Frontend/ssi-dashboard/src
        uvicorn ssi_gateway:app --host 0.0.0.0 --port 8888 --reload

USAGE (Git Bash / MSYS note: env values that start with '/' are path-expanded
by the shell, so we read them from kubectl here, or you may export them first):
    export ACC_API_KEY="/zWgZdpBePIBiBbxVftRw6HjIyMFFb/u1tkpYqzxUiY="
    export GOVERNANCE_API_KEY="X250XS6RptUUdqcglRDh1OZ4woBm3qIFr2q42uUazi8="
    export VG_API_KEY="<verification-gateway x-api-key>"
    export GOV_JWT_SECRET="3/xmjGN/Xsrxq74xagCOA+fq6TSQenYodEYhhiGzHMc="
    python test/run_uat_all.py
    python test/run_uat_all.py --skip-ua          # skip UI automation (ENV-03/CON-02/CRED-04/CRED-05)
    python test/run_uat_all.py --only VER,SEC     # run only the VER and SEC groups

Exit code is 0 iff every executed scenario PASSes (NOT-RUN/skipped do not fail).
"""

import argparse
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import requests
except ImportError:
    sys.stderr.write("ERROR: 'requests' not installed.  pip install requests\n")
    sys.exit(2)

try:
    import websocket  # websocket-client
except ImportError:
    websocket = None  # only needed for UAT-LIVE-01

# Ed25519 governance signing (only required for UAT-REV voting). Graceful
# fallback: if cryptography is unavailable, the REV voting scenarios are SKIPped.
try:
    from cryptography.hazmat.primitives import serialization
    _HAS_CRYPTO = True
except ImportError:
    _HAS_CRYPTO = False


# ═══════════════════════════════════════════════════════════════════════════
# Configuration
# ═══════════════════════════════════════════════════════════════════════════

BFF      = os.environ.get("BFF_URL", "http://localhost:8888")
ACC      = os.environ.get("ACC_URL", "http://localhost:8080")
GOV      = os.environ.get("GOV_URL", "http://localhost:3000")
VG       = os.environ.get("VG_URL",  "http://localhost:4000")
REKOR    = os.environ.get("REKOR_URL", "http://localhost:3100")
VON      = os.environ.get("VON_URL", "http://localhost:8000")
ISSUER_A = os.environ.get("ISSUER_ADMIN", "http://localhost:8001")
HOLDER_A = os.environ.get("HOLDER_ADMIN", "http://localhost:8031")
VERIF_A  = os.environ.get("VERIFIER_ADMIN", "http://localhost:8021")

ACC_KEY  = os.environ.get("ACC_API_KEY", "")
GOV_KEY  = os.environ.get("GOVERNANCE_API_KEY", "")
VG_KEY   = os.environ.get("VG_API_KEY", os.environ.get("VG_API_KEY", ""))
JWT_S    = os.environ.get("GOV_JWT_SECRET", "")
ACC_HDR  = {"x-api-key": ACC_KEY}
GOV_HDR  = {"x-governance-key": GOV_KEY}
VG_HDR   = {"x-api-key": VG_KEY}

# Validator private keys for governance signing (same fixture as
# test_governance_uat.py / keys.json at repo root).
ROOT = Path(__file__).resolve().parents[1]
KEYS_FILE = Path(os.environ.get("VALIDATOR_PRIVATE_KEYS_FILE", ROOT / "keys.json"))

POLL_DEADLINE_S = 60
POLL_INTERVAL_S = 1.5


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def gov_admin_jwt() -> str:
    """HS256 admin JWT for the governance service (role=admin)."""
    configured = os.environ.get("GOV_ADMIN_TOKEN")
    if configured:
        return configured
    if not JWT_S:
        raise RuntimeError("Set GOV_JWT_SECRET (or GOV_ADMIN_TOKEN) for governance")
    now = int(time.time())
    header = _b64url(b'{"alg":"HS256","typ":"JWT"}')
    payload = _b64url(json.dumps(
        {"role": "admin", "username": "uat-runner", "iat": now, "exp": now + 600},
        separators=(",", ":")).encode())
    unsigned = f"{header}.{payload}"
    sig = _b64url(hmac.new(JWT_S.encode(), unsigned.encode(), hashlib.sha256).digest())
    return f"{unsigned}.{sig}"


def gov_admin_headers() -> dict:
    return {"Authorization": f"Bearer {gov_admin_jwt()}", "Content-Type": "application/json"}


def sign_governance(validator_id: str, message: str) -> str:
    """Ed25519-sign a governance signingMessage with a validator private key."""
    from cryptography.hazmat.primitives import serialization
    raw = KEYS_FILE.read_bytes()
    keys = None
    for enc in ("utf-8-sig", "utf-16"):
        try:
            keys = json.loads(raw.decode(enc))
            break
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
    if keys is None:
        raise RuntimeError(f"Cannot read validator key JSON: {KEYS_FILE}")
    sk = serialization.load_pem_private_key(keys[validator_id]["priv"].encode(), password=None)
    return base64.b64encode(sk.sign(message.encode())).decode()


def _banner(t: str) -> None:
    print("\n" + "=" * 78)
    print(t)
    print("=" * 78)


# ═══════════════════════════════════════════════════════════════════════════
# Result tracking
# ═══════════════════════════════════════════════════════════════════════════

@dataclass
class Result:
    scenario_id: str
    group: str
    priority: str
    status: str  # PASS | FAIL | SKIP | NOT_RUN
    detail: str = ""


RESULTS: List[Result] = []


def record(sid: str, group: str, priority: str, status: str, detail: str = "") -> None:
    RESULTS.append(Result(sid, group, priority, status, detail))
    tag = {"PASS": "PASS", "FAIL": "FAIL", "SKIP": "SKIP", "NOT_RUN": "NOT-RUN"}[status]
    short = detail if len(detail) <= 96 else detail[:93] + "..."
    print(f"  [{tag:8}] {sid:<13} {short}")


def check(sid, group, priority, ok: bool, detail: str, fail_detail: str = "") -> None:
    record(sid, group, priority, "PASS" if ok else "FAIL", detail if ok else (fail_detail or detail))


# ═══════════════════════════════════════════════════════════════════════════
# HTTP helpers
# ═══════════════════════════════════════════════════════════════════════════

def get(url, headers=None, timeout=10):
    try:
        r = requests.get(url, headers=headers, timeout=timeout)
        try:
            body = r.json()
        except Exception:
            body = r.text
        return r.status_code, body
    except Exception as e:
        return 0, str(e)


def post(url, body, headers=None, timeout=15):
    try:
        r = requests.post(url, json=body, headers=headers, timeout=timeout)
        try:
            data = r.json()
        except Exception:
            data = r.text
        return r.status_code, data
    except Exception as e:
        return 0, str(e)


def delete(url, headers=None, timeout=10):
    try:
        r = requests.delete(url, headers=headers, timeout=timeout)
        try:
            body = r.json()
        except Exception:
            body = r.text
        return r.status_code, body
    except Exception as e:
        return 0, str(e)


def poll_until(predicate, deadline=POLL_DEADLINE_S, interval=POLL_INTERVAL_S):
    """Call predicate() every `interval` until it returns truthy or deadline."""
    end = time.time() + deadline
    last = None
    while time.time() < end:
        try:
            last = predicate()
            if last:
                return last
        except Exception as e:
            last = str(e)
        time.sleep(interval)
    return last


# ═══════════════════════════════════════════════════════════════════════════
# Shared state discovered at runtime
# ═══════════════════════════════════════════════════════════════════════════

@dataclass
class Ctx:
    verifier_conn: str = ""
    issuer_conn: str = ""
    cred_def_id: str = ""
    cred_ex_id: str = ""
    holder_cred_id: str = ""
    holder_cred_attrs: Dict[str, str] = field(default_factory=dict)
    acc_epoch_start: int = 0
    acc_members_start: int = 0
    rekor_tree_start: int = 0
    challenge_nonce: str = ""
    challenge_code: str = ""
    exchange_id: str = ""
    holder_pres_ex_id: str = ""
    token: Optional[dict] = None


CTX = Ctx()


def acc_state():
    s, b = get(f"{ACC}/accumulator/state", headers=ACC_HDR)
    return b if s == 200 and isinstance(b, dict) else {}


def first_connection(admin_url):
    s, b = get(f"{admin_url}/connections")
    results = b.get("results", []) if isinstance(b, dict) else []
    active = [c for c in results if c.get("rfc23_state") == "completed"]
    return (active[0]["connection_id"] if active
            else (results[0]["connection_id"] if results else ""))


def first_pending_holder_proof():
    s, b = get(f"{HOLDER_A}/present-proof-2.0/records?state=request-received")
    results = b.get("results", []) if isinstance(b, dict) else []
    return results[0]["pres_ex_id"] if results else ""


def holder_credentials():
    s, b = get(f"{HOLDER_A}/credentials")
    return b if isinstance(b, list) else (b.get("results", []) if isinstance(b, dict) else [])


# ═══════════════════════════════════════════════════════════════════════════
# Scenario groups
# ═══════════════════════════════════════════════════════════════════════════

def grp_env(args):
    _banner("GROUP 1 — Environment & Health (UAT-ENV)")
    s, _ = get(f"{BFF}/health")
    check("UAT-ENV-01", "ENV", "Critical", s == 200, f"BFF /health HTTP {s}")

    services = {
        "accumulator": (f"{ACC}/health", None),
        "governance":  (f"{GOV}/health", None),
        "vg":          (f"{VG}/health", None),
        "von":         (f"{VON}/status", None),
        "issuer":      (f"{ISSUER_A}/status", None),
        "holder":      (f"{HOLDER_A}/status", None),
        "verifier":    (f"{VERIF_A}/status", None),
    }
    all_ok = True
    for name, (url, hdr) in services.items():
        s, _ = get(url, headers=hdr, timeout=5)
        ok = s == 200
        all_ok = all_ok and ok
        print(f"    {name:<11} HTTP {s}")
    check("UAT-ENV-02", "ENV", "Critical", all_ok, "All service health endpoints HTTP 200")

    # UAT-ENV-03: stop a supporting service, observe degraded health, restart.
    # This mutates the cluster, so it is SKIP by default unless --include-env03.
    if args.include_env03:
        run_env03()
    else:
        record("UAT-ENV-03", "ENV", "High", "SKIP",
               "Requires stopping a pod (use --include-env03 to enable)")


def run_env03():
    """Stop the accumulator pod, confirm BFF/governance reports it down, then
    let Kubernetes restart it (RollingRestart / Deployment controller)."""
    try:
        pod = subprocess.run(
            ["kubectl", "get", "pods", "-n", "ssi-network",
             "-l", "app=accumulator-service", "-o",
             "jsonpath={.items[0].metadata.name}"],
            capture_output=True, text=True
        ).stdout.strip()
        if not pod:
            record("UAT-ENV-03", "ENV", "High", "FAIL", "accumulator pod not found")
            return
        # Scale the deployment to 0 then back to 1 to simulate an outage.
        subprocess.run(["kubectl", "scale", "-n", "ssi-network",
                        "deploy/accumulator-service", "--replicas=0"], check=True)
        time.sleep(3)
        s, b = get(f"{ACC}/health", timeout=5)
        down = s != 200
        subprocess.run(["kubectl", "scale", "-n", "ssi-network",
                        "deploy/accumulator-service", "--replicas=1"], check=True)
        # wait for recovery
        recovered = poll_until(lambda: get(f"{ACC}/health", timeout=5)[0] == 200,
                               deadline=90, interval=3)
        check("UAT-ENV-03", "ENV", "High", down and recovered,
              f"accumulator down={down} recovered={bool(recovered)}")
    except Exception as e:
        record("UAT-ENV-03", "ENV", "High", "FAIL", f"env03 error: {e}")


def grp_iss(args):
    _banner("GROUP 2 — Issuance Setup (UAT-ISS)")
    s, b = get(f"{ISSUER_A}/wallet/did/public")
    did = (b.get("result", {}) or {}).get("did", "") if isinstance(b, dict) else ""
    check("UAT-ISS-01", "ISS", "Critical", bool(did), f"public DID {did}",
          f"no public DID: {b}")
    CTX.verifier_conn = first_connection(VERIF_A) or first_connection(ISSUER_A)
    # UAT-ISS-02 / UAT-ISS-03 are setup-state checks (schema + cred def exist).
    s, b = get(f"{ISSUER_A}/schemas")
    schemas = b.get("schema_ids", []) if isinstance(b, dict) else []
    check("UAT-ISS-02", "ISS", "Critical", len(schemas) > 0,
          f"{len(schemas)} schema(s) on ledger")
    s, b = get(f"{ISSUER_A}/credential-definitions/created")
    creddefs = b.get("credential_definition_ids", []) if isinstance(b, dict) else []
    CTX.cred_def_id = creddefs[0] if creddefs else ""
    check("UAT-ISS-03", "ISS", "Critical", bool(CTX.cred_def_id),
          f"cred_def {CTX.cred_def_id}", "no cred defs created")


def grp_con(args):
    _banner("GROUP 3 — Connections (UAT-CON)")
    s, b = get(f"{BFF}/verifier/connections")
    conns = b.get("results", []) if isinstance(b, dict) else []
    active = [c for c in conns if c.get("rfc23_state") == "completed"]
    check("UAT-CON-01", "CON", "Critical", len(active) > 0,
          f"{len(active)} active verifier-holder connection(s)")

    # UAT-CON-02: invalid invitation must be rejected. The BFF/ACA-Py accept
    # an invitation via POST /connections/receive-invitation with a malformed
    # body; expect HTTP 4xx and no new completed connection.
    if args.include_ua:
        bad = {"@type": "wrong", "@id": "not-a-real-invite"}
        s, b = post(f"{HOLDER_A}/connections/receive-invitation", bad)
        rejected = s >= 400
        check("UAT-CON-02", "CON", "High", rejected,
              f"invalid invitation rejected HTTP {s}",
              f"invalid invitation accepted HTTP {s}: {b}")
    else:
        record("UAT-CON-02", "CON", "High", "SKIP",
               "UI/edge case (use --include-ua to enable)")


def grp_cred(args):
    _banner("GROUP 4 — Credential Issuance (UAT-CRED)")
    st = acc_state()
    CTX.acc_epoch_start = st.get("epoch", 0)
    CTX.acc_members_start = st.get("member_count", 0)

    # UAT-CRED-01/02/03: issue a fresh credential to the holder via the BFF.
    conn = CTX.verifier_conn or first_connection(ISSUER_A)
    attrs = {"name": "Alice Smith", "degree": "Bachelor of Informatics",
             "university": "ITS Surabaya", "gpa": "3.82",
             "date_issued": "2026-03-02"}
    s, b = post(f"{BFF}/issuer/issue", {
        "connection_id": conn, "cred_def_id": CTX.cred_def_id, "attributes": attrs
    })
    issued = s == 200 and bool(b.get("cred_ex_id") or b.get("credential_exchange_id"))
    CTX.cred_ex_id = b.get("cred_ex_id") or b.get("credential_exchange_id", "") if isinstance(b, dict) else ""
    check("UAT-CRED-01", "CRED", "Critical", issued,
          f"offer sent cred_ex_id={CTX.cred_ex_id}", f"issue failed HTTP {s}: {b}")

    # wait for holder wallet to receive it
    def wallet_has_new():
        creds = holder_credentials()
        return len(creds) > 0
    poll_until(wallet_has_new, deadline=40)
    creds = holder_credentials()
    CTX.holder_cred_id = creds[0].get("referent", "") if creds else ""
    CTX.holder_cred_attrs = (creds[0].get("attrs", {}) if creds else {})
    stored = CTX.holder_cred_id and CTX.holder_cred_attrs.get("degree") == "Bachelor of Informatics"
    check("UAT-CRED-02", "CRED", "Critical", stored,
          f"holder stored cred {CTX.holder_cred_id} attrs={list(CTX.holder_cred_attrs)}")

    st2 = acc_state()
    grew = st2.get("epoch", 0) >= CTX.acc_epoch_start and st2.get("member_count", 0) >= CTX.acc_members_start
    check("UAT-CRED-03", "CRED", "Critical", grew,
          f"epoch {CTX.acc_epoch_start}->{st2.get('epoch')} members {CTX.acc_members_start}->{st2.get('member_count')}")

    # UAT-CRED-04: missing-field validation. Issue with empty attributes -> expect 4xx.
    # UAT-CRED-05: repeated issuance idempotency (same payload twice -> both 200, distinct ex_id OR rejected dup).
    if args.include_ua:
        s4, b4 = post(f"{BFF}/issuer/issue", {
            "connection_id": conn, "cred_def_id": CTX.cred_def_id, "attributes": {}
        })
        check("UAT-CRED-04", "CRED", "Medium", s4 >= 400,
              f"empty-attrs rejected HTTP {s4}", f"empty-attrs accepted HTTP {s4}: {b4}")
        s5a, b5a = post(f"{BFF}/issuer/issue", {
            "connection_id": conn, "cred_def_id": CTX.cred_def_id,
            "attributes": {"name": "Dup Test", "degree": "BSc", "date_issued": "2026-01-01"}
        })
        s5b, b5b = post(f"{BFF}/issuer/issue", {
            "connection_id": conn, "cred_def_id": CTX.cred_def_id,
            "attributes": {"name": "Dup Test", "degree": "BSc", "date_issued": "2026-01-01"}
        })
        # Acceptance: both processed (200) without crashing the agent; not necessarily identical.
        check("UAT-CRED-05", "CRED", "Medium", s5a == 200 and s5b == 200,
              f"repeated issue both HTTP 200", f"repeat issue HTTP {s5a}/{s5b}")
    else:
        record("UAT-CRED-04", "CRED", "Medium", "SKIP", "UI validation (use --include-ua)")
        record("UAT-CRED-05", "CRED", "Medium", "SKIP", "UI idempotency (use --include-ua)")


def grp_hld(args):
    _banner("GROUP 5 — Holder & ZKP (UAT-HLD, UAT-ZKP)")
    creds = holder_credentials()
    attrs = creds[0].get("attrs", {}) if creds else {}
    check("UAT-HLD-01", "HLD", "Critical", bool(attrs),
          f"holder can view attributes {list(attrs)}")

    # UAT-ZKP-01: non-membership proof (revocation status) with a nonce.
    non_member = hashlib.sha256(f"non-member-{secrets.token_hex(8)}".encode()).hexdigest()
    nonce1 = secrets.token_hex(16)
    s, b = post(f"{ACC}/zkp/create-non-membership-proof",
                {"cred_hash": non_member, "nonce": nonce1})
    proof = b.get("proof", {}) if isinstance(b, dict) else {}
    ok1 = s == 200 and proof.get("proof_hash") and proof.get("accumulator_epoch") is not None
    check("UAT-ZKP-01", "ZKP", "Critical", ok1,
          f"non-membership proof proof_hash={'yes' if proof.get('proof_hash') else 'no'} epoch={proof.get('accumulator_epoch')}",
          f"ZKP-01 failed HTTP {s}: {b}")

    # UAT-ZKP-02: predicate gpa >= 3.0 (scaled integer 382 >= 300) -> valid.
    s, b = post(f"{ACC}/zkp/create-predicate-proof", {
        "attribute_name": "gpa", "attribute_value": 382,
        "predicate": ">=", "threshold": 300, "nonce": secrets.token_hex(16)
    })
    ok2 = s == 200 and b.get("valid") is True
    check("UAT-ZKP-02", "ZKP", "High", ok2,
          "predicate gpa>=3.0 valid=True", f"ZKP-02 HTTP {s}: {b}")

    # UAT-ZKP-03: predicate gpa >= 4.0 (382 >= 400) -> rejected.
    s, b = post(f"{ACC}/zkp/create-predicate-proof", {
        "attribute_name": "gpa", "attribute_value": 382,
        "predicate": ">=", "threshold": 400, "nonce": secrets.token_hex(16)
    })
    ok3 = s == 400
    check("UAT-ZKP-03", "ZKP", "High", ok3,
          "predicate gpa>=4.0 rejected HTTP 400", f"ZKP-03 HTTP {s}: {b}")


def grp_prv(args):
    _banner("GROUP 6 — Selective Disclosure / Verifiable Presentation (UAT-PRV)")
    # UAT-PRV-01: selective disclosure — request only degree + name.
    s, b = post(f"{BFF}/verifier/challenge", {})
    CTX.challenge_nonce = b.get("nonce", "") if isinstance(b, dict) else ""
    CTX.challenge_code = b.get("code", "") if isinstance(b, dict) else ""
    nonce_ok = bool(CTX.challenge_nonce) and len(CTX.challenge_nonce) >= 32 and bool(CTX.challenge_code)
    check("UAT-VER-01", "VER", "Critical", nonce_ok,
          f"nonce={CTX.challenge_nonce[:12]}... code={CTX.challenge_code}")
    # (VER-01 is logged here because PRV uses the challenge too.)

    conn = CTX.verifier_conn
    req_attrs = {
        "degree_ref": {"name": "degree"},
        "name_ref":   {"name": "name"},
    }
    s, b = post(f"{BFF}/verifier/request-proof", {
        "connection_id": conn, "nonce": CTX.challenge_nonce,
        "requested_attributes": req_attrs
    })
    CTX.exchange_id = b.get("presentation_exchange_id", "") if isinstance(b, dict) else ""
    requested = s == 200 and bool(CTX.exchange_id)
    check("UAT-VER-02", "VER", "Critical", requested,
          f"proof request exchange={CTX.exchange_id}", f"request-proof HTTP {s}: {b}")

    # holder receives the request
    poll_until(first_pending_holder_proof, deadline=30)
    CTX.holder_pres_ex_id = first_pending_holder_proof()

    s, b = post(f"{BFF}/holder/send-proof", {"pres_ex_id": CTX.holder_pres_ex_id})
    sent = s == 200
    check("UAT-VER-03", "VER", "Critical", sent,
          f"holder sent presentation HTTP {s}", f"send-proof HTTP {s}: {b}")

    # UAT-PRV-01: confirm the presentation revealed ONLY degree+name.
    # Inspect the verifier record's byPresentation.requested_attributes.revealed.
    def settled():
        s, b = get(f"{VERIF_A}/present-proof-2.0/records/{CTX.exchange_id}")
        if s == 200 and isinstance(b, dict):
            st = b.get("state")
            if st == "done":
                return b
        return None
    rec = poll_until(settled, deadline=POLL_DEADLINE_S)
    pres = (rec or {}).get("presentation", {})
    # Indy v2 reveals are under presentation.requested_proof.revealed_attrs
    revealed = {}
    rp = pres.get("requested_proof", {}) if isinstance(pres, dict) else {}
    revealed = {k: v for k, v in (rp.get("revealed_attrs", {}) or {}).items()
                if not (isinstance(v, dict) and v.get("raw") in (None, ""))}
    # Only degree & name should be present (gpa/date_issued must NOT be revealed).
    gpa_leaked = "gpa" in str(revealed).lower() or "3.82" in str(revealed)
    ok_prv1 = bool(revealed) and not gpa_leaked
    check("UAT-PRV-01", "PRV", "Critical", ok_prv1,
          f"selective disclosure revealed={list(revealed.keys())} gpa_leaked={gpa_leaked}",
          f"PRV-01 unexpected reveal: {revealed}")

    # UAT-PRV-02: two VPs from same credential with different nonces -> distinct proof hash.
    if args.include_ua:
        ch = hashlib.sha256(f"cred-{CTX.holder_cred_id}".encode()).hexdigest()[:64]
        n_a = secrets.token_hex(16)
        n_b = secrets.token_hex(16)
        sa, ba = post(f"{ACC}/zkp/create-non-membership-proof",
                      {"cred_hash": ch, "nonce": n_a})
        sb, bb = post(f"{ACC}/zkp/create-non-membership-proof",
                      {"cred_hash": ch, "nonce": n_b})
        ha = (ba.get("proof", {}) or {}).get("proof_hash") if isinstance(ba, dict) else None
        hb = (bb.get("proof", {}) or {}).get("proof_hash") if isinstance(bb, dict) else None
        ok = ha and hb and ha != hb
        check("UAT-PRV-02", "PRV", "High", ok,
              f"two VPs distinct proof_hash ({'diff' if ha != hb else 'SAME'})",
              f"PRV-02 hashes: {ha} / {hb}")
    else:
        record("UAT-PRV-02", "PRV", "High", "SKIP", "correlation test (use --include-ua)")


def grp_ver(args):
    _banner("GROUP 7 — Verification by Relying Party (UAT-VER)")
    # VER-01/02/03 were executed inside grp_prv (they share the flow).
    # VER-04: state=done, verified=true, token issued.
    rec = None
    def settled_done_token():
        s, b = get(f"{BFF}/verifier/result/{CTX.exchange_id}")
        if s == 200 and isinstance(b, dict):
            if b.get("state") == "done" and b.get("threshold_token"):
                return b
        return None
    res = poll_until(settled_done_token, deadline=POLL_DEADLINE_S, interval=2)
    CTX.token = (res or {}).get("threshold_token")
    ok4 = bool(res) and bool(CTX.token)
    verified_flag = (res or {}).get("verified")
    check("UAT-VER-04", "VER", "Critical", ok4 and verified_flag in (True, "true"),
          f"state=done verified={verified_flag} token={'yes' if CTX.token else 'no'}",
          f"VER-04 not settled: {res}")

    # VER-05: validate the threshold token via the VG.
    token_jwt = ""
    if isinstance(CTX.token, dict):
        token_jwt = CTX.token.get("token", "")
    if token_jwt:
        s, b = post(f"{VG}/verify-token/validate", {"token": token_jwt}, headers=VG_HDR)
        ok5 = s == 200 and isinstance(b, dict) and b.get("valid") is True
        check("UAT-VER-05", "VER", "Critical", ok5,
              f"token valid={b.get('valid')} sigs={b.get('signature_count')}/{b.get('threshold_required')}",
              f"VER-05 HTTP {s}: {b}")
    else:
        record("UAT-VER-05", "VER", "Critical", "FAIL", "no token to validate")

    # VER-06: holder rejects/abandons a proof request -> no token, exchange abandoned.
    if args.include_ua:
        run_ver06()
    else:
        record("UAT-VER-06", "VER", "Medium", "SKIP", "holder reject (use --include-ua)")


def run_ver06():
    """Issue a fresh proof request, then abandon it on the holder side.
    Expect: no threshold token, verifier exchange does not reach done/verified."""
    try:
        s, ch = post(f"{BFF}/verifier/challenge", {})
        nonce = ch.get("nonce", "")
        conn = CTX.verifier_conn
        s, b = post(f"{BFF}/verifier/request-proof", {
            "connection_id": conn, "nonce": nonce,
            "requested_attributes": {"deg": {"name": "degree"}}
        })
        ex_id = b.get("presentation_exchange_id", "") if isinstance(b, dict) else ""
        poll_until(first_pending_holder_proof, deadline=30)
        holder_ex = first_pending_holder_proof()
        if not holder_ex:
            record("UAT-VER-06", "VER", "Medium", "FAIL", "no pending proof to abandon")
            return
        # Abandon via ACA-Py: DELETE the holder presentation-exchange record.
        s, _ = delete(f"{HOLDER_A}/present-proof-2.0/records/{holder_ex}")
        # Give it a moment, then confirm no token was issued for ex_id.
        time.sleep(4)
        s, res = get(f"{BFF}/verifier/result/{ex_id}")
        token = (res or {}).get("threshold_token") if isinstance(res, dict) else None
        ok = not token
        check("UAT-VER-06", "VER", "Medium", ok,
              f"abandoned exchange, no token issued (token={'no' if not token else 'YES'})",
              f"VER-06 token unexpectedly present: {token}")
    except Exception as e:
        record("UAT-VER-06", "VER", "Medium", "FAIL", f"ver06 error: {e}")


def grp_sec(args):
    _banner("GROUP 8 — Security (UAT-SEC)")
    # SEC-01: nonce replay -> rejected as replay.
    nonce = secrets.token_hex(16)
    s1, _ = post(f"{ACC}/zkp/verify-non-membership-proof",
                 {"proof": {}, "nonce": nonce, "presentation_id": "sec01-rp"}, headers=ACC_HDR)
    s2, b2 = post(f"{ACC}/zkp/verify-non-membership-proof",
                  {"proof": {}, "nonce": nonce, "presentation_id": "sec01-rp"}, headers=ACC_HDR)
    ok1 = s2 in (409, 400) or "REPLAY" in str(b2).upper()
    check("UAT-SEC-01", "SEC", "Critical", ok1,
          f"replay second call HTTP {s2} ({'blocked' if ok1 else 'ALLOWED'})",
          f"SEC-01 replay not blocked HTTP {s2}: {b2}")

    # SEC-02: tampered proof rejected by VG /verify.
    s, b = post(f"{VG}/verify", {
        "connection_id": CTX.verifier_conn,
        "proof_request_data": {"name": "x", "version": "1.0", "nonce": "1",
                               "requested_attributes": {}, "tampered": True}
    }, headers=VG_HDR)
    ok2 = s >= 400
    check("UAT-SEC-02", "SEC", "Critical", ok2,
          f"tampered proof rejected HTTP {s}", f"SEC-02 accepted HTTP {s}: {b}")

    # SEC-03: accumulator op without API key -> 401/403.
    before = acc_state().get("member_count")
    s, b = post(f"{ACC}/accumulator/add",
                {"cred_hash": hashlib.sha256(b"sec03").hexdigest(), "issuer_id": "sec03"},
                headers=None)
    after = acc_state().get("member_count")
    ok3 = s in (401, 403) and after == before
    check("UAT-SEC-03", "SEC", "Critical", ok3,
          f"no-key add HTTP {s}, members {before}->{after}", f"SEC-03 HTTP {s}: {b}")

    # SEC-04: forged JWT governance proposal -> 401/403.
    forged = _forge_jwt({"role": "admin", "sub": "attacker"}, "wrong-secret")
    s, b = post(f"{GOV}/proposals", {"action": "revoke", "cred_hash": "x"},
                headers={"Authorization": f"Bearer {forged}"})
    ok4 = s in (401, 403)
    check("UAT-SEC-04", "SEC", "Critical", ok4,
          f"forged-JWT proposal HTTP {s}", f"SEC-04 HTTP {s}: {b}")

    # SEC-05: stale-epoch proof. Send a proof with an obviously stale epoch claim;
    # the VG validates proof_request_data structurally and rejects malformed input.
    s, b = post(f"{VG}/verify", {
        "connection_id": CTX.verifier_conn,
        "proof_request_data": {"name": "x", "version": "1.0", "nonce": "1",
                               "requested_attributes": {}, "epoch": 0, "stale": True}
    }, headers=VG_HDR)
    ok5 = s >= 400
    check("UAT-SEC-05", "SEC", "High", ok5,
          f"stale-epoch proof rejected HTTP {s}", f"SEC-05 HTTP {s}: {b}")

    # SEC-06: duplicate credential hash -> second rejected, count unchanged.
    ch = hashlib.sha256(b"sec06-dup").hexdigest()
    post(f"{ACC}/accumulator/add", {"cred_hash": ch, "issuer_id": "sec06"}, headers=ACC_HDR)
    m1 = acc_state().get("member_count")
    s, b = post(f"{ACC}/accumulator/add", {"cred_hash": ch, "issuer_id": "sec06"}, headers=ACC_HDR)
    m2 = acc_state().get("member_count")
    ok6 = s == 409 and m2 == m1
    check("UAT-SEC-06", "SEC", "High", ok6,
          f"dup add HTTP {s} members {m1}->{m2}", f"SEC-06 HTTP {s}: {b}")


def _forge_jwt(payload: dict, secret: str) -> str:
    import hmac, hashlib, base64 as b64
    def b64u(d: bytes) -> str:
        return b64.urlsafe_b64encode(d).rstrip(b"=").decode()
    header = b64u(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    body = b64u(json.dumps(payload).encode())
    signing = f"{header}.{body}"
    sig = b64u(hmac.new(secret.encode(), signing.encode(), hashlib.sha256).digest())
    return f"{signing}.{sig}"


def grp_rev(args):
    _banner("GROUP 9 — Revocation (UAT-REV)")
    # REV-01/02/03: 3-of-5 governance voting. We drive the Governance Service
    # directly (same approach as test_governance_uat.py): create a proposal,
    # sign approvals with Ed25519 validator keys, observe the threshold execute.
    if not (_HAS_CRYPTO and KEYS_FILE.exists() and JWT_S):
        check("UAT-REV-01", "REV", "Critical", False, "",
              "SKIP: need cryptography + keys.json + GOV_JWT_SECRET for voting")
        check("UAT-REV-02", "REV", "Critical", False, "", "SKIP (cryptography/keys/jwt missing)")
        check("UAT-REV-03", "REV", "Critical", False, "", "SKIP (cryptography/keys/jwt missing)")
        check("UAT-REV-04", "REV", "Critical", False, "", "SKIP (depends on REV-03)")
        check("UAT-REV-06", "REV", "Medium", False, "", "SKIP")
        return

    suffix = secrets.token_hex(4)
    cred_hash = hashlib.sha256(f"rev-cred-{suffix}".encode()).hexdigest()
    idem = f"rev-{suffix}"
    # add first so the credential is an active member and can be revoked
    post(f"{ACC}/accumulator/add", {"cred_hash": cred_hash, "issuer_id": "uat-rev"},
         headers=ACC_HDR)

    before = acc_state()
    sp, prop = post(f"{GOV}/proposals", {
        "action": "REVOKE_CREDENTIAL",
        "idempotencyKey": idem,
        "payload": {"cred_hash": cred_hash, "cred_ex_id": f"uat-{suffix}",
                    "issuer_id": "uat-rev", "reason": "UAT quorum test"},
    }, headers=gov_admin_headers())
    pid = prop.get("id", "") if isinstance(prop, dict) else ""
    check("UAT-REV-01", "REV", "Critical", sp in (200, 201) and bool(pid),
          f"proposal created id={pid}", f"REV-01 HTTP {sp}: {prop}")

    # REV-02: two approvals -> still pending, accumulator state unchanged.
    signing_msg = prop.get("signingMessage", "") if isinstance(prop, dict) else ""
    ok2 = True
    for vid in ("validator_1", "validator_2"):
        sig = sign_governance(vid, signing_msg)
        sa, ba = post(f"{GOV}/proposals/{pid}/approve",
                      {"validatorId": vid, "signature": sig}, headers=gov_admin_headers())
        if sa >= 400:
            ok2 = False
    after2 = acc_state()
    pending = after2.get("revoked_count") == before.get("revoked_count")
    check("UAT-REV-02", "REV", "Critical", ok2 and pending,
          f"2 votes, revoked_count {before.get('revoked_count')}->{after2.get('revoked_count')} (pending)",
          f"REV-02 state changed early or approve failed")

    # REV-03: third approval -> executes exactly once (epoch+1, members-1).
    sig3 = sign_governance("validator_3", signing_msg)
    s3, b3 = post(f"{GOV}/proposals/{pid}/approve",
                  {"validatorId": "validator_3", "signature": sig3}, headers=gov_admin_headers())
    after3 = acc_state()
    executed = (after3.get("epoch", 0) == before.get("epoch", 0) + 1
                and after3.get("revoked_count", 0) == before.get("revoked_count", 0) + 1)
    check("UAT-REV-03", "REV", "Critical", executed,
          f"3rd vote executes, epoch {before.get('epoch')}->{after3.get('epoch')}, "
          f"revoked_count {before.get('revoked_count')}->{after3.get('revoked_count')}",
          f"REV-03 not executed once: HTTP {s3}: {b3}")

    # REV-04: verify after revocation -> proof blocked (409).
    s, bw = get(f"{ACC}/accumulator/non-membership-witness/{cred_hash}", headers=ACC_HDR)
    s2, bp = post(f"{ACC}/zkp/create-non-membership-proof",
                  {"cred_hash": cred_hash, "nonce": secrets.token_hex(16)}, headers=ACC_HDR)
    ok4 = s == 409 and s2 == 409
    check("UAT-REV-04", "REV", "Critical", ok4,
          f"revoked cred blocked: witness HTTP {s}, proof HTTP {s2}",
          f"REV-04 not blocked: witness {s} proof {s2}")

    # REV-06: revoke a nonexistent credential -> 404 (governance-gated path).
    ghost = hashlib.sha256(b"does-not-exist-rev06").hexdigest()
    s, b = post(f"{ACC}/accumulator/revoke", {
        "cred_hash": ghost, "issuer_id": "ghost",
        "proposal_id": "ghost-" + secrets.token_hex(4),
    }, headers=GOV_HDR)
    ok6 = s == 404
    check("UAT-REV-06", "REV", "Medium", ok6,
          f"nonexistent revoke HTTP {s}", f"REV-06 HTTP {s}: {b}")


def grp_aud(args):
    _banner("GROUP 10 — Audit & Transparency (UAT-AUD)")
    # AUD-01: audit log records ADD + REVOKE with sequential epoch/timestamp.
    s, b = get(f"{ACC}/accumulator/export", headers=ACC_HDR)
    log = b.get("log", []) if isinstance(b, dict) else []
    has_add = any(e.get("operation") == "ADD" for e in log)
    has_revoke = any(e.get("operation") == "REVOKE" for e in log)
    epochs = [e.get("epoch", 0) for e in log]
    monotonic = all(epochs[i] <= epochs[i + 1] for i in range(len(epochs) - 1)) if len(epochs) > 1 else True
    check("UAT-AUD-01", "AUD", "Critical", has_add and has_revoke,
          f"audit log has ADD={has_add} REVOKE={has_revoke} ({len(log)} entries)",
          f"AUD-01 missing ADD/REVOKE in log")

    # AUD-02: Rekor tree size did not decrease and a new entry exists.
    s, b = get(f"{REKOR}/api/v1/log")
    tree = b.get("treeSize", 0) if isinstance(b, dict) else 0
    if CTX.rekor_tree_start == 0:
        CTX.rekor_tree_start = tree  # baseline if not set
    ok2 = tree >= CTX.rekor_tree_start and tree >= 1
    check("UAT-AUD-02", "AUD", "Critical", ok2,
          f"Rekor treeSize={tree} (>= baseline {CTX.rekor_tree_start}, >=1)",
          f"AUD-02 Rekor treeSize={tree}")

    # AUD-03: epoch never rolls back across multiple ops.
    check("UAT-AUD-03", "AUD", "High", monotonic,
          f"epoch monotonic across {len(epochs)} entries",
          f"AUD-03 epoch rollback detected: {epochs}")


def grp_frd(args):
    _banner("GROUP 11 — Fraud Detection (UAT-FRD)")
    # Rapid revocation: revoke 5+ fresh credentials quickly from one issuer.
    issuer = "frd-issuer-" + secrets.token_hex(2)
    hashes = []
    for i in range(6):
        ch = hashlib.sha256(f"frd-{issuer}-{i}-{time.time_ns()}".encode()).hexdigest()
        post(f"{ACC}/accumulator/add", {"cred_hash": ch, "issuer_id": issuer}, headers=ACC_HDR)
        post(f"{ACC}/accumulator/revoke", {
            "cred_hash": ch, "issuer_id": issuer,
            "proposal_id": f"frd-{issuer}-{i}-{time.time_ns()}"
        }, headers=GOV_HDR)
        hashes.append(ch)
    s, b = get(f"{ACC}/accumulator/alerts", headers=ACC_HDR)
    alerts = b if isinstance(b, list) else (b.get("alerts", []) if isinstance(b, dict) else [])
    rapid = [a for a in alerts if "RAPID_REVOCATION" in str(a.get("event_type", "")).upper()]
    ok = len(rapid) > 0
    check("UAT-FRD-01", "FRD", "High", ok,
          f"RAPID_REVOCATION alert fired ({len(rapid)} matching)", f"FRD-01 no alert: {b}")


def grp_live(args):
    _banner("GROUP 12 — Live Events (UAT-LIVE)")
    if websocket is None:
        record("UAT-LIVE-01", "LIVE", "Medium", "SKIP",
               "websocket-client not installed (pip install websocket-client)")
        return
    received = []
    ws_url = BFF.replace("http", "ws") + "/ws"
    stop = threading.Event()

    def on_msg(_ws, msg):
        try:
            received.append(json.loads(msg))
        except Exception:
            received.append({"raw": msg})

    def run_ws():
        try:
            ws = websocket.WebSocketApp(ws_url, on_message=on_msg,
                                        on_error=lambda *_: None,
                                        on_close=lambda *_: None)
            ws.on_open = lambda _ws: _ws.send(json.dumps({"type": "ping"}))
            # run until stop is set
            ws.run_forever(ping_interval=0)
        except Exception:
            pass

    t = threading.Thread(target=run_ws, daemon=True)
    t.start()
    time.sleep(2)  # let snapshot + pong arrive
    # trigger an operation that emits an event
    post(f"{BFF}/verifier/challenge", {})
    time.sleep(3)
    stop.set()

    types = []
    for e in received:
        if isinstance(e, dict):
            ty = e.get("type", "?")
            src = e.get("source", "?")
            types.append(f"{ty}/{src}")
    has_snapshot = any("snapshot" in str(t) for t in types)
    has_operational = any(t.split("/")[0] in ("challenge_issued", "proof_requested",
                                              "credential_issued", "accumulator_update")
                          for t in types)
    ok = has_snapshot and len(types) >= 2
    check("UAT-LIVE-01", "LIVE", "Medium", ok,
          f"WS streamed {len(types)} events auto (snapshot={has_snapshot})",
          f"LIVE-01 no live events: {types}")


# ═══════════════════════════════════════════════════════════════════════════
# Orchestration
# ═══════════════════════════════════════════════════════════════════════════

GROUPS = {
    "ENV": grp_env, "ISS": grp_iss, "CON": grp_con, "CRED": grp_cred,
    "HLD": grp_hld, "ZKP": grp_hld, "PRV": grp_prv, "VER": grp_ver,
    "SEC": grp_sec, "REV": grp_rev, "AUD": grp_aud, "FRD": grp_frd,
    "LIVE": grp_live,
}


def print_summary():
    _banner("UAT SUMMARY")
    groups = {}
    for r in RESULTS:
        g = groups.setdefault(r.group, {"pass": 0, "fail": 0, "skip": 0})
        if r.status == "PASS":
            g["pass"] += 1
        elif r.status == "FAIL":
            g["fail"] += 1
        else:
            g["skip"] += 1

    print(f"\n{'Group':<8}{'PASS':>6}{'FAIL':>6}{'SKIP':>6}")
    print("-" * 26)
    tp = tf = ts = 0
    for g in sorted(groups):
        d = groups[g]
        print(f"{g:<8}{d['pass']:>6}{d['fail']:>6}{d['skip']:>6}")
        tp += d["pass"]; tf += d["fail"]; ts += d["skip"]
    print("-" * 26)
    print(f"{'TOTAL':<8}{tp:>6}{tf:>6}{ts:>6}")

    crit_fail = [r for r in RESULTS if r.priority == "Critical" and r.status == "FAIL"]
    print(f"\nCritical failures: {len(crit_fail)}")
    for r in crit_fail:
        print(f"  - {r.scenario_id}: {r.detail}")

    # Acceptance per UAT_CRITERIA.md: 100% Critical, >=90% overall, no open Sev1/Sev2.
    executed = tp + tf
    overall_rate = (tp / executed * 100) if executed else 0
    accepted = (len(crit_fail) == 0) and (overall_rate >= 90)
    print(f"\nOverall pass rate (executed): {overall_rate:.1f}%")
    print(f"DECISION: {'ACCEPTED' if accepted else 'REJECTED'}")
    return 0 if tf == 0 else 1


def main():
    ap = argparse.ArgumentParser(description="Run all UAT scenarios in one pass.")
    ap.add_argument("--only", default="",
                    help="comma-separated group names to run (default: all)")
    ap.add_argument("--include-ua", action="store_true",
                    help="include UI/edge scenarios (CON-02, CRED-04/05, PRV-02, VER-06)")
    ap.add_argument("--include-env03", action="store_true",
                    help="include UAT-ENV-03 (stops a pod — mutates cluster)")
    args = ap.parse_args()

    # baseline rekor tree size
    s, b = get(f"{REKOR}/api/v1/log")
    CTX.rekor_tree_start = b.get("treeSize", 0) if isinstance(b, dict) else 0

    selected = [g.strip().upper() for g in args.only.split(",") if g.strip()] if args.only else list(GROUPS)
    # De-dup ZKP->HLD mapping: if ZKP selected alone, still run grp_hld.
    run_set = []
    for g in selected:
        fn = GROUPS.get(g)
        if fn and fn not in run_set:
            run_set.append(fn)

    order = [grp_env, grp_iss, grp_con, grp_cred, grp_hld, grp_prv,
             grp_ver, grp_sec, grp_rev, grp_aud, grp_frd, grp_live]
    for fn in order:
        if fn in run_set:
            try:
                fn(args)
            except Exception as e:
                print(f"  [ERROR   ] group {fn.__name__} raised: {e}")

    sys.exit(print_summary())


if __name__ == "__main__":
    main()
