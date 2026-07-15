from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

import cv2
import numpy as np


Segment = tuple[float, float, float, float]


def read_segments(path: Path) -> list[Segment]:
    segments: list[Segment] = []
    if not path.exists():
        return segments
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        parts = line.split()
        if len(parts) < 4:
            continue
        x0, x1, y0, y1 = map(float, parts[:4])
        segments.append((x0, y0, x1, y1))
    return segments


def segment_length(seg: Segment) -> float:
    x0, y0, x1, y1 = seg
    return float(math.hypot(x1 - x0, y1 - y0))


def segment_stats(segments: list[Segment]) -> dict[str, Any]:
    lengths = [segment_length(s) for s in segments]
    return {
        "count": len(segments),
        "total_length": round(sum(lengths), 4),
        "min_length": round(min(lengths), 4) if lengths else 0.0,
        "max_length": round(max(lengths), 4) if lengths else 0.0,
    }


def bounds_for(layers: list[list[Segment]], pad: float) -> tuple[float, float, float, float]:
    xs: list[float] = []
    ys: list[float] = []
    for segments in layers:
        for x0, y0, x1, y1 in segments:
            xs.extend([x0, x1])
            ys.extend([y0, y1])
    if not xs:
        return (0.0, 0.0, 1.0, 1.0)
    return (min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad)


def to_px(point: tuple[float, float], bounds: tuple[float, float, float, float], scale: float) -> tuple[int, int]:
    min_x, _min_y, _max_x, max_y = bounds
    return (int(round((point[0] - min_x) * scale)), int(round((max_y - point[1]) * scale)))


def draw_segments(
    image: np.ndarray,
    segments: list[Segment],
    bounds: tuple[float, float, float, float],
    scale: float,
    color: tuple[int, int, int],
    thickness: int,
    labels: bool,
) -> None:
    for idx, (x0, y0, x1, y1) in enumerate(segments):
        p0 = to_px((x0, y0), bounds, scale)
        p1 = to_px((x1, y1), bounds, scale)
        cv2.line(image, p0, p1, color, thickness, cv2.LINE_AA)
        if labels:
            mid = ((p0[0] + p1[0]) // 2, (p0[1] + p1[1]) // 2)
            cv2.putText(image, str(idx), mid, cv2.FONT_HERSHEY_SIMPLEX, 0.28, color, 1, cv2.LINE_AA)


def write_preview_png(scene_dir: Path, out_dir: Path, scale: float, padding: float) -> Path:
    ransac = read_segments(scene_dir / "2dsegments")
    hypothesis = read_segments(scene_dir / "segments_initial")
    selected = read_segments(scene_dir / "floorplan")
    bounds = bounds_for([ransac, hypothesis, selected], padding)
    min_x, min_y, max_x, max_y = bounds
    width = max(1, int(math.ceil((max_x - min_x) * scale)))
    height = max(1, int(math.ceil((max_y - min_y) * scale)))

    image = np.full((height, width, 3), 255, dtype=np.uint8)
    draw_segments(image, ransac, bounds, scale, (0, 185, 255), 1, False)
    draw_segments(image, hypothesis, bounds, scale, (255, 170, 0), 1, False)
    draw_segments(image, selected, bounds, scale, (0, 0, 220), 2, True)
    cv2.putText(
        image,
        "orange=RANSAC lines  blue=hypothesis segments  red=ILP selected floorplan",
        (18, 30),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65,
        (30, 30, 30),
        2,
        cv2.LINE_AA,
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "vecim_floorplan_preview.png"
    cv2.imencode(".png", image)[1].tofile(str(path))
    return path


def write_layered_dxf(scene_dir: Path, out_dir: Path) -> Path:
    layers = {
        "RANSAC_LINES": read_segments(scene_dir / "2dsegments"),
        "HYPOTHESIS_SEGMENTS": read_segments(scene_dir / "segments_initial"),
        "ILP_SELECTED_FLOORPLAN": read_segments(scene_dir / "floorplan"),
    }
    lines = ["0", "SECTION", "2", "ENTITIES"]
    for layer, segments in layers.items():
        for x0, y0, x1, y1 in segments:
            lines.extend(
                [
                    "0",
                    "LINE",
                    "8",
                    layer,
                    "10",
                    f"{x0:.8f}",
                    "20",
                    f"{y0:.8f}",
                    "30",
                    "0.0",
                    "11",
                    f"{x1:.8f}",
                    "21",
                    f"{y1:.8f}",
                    "31",
                    "0.0",
                ]
            )
    lines.extend(["0", "ENDSEC", "0", "EOF"])
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "vecim_floorplan_layers.dxf"
    path.write_text("\n".join(lines), encoding="ascii")
    return path


def write_final_dxf(scene_dir: Path, out_dir: Path) -> Path:
    segments = read_segments(scene_dir / "floorplan")
    lines = ["0", "SECTION", "2", "ENTITIES"]
    for x0, y0, x1, y1 in segments:
        lines.extend(
            [
                "0",
                "LINE",
                "8",
                "FLOORPLAN_WIREFRAME",
                "10",
                f"{x0:.8f}",
                "20",
                f"{y0:.8f}",
                "30",
                "0.0",
                "11",
                f"{x1:.8f}",
                "21",
                f"{y1:.8f}",
                "31",
                "0.0",
            ]
        )
    lines.extend(["0", "ENDSEC", "0", "EOF"])
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "floorplan_wireframe.dxf"
    path.write_text("\n".join(lines), encoding="ascii")
    return path


def write_final_svg(scene_dir: Path, out_dir: Path, padding: float) -> Path:
    segments = read_segments(scene_dir / "floorplan")
    bounds = bounds_for([segments], padding)
    min_x, min_y, max_x, max_y = bounds
    width = max(max_x - min_x, 1.0)
    height = max(max_y - min_y, 1.0)
    stroke = max(min(width, height) * 0.0025, 0.015)
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'viewBox="{min_x:.6f} {-max_y:.6f} {width:.6f} {height:.6f}">'
        ),
        '<rect width="100%" height="100%" fill="white"/>',
        '<g stroke="black" stroke-linecap="round" fill="none">',
    ]
    for x0, y0, x1, y1 in segments:
        parts.append(
            f'<line x1="{x0:.6f}" y1="{-y0:.6f}" x2="{x1:.6f}" y2="{-y1:.6f}" '
            f'stroke-width="{stroke:.6f}"/>'
        )
    parts.extend(["</g>", "</svg>"])
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "floorplan_wireframe.svg"
    path.write_text("\n".join(parts), encoding="utf-8")
    return path


