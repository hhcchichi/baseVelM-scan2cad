from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from .exporter import export_results
from .scene_preparer import prepare_scene, write_json


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def load_config(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return data


def resolve_path(path_text: str | Path, base: Path = PROJECT_ROOT) -> Path:
    path = Path(path_text)
    if path.is_absolute():
        return path
    return base / path


def run_vecim(facade_exe: Path, scene_dir: Path, timeout: float | None) -> tuple[int, float, str]:
    env = os.environ.copy()
    env["PATH"] = str(facade_exe.parent) + os.pathsep + env.get("PATH", "")
    started = time.time()
    proc = subprocess.run(
        [str(facade_exe), str(scene_dir)],
        cwd=str(scene_dir),
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        env=env,
        timeout=timeout,
        check=False,
    )
    return int(proc.returncode), time.time() - started, proc.stdout or ""


def read_latest_vecim_log(scene_dir: Path, stdout_text: str) -> str:
    log_files = sorted(scene_dir.glob("log*"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not log_files:
        return stdout_text
    log_text = log_files[0].read_text(encoding="utf-8", errors="ignore")
    if stdout_text.strip():
        return log_text + "\n\n[Captured stdout]\n" + stdout_text
    return log_text


def run_pipeline(
    cfg: dict[str, Any],
    *,
    skip_prepare: bool = False,
    skip_vecim: bool = False,
    timeout: float | None = None,
    allow_failed_vecim_export: bool = False,
) -> dict[str, Any]:
    output_root = resolve_path(cfg["output_root"])
    run_name = cfg["run_name"]
    run_dir = output_root / run_name
    scene_dir = run_dir / "scene"
    export_dir = run_dir / "export"
    run_dir.mkdir(parents=True, exist_ok=True)

    cfg = dict(cfg)
    cfg["input_cloud"] = str(resolve_path(cfg["input_cloud"]))
    cfg["vecim_exe"] = str(resolve_path(cfg["vecim_exe"]))
    write_json(run_dir / "resolved_config.json", cfg)

    t0 = time.time()
    prepare_report: dict[str, Any] | None = None
    if not skip_prepare:
        prepare_report = prepare_scene(cfg, scene_dir)
    elif (scene_dir / "scene_prepare_report.json").exists():
        prepare_report = json.loads((scene_dir / "scene_prepare_report.json").read_text(encoding="utf-8"))

    return_code = None
    vecim_elapsed = 0.0
    stdout_text = ""
    if not skip_vecim:
        return_code, vecim_elapsed, stdout_text = run_vecim(Path(cfg["vecim_exe"]), scene_dir, timeout)

    log_text = read_latest_vecim_log(scene_dir, stdout_text)
    (run_dir / "vecim_run.log").write_text(log_text, encoding="utf-8", errors="ignore")

    if return_code not in (None, 0) and not allow_failed_vecim_export:
        failure = {
            "run_dir": str(run_dir),
            "scene_dir": str(scene_dir),
            "input_cloud": cfg["input_cloud"],
            "prepare_report": prepare_report,
            "vecim": {
                "facade_exe": cfg["vecim_exe"],
                "return_code": return_code,
                "elapsed_seconds": round(vecim_elapsed, 3),
            },
            "error": "VecIM Facade.exe failed or was interrupted. Export is skipped in strict mode.",
        }
        write_json(run_dir / "run_failure_summary.json", failure)
        raise RuntimeError(
            f"VecIM failed or was interrupted with return_code={return_code}. "
            f"See {run_dir / 'vecim_run.log'} and {run_dir / 'run_failure_summary.json'}."
        )

    export_cfg = cfg.get("export", {})
    export_summary = export_results(
        scene_dir,
        export_dir,
        scale=float(export_cfg.get("scale", 80.0)),
        padding=float(export_cfg.get("padding_meter", 0.6)),
        log_text=log_text,
    )

    summary = {
        "run_dir": str(run_dir),
        "scene_dir": str(scene_dir),
        "input_cloud": cfg["input_cloud"],
        "prepare_report": prepare_report,
        "vecim": {
            "facade_exe": cfg["vecim_exe"],
            "return_code": return_code,
            "elapsed_seconds": round(vecim_elapsed, 3),
        },
        "export": export_summary,
        "total_elapsed_seconds": round(time.time() - t0, 3),
    }
    write_json(run_dir / "run_summary.json", summary)

    selected_count = int(export_summary.get("layers", {}).get("selected_floorplan", {}).get("count", 0))
    if not skip_vecim and selected_count == 0 and not allow_failed_vecim_export:
        raise RuntimeError(
            f"VecIM completed but produced zero final floorplan lines. "
            f"See {run_dir / 'run_summary.json'} and {run_dir / 'vecim_run.log'}."
        )
    return summary


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Prepare a point cloud scene and run VecIM floor-plan extraction.")
    parser.add_argument("--config", type=Path, default=PROJECT_ROOT / "config" / "default_10ply.json")
    parser.add_argument("--input-cloud", type=Path, default=None)
    parser.add_argument("--output-root", type=Path, default=None)
    parser.add_argument("--run-name", default=None)
    parser.add_argument("--facade-exe", type=Path, default=None)
    parser.add_argument("--skip-prepare", action="store_true")
    parser.add_argument("--skip-vecim", action="store_true")
    parser.add_argument(
        "--allow-failed-vecim-export",
        action="store_true",
        help="Allow exporting partial/empty debug files when Facade.exe fails. Off by default.",
    )
    parser.add_argument("--timeout", type=float, default=None)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    cfg = load_config(args.config)
    if args.input_cloud is not None:
        cfg["input_cloud"] = str(args.input_cloud)
    if args.output_root is not None:
        cfg["output_root"] = str(args.output_root)
    if args.run_name is not None:
        cfg["run_name"] = args.run_name
    if args.facade_exe is not None:
        cfg["vecim_exe"] = str(args.facade_exe)

    try:
        summary = run_pipeline(
            cfg,
            skip_prepare=args.skip_prepare,
            skip_vecim=args.skip_vecim,
            timeout=args.timeout,
            allow_failed_vecim_export=args.allow_failed_vecim_export,
        )
    except RuntimeError as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1
    print(json.dumps(
        {
            "run_dir": summary["run_dir"],
            "facade_points": (summary.get("prepare_report") or {}).get("facade_points"),
            "log_metrics": summary["export"].get("log_metrics"),
            "preview_png": summary["export"].get("preview_png"),
            "wireframe_dxf": summary["export"].get("final_dxf"),
            "wireframe_svg": summary["export"].get("final_svg"),
            "wireframe_json": summary["export"].get("final_json"),
            "debug_layered_dxf": summary["export"].get("layered_dxf"),
        },
        ensure_ascii=False,
        indent=2,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
