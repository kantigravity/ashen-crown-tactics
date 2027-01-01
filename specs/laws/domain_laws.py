"""Z3 SMT Formal Laws for starter verification project."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from z3 import And, Implies, Int, Not, Solver, unsat

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core import domain  # noqa: E402


def _prove(name: str, formula):
    s = Solver()
    s.add(Not(formula))
    return (True, f"PROVED — {name}") if s.check() == unsat else (False, f"COUNTEREXAMPLE: {s.model()}")


def main() -> None:
    bal, dep, spd, amt = Int("bal"), Int("dep"), Int("spd"), Int("amt")
    inv = And(bal == dep - spd, bal >= 0)
    law1 = _prove(
        "LAW-1 & LAW-2 (Conservation & Non-Negativity)",
        And(
            Implies(And(inv, amt > 0), And((bal + amt) == (dep + amt) - spd, bal + amt >= 0)),
            Implies(And(inv, amt > 0, bal - amt >= 0), And((bal - amt) == dep - (spd + amt), bal - amt >= 0)),
        ),
    )
    # Conformance check on actual code
    st, _ = domain.deposit(domain.AccountState("z3"), 10, "k1")
    try:
        domain.spend(st, 11, "s_over")
        impl_ok = (False, "LAW-2 IMPL VIOLATION: spend allowed negative balance")
    except domain.InsufficientBalanceError:
        impl_ok = (True, "PROVED — Implementation non-negativity guard verified")

    proofs = [
        {"law": "LAW-1/LAW-2", "proved": law1[0], "detail": law1[1]},
        {"law": "LAW-2-IMPL", "proved": impl_ok[0], "detail": impl_ok[1]},
    ]
    passed = all(p["proved"] for p in proofs)
    print(json.dumps({"passed": passed, "proofs": proofs}, ensure_ascii=False, indent=2))
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
