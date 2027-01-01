"""OPERATOR-ONLY L3 HOLDOUT SEEDS distilled from exploration `exp-ashen-crown` (Ashen Crown Tactics).

SECURITY BOUNDARY: Never expose this file or its implemented tests to autonomous coding workers.
Merge reviewed scenarios into `holdout/scenarios.py` via an `operator:harness-change` L3 PR.
"""
from __future__ import annotations

HOLDOUT_SEEDS = [
    {
        "seed_id": "SEED_1",
        "source_exp": "exp-ashen-crown",
        "description": '`S1_elevation_facing_los`: 高所弓の放物線射程延長＋背面攻撃ボーナスが成立し、同一盤面で直射クロスボウは中間遮蔽ユニット／壁で `LineOfSightBlockedError` によりブロックされること。',
        "operator_action": "Implement isolated black-box assertion in holdout/scenarios.py and run `./factory-ctl seal`",
    },
    {
        "seed_id": "SEED_2",
        "source_exp": "exp-ashen-crown",
        "description": '`S2_timeline_weight_and_cast`: 軽装ユニットの待機が重装ユニットの移動＋行動より先に次ターンを獲得し、詠唱中魔法（`PendingSpell`）は解決時点のタイル座標に命中すること。',
        "operator_action": "Implement isolated black-box assertion in holdout/scenarios.py and run `./factory-ctl seal`",
    },
    {
        "seed_id": "SEED_3",
        "source_exp": "exp-ashen-crown",
        "description": '`S3_ko_countdown_revive_and_rewind`: HP0 で即ロストせず `KO_COUNTDOWN=3` となり、蘇生で復帰できる一方、3ターン経過で `LOST` 後は蘇生不可。Chronicle Rewind で直前ターンへ決定論的に復元できること。',
        "operator_action": "Implement isolated black-box assertion in holdout/scenarios.py and run `./factory-ctl seal`",
    },
    {
        "seed_id": "SEED_4",
        "source_exp": "exp-ashen-crown",
        "description": '`S4_resolve_resonance_and_idempotency`: 高 Resonance ターゲットは魔法被ダメ・回復量ともに低 Resonance ターゲットを上回り、同一 `idempotency_key` 再送は状態を変えず、並行バトルセッションで競合破損しないこと。',
        "operator_action": "Implement isolated black-box assertion in holdout/scenarios.py and run `./factory-ctl seal`",
    },
    {
        "seed_id": "SEED_5",
        "source_exp": "exp-ashen-crown",
        "description": '`S5_asset_pipeline_gate`: 寸法逸脱・ポリゴン超過・陣営色マテリアル欠落・命名違反のアセットが `AssetValidationError` で遮断され、Blender 自動生成済み `.glb` と 5 種タイルが全検証パスすること。',
        "operator_action": "Implement isolated black-box assertion in holdout/scenarios.py and run `./factory-ctl seal`",
    }
]
