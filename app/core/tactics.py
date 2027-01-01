"""Pure tactical math: Elevation, Move/Jump pathfinding, Facing, LoS, Resolve/Resonance (ZERO I/O)."""
from __future__ import annotations

import heapq
import math
from typing import Dict, List, Tuple

from app.core.types import (
    Ability,
    BattleState,
    Element,
    Facing,
    FacingRelation,
    LifeStatus,
    TerrainType,
    Trajectory,
    Unit,
)

OPPOSING_ELEMENTS: Dict[Element, Element] = {
    Element.FIRE: Element.WATER,
    Element.WATER: Element.FIRE,
    Element.WIND: Element.EARTH,
    Element.EARTH: Element.WIND,
    Element.LIGHT: Element.SHADOW,
    Element.SHADOW: Element.LIGHT,
}


def manhattan(a: Tuple[int, int], b: Tuple[int, int]) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def facing_relation(
    attacker_pos: Tuple[int, int],
    defender_pos: Tuple[int, int],
    defender_facing: Facing,
) -> FacingRelation:
    """Compute FRONT / SIDE / BACK attack angle relative to defender's facing."""
    dx = attacker_pos[0] - defender_pos[0]
    dy = attacker_pos[1] - defender_pos[1]
    if dx == 0 and dy == 0:
        return FacingRelation.FRONT
    vec = {
        Facing.N: (0, -1),
        Facing.S: (0, 1),
        Facing.E: (1, 0),
        Facing.W: (-1, 0),
    }[defender_facing]
    dot = dx * vec[0] + dy * vec[1]
    perp = abs(dx * (-vec[1]) + dy * vec[0])
    if abs(dot) >= perp:
        return FacingRelation.FRONT if dot > 0 else FacingRelation.BACK
    return FacingRelation.SIDE


def facing_modifiers(rel: FacingRelation) -> Tuple[int, int]:
    """Return (hit_bonus_pct, damage_multiplier_pct). Strictly BACK > SIDE > FRONT (LAW-3)."""
    if rel == FacingRelation.BACK:
        return 30, 130
    if rel == FacingRelation.SIDE:
        return 15, 115
    return 0, 100


def bow_effective_range(base_range: int, h_atk: int, h_def: int) -> int:
    """High ground extends parabolic bow range; low ground compresses it (LAW-3)."""
    diff = h_atk - h_def
    bonus = diff // 2 if diff >= 0 else -((-diff) // 2)
    return max(1, base_range + bonus)


def elemental_multiplier_pct(atk_elem: Element, def_elem: Element, caster_elem: Element) -> int:
    """Element affinity: 125% vs weakness, +15% unit-element resonance."""
    pct = 100
    if atk_elem != Element.NEUTRAL:
        if OPPOSING_ELEMENTS.get(atk_elem) == def_elem:
            pct += 25
        elif atk_elem == def_elem:
            pct -= 15
        if atk_elem == caster_elem:
            pct += 15
    return pct


def _grid_line_intermediate(src: Tuple[int, int], dst: Tuple[int, int]) -> List[Tuple[int, int]]:
    """Deterministic Bresenham grid cells strictly between src and dst."""
    x0, y0 = src
    x1, y1 = dst
    dx = abs(x1 - x0)
    dy = abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx - dy
    cx, cy = x0, y0
    cells: List[Tuple[int, int]] = []
    while (cx, cy) != (x1, y1):
        if (cx, cy) != (x0, y0):
            cells.append((cx, cy))
        e2 = 2 * err
        if e2 > -dy:
            err -= dy
            cx += sx
        if e2 < dx:
            err += dx
            cy += sy
    return cells


