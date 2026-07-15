# Algorithm Notes

This folder packages the exact VecIM floor-plan path that produced the reference
10.ply result:

```text
G:\scantobim\scantocad\version18_vecim_github_pure\scene_10ply_5_25_20_l3_03_beta_05
```

Reference log metrics:

- Input: `G:\HuaFa\0325shiyan\0326shiyan\data\input\10.ply`
- Prepared facade points: `367305`
- VecIM loaded facade points: `367305`
- RANSAC facade planes: `39`
- Projection lines: `39`
- Internal hypothesis segments reported by VecIM log: `587`
- Internal ILP selected segments reported by VecIM log: `116`
- Exported `scene/floorplan` wireframe lines: `38`
- RANSAC facade detection: `133.354s`
- ILP / segment selection: `23.682s`
- VecIM total: `157.76s`

## Main Stages

1. **Point cloud preprocessing**
   - Read full `.ply` point cloud.
   - Estimate normals if missing.
   - Voxel downsample at `0.03m`.
   - Filter finite points only.

2. **Semantic input preparation for VecIM**
   - `facade.ply`: near-horizontal normals, with robust `z` percentile clipping.
   - `floor.ply` / `ceiling.ply`: near-vertical normals split by median height.
   - `cylinder.ply`: empty placeholder for this floor-plan-only run.

3. **Top-only beam side filtering**
   - On facade candidates, build a `0.25m` XY grid.
   - Remove vertical cells that only have high-level support and no low/mid support.
   - This suppresses beam side faces while preserving door jambs and wall piers.

4. **VecIM facade plane detection**
   - C++ `Facade.exe` runs RANSAC plane detection on `facade.ply`.
   - Plane candidates are projected to 2D lines.
   - Reference parameter group: `5/25/20`.

5. **Hypothesis generation**
   - Projection lines are extended.
   - Intersections are computed.
   - Short candidate wall segments are generated.

6. **Binary ILP segment selection**
   - Candidate segments are selected by data fitting, coverage, and complexity terms.
   - Reference floor-plan complexity weight: `lambda3 = 0.30`.

7. **Exports**
   - `2dsegments`: RANSAC projection lines.
   - `segments_initial`: hypothesis candidate segments.
   - `floorplan`: final ILP-selected line graph.
   - `export/floorplan_wireframe.dxf`: final editable CAD wireframe.
   - `export/floorplan_wireframe.svg`: final vector preview.
   - `export/floorplan_wireframe.json`: final segment coordinates in meters.
   - `export/vecim_floorplan_layers.dxf`: editable layered debug DXF.
   - `export/vecim_floorplan_preview.png`: visual debug preview.

## Source Code Map

- `run_pipeline.py`: single entry point for colleagues.
- `src/pipeline.py`: Python orchestration and subprocess call into VecIM.
- `src/scene_preparer.py`: Open3D point-cloud loading, normal estimation,
  downsampling, facade/floor/ceiling split, beam-side filtering, VecIM XML.
- `src/exporter.py`: converts VecIM `2dsegments`, `segments_initial`, and
  `floorplan` files into PNG, DXF, SVG, and JSON outputs.
- `cpp/VecIM_core/Facade/main.cpp`: C++ VecIM facade/floorplan entry.
- `cpp/VecIM_core/Facade/ransac_detection.cpp`: plane RANSAC and 2D projection
  line generation.
- `cpp/VecIM_core/Facade/hypothesis_generator.cpp`: line extension,
  intersections, and short wall segment hypotheses.
- `cpp/VecIM_core/Facade/segment_selection.cpp`: binary ILP segment selection.

## Important Parameters

```text
facade.ransac.angle = 5
facade.regularize.angle_thred = 25
facade.regularize.num_thred = 20
facade.segment.lamda_model_complxity = 0.30
facade.height.(data_fitting, model_coverage) = (0.5, 0.5)
```

The reference XML is kept at:

```text
config/reference_config_modeling_5_25_20_l3_03_beta_05.xml
```
