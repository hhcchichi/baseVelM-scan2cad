from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import open3d as o3d


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_json(path: Path, data: dict[str, Any]) -> None:
    ensure_dir(path.parent)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def ensure_normals(cloud: o3d.geometry.PointCloud, radius: float, max_nn: int) -> None:
    if not cloud.has_normals():
        cloud.estimate_normals(search_param=o3d.geometry.KDTreeSearchParamHybrid(radius=radius, max_nn=max_nn))
    cloud.normalize_normals()


def make_cloud(points: np.ndarray, normals: np.ndarray) -> o3d.geometry.PointCloud:
    cloud = o3d.geometry.PointCloud()
    cloud.points = o3d.utility.Vector3dVector(points)
    cloud.normals = o3d.utility.Vector3dVector(normals)
    return cloud


def write_ply_xyz_normals(path: Path, points: np.ndarray, normals: np.ndarray) -> None:
    ensure_dir(path.parent)
    if len(points) == 0:
        path.write_text(
            "\n".join(
                [
                    "ply",
                    "format ascii 1.0",
                    "element vertex 0",
                    "property float x",
                    "property float y",
                    "property float z",
                    "property float nx",
                    "property float ny",
                    "property float nz",
                    "end_header",
                    "",
                ]
            ),
            encoding="ascii",
        )
        return

    data = np.empty(
        len(points),
        dtype=[("x", "<f4"), ("y", "<f4"), ("z", "<f4"), ("nx", "<f4"), ("ny", "<f4"), ("nz", "<f4")],
    )
    data["x"] = points[:, 0].astype(np.float32)
    data["y"] = points[:, 1].astype(np.float32)
    data["z"] = points[:, 2].astype(np.float32)
    data["nx"] = normals[:, 0].astype(np.float32)
    data["ny"] = normals[:, 1].astype(np.float32)
    data["nz"] = normals[:, 2].astype(np.float32)
    header = (
        "ply\n"
        "format binary_little_endian 1.0\n"
        f"element vertex {len(points)}\n"
        "property float x\n"
        "property float y\n"
        "property float z\n"
        "property float nx\n"
        "property float ny\n"
        "property float nz\n"
        "end_header\n"
    ).encode("ascii")
    with path.open("wb") as f:
        f.write(header)
        data.tofile(f)


def filter_top_only_beams(
    points: np.ndarray,
    candidate_mask: np.ndarray,
    z_low: float,
    z_high: float,
    cfg: dict[str, Any],
) -> tuple[np.ndarray, dict[str, Any]]:
    idx = np.flatnonzero(candidate_mask)
    if idx.size == 0:
        return candidate_mask, {"enabled": bool(cfg.get("enabled", True)), "removed": 0}

    pts = points[idx]
    grid = float(cfg["grid_size"])
    xy_min = pts[:, :2].min(axis=0)
    cols = np.floor((pts[:, 0] - xy_min[0]) / grid).astype(np.int64)
    rows = np.floor((pts[:, 1] - xy_min[1]) / grid).astype(np.int64)
    n_cols = int(cols.max()) + 1
    linear = rows * n_cols + cols
    unique, inverse = np.unique(linear, return_inverse=True)
    cell_count = np.bincount(inverse, minlength=unique.size)

    z = pts[:, 2]
    z_span = max(float(z_high - z_low), 1e-6)
    low_limit = z_low + z_span * float(cfg["low_height_ratio"])
    mid_limit = z_low + z_span * float(cfg["mid_height_ratio"])

    z_min = np.full(unique.size, np.inf, dtype=np.float64)
    z_max = np.full(unique.size, -np.inf, dtype=np.float64)
    np.minimum.at(z_min, inverse, z)
    np.maximum.at(z_max, inverse, z)
    low_count = np.bincount(inverse, weights=(z <= low_limit).astype(np.int32), minlength=unique.size)
    mid_count = np.bincount(
        inverse,
        weights=((z > low_limit) & (z <= mid_limit)).astype(np.int32),
        minlength=unique.size,
    )
    high_count = np.bincount(inverse, weights=(z > mid_limit).astype(np.int32), minlength=unique.size)

    vertical_span = z_max - z_min
    enough_points = cell_count >= int(cfg["min_cell_points"])
    low_support = low_count >= int(cfg["min_low_points"])
    mid_support = mid_count >= int(cfg["min_mid_points"])
    high_support = high_count >= int(cfg["min_high_points"])
    high_ratio = high_count / np.maximum(cell_count, 1)

    top_only = (
        enough_points
        & high_support
        & (~low_support)
        & (~mid_support)
        & (z_min >= mid_limit)
        & (vertical_span <= float(cfg["max_top_only_span"]))
        & (high_ratio >= float(cfg["high_dominance_ratio"]))
    )
    keep_cell = ~top_only
    filtered = np.zeros_like(candidate_mask, dtype=bool)
    filtered[idx[keep_cell[inverse]]] = True
    return filtered, {
        "enabled": True,
        "mode": "remove_top_only_beam_cells",
        "grid_size": grid,
        "candidate_before": int(candidate_mask.sum()),
        "candidate_after": int(filtered.sum()),
        "removed": int(candidate_mask.sum() - filtered.sum()),
        "cell_count": int(unique.size),
        "kept_cell_count": int(keep_cell.sum()),
        "removed_cell_count": int(top_only.sum()),
        "low_limit": float(low_limit),
        "mid_limit": float(mid_limit),
    }


