"""Starter unit & Hypothesis PBT suite."""
from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.core import domain


@given(dep=st.integers(1, 500), spd=st.integers(1, 500))
@settings(max_examples=100)
def test_pbt_conservation_and_non_negativity(dep: int, spd: int) -> None:
    st0 = domain.AccountState("a1")
    st1, a1 = domain.deposit(st0, dep, "k1")
    st1_dup, a2 = domain.deposit(st1, dep, "k1")
    assert a1 and not a2 and st1 == st1_dup
    if spd > dep:
        with pytest.raises(domain.InsufficientBalanceError):
            domain.spend(st1, spd, "s1")
    else:
        st2, _ = domain.spend(st1, spd, "s1")
        assert st2.balance == st2.total_deposited - st2.total_spent
        assert st2.balance >= 0
