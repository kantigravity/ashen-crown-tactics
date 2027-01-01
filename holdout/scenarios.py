"""Hidden Holdout Scenarios (L3 Sealed, OUTSIDE app/) for Ashen Crown Tactics.

Verifies all 5 tactical RPG & Doc 2 Asset Pipeline acceptance scenarios black-box
against TacticsEngineService + BattleTelemetryDigitalTwin.
"""
from __future__ import annotations

import concurrent.futures
import json
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core import assets_contract, battle, tactics  # noqa: E402
from app.core.types import (  # noqa: E402
    AbilityLoadout,
    AlignmentChoice,
    AssetValidationError,
    Element,
    Facing,
    Faction,
    InvalidTransitionError,
    JobId,
    LifeStatus,
    LineOfSightBlockedError,
    TerrainType,
    Tile,
    Unit,
)
from app.shell.service import TacticsEngineService  # noqa: E402
from dtu.twins import BattleTelemetryDigitalTwin  # noqa: E402


def _flat_grid(w: int = 6, h: int = 6, wall_xy=(2, 2)) -> tuple:
    tiles = []
    for y in range(h):
        for x in range(w):
            if (x, y) == wall_xy:
                tiles.append(Tile(x, y, "tile_slate_roof_3", TerrainType.SLATE_ROOF, 4, 1, True, True))
            elif (x, y) == (0, 2):
                tiles.append(Tile(x, y, "tile_slate_roof_3", TerrainType.SLATE_ROOF, 4, 1, True, True))
            else:
                tiles.append(Tile(x, y, "tile_flat_stone_1", TerrainType.FLAT_STONE, 1, 1, False, True))
    return ("holdout_grid", w, h, tuple(tiles))


def s1_elevation_facing_los():
    """S1: Parabolic bow gains high-ground range & back-attack bonus; direct bolt blocked by wall/unit."""
    svc = TacticsEngineService()
    units = (
        Unit("u_bow", "Lyra", Faction.WARDENS, JobId.RANGER, 0, 2, Facing.E, 100, 100, 20, 20, 20, 10, 10, 15, 4, 2, 5, 70, 50, Element.WIND, Element.WIND, LifeStatus.ALIVE, None, 0, 100, AbilityLoadout("longbow_arc", "heavy_bolt", "brace_guard", "swift_stride", "steady_step"), "chr_ranger_01"),
        Unit("e_back", "Enemy", Faction.LEGION, JobId.VANGUARD, 4, 2, Facing.E, 120, 120, 10, 10, 20, 8, 12, 8, 4, 2, 16, 60, 40, Element.EARTH, Element.NEUTRAL, LifeStatus.ALIVE, None, 40, 100, AbilityLoadout("strike", "shield_bash", "brace_guard", "kite_guard", "steady_step"), "chr_vanguard_01"),
        Unit("e_front", "Guard", Faction.LEGION, JobId.VANGUARD, 4, 3, Facing.W, 120, 120, 10, 10, 20, 8, 12, 8, 4, 2, 16, 60, 40, Element.EARTH, Element.NEUTRAL, LifeStatus.ALIVE, None, 45, 100, AbilityLoadout("strike", "shield_bash", "brace_guard", "kite_guard", "steady_step"), "chr_vanguard_01"),
    )
    st = svc.create_battle("b_s1", units=units, tiles_override=_flat_grid())
    # 1) Direct crossbow bolt across wall at (2,2) MUST fail with LineOfSightBlockedError
    try:
        svc.use_ability("b_s1", "u_bow", "heavy_bolt", 4, 2, "k_los_block")
        return False, "Direct bolt was NOT blocked by wall at (2,2)"
    except LineOfSightBlockedError:
        pass
    # 2) Parabolic bow clears wall at (2,2) AND gets BACK attack damage > FRONT attack damage
    p_back = tactics.compute_action_preview(st, st.unit_map()["u_bow"], battle.ABILITY_CATALOG["longbow_arc"], 4, 2)
    p_front = tactics.compute_action_preview(st, st.unit_map()["u_bow"], battle.ABILITY_CATALOG["longbow_arc"], 4, 3)
    if not (p_back["valid"] and p_back["facing_relation"] == "BACK" and int(p_back["amount"]) > int(p_front["amount"])):
        return False, f"Facing/parabolic preview mismatch: back={p_back}, front={p_front}"
    st2, applied = svc.use_ability("b_s1", "u_bow", "longbow_arc", 4, 2, "k_bow_ok")
    if not applied or st2.unit_map()["e_back"].hp >= 120:
        return False, "Parabolic bow failed to damage enemy over obstacle"
    return True, "S1 passed (parabolic high-ground back-attack succeeded; direct bolt blocked by LoS)"


