"""Pure functional Battle State Transitions (ZERO I/O allowed).

Single Source of Truth for all actions, spell resolution, 5-slot ability customization,
KO countdown/revive, Chronicle Rewind determinism, and L/N/C tactical branch choices.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Dict, List, Tuple

from app.core import tactics, timeline
from app.core.catalog import ABILITY_CATALOG, PASSIVE_SLOTS, apply_branch_choice, equip_loadout_slot
from app.core.types import (
    Ability,
    BattleState,
    Facing,
    Faction,
    InvalidActionError,
    InvalidTransitionError,
    LifeStatus,
    LineOfSightBlockedError,
    PendingSpell,
    Unit,
)


def _check_winner(units: Tuple[Unit, ...]) -> Faction | None:
    wardens_up = any(u.faction == Faction.WARDENS and u.status == LifeStatus.ALIVE for u in units)
    legion_up = any(u.faction == Faction.LEGION and u.status == LifeStatus.ALIVE for u in units)
    if wardens_up and not legion_up:
        return Faction.WARDENS
    if legion_up and not wardens_up:
        return Faction.LEGION
    return None


def _apply_damage(unit: Unit, dmg: int) -> Unit:
    new_hp = max(0, unit.hp - max(1, dmg))
    if new_hp == 0 and unit.status == LifeStatus.ALIVE:
        # LAW-2: Reaching HP 0 ALWAYS starts KO_COUNTDOWN(3), never instant LOST
        return replace(unit, hp=0, status=LifeStatus.KO_COUNTDOWN, ko_countdown=3, rt=100)
    return replace(unit, hp=new_hp)


def move_unit(
    state: BattleState,
    unit_id: str,
    dest_x: int,
    dest_y: int,
    idempotency_key: str,
) -> Tuple[BattleState, bool]:
    if not idempotency_key:
        raise InvalidActionError("idempotency_key required")
    key = f"move:{idempotency_key}"
    if key in state.processed_keys:
        return state, False
    if state.active_unit_id != unit_id:
        raise InvalidActionError(f"Unit {unit_id} is not the active unit ({state.active_unit_id})")
    if state.moved_this_turn:
        raise InvalidActionError("Unit has already moved this turn")

    u = state.unit_map().get(unit_id)
    if u is None or u.status != LifeStatus.ALIVE:
        raise InvalidTransitionError(f"Cannot move non-ALIVE unit {unit_id}")

    reach = tactics.reachable_tiles(state, unit_id)
    if (dest_x, dest_y) not in reach:
        raise InvalidActionError(f"Tile ({dest_x},{dest_y}) is unreachable for {unit_id}")

    dx, dy = dest_x - u.x, dest_y - u.y
    new_facing = u.facing
    if abs(dx) >= abs(dy) and dx != 0:
        new_facing = Facing.E if dx > 0 else Facing.W
    elif dy != 0:
        new_facing = Facing.S if dy > 0 else Facing.N

    moved_u = replace(u, x=dest_x, y=dest_y, facing=new_facing)
    new_units = tuple(moved_u if x.unit_id == unit_id else x for x in state.units)
    log = f"[T{state.tick}] {u.name} moved ({u.x},{u.y})->({dest_x},{dest_y}) facing {new_facing.value}"
    return (
        replace(
            state,
            units=new_units,
            moved_this_turn=True,
            processed_keys=state.processed_keys | {key},
            combat_log=state.combat_log + (log,),
        ),
        True,
    )


def _apply_ability_effect(
    state: BattleState,
    caster: Unit,
    ability: Ability,
    target_x: int,
    target_y: int,
    roll_seed: int,
) -> Tuple[Tuple[Unit, ...], Tuple[str, ...]]:
    units_dict = state.unit_map()
    logs: List[str] = []

    affected_coords = [(target_x, target_y)]
    if ability.aoe_radius > 0:
        affected_coords = [
            (x, y)
            for y in range(state.height)
            for x in range(state.width)
            if tactics.manhattan((x, y), (target_x, target_y)) <= ability.aoe_radius
        ]

    for cx, cy in affected_coords:
        tgt = next(
            (
                u
                for u in units_dict.values()
                if u.x == cx and u.y == cy and (u.status == LifeStatus.ALIVE or (ability.is_revive and u.status == LifeStatus.KO_COUNTDOWN))
            ),
            None,
        )
        if tgt is None:
            continue
        prev = tactics.compute_action_preview(state, caster, ability, cx, cy)
        if not prev.get("valid"):
            continue
        if ability.is_revive:
            amt = int(prev["amount"])
            units_dict[tgt.unit_id] = replace(tgt, hp=min(tgt.max_hp, amt), status=LifeStatus.ALIVE, ko_countdown=None, rt=80)
            logs.append(f"[T{state.tick}] {caster.name} revived {tgt.name} (+{amt} HP)")
        elif ability.is_heal:
            amt = int(prev["amount"])
            units_dict[tgt.unit_id] = replace(tgt, hp=min(tgt.max_hp, tgt.hp + amt))
            logs.append(f"[T{state.tick}] {caster.name} cast {ability.name} on {tgt.name} (+{amt} HP)")
        else:
            amt = int(prev["amount"])
            updated_tgt = _apply_damage(tgt, amt)
            units_dict[tgt.unit_id] = updated_tgt
            rel = prev.get("facing_relation", "FRONT")
            logs.append(
                f"[T{state.tick}] {caster.name} used {ability.name} on {tgt.name} ({rel}) for {amt} dmg -> HP {updated_tgt.hp}/{updated_tgt.max_hp}"
            )
            # FFT Resolve-based Reaction trigger (Counter Strike!)
            if (
                updated_tgt.status == LifeStatus.ALIVE
                and not ability.is_magic
                and updated_tgt.loadout.reaction == "counter_strike"
                and tactics.manhattan((updated_tgt.x, updated_tgt.y), (caster.x, caster.y)) == 1
                and roll_seed <= updated_tgt.resolve
            ):
                counter_dmg = max(1, (updated_tgt.atk - caster.defense // 2))
                cur_c = units_dict[caster.unit_id]
                if cur_c.status == LifeStatus.ALIVE:
                    units_dict[caster.unit_id] = _apply_damage(cur_c, counter_dmg)
                    logs.append(
                        f"[T{state.tick}] REACTION! {updated_tgt.name} Counter Strike (Resolve {updated_tgt.resolve}%) -> {caster.name} -{counter_dmg} HP"
                    )

    # Award JP for action
    cur_caster = units_dict[caster.unit_id]
    units_dict[caster.unit_id] = replace(cur_caster, jp=cur_caster.jp + 25)
    ordered = tuple(units_dict[u.unit_id] for u in state.units)
    return ordered, tuple(logs)


def use_ability(
    state: BattleState,
    unit_id: str,
    ability_id: str,
    target_x: int,
    target_y: int,
    idempotency_key: str,
    roll_seed: int = 50,
) -> Tuple[BattleState, bool]:
    if not idempotency_key:
        raise InvalidActionError("idempotency_key required")
    key = f"act:{idempotency_key}"
    if key in state.processed_keys:
        return state, False
    if state.active_unit_id != unit_id:
        raise InvalidActionError(f"Unit {unit_id} is not active")
    if state.acted_this_turn:
        raise InvalidActionError("Unit has already acted this turn")

    caster = state.unit_map().get(unit_id)
    if caster is None or caster.status != LifeStatus.ALIVE:
        raise InvalidTransitionError(f"Unit {unit_id} is not ALIVE")
    ability = ABILITY_CATALOG.get(ability_id)
    if ability is None:
        raise InvalidActionError(f"Unknown ability: {ability_id}")
    if caster.mp < ability.mp_cost:
        raise InvalidActionError(f"Insufficient MP ({caster.mp} < {ability.mp_cost})")

    if ability.is_revive:
        raw_tgt = state.unit_at(target_x, target_y, include_ko=True)
        lost_tgt = next((u for u in state.units if u.x == target_x and u.y == target_y and u.status == LifeStatus.LOST), None)
        if lost_tgt is not None and raw_tgt is None:
            raise InvalidTransitionError(f"Cannot revive permanently LOST unit {lost_tgt.unit_id}")

    prev = tactics.compute_action_preview(state, caster, ability, target_x, target_y)
    if not prev.get("valid"):
        if prev.get("reason") == "LOS_BLOCKED":
            raise LineOfSightBlockedError(f"Direct line of sight blocked to ({target_x},{target_y})")
        raise InvalidActionError(f"Invalid ability target: {prev.get('reason')}")

    # Spend MP
    caster_after_mp = replace(caster, mp=caster.mp - ability.mp_cost)
    units_mp = tuple(caster_after_mp if u.unit_id == unit_id else u for u in state.units)
    st_mp = replace(state, units=units_mp)

    # Delayed spell cast (FFT charge time!)
    if ability.cast_ticks > 0:
        sp = PendingSpell(
            spell_id=f"sp_{state.tick}_{unit_id}_{len(state.pending_spells)}",
            caster_id=unit_id,
            ability_id=ability_id,
            target_x=target_x,
            target_y=target_y,
            remaining_ticks=ability.cast_ticks,
        )
        log = f"[T{state.tick}] {caster.name} began chanting {ability.name} at ({target_x},{target_y}) [resolves in {ability.cast_ticks}t]"
        return (
            replace(
                st_mp,
                pending_spells=state.pending_spells + (sp,),
                acted_this_turn=True,
                processed_keys=state.processed_keys | {key},
                combat_log=state.combat_log + (log,),
            ),
            True,
        )

    new_units, logs = _apply_ability_effect(st_mp, caster_after_mp, ability, target_x, target_y, roll_seed)
    return (
        replace(
            st_mp,
            units=new_units,
            acted_this_turn=True,
            winner=_check_winner(new_units),
            processed_keys=state.processed_keys | {key},
            combat_log=state.combat_log + logs,
        ),
        True,
    )


def resolve_pending_spell(
    state: BattleState,
    spell_id: str,
    idempotency_key: str,
    roll_seed: int = 50,
) -> Tuple[BattleState, bool]:
    key = f"spell:{idempotency_key}"
    if key in state.processed_keys:
        return state, False
    sp = next((s for s in state.pending_spells if s.spell_id == spell_id), None)
    if sp is None:
        raise InvalidActionError(f"Pending spell not found: {spell_id}")
    remaining = tuple(s for s in state.pending_spells if s.spell_id != spell_id)
    caster = state.unit_map().get(sp.caster_id)
    ability = ABILITY_CATALOG[sp.ability_id]
    if caster is None or caster.status != LifeStatus.ALIVE:
        log = f"[T{state.tick}] Spell {ability.name} fizzled (caster incapacitated)"
        return replace(state, pending_spells=remaining, processed_keys=state.processed_keys | {key}, combat_log=state.combat_log + (log,)), True

    new_units, logs = _apply_ability_effect(state, caster, ability, sp.target_x, sp.target_y, roll_seed)
    if not logs:
        logs = (f"[T{state.tick}] {ability.name} resolved on empty tile ({sp.target_x},{sp.target_y})!",)
    return (
        replace(
            state,
            units=new_units,
            pending_spells=remaining,
            winner=_check_winner(new_units),
            processed_keys=state.processed_keys | {key},
            combat_log=state.combat_log + logs,
        ),
        True,
    )


def end_turn(
    state: BattleState,
    unit_id: str,
    facing: Facing,
    idempotency_key: str,
) -> Tuple[BattleState, bool]:
    if not idempotency_key:
        raise InvalidActionError("idempotency_key required")
    key = f"end:{idempotency_key}"
    if key in state.processed_keys:
        return state, False
    if state.active_unit_id != unit_id:
        raise InvalidActionError(f"Unit {unit_id} is not active")

    u = state.unit_map()[unit_id]
    rt_cost = timeline.turn_recovery_cost(
        state.moved_this_turn,
        state.acted_this_turn,
        u.equip_weight,
        has_swift_support=(u.loadout.support == "swift_stride"),
    )
    updated_u = replace(u, facing=facing, rt=rt_cost, mp=min(u.max_mp, u.mp + 2))
    new_units = tuple(updated_u if x.unit_id == unit_id else x for x in state.units)
    action_label = "Move+Act" if (state.moved_this_turn and state.acted_this_turn) else ("Move/Act" if (state.moved_this_turn or state.acted_this_turn) else "Wait")
    log = f"[T{state.tick}] {u.name} ended turn ({action_label}, facing={facing.value}, next RT={rt_cost})"
    mid_state = replace(
        state,
        units=new_units,
        turn_number=state.turn_number + 1,
        active_unit_id=None,
        moved_this_turn=False,
        acted_this_turn=False,
        winner=_check_winner(new_units),
        processed_keys=state.processed_keys | {key},
        combat_log=state.combat_log + (log,),
    )
    if mid_state.winner is not None:
        return mid_state, True

    next_st, kind, tid = timeline.advance_to_next_event(mid_state)
    if kind == "SPELL":
        next_st, _ = resolve_pending_spell(next_st, tid, f"auto_{key}_{tid}")
        if next_st.winner is None:
            next_st, _, _ = timeline.advance_to_next_event(next_st)
    return next_st, True
