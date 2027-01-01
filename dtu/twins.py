"""Starter Digital Twin for external webhook notifications."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List


@dataclass
class NotifierDigitalTwin:
    events: List[str] = field(default_factory=list)

    def notify_empty(self, account_id: str) -> None:
        self.events.append(account_id)
