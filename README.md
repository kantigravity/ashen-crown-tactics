# Ashen Crown Tactics — Original Tactical RPG & Software Dark Factory Validation

An original-IP isometric tactical RPG fusing Tactics Ogre / FFT-inspired tactical mechanics with a **nanobanana + Blender 4.0** automated 3D asset pipeline, built autonomously to empirically validate [`factory-ctl`](https://github.com/kantigravity/quotapulse-dark-factory-poc) (Layer 0 Exploration Studio + Level 4.5 Governed Software Dark Factory).

## Key Features

### 1. Tactical RPG Core (`app/core/`, Pure Functional Core — Zero I/O)
- **RT/CT Hybrid Turn Order & Spell Charge Timeline** ([`app/core/timeline.py`](app/core/timeline.py)): Equipment weight (`equip_weight`) slows recovery ticks; active Wait saves RT; delayed `PendingSpell` casts resolve on target tiles in the timeline.
- **Elevation, Facing & Trajectory / LoS** ([`app/core/tactics.py`](app/core/tactics.py)): Discrete `0.25m` height steps, separated Move & Jump with stairs bonus and enemy chokepoint blocking, `FRONT`/`SIDE`/`BACK` hit & damage modifiers, parabolic bow arcs (extended from high ground) vs. direct line-of-sight occlusion (`LineOfSightBlockedError`).
- **5-Slot Job Build, Resolve/Resonance & KO Countdown** ([`app/core/battle.py`](app/core/battle.py), [`app/core/catalog.py`](app/core/catalog.py)): 5 original jobs (`Vanguard`, `Ranger`, `Arcanist`, `Cleric`, `Skirmisher`), JP-based 5-slot loadout, Resolve reaction rate, symmetric Resonance magic physics, `HP == 0 -> KO_COUNTDOWN(3) -> Revive / LOST`, L/N/C tactical decrees, and deterministic Chronicle Rewind.
- **Tactical Weather Module** ([`app/core/weather.py`](app/core/weather.py)): Implemented via 1→10 Exploration Lane and physically Holdout-stripped `./factory-ctl sandbox-run`.

### 2. Automated 3D Asset Pipeline (`assets/`)
- **Fixed Spec** ([`assets/specs/project.yaml`](assets/specs/project.yaml)): `1.70m ± 2%` characters, `1.00m` tile footprint, `0.25m` height step, `-Y` forward / `+Z` up, separated `mat_faction` material, `<= 8000` char / `<= 2000` tile triangle budgets.
- **Concepts & Measurement**: nanobanana front-referenced 3-view turnaround (`0.3%` height variance, `2px` baseline drift via [`assets/blender/measure_concept.py`](assets/blender/measure_concept.py)) and 5-tile isometric concept sheet.
- **Blender 4.0 Automation & Gate**: Headless [`build_asset.py`](assets/blender/build_asset.py), [`build_tiles.py`](assets/blender/build_tiles.py), and [`verify_assets.py`](assets/blender/verify_assets.py) generating 4 character `.glb`s, 5 isometric tile `.glb`s, sample map `battle_ridge.json`, 4-direction isometric renders, and JSON validation (`9/9 PASS`), bridged into Pure Core (`LAW-5`) & Hidden Holdout (`S5`).

### 3. Dark Factory Verification & Empirical Report
- **L3 Sealed Harness**: 5 Z3 SMT non-vacuous formal proofs ([`specs/laws/domain_laws.py`](specs/laws/domain_laws.py)), Hypothesis PBT ([`app/tests/test_core.py`](app/tests/test_core.py)), and 5 Hidden Holdout scenarios ([`holdout/scenarios.py`](holdout/scenarios.py)) with [`BattleTelemetryDigitalTwin`](dtu/twins.py).
- **Validation Report**: Full quantitative metrics, 5 real defects caught by the harness, 7 cross-project friction findings (`F-G1`–`F-G7`), and `factory-ctl` v0.3 roadmap in [`docs/exploration-and-dark-factory-validation-report.md`](docs/exploration-and-dark-factory-validation-report.md).

## Quickstart

```bash
# 1. Clean-room Dark Factory setup & health check
./factory-ctl init
./factory-ctl doctor
./factory-ctl verify-all --skip-experiments

# 2. Launch the playable isometric tactical RPG web UI
.venv/bin/python3 app/shell/web_server.py 8765
# Open http://127.0.0.1:8765/ in your browser
```
