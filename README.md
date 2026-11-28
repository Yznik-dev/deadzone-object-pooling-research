# Object Pooling, Garbage Collection and Frame-Time Spikes in Unreal Engine 5

Reproducibility package for the Student Research Challenge paper by **Mykyta Onishchenko** (Student ID 77497),
Vistula University, Architecture of Computers (CII3SE003CI), 2026/27.

**Research question:** Does object pooling reduce the slowest frames during enemy waves in an Unreal Engine game,
or do pooled enemies make garbage collection slow enough to cancel the benefit?

**Main result:** pooling cut the slowest frame when a wave appeared by 44–79% (155.6 ms → 32.9 ms at 200 enemies).
It made a forced garbage collection longer (0.36 ms → 0.82 ms at 200 enemies), but that cost is more than 200 times
smaller than the saving.

## What is in this repository

| Folder | Contents |
| --- | --- |
| `blueprints/` | Screenshots of every Blueprint graph built for the study and the `.uasset`/`.umap` files (see below) |
| `scripts/run_tests.bat` | The batch script that ran all 3 warm-up launches and 240 measured launches |
| `data/` | Raw data: 240 CSV Profiler recordings + 240 engine logs (download link below) |
| `analysis/analyze.py` | Computes all metrics, summary statistics and tests from the raw data |
| `analysis/figures.py` | Draws the figures used in the paper |
| `results/` | Output of the analysis: `per_run.csv`, `summary.csv`, `tests.csv`, `slopes.csv`, `drift_check.csv` |
| `figures/` | Figures 1 and 2 of the paper, plus a supplementary GC-time figure (`fig3_gc_time.png`) |

## Raw data

The raw recordings (about 150 MB zipped, 714 MB unzipped) are too large for a normal GitHub file and are attached
to this repository's **Release** as `raw_data.zip`: **https://github.com/Yznik-dev/deadzone-object-pooling-research/releases/download/v1.0/raw_data.zip**.
to this repository's **Release** as `raw_data.zip`: ****.

Unzip it into `data/` so that you get `data/Spawn_25/run1.csv`, `data/Spawn_25/run1.log`, … `data/Pool_200/run20.log`.
Each folder is one condition (`Spawn`, `Control`, `Pool`) and wave size (`25`, `50`, `100`, `200`) with 20 runs.

## Experimental conditions

| Condition | Pool built before the wave | Enemy comes from | Enemy is removed by |
| --- | --- | --- | --- |
| Spawn | No | Spawn Actor | Deactivate, then Destroy Actor |
| Control | Yes, but not used | Spawn Actor | Deactivate, then Destroy Actor |
| Pool | Yes | The pool | Deactivate, then back to the pool |

Timeline of one run (from the start of the CSV recording): wave activated at 2 s, deactivated at 12 s, forced
garbage collection at 15 s, recording stops at 18 s, game quits.

## What already existed and what was built for this study

Deadzone is my third-person wave-survival shooter (Unreal Engine, Blueprints only), made for the course
Introduction to Computer Games.

- **Already existed:** enemy character, AI controller, animation, level, third-party assets.
- **Built for this study** (in a separate copy of the project, `DeadzoneResearch`): `Activate` and `Deactivate`
  events on the enemy, `BP_WaveDirector`, the test level with `BP_TestGameMode` (no player pawn) and a fixed
  top-down camera, `scripts/run_tests.bat`, and the Python analysis.

### Blueprint files and screenshots (`blueprints/`)

Screenshots of every graph built for the study:

| File | What it shows |
| --- | --- |
| `01_enemy_activate.png` | Enemy (`AI_enemy`): `Activate` event – teleport to spawn point, show, enable collision and ticking, walking mode, *AI MoveTo* |
| `02_enemy_deactivate.png` | Enemy: `Deactivate` event – stop movement, hide, disable collision and ticking, move to Z = -5000 |
| `03_wavedirector_variables.png` | `BP_WaveDirector` variables (`Mode`, `WaveSize`, `Target`, `SpawnPoints`, `ActiveEnemies`, `Pool`, `CurrentEnemy`) |
| `04_blocks_A-B_command_line_and_spawn_grid.png` | Block A: reading `Mode=` and `Wave=` from the command line; Block B: 20-column spawn-point grid (150-unit spacing) |
| `05_blocks_C-F_pool_gc_profiler_start_wave.png` | Block C: pool preparation (skipped in Spawn); Blocks D–E: delays, `Collect Garbage`, `csvprofile start`; Block F: wave activation (from the pool in Pool, `Spawn Actor` otherwise) |
| `06_blocks_G-K_despawn_gc_profiler_stop_quit.png` | Block G: 10 s wave; Block H: deactivation (back to the pool in Pool, `Destroy Actor` otherwise); Blocks I–K: forced `Collect Garbage`, `csvprofile stop`, `Quit Game` |

