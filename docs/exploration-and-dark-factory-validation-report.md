# 探索レーン & ダークファクトリー構成 実用性検証レポート
## （対象：オリジナル戦術RPG「Ashen Crown Tactics」＋ nanobanana/Blender アセット自動生成）

本レポートは、[`kantigravity/quotapulse-dark-factory-poc`](https://github.com/kantigravity/quotapulse-dark-factory-poc) の `factory-ctl`（Layer 0 探索レーン＋Graduation Gate＋6層ダークファクトリー）を、元の課金 SaaS ドメインから大きく離れた **「タクティクスオウガ／FFT系オリジナル戦術RPG＋nanobanana/Blender 3Dアセット自動生成ワークフロー」** に適用し、エージェント自律で 0→1 探索から実装・アセット生成・1→10 機能探索・実画面検証まで一気通貫で完走した実証結果をまとめたものである。

---

## 1. エグゼクティブ・サマリー（総合判定）

| 評価軸 | 判定 | 実証結果の要点 |
| :--- | :---: | :--- |
| **Layer 0 探索レーン（0→1 / 1→10）** | **実用性：高（◎）** | `Harness Tax = 0.0x` での高速スパイク（208〜389ms）、`kill → prune` 衛生管理、`MAIN_POLLUTION_GUARD`（`operator` でも遮断）が一切の破綻なく機能。 |
| **5層ダークファクトリー＋専門レビュー** | **実用性：高（◎）** | **1.0〜1.1秒** のフィードバックループで、実装中の **実バグ4件**（IP禁止用語混入、400行超過、負数文字列ソートによる行動順タイブレークバグ、fail-open例外握り潰し）を自動検出・阻止。Product Harness Tax は **`0.30x`**（538 / 1,779 LOC）と極めて軽量。 |
| **物理隔離サンドボックス（`sandbox-run`）** | **実用性：高（◎）** | `holdout/` と `explore/` の双方向物理不在を実証しつつ、`3.3秒` で `app/core/weather.py` の自律生成→外部 Blueprint 検証→ホスト適用→Telemetry 記録まで完走。 |
| **Doc 2 アセット自動化との統合** | **実用性：中〜高（◯）** | nanobanana 参照画像三面図（身長誤差 `0.3%`・足裏ズレ `2px`）＋Blender 4.0 ヘッドレス自動化で 9/9 GLB を生成。自動検証ゲートが `export_yup=False` 軸回転バグを即検知し、Pure Core 契約（`LAW-5`）＋Holdout（`S5`）へシームレスに橋渡しできた。ただし美的品質・武器接続ズレ等は人間／視覚ゲートが必須。 |
| **非SaaS横展開（`graduate --deep-distill` / `operator-promote`）** | **要改修（△）** | **重大な横展開ギャップ（F-G1, F-G2）を実地発見**。オフライン Layer 2 合成器が `QuotaPulseService` にハードコードされており、非SaaSリポの 1→10 では `--deep-distill` が `HOLDOUT_AST_ERROR` で停止、結果として `operator-promote` まで連鎖的に詰まる。また 0→1 では「別ドメインの正しい Z3 証明を PASS 扱いする（Domain-Mismatched Formal Methods Theater）」現象も確認。 |

---

## 2. 構成アーキテクチャと実行フロー

```mermaid
flowchart LR
    subgraph L0["Layer 0: Exploration Studio (0.0x Harness Tax)"]
        E0["0->1: exp-ashen-crown\ncombat/asset spike (389ms)"]
        E1["1->10: exp-gacha-loot\nkill -> prune archive"]
        E2["1->10: exp-tactical-weather\nweather spike (208ms)"]
    end

    subgraph G["Graduation Gate & Scaffold"]
        G1["graduate (L1: 100/100 PASS)"]
        G2["new-project --from-explore\n11s clean-room boot"]
    end

    subgraph A["Doc 2 Asset Pipeline (Original IP)"]
        A1["nanobanana 3-view\n0.3% height var / 2px drift"]
        A2["Blender 4.0 Python\n4 chars + 5 iso tiles (.glb)"]
        A3["verify_assets.py\n9/9 GLB PASS + 4-dir renders"]
        A1 --> A2 --> A3
    end

    subgraph DF["Dark Factory (Level 4.5 Governed)"]
        D1["L3 Sealed: Z3 LAW-1..5\n+ Holdout S1..S5 + DTU"]
        D2["Pure Core (8 files)\n+ Shell Service + Web UI"]
        D3["sandbox-run (3.3s)\n+ blueprint (1.1s) + semantic"]
        D1 --> D2 --> D3
    end

    E0 --> G1 --> G2 --> D1
    A3 -- "asset_validation_report.json (LAW-5 / S5)" --> D1
    E2 -- "L1 Graduated + Sandbox Implement" --> D3
```

---

## 3. 全工程の定量実測ログ

| 工程 | 実行コマンド / 操作 | 実測結果 | 所要時間 / 数値 |
| :--- | :--- | :---: | :--- |
| 0→1 探索初期化 | `./factory-ctl explore init exp-ashen-crown --mode greenfield` | **PASS** | 4ファイル生成 |
| 0→1 スパイク検証 | `./factory-ctl explore check ... --smoke "python3 combat_proto.py && python3 asset_proto.py"` | **PASS** | `389.4 ms` / `Harness Tax 0.0x` |
| 0→1 早計昇格ブロック | 未完了 `findings.md` で `graduate` | **BLOCK（期待通り）** | 10 blockers（重複報告 F-G5 発見） |
| 0→1 蒸留ゲート | `./factory-ctl graduate --from exp-ashen-crown --deep-distill` | **PASS（要注意）** | `100/100`, `NetMonthly=\$1,346/mo`, Payback `4.75 mo`（※L2出力がQuotaPulse化: F-G1） |
| 独立工場生成 | `./factory-ctl new-project /home/antigravity/ashen-crown-tactics --from-explore ...` | **PASS** | `11s`（venv構築＋`doctor` 9/9 PASS） |
| Minimal Ontology 監査 | `Brave` / `Faith` を `deprecated` 登録して `./factory-ctl lint-spec` | **WARN検知→修正後100/100** | 既存IP用語の自動ブロック実証 |
| nanobanana 三面計測 | `measure_concept.py`（正面参照→3面シート） | **PASS (`ACCEPT_FOR_3D`)** | 身長差 **`0.3%`**（666/668/668px）、足裏ズレ **`2px`** |
| Blender 4.0 生成＋検証 | `build_asset.py` + `build_tiles.py` + `verify_assets.py` | **初回FAIL→修正後 9/9 PASS** | 初回 `export_yup=False` 軸バグ検知→修正後 4キャラ（1,548〜1,740 tris, 1.70m）＋5タイル（48〜72 tris）全合格 |
| 5層ハーネス＋4並列専門 | `./factory-ctl blueprint` | **AUTO_MERGE_APPROVED_DARK** | `1.14s`（Z3 5法則 `265ms`・PBT `594ms`・Holdout 5/5 `1.0`・4専門 `81ms`） |
| ハイブリッド意味レビュー | `./factory-ctl review --semantic` | **初回BLOCK→修正後 5/5 APPROVE** | `138.0 ms`（`SEM-001` 実検知→修正） |
| 1→10 高速撤退 | `explore init exp-gacha-loot` → `explore kill` → `explore prune --apply` | **PASS** | `.factory-runs/explore-archive/` へ安全退避 |
| 1→10 `main` 汚染遮断 | `./factory-ctl run --actor operator --changed explore/exp-tactical-weather/...` | **BLOCK（期待通り）** | `E_EXPLORE_BLOCKED_ON_MAIN`（operator でも遮断） |
| 1→10 `--deep-distill` | `./factory-ctl graduate --from exp-tactical-weather --deep-distill` | **FAIL（F-G1実測）** | `HOLDOUT_AST_ERROR`（非SaaSリポで詰まる） |
| 1→10 L1 蒸留 | `./factory-ctl graduate --from exp-tactical-weather` | **PASS** | `100/100`, `LAW-6`, Receipt `98e392b4c604ae7e` |
| 物理隔離 `sandbox-run` | `./factory-ctl sandbox-run --mode auto --apply --cmd "..."` | **PASS (`APPLIED`)** | `3,301.5 ms`（`holdout/`・`explore/` 物理不在を内部アサート） |
| L1 Web UI 自動判定 | `./factory-ctl triage` & `blueprint --changed app/shell/web_server.py web/index.html` | **AUTO_MERGE_APPROVED_DARK** | `Risk: L1`, `1.091s`（無人マージ適格） |
| ブラウザ実画面 E2E 検証 | ブラウザサブエージェントでライブ操作・モーダル・AI・巻き戻し確認 | **PASS** | JSエラー0件、4画像ロード確認、Decree/Wait/AI/Rewind 全正常 |
| 最終健全性・Harness Tax | `./factory-ctl doctor` | **9/9 PASS（警告0）** | Product Harness Tax **`0.30x`**（538 / 1,779 LOC） |

---

## 4. ハーネスが自律開発中に実際に捕捉した「リアルな欠陥」5選

今回の自律開発では、意図的な故障注入ではなく **通常開発の中で以下の実欠陥が自動的に捕捉された**。これはダークファクトリー構成の実用性を裏付ける最も強い証拠である。

1. **既存IP用語の無意識混入（Minimal Ontology Lint）**
   - `specs/ubiquitous-language.md` に `Brave` / `Faith` を `status: deprecated`（`IP Policy`）として登録したところ、`specs/app-spec.md` の括弧書き `Resolve（Brave）` を `./factory-ctl lint-spec` が即時検知（`DEPRECATED_ONTOLOGY_TERM`）。オリジナルIPガバナンス機構として極めて有効だった。
2. **Pure Core の肥大化（Arch Fitness 400行上限＆85%余力警告）**
   - `app/core/battle.py` が 419 行に達した時点で `doctor` が `FILE_TOO_LARGE` で即ブロック。さらに 365 行（91.2%）の段階でも `HEADROOM_WARNING` を発報し、`catalog.py` への責務分離を促して最終的に全 8 ファイルが警告ゼロへ収束した。
3. **負数フォーマット文字列による行動順タイブレークバグ（Hidden Holdout `S2`）**
   - `app/core/timeline.py` で速度降順タイブレークに `f"{-u.speed:05d}"` を用いたところ、文字列比較で `"-0010" < "-0012"` となり低速ユニットが先手を取るバグが潜伏していた。単体テストと Z3 を通過したこのバグを **Stage 5 Hidden Holdout `S2_timeline_weight_and_cast`** が一撃で捕捉した。
4. **例外の無条件握り潰し（Hybrid Semantic Review `SEM-001`）**
   - `app/shell/service.py` の DTU 通知ラッパーに書いた `except Exception: pass` を `./factory-ctl review --semantic` が `BLOCK SEM-001` として捕捉。`except RuntimeError`＋`telemetry_errors` 監査ログ記録へ改善できた。
5. **glTF 座標軸反転バグ＆視覚破綻（Doc 2 `verify_assets.py`＋視覚ゲート）**
   - 初回エクスポート時の `export_yup=False` により全 9 アセットが横倒しになっていたのを `verify_assets.py` が `HEIGHT_OUT_OF_TOLERANCE` / `ORIGIN_Z_DRIFT` で 9/9 機械ブロック。さらに 4 方向レンダリングの視覚ゲートにより、数値検証は通過していた「剣身の僅かな浮き」と「崖タイルの共面 Z-fighting」を発見・修正できた。

---

## 5. 実地検証で露呈した `factory-ctl` v0.2 の課題・摩擦（7件：F-G1〜F-G7）

非 SaaS ドメインへ適用したことで、QuotaPulse 自身の回帰テスト（39 実験）では見えなかった **構造的ギャップ 7 件** が明確になった。

### F-G1【重大】：`distiller_l2` の QuotaPulse ハードコードと「異ドメイン Formal Methods Theater」
- **現象①（0→1 Greenfield）**: `OPENAI_API_KEY` 未設定時のオフライン合成器 `StructuredSynthesisBackend` が、`Ashen Crown Tactics` の `LAW-1 (Timeline Monotonicity)` に対して **QuotaPulse の残高保存則（`bal == granted - spent`）** と **`QuotaPulseService` の Holdout コード** を生成した。しかも Z3 メタ監査（`audit_z3_laws_code`）は「構文が非恒真・非空虚である」という理由で **`z3_meta=PASS`** を返した。これは「形式手法が通っているのに中身が別ドメイン」という **Domain-Mismatched Formal Methods Theater** である。
- **現象②（1→10 独立ゲームリポ内）**: `exp-tactical-weather` で `graduate --deep-distill` を実行すると、`extract_service_api_surface()` は正しく `TacticsEngineService` を抽出する一方、合成器は依然 `QuotaPulseService` を出力するため、`HOLDOUT_AST_ERROR: Synthesized scenarios do not invoke any discovered service API methods` で必ず失敗する。その結果、`--deep-distill` 成果物を必須とする `operator-promote` が **非 QuotaPulse リポのオフライン環境では一切実行不能** になる。

### F-G2【高】：`spec_linter` と `graduation` テンプレートの課金 SaaS 結合
- `graduation.py` の `_build_nlspec_patch`（greenfield）がテンプレート見出し自体に `## 3. 確定済みビジネス意思決定ログ（課金・運用ポリシー）` と埋め込んでいる。そのため、**課金要素がゼロのゲーム仕様書** であっても、テンプレート自身の「課金」の文字に `spec_linter.py` の `BILLING_KEYWORDS` が反応し、`BILLING_ROUNDING_UNSPECIFIED`・`BILLING_TIMEZONE_UNSPECIFIED` で昇格ブロックされる。
- また `idempotency_key`（冪等性）チェックも全ドメイン一律必須となっており、ゲームやバッチ処理など別ドメインではプロファイル切替が必要。

### F-G3【中】：`new-project --from-explore` の残骸ボイラープレートと初回コミット衝突
- `--from-explore` で 0→1 探索から生成しても、`app/core/domain.py`・`specs/laws/domain_laws.py`・`holdout/scenarios.py` には金融アカウント（`AccountState / deposit / spend`）の初期コードが残り、蒸留成果物は別ファイル（`graduation_seeds.py` 等）に置かれる。
- `ubiquitous-language.md` が箇条書き形式で生成されるため、`spec_linter.load_ontology_terms()`（Markdown テーブル前提）に 0 件として無視される。
- 生成直後に `git init && ./factory-ctl init && git add -A && FACTORY_ACTOR=operator git commit` すると、`factory/`（L3）と `app/` が混在するため初回コミットで `OPERATOR_L3_APP_MIX_VIOLATION` が発火する（2段階コミット手順の案内が必要）。

### F-G4【中】：`graduate` 完了後も `explore.yaml` が `active` のまま
- `explore kill` には専用コマンドがあるが、`graduate` 実行後に `explore.yaml` の `metadata.status` が `graduated` に自動遷移しない（または `explore mark-graduated` が無い）ため、`explore prune --apply` の対象にならず手動編集が必要だった。

### F-G5【中】：`graduate` 失敗時の重複ブロッカー出力
- 未完了の `findings.md` を渡した際、同一の `TODO` 行が `_has_placeholders`・`candidate_spec` lint・`patch_only` lint の 3 箇所から計 3 回重複出力され、エージェント／人間双方のノイズになる。

### F-G6【設計論点】：多言語（Web/JS）およびバイナリ 3D アセット（Blender/GLB）の射程外問題
- 現行ハーネスは Python Pure Core（`app/core/*.py`）に強く最適化されており、`web/index.html` の描画バグや `.glb` の形状品質は直接検査できない。
- 今回は **「Blender 検証レポート JSON → Pure Core 契約（`assets_contract.py` + `LAW-5`）→ Hidden Holdout（`S5`）＋ブラウザサブエージェント検証」** の 2 段ブリッジで解決したが、「シルエットの視認性」「ゲームの面白さ」「武器の浮き」といった視覚・感性品質は機械検証で代替できず、**Doc 2 の 3 か所の人間視覚ゲート＋L2 Decision Brief の `unverifiedScope` 明示** が不可欠であることを再確認した。

### F-G7【軽】：`web/` および `assets/blender/` のリスク階層設計
- デフォルトの `boundary-policy.json` では `web/` や `assets/` は L0/L1 にフォールバックする。ゲーム開発では「アセット検証スクリプト（`verify_assets.py`）や仕様 YAML（`assets/specs/project.yaml`）は L3/L2 保護対象」「フロントエンド UI（`web/`）は L1」と明示的にパスルールへ追加できる設定テンプレートがあると安全である。

---

## 6. `factory-ctl` v0.3 への具体的改善提言

| 優先度 | 対象ファイル | 改善案 |
| :---: | :--- | :--- |
| **P0** | `factory/distiller_l2.py` | オフライン合成器の QuotaPulse ハードコードを廃止し、`extract_service_api_surface()` から抽出した実クラス・メソッド・`findings.md` の数式／境界語彙に基づく **汎用ドメイン・スキャフォールド合成** へ刷新。あわせて Z3 メタ監査に「NLSpec の LAW 変数名と Z3 変数名のセマンティック整合チェック（Domain Grounding Check）」を追加し、異ドメイン Theater を遮断する。 |
| **P0** | `factory/spec_linter.py`, `factory/graduation.py` | `factory.yaml` に `domainProfile: billing-saas | generic | game-simulation` を導入し、非課金プロファイルではテンプレート見出しから「課金」を除去し、`BILLING_*` ルールをオプトイン化する。 |
| **P1** | `factory/project_generator.py` | `--from-explore` 時に `ubiquitous-language.md` を自動で Minimal Ontology テーブル形式で出力し、生成後の推奨手順に「2段階初回コミット（L3先行→`app/`）」を明記する。 |
| **P1** | `factory/graduation.py`, `factory/explore.py` | `graduate` 成功時に `--mark-graduated`（または自動ステータス更新）を提供し、`explore prune --apply` まで手編集ゼロで完結させる。またブロッカーの `(code, line)` 重複排除を行う。 |
| **P2** | `factory/factory.yaml`, `factory/runner/factory_runner.py` | 非 Python 成果物（Blender 検証・Playwright/ブラウザ検証など）を Stage 5 に差し込める `extraArtifactGates:` フック（JSON 出力契約）を追加し、3D アセット／フロントエンドを第一級市民として統合する。 |

---

## 7. 成果物一覧（`ashen-crown-tactics`）

- **プロジェクトルート**: `/home/antigravity/ashen-crown-tactics`
- **Pure Core（8 モジュール・全 400 行未満・I/O ゼロ）**: `app/core/{types,timeline,tactics,battle,catalog,assets_contract,weather}.py`
- **Imperative Shell & Web UI**: `app/shell/{service,web_server}.py`, `web/index.html`
- **L3 封印資産**: `specs/app-spec.md`, `specs/ubiquitous-language.md`, `specs/laws/domain_laws.py`（Z3 `LAW-1`〜`LAW-5`）, `holdout/scenarios.py`（`S1`〜`S5`）, `holdout/manifest.sha256`, `dtu/twins.py`
- **Doc 2 アセット生成パイプライン**: `assets/specs/project.yaml`, `assets/concepts/accepted/`, `assets/blender/{measure_concept,build_asset,build_tiles,verify_assets}.py`, `assets/exports/*.glb`（キャラ4種・タイル5種・合成マップ）, `assets/maps/{tileset,battle_ridge}.json`, `assets/reports/{concept_consistency,asset_validation_report}.json`＋4方向＆マップ PNG レンダリング
