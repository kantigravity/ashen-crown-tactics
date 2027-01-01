"""Imperative Shell: Thread-safe TacticsEngineService, Tactical AI, Map Loader & Chronicle Rewind."""
from __future__ import annotations

import json
import threading
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.core import assets_contract, battle, tactics, timeline
from app.core.types import (
    AbilityLoadout,
    AlignmentChoice,
    BattleState,
    Element,
    Facing,
    Faction,
    InvalidActionError,
    JobId,
    LifeStatus,
    TerrainType,
    Tile,
    Unit,
)

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MAP_PATH = ROOT / "assets" / "maps" / "battle_ridge.json"
DEFAULT_ASSET_REPORT_PATH = ROOT / "assets" / "reports" / "asset_validation_report.json"


def load_map_tiles(map_path: Path = DEFAULT_MAP_PATH) -> Tuple[str, int, int, Tuple[Tile, ...]]:
    raw = json.loads(map_path.read_text(encoding="utf-8"))
    tiles: List[Tile] = []
    for row in raw["grid"]:
        for cell in row:
            tiles.append(
                Tile(
                    x=int(cell["x"]),
                    y=int(cell["y"]),
                    tile_id=str(cell["tile"]),
                    terrain=TerrainType(cell["terrain"]),
                    height=int(cell["height"]),
                    move_cost=int(cell["move_cost"]),
                    blocks_los=bool(cell["blocks_los"]),
                    walkable=bool(cell["walkable"]),
                )
            )
    return str(raw["map_id"]), int(raw["width"]), int(raw["height"]), tuple(tiles)


def create_default_squads() -> Tuple[Unit, ...]:
    """Original IP squads: Crimson Wardens (4 heroes) vs Slate Legion (4 enemies)."""
    return (
        Unit(
            "w_vanguard", "Alden", Faction.WARDENS, JobId.VANGUARD, 2, 5, Facing.E,
            145, 145, 16, 16, 26, 8, 18, 10, 4, 2, 16, 78, 45,
            Element.EARTH, Element.EARTH, LifeStatus.ALIVE, None, 20, 120,
            AbilityLoadout("strike", "shield_bash", "counter_strike", "kite_guard", "steady_step"),
            "chr_vanguard_01",
        ),
        Unit(
            "w_ranger", "Lyra", Faction.WARDENS, JobId.RANGER, 2, 3, Facing.E,
            105, 105, 18, 18, 22, 10, 11, 14, 5, 3, 6, 70, 55,
            Element.WIND, Element.WIND, LifeStatus.ALIVE, None, 10, 150,
            AbilityLoadout("longbow_arc", "heavy_bolt", "brace_guard", "swift_stride", "jump_plus_1"),
            "chr_ranger_01",
        ),
        Unit(
            "w_arcanist", "Soren", Faction.WARDENS, JobId.ARCANIST, 1, 4, Facing.E,
            92, 92, 36, 36, 10, 28, 9, 11, 4, 2, 5, 55, 86,
            Element.FIRE, Element.FIRE, LifeStatus.ALIVE, None, 18, 140,
            AbilityLoadout("ember_burst", "frost_lance", "brace_guard", "arcane_focus", "move_plus_1"),
            "chr_arcanist_01",
        ),
        Unit(
            "w_cleric", "Mirelle", Faction.WARDENS, JobId.CLERIC, 1, 5, Facing.E,
            108, 108, 34, 34, 14, 23, 13, 11, 4, 2, 8, 66, 82,
            Element.LIGHT, Element.LIGHT, LifeStatus.ALIVE, None, 22, 150,
            AbilityLoadout("mending_light", "phoenix_rite", "brace_guard", "kite_guard", "steady_step"),
            "chr_cleric_01",
        ),
        # Enemy Slate Legion holding the high ridge
        Unit(
            "l_vanguard", "Ironclad Dax", Faction.LEGION, JobId.VANGUARD, 4, 3, Facing.W,
            140, 140, 12, 12, 24, 8, 17, 9, 4, 2, 18, 72, 35,
            Element.EARTH, Element.NEUTRAL, LifeStatus.ALIVE, None, 25, 100,
            AbilityLoadout("strike", "shield_bash", "counter_strike", "kite_guard", "steady_step"),
            "chr_vanguard_01",
        ),
        Unit(
            "l_ranger", "Vex Marksman", Faction.LEGION, JobId.RANGER, 5, 2, Facing.W,
            98, 98, 16, 16, 21, 9, 10, 13, 4, 3, 7, 65, 50,
            Element.WIND, Element.WIND, LifeStatus.ALIVE, None, 14, 100,
            AbilityLoadout("longbow_arc", "heavy_bolt", "brace_guard", "swift_stride", "steady_step"),
            "chr_ranger_01",
        ),
        Unit(
            "l_arcanist", "Cinder Magus", Faction.LEGION, JobId.ARCANIST, 6, 2, Facing.W,
            88, 88, 32, 32, 9, 26, 8, 11, 3, 2, 6, 52, 84,
            Element.WATER, Element.WATER, LifeStatus.ALIVE, None, 24, 100,
            AbilityLoadout("ember_burst", "frost_lance", "brace_guard", "arcane_focus", "steady_step"),
            "chr_arcanist_01",
        ),
        Unit(
            "l_cleric", "Acolyte Vane", Faction.LEGION, JobId.CLERIC, 6, 5, Facing.W,
            96, 96, 28, 28, 13, 20, 12, 10, 4, 2, 9, 60, 76,
            Element.SHADOW, Element.SHADOW, LifeStatus.ALIVE, None, 28, 100,
            AbilityLoadout("mending_light", "phoenix_rite", "brace_guard", "kite_guard", "steady_step"),
            "chr_cleric_01",
        ),
    )


