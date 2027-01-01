"""Pure Ability & 5-Slot Job Build Catalog for Ashen Crown Tactics (ZERO I/O allowed)."""
from __future__ import annotations

from dataclasses import replace
from typing import Dict, Tuple

from app.core.types import (
    Ability,
    AlignmentChoice,
    BattleState,
    Element,
    Faction,
    InvalidActionError,
    InvalidTransitionError,
    JobId,
    LifeStatus,
    Trajectory,
    Unit,
)

ABILITY_CATALOG: Dict[str, Ability] = {
    "strike": Ability("strike", "Steel Strike", JobId.VANGUARD, 0, 18, 1, 1, Trajectory.MELEE, Element.NEUTRAL, jp_cost=0),
    "shield_bash": Ability("shield_bash", "Aegis Bash", JobId.VANGUARD, 4, 24, 1, 1, Trajectory.MELEE, Element.EARTH, jp_cost=100),
    "longbow_arc": Ability("longbow_arc", "Arcing Shot", JobId.RANGER, 0, 17, 2, 4, Trajectory.PARABOLIC, Element.WIND, jp_cost=0),
    "heavy_bolt": Ability("heavy_bolt", "Piercing Bolt", JobId.RANGER, 4, 28, 1, 4, Trajectory.DIRECT, Element.NEUTRAL, jp_cost=120),
    "ember_burst": Ability("ember_burst", "Ember Burst", JobId.ARCANIST, 8, 42, 1, 4, Trajectory.AREA, Element.FIRE, cast_ticks=3, aoe_radius=1, is_magic=True, jp_cost=0),
    "frost_lance": Ability("frost_lance", "Frost Lance", JobId.ARCANIST, 6, 36, 1, 4, Trajectory.DIRECT, Element.WATER, cast_ticks=0, is_magic=True, jp_cost=100),
    "mending_light": Ability("mending_light", "Mending Light", JobId.CLERIC, 6, 38, 0, 3, Trajectory.AREA, Element.LIGHT, cast_ticks=0, is_magic=True, is_heal=True, jp_cost=0),
    "phoenix_rite": Ability("phoenix_rite", "Phoenix Rite", JobId.CLERIC, 10, 0, 1, 2, Trajectory.AREA, Element.LIGHT, cast_ticks=0, is_magic=True, is_revive=True, jp_cost=120),
    "flank_blade": Ability("flank_blade", "Shadow Flank", JobId.SKIRMISHER, 4, 22, 1, 1, Trajectory.MELEE, Element.SHADOW, jp_cost=80),
}

PASSIVE_SLOTS: Dict[str, Tuple[str, ...]] = {
    "reaction": ("counter_strike", "brace_guard"),
    "support": ("kite_guard", "swift_stride", "arcane_focus"),
    "movement": ("move_plus_1", "jump_plus_1", "steady_step"),
}


def equip_loadout_slot(
    state: BattleState,
    unit_id: str,
    slot: str,
    ability_id: str,
    idempotency_key: str,
) -> Tuple[BattleState, bool]:
    """FFT-style 5-slot job build customization spending JP."""
    key = f"equip:{idempotency_key}"
    if key in state.processed_keys:
        return state, False
    u = state.unit_map().get(unit_id)
    if u is None or u.status != LifeStatus.ALIVE:
        raise InvalidTransitionError(f"Unit {unit_id} cannot change loadout")
    if slot not in ("primary", "secondary", "reaction", "support", "movement"):
        raise InvalidActionError(f"Invalid loadout slot: {slot}")
    if slot in ("primary", "secondary"):
        ab = ABILITY_CATALOG.get(ability_id)
        if ab is None:
            raise InvalidActionError(f"Unknown active ability: {ability_id}")
        jp_cost = ab.jp_cost
    else:
        if ability_id not in PASSIVE_SLOTS[slot]:
            raise InvalidActionError(f"Unknown passive {ability_id} for {slot}")
        jp_cost = 50
    if u.jp < jp_cost:
        raise InvalidActionError(f"Insufficient JP ({u.jp} < {jp_cost})")
    new_loadout = replace(u.loadout, **{slot: ability_id})
    updated_u = replace(u, loadout=new_loadout, jp=u.jp - jp_cost)
    new_units = tuple(updated_u if x.unit_id == unit_id else x for x in state.units)
    return replace(state, units=new_units, processed_keys=state.processed_keys | {key}), True


def apply_branch_choice(
    state: BattleState,
    choice: AlignmentChoice,
    idempotency_key: str,
) -> Tuple[BattleState, bool]:
    """Tactics Ogre-inspired Law/Neutral/Chaos pre-battle tactical decree."""
    if not idempotency_key:
        raise InvalidActionError("idempotency_key required")
    key = f"branch:{idempotency_key}"
    if key in state.processed_keys:
        return state, False
    if state.branch_choice is not None:
        raise InvalidTransitionError("Branch choice already locked for this battle")

    updated_units = []
    for u in state.units:
        if u.faction == Faction.WARDENS:
            if choice == AlignmentChoice.LAW:
                updated_units.append(replace(u, resolve=min(100, u.resolve + 10), defense=u.defense + 2))
            elif choice == AlignmentChoice.CHAOS:
                updated_units.append(replace(u, resonance=min(100, u.resonance + 10), atk=u.atk + 3, speed=u.speed + 1))
            else:
                updated_units.append(replace(u, resolve=min(100, u.resolve + 5), resonance=min(100, u.resonance + 5)))
        else:
            updated_units.append(u)

    log = f"[Decree:{choice.value.upper()}] Warden doctrine applied to squad."
    return (
        replace(
            state,
            units=tuple(updated_units),
            branch_choice=choice,
            processed_keys=state.processed_keys | {key},
            combat_log=state.combat_log + (log,),
        ),
        True,
    )