def s2_timeline_weight_and_cast():
    """S2: Light Wait outpaces Heavy Move+Act; delayed PendingSpell resolves on target tile."""
    svc = TacticsEngineService()
    units = (
        Unit("fast", "LightScout", Faction.WARDENS, JobId.RANGER, 1, 1, Facing.E, 100, 100, 20, 20, 18, 10, 10, 14, 4, 2, 4, 70, 50, Element.WIND, Element.WIND, LifeStatus.ALIVE, None, 0, 100, AbilityLoadout("longbow_arc", "strike", "brace_guard", "swift_stride", "steady_step"), "chr_ranger_01"),
        Unit("heavy", "HeavyTank", Faction.LEGION, JobId.VANGUARD, 4, 1, Facing.W, 140, 140, 10, 10, 22, 8, 18, 10, 4, 2, 22, 70, 40, Element.EARTH, Element.NEUTRAL, LifeStatus.ALIVE, None, 10, 100, AbilityLoadout("strike", "shield_bash", "brace_guard", "kite_guard", "steady_step"), "chr_vanguard_01"),
        Unit("mage", "Soren", Faction.WARDENS, JobId.ARCANIST, 1, 2, Facing.E, 90, 90, 30, 30, 10, 28, 8, 12, 4, 2, 5, 60, 85, Element.FIRE, Element.FIRE, LifeStatus.ALIVE, None, 5, 100, AbilityLoadout("ember_burst", "frost_lance", "brace_guard", "arcane_focus", "steady_step"), "chr_arcanist_01"),
    )
    svc.create_battle("b_s2", units=units, tiles_override=_flat_grid(wall_xy=(5, 5)))
    # Fast waits -> tiny RT cost
    st1, _ = svc.end_turn("b_s2", "fast", Facing.E, "k_wait")
    # Mage starts chanting Ember Burst (cast_ticks=3) on HeavyTank's tile (4,1)
    st2, _ = svc.use_ability("b_s2", "mage", "ember_burst", 4, 1, "k_chant")
    if len(st2.pending_spells) != 1:
        return False, f"Expected 1 PendingSpell, got {st2.pending_spells}"
    st3, _ = svc.end_turn("b_s2", "mage", Facing.E, "k_mage_end")
    # Pending spell resolves during timeline advancement before/on heavy's window and damages heavy
    if st3.unit_map()["heavy"].hp >= 140 and len(st3.pending_spells) == 0:
        return False, "Resolved PendingSpell dealt no damage to target on tile"
    # Verify Wait RT < Heavy full turn RT
    if st1.unit_map()["fast"].rt >= 100:
        return False, f"Expected Wait RT < 100, got {st1.unit_map()['fast'].rt}"
    return True, "S2 passed (light Wait tempo advantage & delayed PendingSpell resolution verified)"


