"""Pure validation contract for Doc 2 3D Asset Pipeline (ZERO I/O allowed).

Enforces LAW-5:
  - Character height within 1.70m ± 2% [1.666, 1.734]
  - Character origin at foot sole center (|min_z| <= 0.025m)
  - Tile footprint 1.00m ± 2% and top face center origin (|max_z| <= 0.025m)
  - Polycount <= 8000 (character) / <= 2000 (tile)
  - Faction material separation (`mat_faction`)
  - Naming convention (`chr_{role}_{variant}`, `tile_{terrain}_{height}`)
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Sequence, Tuple

from app.core.types import AssetValidationError

CHAR_NAME_RE = re.compile(r"^chr_[a-z0-9]+_[a-z0-9]+$")
TILE_NAME_RE = re.compile(r"^tile_[a-z0-9_]+_[0-9]+$")

CHAR_HEIGHT_M = 1.70
HEIGHT_TOL_PCT = 0.02
CHAR_POLY_BUDGET = 8000
TILE_POLY_BUDGET = 2000
HEIGHT_STEP_M = 0.25


@dataclass(frozen=True)
class AssetMetricRecord:
    asset_id: str
    kind: str  # "character" | "tile"
    dim_x: float
    dim_y: float
    dim_z: float
    min_z: float
    max_z: float
    tri_count: int
    materials: Tuple[str, ...]


def validate_asset_record(rec: AssetMetricRecord) -> Tuple[bool, Tuple[str, ...]]:
    """Pure validator returning (passed, violations) for a single exported 3D asset."""
    errors: List[str] = []
    if not rec.materials:
        errors.append("MISSING_MATERIALS")

    if rec.kind == "character":
        if not CHAR_NAME_RE.match(rec.asset_id):
            errors.append(f"NAMING_VIOLATION:{rec.asset_id}")
        lo = CHAR_HEIGHT_M * (1.0 - HEIGHT_TOL_PCT)
        hi = CHAR_HEIGHT_M * (1.0 + HEIGHT_TOL_PCT)
        if not (lo <= rec.dim_z <= hi):
            errors.append(f"HEIGHT_OUT_OF_TOLERANCE:{rec.dim_z:.4f}")
        if abs(rec.min_z) > 0.025:
            errors.append(f"ORIGIN_Z_DRIFT:{rec.min_z:.4f}")
        if rec.tri_count > CHAR_POLY_BUDGET:
            errors.append(f"POLY_BUDGET_EXCEEDED:{rec.tri_count}>{CHAR_POLY_BUDGET}")
        if not any(m.startswith("mat_faction") for m in rec.materials):
            errors.append("MISSING_FACTION_MATERIAL")
    elif rec.kind == "tile":
        if not TILE_NAME_RE.match(rec.asset_id):
            errors.append(f"NAMING_VIOLATION:{rec.asset_id}")
        if not (0.98 <= rec.dim_x <= 1.02 and 0.98 <= rec.dim_y <= 1.02):
            errors.append(f"TILE_FOOTPRINT_OUT_OF_TOLERANCE:{rec.dim_x:.3f}x{rec.dim_y:.3f}")
        if abs(rec.max_z) > 0.025:
            errors.append(f"TILE_ORIGIN_TOP_DRIFT:{rec.max_z:.4f}")
        if rec.tri_count > TILE_POLY_BUDGET:
            errors.append(f"POLY_BUDGET_EXCEEDED:{rec.tri_count}>{TILE_POLY_BUDGET}")
        # Height must be an integer multiple of 0.25m within tolerance
        steps = round(rec.dim_z / HEIGHT_STEP_M)
        if steps < 1 or abs(rec.dim_z - steps * HEIGHT_STEP_M) > 0.025:
            errors.append(f"TILE_HEIGHT_STEP_MISMATCH:{rec.dim_z:.4f}")
    else:
        errors.append(f"UNKNOWN_ASSET_KIND:{rec.kind}")

    return len(errors) == 0, tuple(errors)


def enforce_asset_records(records: Sequence[AssetMetricRecord]) -> Dict[str, object]:
    """Validate all assets and raise AssetValidationError if any fail."""
    failed: Dict[str, Tuple[str, ...]] = {}
    for rec in records:
        ok, errs = validate_asset_record(rec)
        if not ok:
            failed[rec.asset_id] = errs
    if failed:
        raise AssetValidationError(f"Asset validation failed for {list(failed.keys())}: {failed}")
    return {"passed": True, "checked_count": len(records)}