class TacticsEngineService:
    """Thread-safe Imperative Shell managing battles, Chronicle Rewind history, AI, and DTU events."""

    def __init__(self, telemetry: Optional[Any] = None, map_path: Path = DEFAULT_MAP_PATH) -> None:
        self._lock = threading.RLock()
        self._battles: Dict[str, BattleState] = {}
        self._history: Dict[str, List[BattleState]] = {}
        self.telemetry = telemetry
        self.telemetry_errors: List[str] = []
        self.map_path = map_path

    def _emit(self, event_type: str, battle_id: str, payload: Dict[str, Any]) -> None:
        if self.telemetry is not None:
            try:
                self.telemetry.emit(event_type, battle_id, payload)
            except RuntimeError as exc:
                self.telemetry_errors.append(f"{event_type}:{battle_id}:{exc}")

    def create_battle(
        self,
        battle_id: str,
        units: Optional[Tuple[Unit, ...]] = None,
        tiles_override: Optional[Tuple[str, int, int, Tuple[Tile, ...]]] = None,
    ) -> BattleState:
        with self._lock:
            map_id, w, h, tiles = tiles_override or load_map_tiles(self.map_path)
            st0 = BattleState(
                battle_id=battle_id,
                map_id=map_id,
                width=w,
                height=h,
                tiles=tiles,
                units=units or create_default_squads(),
            )
            st_ready, _, _ = timeline.advance_to_next_event(st0)
            self._battles[battle_id] = st_ready
            self._history[battle_id] = [st_ready]
            self._emit("battle_created", battle_id, {"map_id": map_id, "unit_count": len(st_ready.units)})
            return st_ready

    def get_battle(self, battle_id: str) -> BattleState:
        with self._lock:
            if battle_id not in self._battles:
                raise InvalidActionError(f"Unknown battle_id: {battle_id}")
            return self._battles[battle_id]

    def _commit_state(self, battle_id: str, new_state: BattleState, applied: bool) -> BattleState:
        if applied:
            self._history[battle_id].append(new_state)
            # Keep last 50 Chronicle snapshots (C.H.A.R.I.O.T.-style cap)
            if len(self._history[battle_id]) > 51:
                self._history[battle_id] = self._history[battle_id][-51:]
            self._battles[battle_id] = new_state
        return self._battles[battle_id]

    def apply_branch_choice(self, battle_id: str, choice: AlignmentChoice, key: str) -> Tuple[BattleState, bool]:
        with self._lock:
            st, applied = battle.apply_branch_choice(self.get_battle(battle_id), choice, key)
            st = self._commit_state(battle_id, st, applied)
            if applied:
                self._emit("branch_choice", battle_id, {"choice": choice.value})
            return st, applied

    def move_unit(self, battle_id: str, unit_id: str, x: int, y: int, key: str) -> Tuple[BattleState, bool]:
        with self._lock:
            st, applied = battle.move_unit(self.get_battle(battle_id), unit_id, x, y, key)
            return self._commit_state(battle_id, st, applied), applied

    def use_ability(
        self,
        battle_id: str,
        unit_id: str,
        ability_id: str,
        x: int,
        y: int,
        key: str,
        roll_seed: int = 50,
    ) -> Tuple[BattleState, bool]:
        with self._lock:
            prev = self.get_battle(battle_id)
            st, applied = battle.use_ability(prev, unit_id, ability_id, x, y, key, roll_seed=roll_seed)
            st = self._commit_state(battle_id, st, applied)
            if applied:
                for u in st.units:
                    prev_u = prev.unit_map()[u.unit_id]
                    if prev_u.status == LifeStatus.ALIVE and u.status == LifeStatus.KO_COUNTDOWN:
                        self._emit("unit_ko_countdown", battle_id, {"unit_id": u.unit_id, "countdown": u.ko_countdown})
                    elif prev_u.status == LifeStatus.KO_COUNTDOWN and u.status == LifeStatus.ALIVE:
                        self._emit("unit_revived", battle_id, {"unit_id": u.unit_id, "hp": u.hp})
                if st.winner is not None:
                    self._emit("battle_won", battle_id, {"winner": st.winner.value})
            return st, applied

    def end_turn(self, battle_id: str, unit_id: str, facing: Facing, key: str) -> Tuple[BattleState, bool]:
        with self._lock:
            st, applied = battle.end_turn(self.get_battle(battle_id), unit_id, facing, key)
            st = self._commit_state(battle_id, st, applied)
            if applied and st.winner is not None:
                self._emit("battle_won", battle_id, {"winner": st.winner.value})
            return st, applied

    def equip_loadout_slot(self, battle_id: str, unit_id: str, slot: str, ability_id: str, key: str) -> Tuple[BattleState, bool]:
        with self._lock:
            st, applied = battle.equip_loadout_slot(self.get_battle(battle_id), unit_id, slot, ability_id, key)
            return self._commit_state(battle_id, st, applied), applied

    def rewind_chronicle(self, battle_id: str, steps: int = 1) -> BattleState:
        """C.H.A.R.I.O.T.-inspired deterministic rollback through immutable BattleState snapshots."""
        with self._lock:
            hist = self._history.get(battle_id)
            if not hist or steps < 1 or steps >= len(hist):
                raise InvalidActionError(f"Cannot rewind {steps} step(s); history depth={len(hist or [])}")
            del hist[-steps:]
            restored = hist[-1]
            self._battles[battle_id] = restored
            self._emit("chronicle_rewind", battle_id, {"steps": steps, "turn_number": restored.turn_number})
            return restored

    def run_ai_turn(self, battle_id: str) -> BattleState:
        """Deterministic tactical AI for enemy LEGION units (seeks high ground & back attacks!)."""
        with self._lock:
            st = self.get_battle(battle_id)
            uid = st.active_unit_id
            if st.winner is not None or uid is None:
                return st
            unit = st.unit_map()[uid]
            enemies = [u for u in st.units if u.faction != unit.faction and u.status == LifeStatus.ALIVE]
            if not enemies:
                return st

            # Move toward best reachable high-ground/flank tile near closest enemy
            reach = tactics.reachable_tiles(st, uid)
            primary = battle.ABILITY_CATALOG[unit.loadout.primary]
            best_pos = (unit.x, unit.y)
            best_score = -10_000
            for (rx, ry) in reach:
                t = st.tile_at(rx, ry)
                nearest_d = min(tactics.manhattan((rx, ry), (e.x, e.y)) for e in enemies)
                in_range_bonus = 40 if primary.min_range <= nearest_d <= primary.max_range else 0
                score = in_range_bonus + (t.height * 6 if t else 0) - abs(nearest_d - primary.max_range) * 5
                if score > best_score:
                    best_score = score
                    best_pos = (rx, ry)
            if best_pos != (unit.x, unit.y):
                st, _ = self.move_unit(battle_id, uid, best_pos[0], best_pos[1], f"ai_mv_{st.turn_number}_{uid}")

            # Try healing an injured ally if Cleric, else attack best valid enemy target
            u_now = st.unit_map()[uid]
            chosen_ab = unit.loadout.primary
            target_xy = None
            if primary.is_heal:
                allies = [a for a in st.units if a.faction == unit.faction and a.status == LifeStatus.ALIVE and a.hp < a.max_hp]
                for a in sorted(allies, key=lambda x: x.hp):
                    p = tactics.compute_action_preview(st, u_now, primary, a.x, a.y)
                    if p.get("valid") and u_now.mp >= primary.mp_cost:
                        target_xy = (a.x, a.y)
                        break
            if target_xy is None:
                best_dmg = -1
                for ab_id in (unit.loadout.primary, unit.loadout.secondary, "strike"):
                    ab = battle.ABILITY_CATALOG.get(ab_id)
                    if ab is None or ab.is_heal or ab.is_revive or u_now.mp < ab.mp_cost:
                        continue
                    for e in enemies:
                        p = tactics.compute_action_preview(st, u_now, ab, e.x, e.y)
                        if p.get("valid") and int(p.get("amount", 0)) > best_dmg:
                            best_dmg = int(p.get("amount", 0))
                            chosen_ab = ab_id
                            target_xy = (e.x, e.y)
            if target_xy is not None:
                st, _ = self.use_ability(battle_id, uid, chosen_ab, target_xy[0], target_xy[1], f"ai_act_{st.turn_number}_{uid}")

            # Face nearest living enemy to guard against BACK attacks!
            u_end = st.unit_map()[uid]
            nearest_e = min(enemies, key=lambda e: tactics.manhattan((u_end.x, u_end.y), (e.x, e.y)))
            dx, dy = nearest_e.x - u_end.x, nearest_e.y - u_end.y
            end_face = (Facing.E if dx >= 0 else Facing.W) if abs(dx) >= abs(dy) else (Facing.S if dy >= 0 else Facing.N)
            st, _ = self.end_turn(battle_id, uid, end_face, f"ai_end_{st.turn_number}_{uid}")
            return st

    def validate_exported_assets(self, report_path: Path = DEFAULT_ASSET_REPORT_PATH) -> Dict[str, Any]:
        raw = json.loads(report_path.read_text(encoding="utf-8"))
        records = [
            assets_contract.AssetMetricRecord(
                asset_id=item["id"],
                kind=item["kind"],
                dim_x=float(item["dimensions_m"][0]),
                dim_y=float(item["dimensions_m"][1]),
                dim_z=float(item["dimensions_m"][2]),
                min_z=float(item["min_z"]),
                max_z=float(item["max_z"]),
                tri_count=int(item["tri_count"]),
                materials=tuple(item["materials"]),
            )
            for item in raw["assets"]
        ]
        res = assets_contract.enforce_asset_records(records)
        self._emit("assets_validated", "pipeline", res)
        return res

    def serialize_battle(self, battle_id: str) -> Dict[str, Any]:
        with self._lock:
            st = self.get_battle(battle_id)
            reach = tactics.reachable_tiles(st, st.active_unit_id) if (st.active_unit_id and not st.moved_this_turn) else {}
            return {
                "battle_id": st.battle_id,
                "map_id": st.map_id,
                "width": st.width,
                "height": st.height,
                "tick": st.tick,
                "turn_number": st.turn_number,
                "active_unit_id": st.active_unit_id,
                "moved_this_turn": st.moved_this_turn,
                "acted_this_turn": st.acted_this_turn,
                "branch_choice": st.branch_choice.value if st.branch_choice else None,
                "winner": st.winner.value if st.winner else None,
                "history_depth": len(self._history.get(battle_id, [])),
                "reachable": [[x, y] for (x, y) in reach.keys()],
                "timeline": list(timeline.predict_turn_order(st, count=8)),
                "tiles": [
                    {
                        "x": t.x, "y": t.y, "tile_id": t.tile_id, "terrain": t.terrain.value,
                        "height": t.height, "move_cost": t.move_cost, "blocks_los": t.blocks_los, "walkable": t.walkable,
                    }
                    for t in st.tiles
                ],
                "units": [
                    {
                        **asdict(u),
                        "faction": u.faction.value,
                        "job": u.job.value,
                        "facing": u.facing.value,
                        "element": u.element.value,
                        "weapon_element": u.weapon_element.value,
                        "status": u.status.value,
                    }
                    for u in st.units
                ],
                "pending_spells": [asdict(sp) for sp in st.pending_spells],
                "abilities": {
                    k: {**asdict(v), "job": v.job.value, "trajectory": v.trajectory.value, "element": v.element.value}
                    for k, v in battle.ABILITY_CATALOG.items()
                },
                "combat_log": list(st.combat_log[-14:]),
            }
