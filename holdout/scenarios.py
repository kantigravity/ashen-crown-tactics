"""Hidden Holdout Scenarios (OUTSIDE app/) for starter verification project."""
from __future__ import annotations

import concurrent.futures
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.domain import InsufficientBalanceError  # noqa: E402
from app.shell.service import StarterService  # noqa: E402
from dtu.twins import NotifierDigitalTwin  # noqa: E402


def s1_lifecycle_and_dtu():
    dtu = NotifierDigitalTwin()
    svc = StarterService(notifier=dtu)
    svc.create_account("acct1", initial=100)
    svc.deposit("acct1", 50, "d1")
    svc.deposit("acct1", 50, "d1")  # idempotent
    svc.spend("acct1", 150, "s1")
    st = svc.get_account("acct1")
    if st.balance != 0 or dtu.events != ["acct1"]:
        return False, f"unexpected state={st}, dtu={dtu.events}"
    return True, "S1 passed (balance=0, DTU alert fired once)"


def s2_concurrent_race():
    svc = StarterService()
    svc.create_account("race", initial=100)

    def worker(i: int) -> str:
        try:
            svc.spend("race", 20, f"k_{i}")
            return "ok"
        except InsufficientBalanceError:
            return "rejected"

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        res = list(ex.map(worker, range(15)))
    if res.count("ok") != 5 or res.count("rejected") != 10:
        return False, f"concurrency race: ok={res.count('ok')}, rej={res.count('rejected')}"
    return True, "S2 passed (15 concurrent spends: 5 ok, 10 rejected)"


def main() -> None:
    scenarios = [("S1_lifecycle_and_dtu", s1_lifecycle_and_dtu), ("S2_concurrent_race", s2_concurrent_race)]
    out = []
    passed = 0
    for name, fn in scenarios:
        ok, detail = fn()
        if ok:
            passed += 1
        out.append({"scenario": name, "passed": ok, "detail": detail})
    score = passed / len(scenarios)
    report = {
        "passed": score >= 0.95,
        "satisfaction_score": round(score, 4),
        "threshold": 0.95,
        "passed_count": passed,
        "total_scenarios": len(scenarios),
        "scenarios": out,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    sys.exit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
