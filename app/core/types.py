"""Pure immutable domain types for Ashen Crown Tactics (ZERO I/O allowed).

Eliminates illegal states via Enums (`LifeStatus`, `Facing`, `Trajectory`, `JobId`)
and frozen dataclass invariant guards.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, FrozenSet, Optional, Tuple


class TacticsError(Exception):
    """Base domain error for Ashen Crown Tactics."""


class InvalidActionError(TacticsError):
    """Raised when an action violates turn ownership, range, MP, or movement rules."""


class LineOfSightBlockedError(TacticsError):
    """Raised when a DIRECT trajectory is obstructed by terrain or intervening units."""


class InvalidTransitionError(TacticsError):
    """Raised on illegal lifecycle transitions (e.g., reviving a LOST unit)."""


class AssetValidationError(TacticsError):
    """Raised when a 3D asset violates Doc 2 geometry, origin, budget, or material specs."""


class Faction(str, Enum):
    WARDENS = "wardens"  # Player faction (Crimson Wardens)
    LEGION = "legion"    # Enemy faction (Slate Legion)


class Facing(str, Enum):
    N = "N"
    E = "E"
    S = "S"
    W = "W"


class FacingRelation(str, Enum):
    FRONT = "FRONT"
    SIDE = "SIDE"
    BACK = "BACK"


class LifeStatus(str, Enum):
    ALIVE = "ALIVE"
    KO_COUNTDOWN = "KO_COUNTDOWN"
    LOST = "LOST"


class Trajectory(str, Enum):
    MELEE = "MELEE"
    PARABOLIC = "PARABOLIC"
    DIRECT = "DIRECT"
    AREA = "AREA"


class Element(str, Enum):
    NEUTRAL = "neutral"
    FIRE = "fire"
    WATER = "water"
    WIND = "wind"
    EARTH = "earth"
    LIGHT = "light"
    SHADOW = "shadow"


class TerrainType(str, Enum):
    FLAT_STONE = "flat_stone"
    CLIFF_STEP = "cliff_step"
    STONE_STAIRS = "stone_stairs"
    SHALLOW_WATER = "shallow_water"
    SLATE_ROOF = "slate_roof"


class JobId(str, Enum):
    VANGUARD = "vanguard"
    RANGER = "ranger"
    ARCANIST = "arcanist"
    CLERIC = "cleric"
    SKIRMISHER = "skirmisher"


class AlignmentChoice(str, Enum):
    LAW = "law"
    NEUTRAL = "neutral"
    CHAOS = "chaos"


@dataclass(frozen=True)
class Ability:
    ability_id: str
    name: str
    job: JobId
    mp_cost: int
    power: int
    min_range: int
    max_range: int
    trajectory: Trajectory
    element: Element = Element.NEUTRAL
    cast_ticks: int = 0
    aoe_radius: int = 0
    is_magic: bool = False
    is_heal: bool = False
    is_revive: bool = False
    jp_cost: int = 100


@dataclass(frozen=True)
class AbilityLoadout:
    """FFT-inspired 5-slot ability build."""

    primary: str
    secondary: str
    reaction: str
    support: str
    movement: str


@dataclass(frozen=True)
class Tile:
    x: int
    y: int
    tile_id: str
    terrain: TerrainType
    height: int
    move_cost: int
    blocks_los: bool
    walkable: bool


@dataclass(frozen=True)
class Unit:
    unit_id: str
    name: str
    faction: Faction
    job: JobId
    x: int
    y: int
    facing: Facing
    hp: int
    max_hp: int
    mp: int
    max_mp: int
    atk: int
    mag: int
    defense: int
    speed: int
    move: int
    jump: int
    equip_weight: int
    resolve: int
    resonance: int
    element: Element
    weapon_element: Element
    status: LifeStatus
    ko_countdown: Optional[int]
    rt: int
    jp: int
    loadout: AbilityLoadout
    asset_id: str

    def __post_init__(self) -> None:
        if self.max_hp <= 0 or self.hp < 0 or self.hp > self.max_hp:
            raise InvalidTransitionError(f"Invalid HP bounds for {self.unit_id}: {self.hp}/{self.max_hp}")
        if not (0 <= self.resolve <= 100) or not (0 <= self.resonance <= 100):
            raise InvalidTransitionError(f"Resolve/Resonance out of [0,100] for {self.unit_id}")
        if self.status == LifeStatus.ALIVE and (self.hp <= 0 or self.ko_countdown is not None):
            raise InvalidTransitionError(f"Illegal ALIVE state for {self.unit_id}")
        if self.status == LifeStatus.KO_COUNTDOWN and (
            self.hp != 0 or self.ko_countdown is None or not (1 <= self.ko_countdown <= 3)
        ):
            raise InvalidTransitionError(f"Illegal KO_COUNTDOWN state for {self.unit_id}")
        if self.status == LifeStatus.LOST and (self.hp != 0 or self.ko_countdown != 0):
            raise InvalidTransitionError(f"Illegal LOST state for {self.unit_id}")

    @property
    def is_panicked(self) -> bool:
        return self.resolve < 15


@dataclass(frozen=True)
class PendingSpell:
    spell_id: str
    caster_id: str
    ability_id: str
    target_x: int
    target_y: int
    remaining_ticks: int


@dataclass(frozen=True)
class BattleState:
    battle_id: str
    map_id: str
    width: int
    height: int
    tiles: Tuple[Tile, ...]
    units: Tuple[Unit, ...]
    pending_spells: Tuple[PendingSpell, ...] = ()
    tick: int = 0
    turn_number: int = 1
    active_unit_id: Optional[str] = None
    moved_this_turn: bool = False
    acted_this_turn: bool = False
    branch_choice: Optional[AlignmentChoice] = None
    winner: Optional[Faction] = None
    processed_keys: FrozenSet[str] = field(default_factory=frozenset)
    combat_log: Tuple[str, ...] = ()

    def tile_at(self, x: int, y: int) -> Optional[Tile]:
        if 0 <= x < self.width and 0 <= y < self.height:
            return self.tiles[y * self.width + x]
        return None

    def unit_map(self) -> Dict[str, Unit]:
        return {u.unit_id: u for u in self.units}

    def unit_at(self, x: int, y: int, include_ko: bool = False) -> Optional[Unit]:
        for u in self.units:
            if u.x == x and u.y == y:
                if u.status == LifeStatus.ALIVE or (include_ko and u.status == LifeStatus.KO_COUNTDOWN):
                    return u
        return None