def write_segments_json(scene_dir: Path, out_dir: Path) -> Path:
    selected = read_segments(scene_dir / "floorplan")
    data = {
        "unit": "meter",
        "source": "VecIM floorplan ILP selected segments",
        "segments": [
            {
                "id": idx,
                "type": "LINE",
                "layer": "FLOORPLAN_WIREFRAME",
                "p0": [round(x0, 8), round(y0, 8)],
                "p1": [round(x1, 8), round(y1, 8)],
                "length": round(segment_length(seg), 8),
                "angle_deg": round(math.degrees(math.atan2(y1 - y0, x1 - x0)), 8),
            }
            for idx, seg in enumerate(selected)
            for x0, y0, x1, y1 in [seg]
        ],
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "floorplan_wireframe.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def parse_vecim_log(log_text: str) -> dict[str, Any]:
    patterns = {
        "loaded_facade_points": r"Load\s+(\d+)\s+facade points",
        "detected_planes": r"(\d+)\s+detected planes",
        "projection_lines": r"(\d+)\s+lines are generated",
        "ransac_seconds": r"Facade detection and projection time:\s+([0-9.]+)s",
        "hypothesis_segments": r"Generate\s+(\d+)\s+hypothesis segments",
        "intersecting_points": r"hypothesis segments,\s+(\d+)\s+intersecting points",
        "selected_segments": r"(\d+)\s+segments are selected",
        "ilp_seconds": r"Optimization Time:\s+([0-9.]+)s",
        "vecim_total_seconds": r"Total time:\s+([0-9.]+)s",
    }
    out: dict[str, Any] = {}
    for key, pattern in patterns.items():
        match = re.search(pattern, log_text)
        if not match:
            continue
        value = match.group(1)
        out[key] = float(value) if "." in value else int(value)
    return out


def export_results(scene_dir: Path, out_dir: Path, scale: float, padding: float, log_text: str = "") -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    ransac = read_segments(scene_dir / "2dsegments")
    hypothesis = read_segments(scene_dir / "segments_initial")
    selected = read_segments(scene_dir / "floorplan")
    preview = write_preview_png(scene_dir, out_dir, scale, padding)
    layered_dxf = write_layered_dxf(scene_dir, out_dir)
    final_dxf = write_final_dxf(scene_dir, out_dir)
    final_svg = write_final_svg(scene_dir, out_dir, padding)
    final_json = write_segments_json(scene_dir, out_dir)
    summary = {
        "scene_dir": str(scene_dir),
        "preview_png": str(preview),
        "dxf": str(final_dxf),
        "final_dxf": str(final_dxf),
        "final_svg": str(final_svg),
        "final_json": str(final_json),
        "layered_dxf": str(layered_dxf),
        "log_metrics": parse_vecim_log(log_text),
        "layers": {
            "ransac_lines": segment_stats(ransac),
            "hypothesis_segments": segment_stats(hypothesis),
            "selected_floorplan": segment_stats(selected),
        },
    }
    summary_path = out_dir / "vecim_floorplan_summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    summary["summary_json"] = str(summary_path)
    return summary
