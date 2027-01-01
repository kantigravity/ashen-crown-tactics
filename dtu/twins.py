"""Digital Twin Universe (DTU) for Ashen Crown Tactics.

Deterministic external telemetry & asset-gate notification twin used by Holdout scenarios.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class BattleTelemetryDigitalTwin:
    events: List[Dict[str, Any]] = field(default_factory=list)
    fail_next: bool = False

    def emit(self, event_type: str, battle_id: str, payload: Dict[str, Any]) -> None:
        if self.fail_next:
            self.fail_next = False
            raise RuntimeError("DTU_SIMULATED_TRANSIENT_FAILURE")
        self.events.append({"type": event_type, "battle_id": battle_id, "payload": payload})

    def count(self, event_type: str) -> int:
        return sum(1 for e in self.events if e["type"] == event_type)