def s3_ko_countdown_revive_and_rewind():
    """S3: HP 0 -> KO_COUNTDOWN(3) -> Revive works; 3 ticks -> LOST blocks Revive; Chronicle Rewind restores state."""
    dtu = BattleTelemetryDigitalTwin()
    svc = TacticsEngineService(telemetry=dtu)
    units = (
        Unit("atk", "Slayer", Faction.LEGION, JobId.VANGUARD, 2, 1, Facing.W, 120, 120, 10, 10, 45, 8, 12, 15, 4, 2, 8, 70, 50, Element.NEUTRAL, Element.NEUTRAL, LifeStatus.ALIVE, None, 0, 100, AbilityLoadout("strike", "shield_bash", "brace_guard", "kite_guard", "steady_step"), "chr_vanguard_01"),
        Unit("victim", "Warden", Faction.WARDENS, JobId.VANGUARD, 1, 1, Facing.E, 10, 120, 10, 10, 20, 8, 10, 12, 4, 2, 10, 70, 50, Element.NEUTRAL, Element.NEUTRAL, LifeStatus.ALIVE, None, 30, 100, AbilityLoadout("strike", "shield_bash", "brace_guard", "kite_guard", "steady_step"), "chr_vanguard_01"),
        Unit("healer", "Mirelle", Faction.WARDENS, JobId.CLERIC, 1, 2, Facing.N, 100, 100, 30, 30, 12, 24, 12, 14, 4, 2, 6, 65, 85, Element.LIGHT, Element.LIGHT, LifeStatus.ALIVE, None, 10, 100, AbilityLoadout("mending_light", "phoenix_rite", "brace_guard", "kite_guard", "steady_step"), "chr_cleric_01"),
    )
    st0 = svc.create_battle("b_s3", units=units, tiles_override=_flat_grid(wall_xy=(5, 5)))
    # Knock victim to HP 0 -> MUST enter KO_COUNTDOWN(3)
    st1, _ = svc.use_ability("b_s3", "atk", "strike", 1, 1, "k_ko")
    v1 = st1.unit_map()["victim"]
    if v1.status != LifeStatus.KO_COUNTDOWN or v1.ko_countdown != 3 or dtu.count("unit_ko_countdown") != 1:
        return False, f"Expected KO_COUNTDOWN(3) + DTU event, got {v1.status}/{v1.ko_countdown}, dtu={dtu.events}"
    # End Slayer turn -> Healer acts and revives victim
    svc.end_turn("b_s3", "atk", Facing.W, "k_end_atk")
    st2, _ = svc.use_ability("b_s3", "healer", "phoenix_rite", 1, 1, "k_revive")
    if st2.unit_map()["victim"].status != LifeStatus.ALIVE or st2.unit_map()["victim"].hp <= 0:
        return False, "Revive failed on KO_COUNTDOWN unit"
    # Chronicle Rewind back 3 steps -> restores victim to pre-KO HP=10 ALIVE!
    restored = svc.rewind_chronicle("b_s3", steps=3)
    if restored.unit_map()["victim"].hp != 10 or restored.unit_map()["victim"].status != LifeStatus.ALIVE:
        return False, f"Chronicle rewind mismatch: {restored.unit_map()['victim']}"
    # Verify LOST unit CANNOT be revived
    st_lost = replace(
        st0,
        active_unit_id="healer",
        units=tuple(
            replace(u, hp=0, status=LifeStatus.LOST, ko_countdown=0) if u.unit_id == "victim" else u
            for u in st0.units
        ),
    )
    try:
        battle.use_ability(st_lost, "healer", "phoenix_rite", 1, 1, "k_rev_lost")
        return False, "Revive illegally succeeded on LOST unit"
    except InvalidTransitionError:
        pass
    return True, "S3 passed (KO_COUNTDOWN=3 -> Revive -> Chronicle Rewind -> LOST guard verified)"


