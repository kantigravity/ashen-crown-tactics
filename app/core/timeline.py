"""Pure RT/CT hybrid Turn Order & Spell Charge Timeline (ZERO I/O allowed).

Combines Tactics Ogre equipment-weight RT tempo with FFT Wait/Move/Act cost savings
and delayed spell casting ticks.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Dict, List, Tuple

from app.core.types import BattleState, LifeStatus, PendingSpell, Unit


def turn_recovery_cost(moved: bool, acted: bool, equip_weight: int, has_swift_support: bool = False) -> int:
    """Compute next-turn recovery tick cost (LAW-1: strictly positive & monotone in action/weight)."""
    if moved and acted:
        base = 100
    elif moved or acted:
        base = 75
    else:
        base = 50  # Active Wait buys faster next turn!
    weight_penalty = max(0, equip_weight) * 2
    discount = 10 if has_swift_support else 0
    return max(20, base + weight_penalty - discount)


def effective_rt_ticks(rt: int, speed: int) -> int:
    """Ticks until a unit with `rt` remaining reaches 0 at its speed (floor, min 0)."""
    if rt <= 0:
        return 0
    eff_spd = max(1, speed)
    return (rt + eff_spd - 1) // eff_spd


def _advance_single_step(state: BattleState) -> Tuple[BattleState, str, str]:
    """Advance global tick to the earliest spell resolution or unit activation."""
    candidates: List[Tuple[int, int, int, str, str]] = []
    # Priority 0 = PendingSpell (resolves before unit move at same tick), Priority 1 = Unit
    for sp in state.pending_spells:
        candidates.append((max(0, sp.remaining_ticks), 0, 0, sp.spell_id, "SPELL"))
    for u in state.units:
        if u.status in (LifeStatus.ALIVE, LifeStatus.KO_COUNTDOWN):
            ticks = effective_rt_ticks(u.rt, u.speed)
            # Higher speed breaks ties first (-u.speed as integer!)
            candidates.append((ticks, 1, -u.speed, u.unit_id, "UNIT"))

    if not candidates:
        return state, "NONE", ""

    candidates.sort(key=lambda c: (c[0], c[1], c[2], c[3]))
    dt = candidates[0][0]
    target_id = candidates[0][3]
    kind = candidates[0][4]

    new_spells = tuple(
        replace(sp, remaining_ticks=max(0, sp.remaining_ticks - dt))
        for sp in state.pending_spells
    )
    new_units: List[Unit] = []
    for u in state.units:
        if u.status in (LifeStatus.ALIVE, LifeStatus.KO_COUNTDOWN):
            dec = dt * max(1, u.speed)
            new_units.append(replace(u, rt=max(0, u.rt - dec)))
        else:
            new_units.append(u)

    next_state = replace(
        state,
        tick=state.tick + dt,
        pending_spells=new_spells,
        units=tuple(new_units),
    )
    return next_state, kind, target_id


def advance_to_next_event(state: BattleState) -> Tuple[BattleState, str, str]:
    """Advance timeline, ticking down KO_COUNTDOWN units automatically until an ALIVE unit or SPELL is ready."""
    cur = state
    for _ in range(32):
        if cur.winner is not None:
            return cur, "DONE", ""
        cur, kind, tid = _advance_single_step(cur)
        if kind in ("NONE", "SPELL"):
            return cur, kind, tid
        # Check if activated unit is in KO_COUNTDOWN
        umap = cur.unit_map()
        u = umap[tid]
        if u.status == LifeStatus.ALIVE:
            return (
                replace(
                    cur,
                    active_unit_id=u.unit_id,
                    moved_this_turn=False,
                    acted_this_turn=False,
                ),
                "UNIT",
                u.unit_id,
            )
        if u.status == LifeStatus.KO_COUNTDOWN:
            assert u.ko_countdown is not None
            next_cd = u.ko_countdown - 1
            if next_cd <= 0:
                updated_u = replace(u, status=LifeStatus.LOST, ko_countdown=0, rt=9999)
                log_msg = f"[T{cur.tick}] {u.name} countdown expired -> LOST (Remnant Crystal)"
            else:
                updated_u = replace(u, ko_countdown=next_cd, rt=100)
                log_msg = f"[T{cur.tick}] {u.name} KO countdown -> {next_cd} left"
            units_next = tuple(updated_u if x.unit_id == u.unit_id else x for x in cur.units)
            cur = replace(cur, units=units_next, combat_log=cur.combat_log + (log_msg,))
    return cur, "NONE", ""


def predict_turn_order(state: BattleState, count: int = 8) -> Tuple[Dict[str, object], ...]:
    """Non-mutating timeline forecast showing upcoming units & pending spells."""
    sim_units = [
        {
            "id": u.unit_id,
            "name": u.name,
            "faction": u.faction.value,
            "status": u.status.value,
            "rt": u.rt,
            "speed": max(1, u.speed),
            "equip_weight": u.equip_weight,
        }
        for u in state.units
        if u.status in (LifeStatus.ALIVE, LifeStatus.KO_COUNTDOWN)
    ]
    sim_spells = [
        {
            "id": sp.spell_id,
            "ability_id": sp.ability_id,
            "remaining": sp.remaining_ticks,
            "target": [sp.target_x, sp.target_y],
        }
        for sp in state.pending_spells
    ]
    timeline: List[Dict[str, object]] = []
    sim_tick = state.tick
    for _ in range(count):
        best_dt = None
        best_kind = None
        best_obj = None
        for sp in sim_spells:
            dt = max(0, int(sp["remaining"]))
            if best_dt is None or dt < best_dt:
                best_dt, best_kind, best_obj = dt, "SPELL", sp
        for su in sim_units:
            dt = effective_rt_ticks(int(su["rt"]), int(su["speed"]))
            if best_dt is None or dt < best_dt:
                best_dt, best_kind, best_obj = dt, "UNIT", su
        if best_obj is None or best_dt is None:
            break
        sim_tick += best_dt
        for sp in sim_spells:
            sp["remaining"] = max(0, int(sp["remaining"]) - best_dt)
        for su in sim_units:
            su["rt"] = max(0, int(su["rt"]) - best_dt * int(su["speed"]))
        if best_kind == "SPELL":
            timeline.append(
                {
                    "kind": "SPELL",
                    "id": best_obj["id"],
                    "label": f"Cast: {best_obj['ability_id']}",
                    "tick": sim_tick,
                    "target": best_obj["target"],
                }
            )
            sim_spells.remove(best_obj)
        else:
            timeline.append(
                {
                    "kind": "UNIT",
                    "id": best_obj["id"],
                    "label": best_obj["name"],
                    "faction": best_obj["faction"],
                    "status": best_obj["status"],
                    "tick": sim_tick,
                }
            )
            best_obj["rt"] = turn_recovery_cost(True, True, int(best_obj["equip_weight"]))
    return tuple(timeline)
