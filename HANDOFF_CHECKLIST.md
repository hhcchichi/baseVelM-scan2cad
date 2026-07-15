# Handoff Checklist

Use this checklist before giving the folder to another engineer.

## Required Runtime Files

- `run_pipeline.py`
- `requirements.txt`
- `config/default_10ply.json`
- `bin/Facade.exe`
- `bin/basic.dll`
- `bin/math.dll`
- `bin/glog.dll`
- `bin/gflags.dll`
- `bin/gmp-10.dll`
- `bin/mpfr-6.dll`

## Required Source Files

- `src/pipeline.py`
- `src/scene_preparer.py`
- `src/exporter.py`
- `cpp/VecIM_core/CMakeLists.txt`
- `cpp/VecIM_core/Facade/main.cpp`
- `cpp/VecIM_core/Facade/ransac_detection.cpp`
- `cpp/VecIM_core/Facade/hypothesis_generator.cpp`
- `cpp/VecIM_core/Facade/segment_selection.cpp`

## Verification Commands

```powershell
cd G:\scantobim\scantocad\deliver_vecim_floorplan_10ply
G:\scantobim\scantocad\.conda\python.exe .\scripts\verify_delivery.py
```

Smoke test for Python preprocessing and exporters only:

```powershell
G:\scantobim\scantocad\.conda\python.exe .\run_pipeline.py `
  --run-name smoke_prepare_10ply_delivery `
  --skip-vecim
```

Full reproduction:

```powershell
G:\scantobim\scantocad\.conda\python.exe .\run_pipeline.py
```

## Final Deliverables Produced By A Full Run

- `outputs/<run_name>/scene/facade.ply`
- `outputs/<run_name>/scene/2dsegments`
- `outputs/<run_name>/scene/segments_initial`
- `outputs/<run_name>/scene/floorplan`
- `outputs/<run_name>/export/floorplan_wireframe.dxf`
- `outputs/<run_name>/export/floorplan_wireframe.svg`
- `outputs/<run_name>/export/floorplan_wireframe.json`
- `outputs/<run_name>/export/vecim_floorplan_layers.dxf`
- `outputs/<run_name>/export/vecim_floorplan_preview.png`
- `outputs/<run_name>/run_summary.json`
- `outputs/<run_name>/vecim_run.log`
