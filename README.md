# VecIM Floorplan Pipeline Handoff

中文详细说明、项目架构和调参指南见：`README_ZH.md`。

This folder is the cleaned, self-contained delivery version of the point-cloud to
floor-plan wireframe pipeline that produced the reference screenshot result.

It contains both:

- Python orchestration code for raw point-cloud preprocessing, VecIM scene
  preparation, running the solver, and exporting CAD/debug results.
- The matching VecIM C++ source snapshot and a tested Windows `Facade.exe` binary
  for direct reproduction.

Historical reference run:

```text
G:\scantobim\scantocad\version18_vecim_github_pure\scene_10ply_5_25_20_l3_03_beta_05
```

## Directory Layout

```text
deliver_vecim_floorplan_10ply/
  run_pipeline.py                       # One-command entry point.
  requirements.txt                      # Python runtime dependencies.
  README.md
  ALGORITHM_NOTES.md
  SOURCE_INFO.txt

  config/
    default_10ply.json                  # Editable pipeline config.
    reference_config_modeling_*.xml     # Historical VecIM XML for comparison.

  src/
    pipeline.py                         # Main orchestration.
    scene_preparer.py                   # Raw point cloud -> VecIM semantic inputs.
    exporter.py                         # VecIM text outputs -> DXF/SVG/PNG/JSON.

  scripts/
    run_10ply.py                        # Compatibility wrapper around run_pipeline.py.
    verify_delivery.py                  # Checks handoff completeness and Python deps.
    build_vecim_windows.ps1             # Rebuild helper for the C++ solver.

  bin/
    Facade.exe                          # Tested VecIM solver binary.
    *.dll                               # Runtime DLLs required by Facade.exe.

  cpp/
    VecIM_core/                         # Matching C++ source code.
      Facade/
        main.cpp                        # C++ pipeline entry.
        ransac_detection.cpp            # Facade plane RANSAC and projection lines.
        hypothesis_generator.cpp        # Intersections and candidate wall segments.
        segment_selection.cpp           # Binary ILP segment selection.
        base.h                          # Core data structures.
```

## Pipeline

```text
raw point cloud (.ply/.pcd readable by Open3D)
  -> estimate normals if missing
  -> voxel downsample
  -> facade/floor/ceiling candidate extraction
  -> top-only beam side filtering
  -> write VecIM scene inputs
  -> VecIM C++ facade RANSAC plane detection
  -> projection lines
  -> short hypothesis segment generation
  -> binary ILP floor-plan segment selection
  -> wireframe DXF/SVG/JSON plus debug PNG/DXF
```

The Python layer does not replace VecIM. It prepares the exact scene inputs and
exports the outputs cleanly. The core solver logic is in `cpp/VecIM_core/Facade`.

## Install

Recommended local Python environment used during testing:

```text
G:\scantobim\scantocad\.conda\python.exe
```

Install Python dependencies:

```powershell
cd G:\scantobim\scantocad\deliver_vecim_floorplan_10ply
python -m pip install -r requirements.txt
```

Then verify the delivery folder:

```powershell
python .\scripts\verify_delivery.py
```

Expected `ok` field:

```json
{
  "ok": true
}
```

## Run The Reference Data

Default input in `config/default_10ply.json`:

```text
G:\HuaFa\0325shiyan\0326shiyan\data\input\10.ply
```

Run:

```powershell
cd G:\scantobim\scantocad\deliver_vecim_floorplan_10ply
G:\scantobim\scantocad\.conda\python.exe .\run_pipeline.py
```

The VecIM C++ stage takes roughly 150-160 seconds on the tested machine for
`10.ply`.

## Run Another Point Cloud

```powershell
G:\scantobim\scantocad\.conda\python.exe .\run_pipeline.py `
  --input-cloud "G:\path\to\your_cloud.ply" `
  --run-name "your_scene_name"
```

Useful development options:

```powershell
# Prepare facade/floor/ceiling inputs only; does not run C++ VecIM.
G:\scantobim\scantocad\.conda\python.exe .\run_pipeline.py --skip-vecim

# Reuse an existing prepared scene and rerun only VecIM/export.
G:\scantobim\scantocad\.conda\python.exe .\run_pipeline.py --skip-prepare

# Debug only: export partial/empty files even if Facade.exe fails.
G:\scantobim\scantocad\.conda\python.exe .\run_pipeline.py --allow-failed-vecim-export
```

