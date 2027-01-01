"""Pure functional starter domain core (ZERO I/O allowed)."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import FrozenSet, Tuple


class DomainError(Exception):
    pass


class InvalidAmountError(DomainError):
    pass


class InsufficientBalanceError(DomainError):
    pass


@dataclass(frozen=True)
class AccountState:
    account_id: str
    balance: int = 0
    total_deposited: int = 0
    total_spent: int = 0
    processed_keys: FrozenSet[str] = field(default_factory=frozenset)


def deposit(state: AccountState, amount: int, idempotency_key: str) -> Tuple[AccountState, bool]:
    if not idempotency_key:
        raise ValueError("idempotency_key required")
    if amount <= 0:
        raise InvalidAmountError("deposit amount must be > 0")
    key = f"dep:{idempotency_key}"
    if key in state.processed_keys:
        return state, False
    return (
        replace(
            state,
            balance=state.balance + amount,
            total_deposited=state.total_deposited + amount,
            processed_keys=state.processed_keys | {key},
        ),
        True,
    )


def spend(state: AccountState, amount: int, idempotency_key: str) -> Tuple[AccountState, bool]:
    if not idempotency_key:
        raise ValueError("idempotency_key required")
    if amount <= 0:
        raise InvalidAmountError("spend amount must be > 0")
    key = f"spd:{idempotency_key}"
    if key in state.processed_keys:
        return state, False
    if state.balance - amount < 0:
        raise InsufficientBalanceError(f"balance={state.balance} < amount={amount}")
    return (
        replace(
            state,
            balance=state.balance - amount,
            total_spent=state.total_spent + amount,
            processed_keys=state.processed_keys | {key},
        ),
        True,
    )