def has_direct_los(state: BattleState, src: Tuple[int, int], dst: Tuple[int, int]) -> bool:
    """DIRECT trajectory raycast: blocked by intervening units or elevated blocks_los tiles."""
    t_src = state.tile_at(*src)
    t_dst = state.tile_at(*dst)
    if t_src is None or t_dst is None:
        return False
    inter = _grid_line_intermediate(src, dst)
    n = len(inter) + 1
    for idx, (cx, cy) in enumerate(inter, start=1):
        tile = state.tile_at(cx, cy)
        if tile is None:
            return False
        # Interpolated sightline height + unit eye height (+1 elevation step)
        line_h = t_src.height + 1.0 + (t_dst.height - t_src.height) * (idx / n)
        if tile.blocks_los and tile.height >= line_h:
            return False
        blocker = state.unit_at(cx, cy, include_ko=False)
        if blocker is not None and (tile.height + 1.5) >= line_h:
            return False
    return True


def reachable_tiles(state: BattleState, unit_id: str) -> Dict[Tuple[int, int], int]:
    """Height-aware Move + Jump Dijkstra pathfinding with enemy chokepoint blocking."""
    unit = state.unit_map().get(unit_id)
    if unit is None or unit.status != LifeStatus.ALIVE:
        return {}
    extra_move = 1 if unit.loadout.movement == "move_plus_1" else 0
    extra_jump = 1 if unit.loadout.movement == "jump_plus_1" else 0
    max_move = unit.move + extra_move
    max_jump = unit.jump + extra_jump

    start = (unit.x, unit.y)
    dist: Dict[Tuple[int, int], int] = {start: 0}
    pq: List[Tuple[int, int, int]] = [(0, start[0], start[1])]

    while pq:
        cost, cx, cy = heapq.heappop(pq)
        if cost > dist.get((cx, cy), 9999):
            continue
        cur_tile = state.tile_at(cx, cy)
        if cur_tile is None:
            continue
        for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
            nx, ny = cx + dx, cy + dy
            nxt = state.tile_at(nx, ny)
            if nxt is None or not nxt.walkable:
                continue
            # Stairs grant +1 effective step tolerance
            step_tol = max_jump + (1 if (cur_tile.terrain == TerrainType.STONE_STAIRS or nxt.terrain == TerrainType.STONE_STAIRS) else 0)
            if abs(nxt.height - cur_tile.height) > step_tol:
                continue
            # Narrow chokepoint wall rule: cannot traverse through enemy unit
            occ = state.unit_at(nx, ny, include_ko=False)
            if occ is not None and occ.faction != unit.faction:
                continue
            ncost = cost + nxt.move_cost
            if ncost <= max_move and ncost < dist.get((nx, ny), 9999):
                dist[(nx, ny)] = ncost
                heapq.heappush(pq, (ncost, nx, ny))

    # Cannot finish movement on an occupied tile (ally or KO unit)
    return {
        pos: c
        for pos, c in dist.items()
        if pos == start or state.unit_at(pos[0], pos[1], include_ko=True) is None
    }


def compute_magic_potency(base_power: int, caster_resonance: int, target_resonance: int) -> int:
    """FFT-inspired Resonance (Faith) symmetry law: floor(base * caster_res * target_res / 10000), min 1."""
    raw = math.floor(base_power * caster_resonance * target_resonance / 10000)
    return max(1, raw)


