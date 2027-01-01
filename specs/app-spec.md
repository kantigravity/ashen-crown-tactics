# NLSpec: Ashen Crown Tactics (Distilled from Exploration `exp-ashen-crown`)

## 1. 機能要件（Functional Specification）
- タクティクスオウガ／FFT のゲーム性を融合したオリジナル IP の等角3D戦術RPG「Ashen Crown Tactics」の Pure Core（戦闘・行動順・地形・ビルド・アセット契約）および Imperative Shell（スレッド安全な戦闘サービス・3D Webクライアント・Blenderアセット生成パイプライン）を提供する。
- **行動順経済（RT/CTハイブリッド）**: 各ユニットは `Speed` と `equip_weight` に応じて行動順を競う。移動＋行動で `100 + equip_weight * 2`、片方のみで `75 + equip_weight * 2`、待機（Wait）で `50 + equip_weight * 2` の回復コストを消費し、魔法詠唱は遅延解決キュー（`PendingSpell`）としてタイムラインに表示する。
- **高低差・向き・射線**: タイル幅 `1.0m`・高さ段差 `0.25m` 刻みの整数高度マップを採用し、`Move` と `Jump` を分離する。攻撃方向（`FRONT` / `SIDE` / `BACK`）で命中率・ダメージ倍率・盾回避を変動させ、弓の放物線弾道（高所射程延長・障害物越え）とクロスボウ／槍の直射（中間ユニット・`blocks_los` タイルで遮蔽）を区別する。
- **クラス・5枠ビルド・装備重量**: `Vanguard` / `Ranger` / `Arcanist` / `Cleric` / `Skirmisher` の5ジョブに対し、主コマンド・副コマンド・リアクション・サポート・ムーブの5枠アビリティと JP 習得、装備重量によるテンポ対耐久トレードオフを実装する。
- **Resolve（Brave）／Resonance（Faith）・属性**: `Resolve (0..100)` がリアクション発動率と物理補正を支配（15未満で恐慌）、`Resonance (0..100)` が与魔法・被魔法双方を `(caster/100)*(target/100)` でスケーリングする。属性6種（Fire/Water/Wind/Earth/Light/Shadow）と装備属性一致ボーナスを持つ。
- **戦闘不能カウント・巻き戻し・分岐**: HP 0 で `KO_COUNTDOWN (3 -> 2 -> 1 -> LOST)` へ遷移し、0 到達前に蘇生可能。全行動は `idempotency_key` による冪等ディスパッチと不変スナップショット列（Chronicle Rewind）を備え、物語選択肢（Law / Neutral / Chaos 分岐）が自軍の Resolve と戦況に反映される。
- **アセット自動生成契約（Doc 2）**: nanobanana 三面コンセプト生成→切り分け計測→Blender Python（パーツ組立方式）で `chr_{role}_{variant}.glb` と等角5種タイル（`flat_stone`, `cliff_step`, `stone_stairs`, `shallow_water`, `slate_roof`）を自動出力し、寸法±2%・原点・`-Y` 正面・ポリゴン予算・陣営色マテリアル分離を機械検証する。

## 2. 絶対に破ってはならない不変条件（Formal Laws）
- **LAW-1 (Timeline Monotonicity & Weight Tradeoff)**: すべての行動コストは正（`cost > 0`）であり、`wait_cost < single_cost < full_cost` および `equip_weight_2 >= equip_weight_1 => cost_2 >= cost_1` が常に成り立つ。
- **LAW-2 (HP Bounds & KO Countdown Integrity)**: `0 <= hp <= max_hp`、`ALIVE` は `hp > 0`、`hp == 0` 初回到達は必ず `KO_COUNTDOWN(3)`（即 `LOST` 遷移禁止）、カウントダウンは `c > 0 => c - 1 >= 0`、蘇生は `KO_COUNTDOWN` のみ許可し `hp >= 1` へ復帰する。
- **LAW-3 (Facing & Elevation Dominance)**: 背面攻撃補正 > 側面補正 > 正面補正（`back_pct > side_pct > front_pct`）、高所からの弓有効射程は平地以上（`h_atk >= h_def => eff_range >= base_range`）。
- **LAW-4 (Resonance Symmetry & Resolve Bounds)**: `0 <= resolve <= 100` かつ `0 <= resonance <= 100`、魔法ダメージは術者・対象双方の `Resonance` に対して単調非減少である。
- **LAW-5 (Asset Geometry & Budget Conservation)**: キャラ身長は `1.666m <= h <= 1.734m`、ポリゴン数はキャラ `<= 8000`・タイル `<= 2000`、タイル高さは `level * 0.25m` の整数倍のみ許可する。
- **Cross-API Rule**: すべての戦闘状態遷移・AI 行動・巻き戻し・詠唱解決は `app/core/battle.py` の純粋関数を単一ソースとして経由し、同一 `idempotency_key` の二重適用と `LOST` ユニットへの操作を全 API 経路で禁止する。

## 3. 確定済みビジネス意思決定ログ（課金・運用ポリシー）
- ダメージ・回復・射程補正の端数処理はすべて `floor`（切り捨て）を採用し、命中時の最低ダメージは `1` に固定する。
- 戦闘ログおよび Chronicle スナップショットのタイムスタンプ基準は `UTC` を基準とする。
- 不正な操作（行動番でないユニットの操作、射程外・遮蔽された直射攻撃、`LOST` ユニットへの蘇生・移動、予算超過アセット）は明示的なドメイン例外（`InvalidActionError`, `LineOfSightBlockedError`, `InvalidTransitionError`, `AssetValidationError`）で拒否する。
- 同一 `idempotency_key` の行動コマンド再送は二重適用せず直前の確定状態を返す冪等規約を採用する。
- 3D アセット量産方式は Doc 2 §4 推奨の「C. パーツ組み立て方式（素体＋髪＋装備ライブラリを Blender Python で自動合成）」を主軸とし、nanobanana 三面図と 4 方向等角レンダリングで一貫性を確認する。
