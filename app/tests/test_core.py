"""Unit & Hypothesis Property-Based Tests for Ashen Crown Tactics Pure Core."""
from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.core import assets_contract, battle, tactics, timeline
from app.core.types import (
    AbilityLoadout,
    AlignmentChoice,
    AssetValidationError,
    Element,
    Facing,
    FacingRelation,
    Faction,
    InvalidTransitionError,
    JobId,
    LifeStatus,
    Unit,
)
from app.shell.service import TacticsEngineService


@given(w1=st.integers(0, 40), w2=st.integers(0, 40))
@settings(max_examples=100)
def test_pbt_law1_timeline_weight_monotonicity(w1: int, w2: int) -> None:
    lo, hi = min(w1, w2), max(w1, w2)
    c_wait = timeline.turn_recovery_cost(False, False, lo)
    c_one = timeline.turn_recovery_cost(True, False, lo)
    c_full = timeline.turn_recovery_cost(True, True, lo)
    c_heavy = timeline.turn_recovery_cost(True, True, hi)
    assert 0 < c_wait < c_one < c_full <= c_heavy


@given(base_r=st.integers(1, 6), h_atk=st.integers(0, 8), h_def=st.integers(0, 8))
@settings(max_examples=100)
def test_pbt_law3_bow_elevation_range(base_r: int, h_atk: int, h_def: int) -> None:
    eff = tactics.bow_effective_range(base_r, h_atk, h_def)
    assert eff >= 1
    if h_atk >= h_def:
        assert eff >= base_r


@given(
    power=st.integers(10, 120),
    c1=st.integers(0, 100),
    c2=st.integers(0, 100),
    t1=st.integers(0, 100),
    t2=st.integers(0, 100),
)
@settings(max_examples=100)
def test_pbt_law4_resonance_monotonicity(power: int, c1: int, c2: int, t1: int, t2: int) -> None:
    cl, ch = min(c1, c2), max(c1, c2)
    tl, th = min(t1, t2), max(t1, t2)
    d_lo = tactics.compute_magic_potency(power, cl, tl)
    d_hi = tactics.compute_magic_potency(power, ch, th)
    assert 1 <= d_lo <= d_hi


def test_illegal_unit_states_eliminated() -> None:
    with pytest.raises(InvalidTransitionError):
        Unit(
            "bad", "Bad", Faction.WARDENS, JobId.VANGUARD, 0, 0, Facing.N,
            0, 100, 10, 10, 10, 10, 10, 10, 4, 2, 10, 50, 50,
            Element.NEUTRAL, Element.NEUTRAL, LifeStatus.ALIVE, None, 0, 0,
            AbilityLoadout("strike", "shield_bash", "counter_strike", "kite_guard", "steady_step"),
            "chr_vanguard_01",
        )


def test_facing_modifiers_strict_ordering() -> None:
    f_hit, f_dmg = tactics.facing_modifiers(FacingRelation.FRONT)
    s_hit, s_dmg = tactics.facing_modifiers(FacingRelation.SIDE)
    b_hit, b_dmg = tactics.facing_modifiers(FacingRelation.BACK)
    assert f_hit < s_hit < b_hit
    assert f_dmg < s_dmg < b_dmg


def test_asset_contract_rejects_bad_budget_and_accepts_valid() -> None:
    good = assets_contract.AssetMetricRecord("chr_ranger_01", "character", 0.75, 0.45, 1.70, 0.0, 1.70, 1632, ("mat_cloth", "mat_faction"))
    assert assets_contract.validate_asset_record(good) == (True, ())
    bad = assets_contract.AssetMetricRecord("bad_name", "character", 0.75, 0.45, 1.50, 0.1, 1.60, 9000, ("mat_cloth",))
    with pytest.raises(AssetValidationError):
        assets_contract.enforce_asset_records([bad])


def test_service_5slot_equip_and_ai_turn() -> None:
    svc = TacticsEngineService()
    st = svc.create_battle("t_ai")
    st, applied = svc.apply_branch_choice("t_ai", AlignmentChoice.NEUTRAL, "k_n")
    assert applied and st.branch_choice == AlignmentChoice.NEUTRAL
    st_eq, eq_ok = svc.equip_loadout_slot("t_ai", "w_ranger", "movement", "move_plus_1", "k_eq")
    assert eq_ok and st_eq.unit_map()["w_ranger"].loadout.movement == "move_plus_1"
    st_next = svc.run_ai_turn("t_ai")
    assert st_next.turn_number >= st_eq.turn_number
