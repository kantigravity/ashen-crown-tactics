"""Imperative shell orchestrating pure domain transitions + DTU webhook."""
from __future__ import annotations

import threading
from typing import Any, Dict, Optional, Tuple

from app.core import domain


class StarterService:
    def __init__(self, notifier: Optional[Any] = None) -> None:
        self._store: Dict[str, domain.AccountState] = {}
        self._lock = threading.RLock()
        self.notifier = notifier

    def create_account(self, account_id: str, initial: int = 0) -> domain.AccountState:
        with self._lock:
            st = domain.AccountState(account_id=account_id)
            if initial > 0:
                st, _ = domain.deposit(st, initial, "init")
            self._store[account_id] = st
            return st

    def get_account(self, account_id: str) -> domain.AccountState:
        with self._lock:
            return self._store[account_id]

    def deposit(self, account_id: str, amount: int, key: str) -> Tuple[domain.AccountState, bool]:
        with self._lock:
            st, applied = domain.deposit(self._store[account_id], amount, key)
            self._store[account_id] = st
            return st, applied

    def spend(self, account_id: str, amount: int, key: str) -> Tuple[domain.AccountState, bool]:
        with self._lock:
            st, applied = domain.spend(self._store[account_id], amount, key)
            self._store[account_id] = st
            if applied and self.notifier is not None and st.balance == 0:
                self.notifier.notify_empty(account_id)
            return st, applied