The Unreal assets themselves are in `blueprints/uasset/` (Unreal Engine 5.8). Copy them into the project's
`Content` folder at these paths:

| File | Path in the project |
| --- | --- |
| `BP_WaveDirector.uasset` | `Content/BP_WaveDirector.uasset` |
| `AI_enemy.uasset` | `Content/AI_enemy.uasset` |
| `BP_TestGameMode.uasset` | `Content/BP_TestGameMode.uasset` (Default Pawn Class = None) |
| `Test.umap` | `Content/Maps/Test.umap` (floor, lights, NavMesh, target point, `BP_WaveDirector`, top-down camera with *Auto Activate for Player = Player 0*) |

`AI_enemy` uses the skeletal mesh `/Game/Mutant/Mesh/SK_mutant` and the animation Blueprint
`/Game/Mutant/Mesh/AnimBP_Enemy`, which plays animations from Paragon: Drongo (both listed below).
`AnimBP_Enemy` is not included; to reproduce, create an animation Blueprint for `SK_mutant` that plays a
run animation while the enemy moves; absolute frame times may then differ slightly from the paper.

## Third-party assets (not redistributed)

The project uses third-party models and animations from Fab, which cannot be redistributed under their licence.
They are free to obtain:

- **Mutant 3d model** (enemy mesh `SK_mutant`, folder `Content/Mutant`) –
  https://www.fab.com/listings/f81ffb7d-8983-4fba-a462-80fa685f587a
- **Paragon: Drongo** by Epic Games (free; its animations are used by the enemy's `AnimBP_Enemy`;
  folder `Content/ParagonDrongo`)

## How to reproduce

### 1. Run the experiment (Windows, Unreal Engine 5.8.4)

1. Get the enemy character from Fab (link above), copy the files from `blueprints/uasset/` into the project as
   listed above, and set `Maps/Test` as the *Game Default Map*.
2. Package a **Development** build (the CSV Profiler does not work in Shipping) to `C:\DZBuild`.
3. Copy `scripts/run_tests.bat` to `C:\DZBuild` and double-click it. It runs 3 warm-up launches (discarded) and then
   240 launches, interleaving conditions and wave sizes, and sorts the CSV files and logs into `C:\DZBuild\results`.
   This takes about 2.5–3 hours. Keep the PC on mains power, disable sleep and display power-saving, and close other
   applications.

Every launch uses the same command line:

```
DeadzoneResearch.exe -Mode=<Spawn|Control|Pool> -Wave=<25|50|100|200> -windowed -ResX=1920 -ResY=1080 -ExecCmds="r.VSync 0, t.MaxFPS 0" -LogCmds="LogGarbage Log"
```

### 2. Run the analysis (Python 3.13)

```
pip install -r requirements.txt
python analysis/analyze.py data results
python analysis/figures.py data results
```

`analyze.py` writes the result tables to `results/`; `figures.py` writes the PNG figures to the same folder.
Every number in the paper comes from these tables.

## Test machine

Intel Core i9-10900KF · NVIDIA GeForce RTX 3060 12 GB (driver 610.88) · 32 GB RAM · SSD ·
Windows 11 Pro (build 26300) · Unreal Engine 5.8.4, Development build, Direct3D 12, 1920×1080 windowed, VSync off.

## Limitations

One PC, one scene, one enemy type and Blueprints only; garbage collection was forced at a fixed time; each wave was
activated in a single frame. See Section 5.4 of the paper.

## Licence

Code (`analysis/`, `scripts/`): MIT. Data and figures: CC BY 4.0.