By default, a full run returns a non-zero exit code if `Facade.exe` fails or if
the solver produces zero final floor-plan lines. This prevents empty CAD files
from being mistaken for successful results.

## Outputs

```text
outputs/<run_name>/
  resolved_config.json
  run_summary.json
  vecim_run.log

  scene/
    facade.ply                          # Prepared vertical wall/facade candidates.
    floor.ply
    ceiling.ply
    cylinder.ply
    config_modeling.xml                 # Actual VecIM runtime config.
    scene_prepare_report.json
    2dsegments                          # RANSAC projection lines.
    segments_initial                    # Hypothesis candidate segments.
    floorplan                           # Final selected wireframe segments.

  export/
    floorplan_wireframe.dxf             # Final editable CAD LINE output.
    floorplan_wireframe.svg             # Final quick-view vector output.
    floorplan_wireframe.json            # Final segment coordinates in meters.
    vecim_floorplan_layers.dxf          # Debug layers: RANSAC / hypotheses / final.
    vecim_floorplan_preview.png         # Debug preview image.
    vecim_floorplan_summary.json
```

## Main Parameters

Edit `config/default_10ply.json`.

Preprocessing:

- `preprocess.voxel_size`: downsample size in meters. Reference: `0.03`.
- `preprocess.normal_radius`: Open3D normal estimation radius. Reference: `0.15`.
- `preprocess.normal_z_max`: keeps near-vertical surfaces whose normals are close
  to horizontal. Reference: `0.35`.
- `preprocess.z_low_percentile` / `z_high_percentile`: robust height clipping to
  suppress floor/ceiling extremes. Reference: `2` / `98`.

Beam/top-only vertical face filtering:

- `beam_filter.enabled`: turns the extra top-only beam side filter on/off.
- `beam_filter.grid_size`: XY support grid size. Reference: `0.25`.
- `beam_filter.max_top_only_span`: maximum vertical span considered top-only.
- `min_low_points`, `min_mid_points`, `min_high_points`: vertical support checks.

VecIM RANSAC / regularization / ILP:

- `vecim_params.facade_ransac_min_points`: minimum points supporting one plane.
- `vecim_params.facade_ransac_epsilon`: max point-to-plane inlier distance.
- `vecim_params.facade_ransac_angle`: plane regularization angle. Reference: `5`.
- `vecim_params.regularize_angle_thred`: wall segment merge angle threshold.
  Reference: `25`.
- `vecim_params.regularize_num_thred`: wall segment merge support threshold.
  Reference: `20`.
- `vecim_params.lambda_model_complexity`: ILP complexity penalty. Reference:
  `0.30`.

## Reference Metrics

The packaged reference run used:

```text
facade.ransac.angle = 5
facade.regularize.angle_thred = 25
facade.regularize.num_thred = 20
lambda_model_complexity / lambda3 = 0.30
height reconstruction weights = (0.5, 0.5)
```

Reference output:

```text
Prepared facade points: 367305
VecIM loaded facade points: 367305
Detected planes: 39
Projection lines: 39
Internal hypothesis segments reported by VecIM log: 587
Internal ILP selected segments reported by VecIM log: 116
Exported scene/floorplan wireframe lines: 38
RANSAC facade detection: 133.354s
ILP / segment selection: 23.682s
VecIM total: 157.76s
```

## Rebuild C++ Solver

The included `bin/Facade.exe` is the tested binary. If another machine needs to
rebuild it:

```powershell
cd G:\scantobim\scantocad\deliver_vecim_floorplan_10ply
.\scripts\build_vecim_windows.ps1 -VcpkgRoot "G:\vcpkg"
```

Dependencies include CMake, CGAL, OpenCV, glog, GMP, MPFR, SCIP/Soplex, and GCO.
`cpp/VecIM_core` includes the matching source snapshot. See `SOURCE_INFO.txt`
for the upstream source commit.

## Notes For Colleagues

- Use `run_pipeline.py` as the main entry.
- Use `export/floorplan_wireframe.dxf` as the final editable floor-plan result.
- Use `export/vecim_floorplan_layers.dxf` and `scene/2dsegments`,
  `scene/segments_initial`, `scene/floorplan` when debugging where a line was
  produced or removed.
- Keep `cpp/VecIM_core` unchanged unless intentionally modifying the VecIM core
  algorithm.
