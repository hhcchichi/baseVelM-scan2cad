from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


REQUIRED_PATHS = [
    "run_pipeline.py",
    "requirements.txt",
    "config/default_10ply.json",
    "src/pipeline.py",
    "src/scene_preparer.py",
    "src/exporter.py",
    "bin/Facade.exe",
    "cpp/VecIM_core/CMakeLists.txt",
    "cpp/VecIM_core/Facade/main.cpp",
    "cpp/VecIM_core/Facade/ransac_detection.cpp",
    "cpp/VecIM_core/Facade/hypothesis_generator.cpp",
    "cpp/VecIM_core/Facade/segment_selection.cpp",
]


REQUIRED_MODULES = ["numpy", "open3d", "cv2"]


def check_paths() -> list[str]:
    missing = []
    for rel in REQUIRED_PATHS:
        path = ROOT / rel
        if not path.exists():
            missing.append(rel)
    return missing


def check_modules() -> list[str]:
    missing = []
    for name in REQUIRED_MODULES:
        if importlib.util.find_spec(name) is None:
            missing.append(name)
    return missing


def check_config() -> list[str]:
    errors = []
    config_path = ROOT / "config" / "default_10ply.json"
    try:
        cfg = json.loads(config_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [f"cannot read config/default_10ply.json: {exc}"]

    for key in ["input_cloud", "output_root", "run_name", "vecim_exe", "preprocess", "beam_filter", "vecim_params"]:
        if key not in cfg:
            errors.append(f"missing config key: {key}")
    vecim_exe = ROOT / cfg.get("vecim_exe", "")
    if not vecim_exe.exists():
        errors.append(f"configured vecim_exe does not exist: {vecim_exe}")
    return errors


def main() -> int:
    missing_paths = check_paths()
    missing_modules = check_modules()
    config_errors = check_config()

    report = {
        "root": str(ROOT),
        "missing_paths": missing_paths,
        "missing_python_modules": missing_modules,
        "config_errors": config_errors,
        "ok": not missing_paths and not missing_modules and not config_errors,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