def downsample_mask(mask: np.ndarray, limit: int, seed: int) -> np.ndarray:
    idx = np.flatnonzero(mask)
    if limit <= 0 or idx.size <= limit:
        return mask
    rng = np.random.default_rng(seed)
    keep = rng.choice(idx, size=limit, replace=False)
    out = np.zeros_like(mask, dtype=bool)
    out[keep] = True
    return out


def write_vecim_config(path: Path, cfg: dict[str, Any]) -> None:
    p = cfg["vecim_params"]
    text = f"""<?xml version="1.0" encoding="utf-8"?>
<file>
  <facadename>facade.ply</facadename>
  <floorname>floor.ply</floorname>
  <ceilingname>ceiling.ply</ceilingname>
  <cylindername>cylinder.ply</cylindername>
</file>
<fheight>
  <enabled>false</enabled>
  <top>153.407</top>
  <bottom>150.597</bottom>
</fheight>
<facade>
  <enabled>true</enabled>
  <ransac>
    <min_points>{int(p["facade_ransac_min_points"])}</min_points>
    <epsilon>{float(p["facade_ransac_epsilon"]):.6g}</epsilon>
    <normal_threshold>{float(p["facade_ransac_normal_threshold"]):.6g}</normal_threshold>
    <cluster_epsilon>{float(p["facade_ransac_cluster_epsilon"]):.6g}</cluster_epsilon>
    <probability>{float(p["facade_ransac_probability"]):.6g}</probability>
    <cos_angle>{float(p["facade_ransac_cos_angle"]):.6g}</cos_angle>
    <angle>{float(p["facade_ransac_angle"]):.6g}</angle>
  </ransac>
  <regularize>
    <extend_ratio>{float(p["regularize_extend_ratio"]):.6g}</extend_ratio>
    <angle_thred>{float(p["regularize_angle_thred"]):.6g}</angle_thred>
    <num_thred>{float(p["regularize_num_thred"]):.6g}</num_thred>
  </regularize>
  <segment>
    <lamda_data_fitting>{float(p["lambda_data_fitting"]):.6g}</lamda_data_fitting>
    <lamda_model_coverage>{float(p["lambda_model_coverage"]):.6g}</lamda_model_coverage>
    <lamda_model_complxity>{float(p["lambda_model_complexity"]):.6g}</lamda_model_complxity>
    <alpha>{float(p["segment_alpha"]):.6g}</alpha>
  </segment>
  <height>
    <lamda_data_fitting>{float(p["height_lambda_data_fitting"]):.6g}</lamda_data_fitting>
    <lamda_model_coverage>{float(p["height_lambda_model_coverage"]):.6g}</lamda_model_coverage>
    <lamda_model_complexity>{float(p["height_lambda_model_complexity"]):.6g}</lamda_model_complexity>
  </height>
  <ratio>0.40</ratio>
  <density>0.01</density>
  <ceiling_detection>false</ceiling_detection>
</facade>
<ceiling_floor>false</ceiling_floor>
<ceiling>
  <enabled>true</enabled>
  <ransac>
    <min_points>10000</min_points>
    <epsilon>0.05</epsilon>
    <normal_threshold>0.90</normal_threshold>
    <cluster_epsilon>1.0</cluster_epsilon>
    <probability>0.001</probability>
    <cos_angle>0.996</cos_angle>
  </ransac>
  <regularize><dis_thred>0.15</dis_thred></regularize>
</ceiling>
<floor>
  <enabled>true</enabled>
  <ransac>
    <min_points>100000</min_points>
    <epsilon>0.05</epsilon>
    <normal_threshold>0.90</normal_threshold>
    <cluster_epsilon>1.0</cluster_epsilon>
    <probability>0.001</probability>
    <cos_angle>0.996</cos_angle>
  </ransac>
  <ransac2>
    <min_points>30000</min_points>
    <epsilon>0.05</epsilon>
    <normal_threshold>0.90</normal_threshold>
    <cluster_epsilon>1.0</cluster_epsilon>
    <probability>0.001</probability>
    <cos_angle>0.996</cos_angle>
  </ransac2>
  <regularize><dis_thred>0.5</dis_thred></regularize>
</floor>
<arr>
  <step>0.05</step>
  <extend>0.1</extend>
  <mrf><use_swap>true</use_swap><balance>0.2</balance><iterations>40</iterations></mrf>
</arr>
<cylinder>
  <enabled>true</enabled>
  <ransac>
    <min_points>50000</min_points>
    <epsilon>0.05</epsilon>
    <normal_threshold>0.90</normal_threshold>
    <cluster_epsilon>1.0</cluster_epsilon>
    <probability>0.001</probability>
    <cos_angle>0.08</cos_angle>
  </ransac>
  <regularize><cylinder_r>0.65</cylinder_r></regularize>
</cylinder>
<merge>false</merge>
"""
    path.write_text(text, encoding="utf-8")


