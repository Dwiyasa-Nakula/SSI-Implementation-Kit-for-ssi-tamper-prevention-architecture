"""RSA accumulators for active credentials and the revocation set."""

import hashlib
import logging
import time
from dataclasses import asdict, dataclass
from typing import Dict, List, Optional

from sympy import gcdex, nextprime

logger = logging.getLogger(__name__)


@dataclass
class AccumulatorParams:
    n: int
    g: int


@dataclass
class LogEntry:
    epoch: int
    operation: str
    element_prefix: str
    timestamp: float
    accumulator_prefix: str


class RSAAccumulator:
    """
    Maintain two related sets:

    - ``members`` / ``active_A``: credentials currently active;
    - ``revoked`` / ``A``: credentials revoked by threshold governance.

    Non-membership proofs are evaluated against ``A``. Therefore a revoked
    credential is a member of the revocation accumulator and cannot produce a
    proof claiming it is not revoked.
    """

    def __init__(self, params: AccumulatorParams) -> None:
        self.n = params.n
        self.g = params.g
        self.A = params.g
        self.active_A = params.g
        self.members: Dict[str, int] = {}
        self.revoked: Dict[str, int] = {}
        self.epoch = 0
        self.state_log: List[LogEntry] = []

    def hash_to_prime(self, element: str) -> int:
        raw = int(hashlib.sha256(element.encode("utf-8")).hexdigest(), 16)
        reduced = (raw % (2 ** 128)) | (2 ** 127)
        return int(nextprime(reduced))

    def add(self, cred_hash: str) -> Dict:
        if cred_hash in self.members:
            return {"error": "Already a member", "epoch": self.epoch}
        if cred_hash in self.revoked:
            return {
                "error": "Credential was revoked and cannot be re-added",
                "epoch": self.epoch,
            }

        prime = self.hash_to_prime(cred_hash)
        self.members[cred_hash] = prime
        self.active_A = pow(self.active_A, prime, self.n)
        self.epoch += 1
        self._append_log("ADD", cred_hash)
        return self._result()

    def revoke(self, cred_hash: str) -> Dict:
        if cred_hash not in self.members:
            return {"error": "Not a member — cannot revoke"}

        prime = self.members.pop(cred_hash)
        self.revoked[cred_hash] = prime

        self.active_A = self.g
        for active_prime in self.members.values():
            self.active_A = pow(self.active_A, active_prime, self.n)

        self.A = pow(self.A, prime, self.n)
        self.epoch += 1
        self._append_log("REVOKE", cred_hash)
        return self._result()

    def _result(self) -> Dict:
        return {
            "success": True,
            "epoch": self.epoch,
            "accumulator": str(self.A),
            "active_accumulator": str(self.active_A),
            "member_count": len(self.members),
            "revoked_count": len(self.revoked),
        }

    def membership_witness(self, cred_hash: str) -> Optional[Dict]:
        if cred_hash not in self.members:
            return None

        other_product = 1
        for member_hash, prime in self.members.items():
            if member_hash != cred_hash:
                other_product *= prime

        witness = pow(self.g, other_product, self.n)
        return {
            "witness": str(witness),
            "prime": str(self.members[cred_hash]),
            "epoch": self.epoch,
            "accumulator": str(self.active_A),
        }

    def verify_membership(self, cred_hash: str, witness: int) -> bool:
        prime = self.hash_to_prime(cred_hash)
        return pow(witness, prime, self.n) == self.active_A

    def non_membership_witness(self, cred_hash: str) -> Optional[Dict]:
        if cred_hash in self.revoked:
            return None

        prime_x = self.hash_to_prime(cred_hash)
        if not self.revoked:
            return {
                "a": "1",
                "d": "1",
                "prime_x": str(prime_x),
                "epoch": self.epoch,
                "accumulator": str(self.A),
                "trivial": True,
            }

        product = 1
        for revoked_prime in self.revoked.values():
            product *= revoked_prime

        s, t, gcd_value = gcdex(prime_x, product)
        if gcd_value != 1:
            logger.error("gcd != 1 for credential outside revocation set")
            return None

        a, b = int(t), int(s)
        if b >= 0:
            d = pow(self.g, b, self.n)
        else:
            generator_inverse = pow(self.g, -1, self.n)
            d = pow(generator_inverse, -b, self.n)

        return {
            "a": str(a),
            "d": str(d),
            "prime_x": str(prime_x),
            "epoch": self.epoch,
            "accumulator": str(self.A),
        }

    def verify_non_membership(
        self,
        cred_hash: str,
        a: int,
        d: int,
    ) -> bool:
        prime_x = self.hash_to_prime(cred_hash)
        if a >= 0:
            part_one = pow(self.A, a, self.n)
        else:
            accumulator_inverse = pow(self.A, -1, self.n)
            part_one = pow(accumulator_inverse, -a, self.n)
        part_two = pow(d, prime_x, self.n)
        return (part_one * part_two) % self.n == self.g

    def _append_log(self, operation: str, cred_hash: str) -> None:
        self.state_log.append(
            LogEntry(
                epoch=self.epoch,
                operation=operation,
                element_prefix=cred_hash[:16] + "…",
                timestamp=time.time(),
                accumulator_prefix=str(self.A)[:32] + "…",
            )
        )

    def export_state(self) -> Dict:
        return {
            "accumulator": str(self.A),
            "active_accumulator": str(self.active_A),
            "epoch": self.epoch,
            "member_count": len(self.members),
            "revoked_count": len(self.revoked),
            "members": {key: str(value) for key, value in self.members.items()},
            "revoked": {key: str(value) for key, value in self.revoked.items()},
            "log": [asdict(entry) for entry in self.state_log],
        }

    def import_state(self, data: Dict) -> None:
        self.A = int(data["accumulator"])
        self.epoch = data["epoch"]
        self.members = {
            key: int(value) for key, value in data.get("members", {}).items()
        }
        self.revoked = {
            key: int(value) for key, value in data.get("revoked", {}).items()
        }
        self.active_A = int(
            data.get(
                "active_accumulator",
                self._recompute_accumulator(self.members),
            )
        )
        self.state_log = [
            LogEntry(**entry) for entry in data.get("log", [])
        ]

    def _recompute_accumulator(self, values: Dict[str, int]) -> int:
        accumulator = self.g
        for prime in values.values():
            accumulator = pow(accumulator, prime, self.n)
        return accumulator