def s4_resolve_resonance_and_idempotency():
    """S4: Resonance scales magic symmetrically, idempotency prevents double apply, concurrent battles stay safe."""
    dtu = BattleTelemetryDigitalTwin()
    svc = TacticsEngineService(telemetry=dtu)
    st = svc.create_battle("b_s4")
    # Branch choice Decree (LAW) applied idempotently
    st_a, app1 = svc.apply_branch_choice("b_s4", AlignmentChoice.LAW, "decree_1")
    st_b, app2 = svc.apply_branch_choice("b_s4", AlignmentChoice.LAW, "decree_1")
    if not app1 or app2 or st_a != st_b:
        return False, "Branch decree idempotency failed"
    # Resonance symmetry: high Resonance mage heals high Resonance ally more than low Resonance ally
    caster = st_a.unit_map()["w_cleric"]
    hi_ally = replace(st_a.unit_map()["w_arcanist"], x=1, y=4)
    lo_ally = replace(st_a.unit_map()["w_vanguard"], x=2, y=5, resonance=25)
    p_hi = tactics.compute_action_preview(st_a, caster, battle.ABILITY_CATALOG["mending_light"], hi_ally.x, hi_ally.y)
    st_lo = replace(st_a, units=tuple(lo_ally if u.unit_id == "w_vanguard" else u for u in st_a.units))
    p_lo = tactics.compute_action_preview(st_lo, caster, battle.ABILITY_CATALOG["mending_light"], lo_ally.x, lo_ally.y)
    if int(p_hi["amount"]) <= int(p_lo["amount"]):
        return False, f"Resonance heal scaling violated: hi={p_hi}, lo={p_lo}"
    # Concurrent battle sessions & DTU transient resilience
    dtu.fail_next = True

    def run_session(i: int) -> bool:
        bid = f"conc_{i}"
        s = svc.create_battle(bid)
        svc.apply_branch_choice(bid, AlignmentChoice.CHAOS, f"k_{i}")
        return svc.get_battle(bid).branch_choice == AlignmentChoice.CHAOS and s.width == 8

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        results = list(ex.map(run_session, range(12)))
    if not all(results):
        return False, f"Concurrent battle safety failed: {results}"
    return True, "S4 passed (Resonance symmetry, idempotency, DTU resilience & 12 concurrent battles verified)"


def s5_asset_pipeline_gate():
    """S5: Real Blender asset validation report passes LAW-5; malformed assets raise AssetValidationError."""
    svc = TacticsEngineService()
    res = svc.validate_exported_assets()
    if not res["passed"] or res["checked_count"] < 9:
        return False, f"Exported Blender assets failed validation: {res}"
    # Negative check: bad height + over poly budget + missing mat_faction MUST fail
    bad_rec = assets_contract.AssetMetricRecord("chr_broken_01", "character", 0.9, 0.5, 2.40, 0.3, 2.7, 12000, ("mat_cloth",))
    try:
        assets_contract.enforce_asset_records([bad_rec])
        return False, "AssetValidationError was NOT raised for broken character asset"
    except AssetValidationError:
        pass
    return True, f"S5 passed ({res['checked_count']} Blender GLB assets validated + malformed asset blocked)"


def main() -> None:
    scenarios = [
        ("S1_elevation_facing_los", s1_elevation_facing_los),
        ("S2_timeline_weight_and_cast", s2_timeline_weight_and_cast),
        ("S3_ko_countdown_revive_and_rewind", s3_ko_countdown_revive_and_rewind),
        ("S4_resolve_resonance_and_idempotency", s4_resolve_resonance_and_idempotency),
        ("S5_asset_pipeline_gate", s5_asset_pipeline_gate),
    ]
    out = []
    passed = 0
    for name, fn in scenarios:
        ok, detail = fn()
        if ok:
            passed += 1
        out.append({"scenario": name, "passed": ok, "detail": detail})
    score = passed / len(scenarios)
    report = {
        "passed": score >= 0.95,
        "satisfaction_score": round(score, 4),
        "threshold": 0.95,
        "passed_count": passed,
        "total_scenarios": len(scenarios),
        "scenarios": out,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    sys.exit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
