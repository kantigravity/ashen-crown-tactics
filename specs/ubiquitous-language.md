# Ubiquitous Language & Minimal Ontology — Ashen Crown Tactics

| Term | Identifier | Definition | Owner | Source | Status | Valid Period |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **RecoveryTick** | `rt` | ユニットの次行動までの待機ティック。行動種別と `equip_weight` で増加する。 | `@kantigravity` | `Graduated exp-ashen-crown` | `active` | `2027-01-01..open` |
| **ChargeTick** | `ct` | ユニットの行動準備ゲージ。Speed に応じて蓄積し 100 到達で行動権を獲得。 | `@kantigravity` | `Graduated exp-ashen-crown` | `active` | `2027-01-01..open` |
| **ElevationStep** | `height` | `0.25m` 刻みの整数高度レベル。高所からの弓射程延長および段差移動判定に使用。 | `@kantigravity` | `Graduated exp-ashen-crown` | `active` | `2027-01-01..open` |
| **Facing** | `Facing` | ユニットの向き（`N`, `E`, `S`, `W`）。相対位置から `FRONT` / `SIDE` / `BACK` を判定。 | `@kantigravity` | `Graduated exp-ashen-crown` | `active` | `2027-01-01..open` |
| **Trajectory** | `Trajectory` | 攻撃弾道種別（`MELEE`, `PARABOLIC`, `DIRECT`, `AREA`）。 | `@kantigravity` | `Graduated exp-ashen-crown` | `active` | `2027-01-01..open` |
| **Resolve** | `resolve` | 0..100 の勇気指標。リアクション発動率および物理補正を支配し 15 未満で恐慌化。 | `@kantigravity` | `Graduated exp-ashen-crown` | `active` | `2027-01-01..open` |
| **Resonance** | `resonance` | 0..100 の魔力感応指標。与魔法・被魔法双方に積算される。 | `@kantigravity` | `Graduated exp-ashen-crown` | `active` | `2027-01-01..open` |
| **LifeStatus** | `LifeStatus` | `ALIVE` / `KO_COUNTDOWN` / `LOST` の 3 状態 Enum（bool フラグ乱立禁止）。 | `@kantigravity` | `Graduated exp-ashen-crown` | `active` | `2027-01-01..open` |
| **ChronicleSnapshot** | `BattleState` | 戦闘内巻き戻し用の不変状態スナップショット。 | `@kantigravity` | `Graduated exp-ashen-crown` | `active` | `2027-01-01..open` |
| **AssetSpec** | `AssetSpec` | 身長 1.70m±2%・タイル 1.00m・段差 0.25m・正面 -Y・ポリゴン上限のアセット契約。 | `@kantigravity` | `Doc 2 Recipe` | `active` | `2027-01-01..open` |
| **Brave** | `Resolve` | 既存作品固有名詞の流用禁止。必ず `Resolve` を使用すること。 | `@kantigravity` | `IP Policy` | `deprecated` | `2027-01-01..2027-01-01` |
| **Faith** | `Resonance` | 既存作品固有名詞の流用禁止。必ず `Resonance` を使用すること。 | `@kantigravity` | `IP Policy` | `deprecated` | `2027-01-01..2027-01-01` |