def compute_action_preview(
    state: BattleState,
    attacker: Unit,
    ability: Ability,
    target_x: int,
    target_y: int,
) -> Dict[str, object]:
    """Deterministic combat preview (floor truncation, min 1) used by both Core and UI."""
    src_tile = state.tile_at(attacker.x, attacker.y)
    dst_tile = state.tile_at(target_x, target_y)
    if src_tile is None or dst_tile is None:
        return {"valid": False, "reason": "OUT_OF_BOUNDS"}

    dist = manhattan((attacker.x, attacker.y), (target_x, target_y))
    h_diff = src_tile.height - dst_tile.height

    eff_max_range = (
        bow_effective_range(ability.max_range, src_tile.height, dst_tile.height)
        if ability.trajectory == Trajectory.PARABOLIC
        else ability.max_range
    )
    if dist < ability.min_range or dist > eff_max_range:
        return {
            "valid": False,
            "reason": "OUT_OF_RANGE",
            "distance": dist,
            "effective_max_range": eff_max_range,
        }
    if ability.trajectory == Trajectory.MELEE and abs(h_diff) > max(2, attacker.jump):
        return {"valid": False, "reason": "HEIGHT_DELTA_TOO_LARGE", "height_diff": h_diff}

    los_ok = True
    if ability.trajectory == Trajectory.DIRECT:
        los_ok = has_direct_los(state, (attacker.x, attacker.y), (target_x, target_y))
        if not los_ok:
            return {"valid": False, "reason": "LOS_BLOCKED", "los_ok": False}

    target = state.unit_at(target_x, target_y, include_ko=ability.is_revive)
    if target is None and ability.aoe_radius == 0:
        return {"valid": False, "reason": "NO_TARGET_AT_TILE"}

    if ability.is_revive:
        if target is None or target.status != LifeStatus.KO_COUNTDOWN:
            return {"valid": False, "reason": "TARGET_NOT_KO_COUNTDOWN"}
        heal_amt = max(1, math.floor(target.max_hp * 0.45))
        return {
            "valid": True,
            "hit_chance_pct": 100,
            "amount": heal_amt,
            "is_revive": True,
            "los_ok": True,
            "height_diff": h_diff,
        }

    if target is None:
        return {
            "valid": True,
            "hit_chance_pct": 100,
            "amount": ability.power,
            "aoe_radius": ability.aoe_radius,
            "los_ok": los_ok,
            "height_diff": h_diff,
        }

    if ability.is_heal:
        base_heal = ability.power + attacker.mag
        amt = compute_magic_potency(base_heal, attacker.resonance, target.resonance)
        return {
            "valid": True,
            "hit_chance_pct": 100,
            "amount": amt,
            "is_heal": True,
            "resonance_scale_pct": math.floor(attacker.resonance * target.resonance / 100),
            "los_ok": True,
            "height_diff": h_diff,
        }

    rel = facing_relation((attacker.x, attacker.y), (target.x, target.y), target.facing)
    hit_bonus, dmg_pct = facing_modifiers(rel)
    elem = ability.element if ability.element != Element.NEUTRAL else attacker.weapon_element
    elem_pct = elemental_multiplier_pct(elem, target.element, attacker.element)
    height_dmg_pct = max(-20, min(25, h_diff * 8))

    if ability.is_magic:
        raw_base = ability.power + attacker.mag * 2 - math.floor(target.defense * 0.4)
        scaled = compute_magic_potency(max(1, raw_base), attacker.resonance, target.resonance)
        final_dmg = max(1, math.floor(scaled * elem_pct * (100 + height_dmg_pct) / 10000))
        hit_pct = min(100, max(50, 92 + hit_bonus // 2))
    else:
        # Resolve slightly enhances physical mastery; panic penalizes it
        resolve_pct = 75 if attacker.is_panicked else (90 + math.floor(attacker.resolve / 5))
        raw_base = max(4, ability.power + attacker.atk * 2 - target.defense)
        final_dmg = max(
            1,
            math.floor(raw_base * dmg_pct * elem_pct * (100 + height_dmg_pct) * resolve_pct / 100_000_000),
        )
        # Back attacks bypass shield evasion!
        evade_penalty = 0 if rel == FacingRelation.BACK else (12 if target.loadout.support == "kite_guard" else 5)
        hit_pct = min(100, max(35, 82 + hit_bonus + h_diff * 3 - evade_penalty))

    return {
        "valid": True,
        "facing_relation": rel.value,
        "hit_chance_pct": hit_pct,
        "amount": final_dmg,
        "height_diff": h_diff,
        "element_pct": elem_pct,
        "los_ok": los_ok,
        "reaction_chance_pct": target.resolve if (not ability.is_magic and target.loadout.reaction == "counter_strike") else 0,
    }