def prepare_scene(cfg: dict[str, Any], scene_dir: Path) -> dict[str, Any]:
    prep = cfg["preprocess"]
    beam = cfg["beam_filter"]
    ensure_dir(scene_dir)

    input_cloud = Path(cfg["input_cloud"])
    cloud = o3d.io.read_point_cloud(str(input_cloud))
    original_count = len(cloud.points)
    if original_count == 0:
        raise RuntimeError(f"Empty point cloud: {input_cloud}")

    ensure_normals(cloud, float(prep["normal_radius"]), int(prep["normal_max_nn"]))
    if float(prep["voxel_size"]) > 0:
        cloud = cloud.voxel_down_sample(float(prep["voxel_size"]))
        ensure_normals(cloud, float(prep["normal_radius"]), int(prep["normal_max_nn"]))

    points = np.asarray(cloud.points, dtype=np.float64)
    normals = np.asarray(cloud.normals, dtype=np.float64)
    finite = np.isfinite(points).all(axis=1) & np.isfinite(normals).all(axis=1)
    points = points[finite]
    normals = normals[finite]

    z = points[:, 2]
    nz = np.abs(normals[:, 2])
    z_low, z_high = np.percentile(z, [float(prep["z_low_percentile"]), float(prep["z_high_percentile"])])

    facade_raw = (nz <= float(prep["normal_z_max"])) & (z >= z_low) & (z <= z_high)
    if bool(beam.get("enabled", True)):
        facade_mask, beam_report = filter_top_only_beams(points, facade_raw, float(z_low), float(z_high), beam)
    else:
        facade_mask = facade_raw
        beam_report = {"enabled": False, "candidate_before": int(facade_raw.sum()), "candidate_after": int(facade_raw.sum()), "removed": 0}

    facade_mask = downsample_mask(facade_mask, int(prep.get("max_facade_points", 0)), int(prep.get("seed", 7)))
    horizontal_mask = nz >= float(prep["floor_ceiling_normal_z_min"])
    z_median = float(np.median(z))
    floor_mask = horizontal_mask & (z <= z_median)
    ceiling_mask = horizontal_mask & (z > z_median)

    write_ply_xyz_normals(scene_dir / "facade.ply", points[facade_mask], normals[facade_mask])
    write_ply_xyz_normals(scene_dir / "floor.ply", points[floor_mask], normals[floor_mask])
    write_ply_xyz_normals(scene_dir / "ceiling.ply", points[ceiling_mask], normals[ceiling_mask])
    write_ply_xyz_normals(scene_dir / "cylinder.ply", np.empty((0, 3), dtype=np.float64), np.empty((0, 3), dtype=np.float64))
    write_vecim_config(scene_dir / "config_modeling.xml", cfg)

    report = {
        "input_cloud": str(input_cloud),
        "original_points": int(original_count),
        "voxel_size": float(prep["voxel_size"]),
        "downsampled_points": int(len(points)),
        "z_low": float(z_low),
        "z_high": float(z_high),
        "normal_z_max": float(prep["normal_z_max"]),
        "facade_points_before_beam_filter": int(facade_raw.sum()),
        "facade_points": int(facade_mask.sum()),
        "beam_filter": beam_report,
        "floor_points": int(floor_mask.sum()),
        "ceiling_points": int(ceiling_mask.sum()),
        "vecim_params": cfg["vecim_params"],
    }
    write_json(scene_dir / "scene_prepare_report.json", report)
    return report

