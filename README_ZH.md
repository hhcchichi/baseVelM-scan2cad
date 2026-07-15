# VecIM Floorplan Pipeline 中文说明与调参指南

本文档面向接手项目的同事，说明本交付文件夹如何从原始室内点云生成可编辑的二维墙线框平面图，并说明每个文件夹的作用、核心算法目的、关键参数位置和调参方法。

交付目录：

```text
G:\scantobim\scantocad\deliver_vecim_floorplan_10ply
```

## 1. 项目定位

本项目是一套基于 VecIM 方法整理出来的点云到平面线框的交付工程。它的目标不是生成完整 IFC/BIM 模型，而是完成下面这条稳定的工程链路：

```text
原始室内点云
  -> 预处理和墙面候选点提取
  -> 生成 VecIM 所需语义输入
  -> RANSAC 检测竖向墙面平面
  -> 墙面投影为二维直线
  -> 生成候选墙线段
  -> ILP/整数规划选择最终墙线段
  -> 输出可编辑 DXF/SVG/JSON 线框结果
```

最终主要产物是：

```text
outputs/<run_name>/export/floorplan_wireframe.dxf
```

这个 DXF 是可编辑的 CAD 线框，不是图片。

## 2. VecIM 在这里具体是什么

VecIM 可以理解为一种“先检测建筑 primitive，再用优化方法选择最终结构线”的 Scan-to-BIM/Scan-to-CAD 方法。本工程只使用了其中和平面墙线重建相关的部分：

1. 从墙体候选点云中用 RANSAC 找竖向墙面平面。
2. 把每个墙面平面投影到 XY 平面，得到二维墙线。
3. 延长这些线并求交，生成大量候选短线段。
4. 对候选短线段建立优化问题。
5. 用 ILP/整数规划选择最合理的一组墙线。
6. 输出二维平面线框。

它对门洞、窗洞、扫描缺失有一定鲁棒性，因为它不是简单按栅格连续性找线，而是先找大尺度墙面平面，再通过候选线段和优化选择恢复结构。

## 3. 运行环境

### 3.1 Python 环境

本工程的 Python 层负责点云预处理、VecIM 场景准备、运行 C++ 求解器、结果导出。

依赖文件：

```text
requirements.txt
```

当前依赖：

```text
numpy
open3d
opencv-python
```

推荐使用当前已测试环境：

```text
G:\scantobim\scantocad\.conda\python.exe
```

安装依赖：

```powershell
cd G:\scantobim\scantocad\deliver_vecim_floorplan_10ply
python -m pip install -r requirements.txt
```

### 3.2 C++ 求解器

核心 VecIM 算法在 C++ 中，已提供可直接运行的二进制：

```text
bin\Facade.exe
```

同时提供运行所需 DLL：

```text
bin\basic.dll
bin\math.dll
bin\glog.dll
bin\gflags.dll
bin\gmp-10.dll
bin\mpfr-6.dll
```

如果二进制在新机器不能直接运行，可使用：

```text
scripts\build_vecim_windows.ps1
```

重新编译。C++ 依赖包括 CMake、CGAL、OpenCV、glog、GMP、MPFR、SCIP/Soplex、GCO 等。

## 4. 快速运行

### 4.1 自检交付目录

运行：

```powershell
cd G:\scantobim\scantocad\deliver_vecim_floorplan_10ply
G:\scantobim\scantocad\.conda\python.exe -B .\scripts\verify_delivery.py
```

期望输出：

```json
{
  "ok": true
}
```

如果 `missing_paths` 不为空，说明交付文件不完整。

如果 `missing_python_modules` 不为空，说明 Python 依赖没有安装。

### 4.2 运行默认 10.ply

默认输入写在：

```text
config\default_10ply.json
```

默认输入点云：

```text
G:\HuaFa\0325shiyan\0326shiyan\data\input\10.ply
```

运行：

```powershell
cd G:\scantobim\scantocad\deliver_vecim_floorplan_10ply
G:\scantobim\scantocad\.conda\python.exe -B .\run_pipeline.py
```

默认输出目录：

```text
outputs\scene_10ply_5_25_20_l3_03_beta_05
```

### 4.3 运行其他点云

```powershell
G:\scantobim\scantocad\.conda\python.exe -B .\run_pipeline.py `
  --input-cloud "G:\path\to\your_cloud.ply" `
  --run-name "your_scene_name"
```

支持 Open3D 可读取的点云格式，常用是 `.ply`、`.pcd`。

### 4.4 只做预处理，不跑 VecIM

用于快速检查 facade/floor/ceiling 输入是否合理：

```powershell
G:\scantobim\scantocad\.conda\python.exe -B .\run_pipeline.py `
  --run-name "debug_prepare_only" `
  --skip-vecim
```

### 4.5 复用已准备好的 scene，只重跑 VecIM

如果已经有 `outputs/<run_name>/scene/facade.ply` 等输入文件：

```powershell
G:\scantobim\scantocad\.conda\python.exe -B .\run_pipeline.py `
  --run-name "<run_name>" `
  --skip-prepare
```

## 5. 工程目录结构

```text
deliver_vecim_floorplan_10ply/
  run_pipeline.py
  requirements.txt
  README.md
  README_ZH.md
  ALGORITHM_NOTES.md
  HANDOFF_CHECKLIST.md
  SOURCE_INFO.txt

  config/
  src/
  scripts/
  bin/
  cpp/
  outputs/

  reference_scene_prepare_report_10ply.json
  reference_vecim_run_10ply.log
  reference_vecim_quick_overlay.png
  reference_vecim_quick_layers.dxf
```

### 5.1 根目录文件

#### `run_pipeline.py`

主入口。正常交付运行只需要调用这个文件。

职责：

1. 读取配置。
2. 调用 Python 预处理。
3. 调用 `bin\Facade.exe`。
4. 调用导出器输出 DXF/SVG/JSON/PNG。
5. 写入 `run_summary.json` 和 `vecim_run.log`。

#### `requirements.txt`

Python 依赖列表。

#### `README.md`

英文简要交付说明。

#### `README_ZH.md`

当前中文详细说明和调参指南。

#### `ALGORITHM_NOTES.md`

算法流程摘要，包含参考运行指标和 C++ 核心文件映射。

#### `HANDOFF_CHECKLIST.md`

交付验收清单，用于确认代码、二进制、配置、输出项是否齐全。

#### `SOURCE_INFO.txt`

VecIM 上游源码来源和 commit 信息。

### 5.2 `config/`

配置目录。

```text
config/
  default_10ply.json
  reference_config_modeling_5_25_20_l3_03_beta_05.xml
```

#### `default_10ply.json`

主配置文件。平时调参主要改这个文件。

它控制：

1. 输入点云路径。
2. 输出目录和 run name。
3. Python 预处理参数。
4. 梁/顶部竖向面过滤参数。
5. VecIM RANSAC 参数。
6. VecIM 规则化和 ILP 参数。
7. 导出图像比例。

#### `reference_config_modeling_*.xml`

历史参考运行的 VecIM XML 配置，仅用于对照。

实际每次运行时，Python 会根据 `default_10ply.json` 自动生成：

```text
outputs/<run_name>/scene/config_modeling.xml
```

不要直接手改 reference XML 来调参。

### 5.3 `src/`

Python 工程代码。

```text
src/
  __init__.py
  pipeline.py
  scene_preparer.py
  exporter.py
```

#### `src/pipeline.py`

完整流程编排。

关键函数：

```python
run_pipeline()
run_vecim()
read_latest_vecim_log()
```

职责：

1. 解析配置。
2. 建立输出目录。
3. 写入 `resolved_config.json`。
4. 调用 `prepare_scene()`。
5. 调用 `Facade.exe`。
6. 收集 VecIM log。
7. 调用 `export_results()`。
8. 写入 `run_summary.json`。

重要设计：

默认是严格模式。如果 `Facade.exe` 返回非 0，或者完整运行后没有最终线段，程序返回失败，避免空 DXF 被误判为成功。

如果确实要调试失败中间态，可加：

```powershell
--allow-failed-vecim-export
```

#### `src/scene_preparer.py`

从原始点云生成 VecIM 需要的输入文件。

主要输出：

```text
scene/facade.ply
scene/floor.ply
scene/ceiling.ply
scene/cylinder.ply
scene/config_modeling.xml
scene/scene_prepare_report.json
```

核心步骤：

1. 读取点云。
2. 如果点云没有 normals，则估计 normals。
3. voxel downsample。
4. 删除非有限值点。
5. 根据 normal 和 z 分位数提取 facade candidates。
6. 根据 normal.z 区分 floor/ceiling candidates。
7. 用 top-only beam filter 去掉只出现在顶部的竖向梁侧面。
8. 写 VecIM XML 配置。

#### `src/exporter.py`

读取 VecIM 输出的文本文件并导出可读结果。

输入：

```text
scene/2dsegments
scene/segments_initial
scene/floorplan
```

输出：

```text
export/floorplan_wireframe.dxf
export/floorplan_wireframe.svg
export/floorplan_wireframe.json
export/vecim_floorplan_layers.dxf
export/vecim_floorplan_preview.png
export/vecim_floorplan_summary.json
```

注意：

VecIM 文本文件每行格式是：

```text
x0 x1 y0 y1
```

导出器会转换成 CAD 常规线段：

```text
(x0, y0) -> (x1, y1)
```

### 5.4 `scripts/`

辅助脚本。

```text
scripts/
  run_10ply.py
  verify_delivery.py
  build_vecim_windows.ps1
```

#### `run_10ply.py`

历史兼容入口，本质上也是调用 `src.pipeline.main()`。

新同事优先使用根目录：

```text
run_pipeline.py
```

#### `verify_delivery.py`

检查交付目录是否完整。

检查内容：

1. 必要 Python 文件是否存在。
2. 必要 C++ 核心文件是否存在。
3. `bin\Facade.exe` 是否存在。
4. 配置文件是否可读取。
5. Python 依赖是否可 import。

#### `build_vecim_windows.ps1`

Windows 下重编译 C++ VecIM 的辅助脚本。

用法：

```powershell
.\scripts\build_vecim_windows.ps1 -VcpkgRoot "G:\vcpkg"
```

### 5.5 `bin/`

C++ 求解器和运行 DLL。

```text
bin/
  Facade.exe
  basic.dll
  math.dll
  glog.dll
  gflags.dll
  gmp-10.dll
  mpfr-6.dll
```

如果 `Facade.exe` 无法运行，常见原因：

1. DLL 缺失。
2. Visual C++ runtime 缺失。
3. 机器架构不一致。
4. 路径含特殊权限问题。

### 5.6 `cpp/`

VecIM C++ 源码。

主要目录：

```text
cpp/
  VecIM_core/
    Facade/
    basic/
    math/
    3rd_party/
    3rd_scip/
    3rd_soplex/
```

重点文件：

```text
cpp/VecIM_core/Facade/main.cpp
cpp/VecIM_core/Facade/ransac_detection.cpp
cpp/VecIM_core/Facade/hypothesis_generator.cpp
cpp/VecIM_core/Facade/segment_selection.cpp
cpp/VecIM_core/Facade/base.h
```

#### `Facade/main.cpp`

C++ 求解器入口。

主要做：

1. 读取 `config_modeling.xml`。
2. 读取 `facade.ply` 等输入。
3. 运行 facade detection。
4. 生成投影线。
5. 生成候选线段。
6. 运行 segment selection。
7. 输出中间和最终文本文件。

#### `Facade/ransac_detection.cpp`

RANSAC 平面检测和墙面投影线生成。

这是影响“墙面有没有被找到”的关键位置。

对应输出：

```text
scene/2dsegments
```

#### `Facade/hypothesis_generator.cpp`

候选墙线段生成。

主要做：

1. 延长投影线。
2. 求交点。
3. 用交点切分成候选短线段。
4. 形成待 ILP 选择的 candidate segments。

对应输出：

```text
scene/segments_initial
```

#### `Facade/segment_selection.cpp`

ILP/整数规划选线。

主要做：

1. 给候选线段算数据支撑。
2. 给候选线段算覆盖程度。
3. 加模型复杂度惩罚。
4. 解优化问题。
5. 输出最终 floorplan。

对应输出：

```text
scene/floorplan
```

### 5.7 `outputs/`

运行输出目录。

每次运行生成一个子目录：

```text
outputs/<run_name>/
```

建议每次测试使用不同 `--run-name`，避免覆盖结果。

## 6. 完整输出说明

一次完整运行后，目录形态如下：

```text
outputs/<run_name>/
  resolved_config.json
  run_summary.json
  vecim_run.log

  scene/
    facade.ply
    floor.ply
    ceiling.ply
    cylinder.ply
    config_modeling.xml
    scene_prepare_report.json
    2dsegments
    segments_initial
    floorplan

  export/
    floorplan_wireframe.dxf
    floorplan_wireframe.svg
    floorplan_wireframe.json
    vecim_floorplan_layers.dxf
    vecim_floorplan_preview.png
    vecim_floorplan_summary.json
```

### 6.1 `resolved_config.json`

运行时解析后的配置，包括绝对路径。

调试时先看它，确认输入点云、输出目录、exe 路径是否正确。

### 6.2 `run_summary.json`

整体运行统计，包括：

1. 输入点云路径。
2. 预处理点数。
3. facade 点数。
4. beam filter 去除点数。
5. VecIM 返回码。
6. VecIM 耗时。
7. 导出文件路径。
8. 各层线段数量。

### 6.3 `vecim_run.log`

C++ VecIM 的运行日志。

重点看：

```text
Load xxx facade points
xx detected planes
xx lines are generated
Generate xxx hypothesis segments
xxx segments are selected
Facade detection and projection time
Optimization Time
Total time
```

如果日志只停在 `Config file loaded`，说明 C++ 还在 RANSAC 前段计算，或者被中断。

### 6.4 `scene/facade.ply`

墙面候选点云。

这是最关键的中间结果之一。很多错误都可以从它判断：

1. 如果墙缺了，后面一定找不到墙线。
2. 如果家具、梁、杂物太多，后面容易出错线。
3. 如果柱子没有进入 facade，后面也不会有柱子线。

### 6.5 `scene/2dsegments`

RANSAC 检测到的墙面平面投影线。

如果这一步不对，说明问题主要在：

1. facade 点云质量。
2. RANSAC 参数。
3. 点云尺度或坐标异常。

### 6.6 `scene/segments_initial`

由投影线求交后生成的候选线段。

如果 `2dsegments` 基本对，但 `segments_initial` 很乱，问题在：

1. 交点过多。
2. 投影线过长。
3. 线太密导致候选爆炸。
4. 后续 ILP 压力变大。

### 6.7 `scene/floorplan`

最终被选择的线框结果。

这个文件会被导出成最终 DXF/SVG/JSON。

### 6.8 `export/floorplan_wireframe.dxf`

最终 CAD 线框结果。

图层：

```text
FLOORPLAN_WIREFRAME
```

### 6.9 `export/vecim_floorplan_layers.dxf`

调试用分层 DXF。

图层包括：

```text
RANSAC_LINES
HYPOTHESIS_SEGMENTS
ILP_SELECTED_FLOORPLAN
```

这个文件适合定位错误发生在哪个阶段。

### 6.10 `export/vecim_floorplan_preview.png`

快速预览图。

颜色含义：

```text
orange = RANSAC projection lines
blue   = hypothesis segments
red    = final selected floorplan
```

## 7. 算法流程详解

### 7.1 点云读取

位置：

```text
src/scene_preparer.py
```

使用 Open3D：

```python
o3d.io.read_point_cloud(...)
```

输入至少需要有 XYZ。

如果点云有 RGB，本流程不会依赖 RGB。

如果点云没有 normal，会自动估计。

### 7.2 法向估计

位置：

```text
src/scene_preparer.py
ensure_normals()
```

参数：

```json
"normal_radius": 0.15,
"normal_max_nn": 30
```

目的：

1. 判断哪些点属于竖向墙面候选。
2. 判断哪些点属于 floor/ceiling。
3. 给 VecIM 输入提供 normal 字段。

基本判断逻辑：

墙面通常是竖直面，所以墙面法向应接近水平，即 `abs(normal.z)` 较小。

地面/天花通常是水平面，所以法向接近 Z 轴，即 `abs(normal.z)` 较大。

### 7.3 Voxel downsample

位置：

```text
src/scene_preparer.py
prepare_scene()
```

参数：

```json
"voxel_size": 0.03
```

目的：

1. 降低点数。
2. 提高 RANSAC 速度。
3. 降低局部重复扫描点对支撑项的过强影响。

注意：

voxel 太大，薄墙侧面、门垛、柱边细节会丢。

voxel 太小，RANSAC 会慢，噪声也更多。

### 7.4 facade 候选点提取

位置：

```text
src/scene_preparer.py
prepare_scene()
```

核心条件：

```text
abs(normal.z) <= normal_z_max
z_low <= z <= z_high
```

配置：

```json
"normal_z_max": 0.35,
"z_low_percentile": 2.0,
"z_high_percentile": 98.0
```

目的：

从完整点云中提取竖向墙面候选，减少 floor、ceiling、离群高低点对后续 RANSAC 的影响。

效果：

1. 保留墙体、柱子、门垛等竖向结构。
2. 去掉地面、天花、极低/极高异常点。
3. 但家具竖面也可能被保留，这是后续需要调参处理的主要来源之一。

### 7.5 floor/ceiling 候选提取

位置：

```text
src/scene_preparer.py
prepare_scene()
```

配置：

```json
"floor_ceiling_normal_z_min": 0.82
```

逻辑：

1. `abs(normal.z) >= floor_ceiling_normal_z_min` 的点认为是水平面候选。
2. 按 z 中位数拆成 floor 和 ceiling。

本工程主要做 floorplan，floor/ceiling 不是当前线框提取的核心，但 VecIM 输入结构需要这些文件。

### 7.6 top-only beam side filter

位置：

```text
src/scene_preparer.py
filter_top_only_beams()
```

配置：

```json
"beam_filter": {
  "enabled": true,
  "grid_size": 0.25,
  "max_top_only_span": 1.10,
  "high_dominance_ratio": 0.80,
  "min_cell_points": 6,
  "min_low_points": 1,
  "min_mid_points": 1,
  "min_high_points": 1,
  "low_height_ratio": 0.35,
  "mid_height_ratio": 0.70
}
```

目的：

去掉只出现在顶部的短竖向面，例如梁侧面或顶部构件侧面。

为什么需要这一步：

室内点云中，梁的侧面也是竖向面，normal 也接近水平。如果直接进入 facade，会被 VecIM 当成墙面 primitive，后续可能生成错误墙线。

基本逻辑：

1. 对 facade 候选点建 XY 栅格。
2. 每个栅格统计低/中/高三个高度段的点数。
3. 如果某个格子主要只有高处支撑，没有低/中高度支撑，且竖向跨度有限，则认为是 top-only beam side。
4. 从 facade 候选点中移除。

注意：

这个过滤器是为了去梁，但不能过强。门垛或矮墙局部可能不完全到顶，如果参数太激进，可能误删细节。

### 7.7 写 VecIM 输入

位置：

```text
src/scene_preparer.py
write_vecim_config()
write_ply_xyz_normals()
```

输出：

```text
scene/facade.ply
scene/floor.ply
scene/ceiling.ply
scene/cylinder.ply
scene/config_modeling.xml
```

VecIM 需要 PLY 中包含：

```text
x y z nx ny nz
```

### 7.8 VecIM RANSAC 墙面平面检测

位置：

```text
cpp/VecIM_core/Facade/ransac_detection.cpp
```

配置来自：

```json
"vecim_params": {
  "facade_ransac_min_points": 1000,
  "facade_ransac_epsilon": 0.02,
  "facade_ransac_normal_threshold": 0.90,
  "facade_ransac_cluster_epsilon": 0.50,
  "facade_ransac_probability": 0.001,
  "facade_ransac_cos_angle": 0.08,
  "facade_ransac_angle": 5.0
}
```

目的：

从 facade 点云中找出一批墙面平面 primitive。

RANSAC 的特点：

1. 对离群点有鲁棒性。
2. 倾向于先找到点数多、支撑强的大平面。
3. 小平面、窄面、薄墙侧面容易被大平面和噪声淹没。
4. 参数太宽会合并杂面；参数太严会碎片化或漏面。

输出：

```text
scene/2dsegments
```

这里的 `2dsegments` 本质是墙面平面投影到 XY 后的二维线。

### 7.9 线方向规则化

位置：

```text
cpp/VecIM_core/Facade/ransac_detection.cpp
```

相关参数：

```json
"facade_ransac_angle": 5.0
```

目的：

对检测到的墙面平面方向做一定规则化，增强平行/垂直关系。

作用：

1. 减少同一主方向墙线因为噪声出现轻微角度偏差。
2. 帮助后续求交和候选线段生成。
3. 但过强规则化可能破坏真实斜墙。

### 7.10 候选线段生成

位置：

```text
cpp/VecIM_core/Facade/hypothesis_generator.cpp
```

输入：

```text
scene/2dsegments
```

输出：

```text
scene/segments_initial
```

算法目的：

1. 将检测到的二维墙线延长。
2. 计算墙线之间的交点。
3. 用交点把长线切成许多短候选线段。
4. 让 ILP 在这些候选线段中做选择。

如果这一步候选过多，后面 ILP 可能慢或者选择混乱。

如果这一步候选过少，说明 RANSAC 检测到的线不够，后面也补不回来。

### 7.11 ILP 线段选择

位置：

```text
cpp/VecIM_core/Facade/segment_selection.cpp
```

输入：

```text
scene/segments_initial
```

输出：

```text
scene/floorplan
```

核心思想：

从大量候选短线段里，选择一组最合理的线段，使它们既能解释点云，又不过于复杂。

主要能量项：

1. 数据拟合项：线段附近有多少点云支撑。
2. 覆盖项：线段对点云覆盖是否充分。
3. 复杂度惩罚：防止选出过多短碎线。

相关参数：

```json
"lambda_data_fitting": 0.50,
"lambda_model_coverage": 0.20,
"lambda_model_complexity": 0.30,
"segment_alpha": 15.0
```

调参重点：

`lambda_model_complexity` 越大，结果越简洁，但容易丢小结构。

`lambda_model_complexity` 越小，结果越完整，但可能多出噪声线和碎线。

### 7.12 结果导出

位置：

```text
src/exporter.py
```

目的：

将 VecIM 原始文本结果导出成同事更容易使用的格式：

1. DXF：CAD 可编辑。
2. SVG：浏览器可快速查看。
3. JSON：后续程序处理。
4. PNG：调试预览。

## 8. 配置文件完整说明

配置文件：

```text
config/default_10ply.json
```

建议新场景不要直接覆盖默认文件，而是复制一份：

```text
config/my_scene.json
```

然后运行：

```powershell
G:\scantobim\scantocad\.conda\python.exe -B .\run_pipeline.py `
  --config .\config\my_scene.json
```

### 8.1 顶层参数

#### `input_cloud`

输入点云路径。

示例：

```json
"input_cloud": "G:\\HuaFa\\0325shiyan\\0326shiyan\\data\\input\\10.ply"
```

#### `output_root`

输出根目录。

默认：

```json
"output_root": "outputs"
```

#### `run_name`

当前运行名称。

输出目录会变成：

```text
outputs/<run_name>
```

建议每次调参都改一个新 run name，例如：

```json
"run_name": "input2_eps002_lam03"
```

#### `vecim_exe`

VecIM 求解器路径。

默认：

```json
"vecim_exe": "bin\\Facade.exe"
```

一般不需要改。

## 9. 预处理参数调参

### 9.1 `preprocess.voxel_size`

默认：

```json
"voxel_size": 0.03
```

作用：

控制点云降采样粒度，单位米。

调大：

1. 点数减少。
2. 运行更快。
3. 噪声减少。
4. 细节更容易丢失，尤其是薄墙侧面、门垛、柱边。

调小：

1. 细节保留更好。
2. RANSAC 更慢。
3. 杂点和家具竖面影响更大。

建议范围：

```text
0.02 - 0.06
```

调参建议：

| 现象 | 建议 |
|---|---|
| 薄墙侧面丢失 | 降到 0.02 或 0.025 |
| 运行太慢 | 升到 0.04 或 0.05 |
| 噪声线很多 | 先试 0.04，再配合提高 RANSAC min_points |

### 9.2 `preprocess.normal_radius`

默认：

```json
"normal_radius": 0.15
```

作用：

Open3D 法向估计半径。

调大：

1. normal 更平滑。
2. 对噪声更稳。
3. 小结构法向可能被周围大平面带偏。

调小：

1. 小结构保留更敏感。
2. normal 更容易受噪声影响。

建议范围：

```text
0.08 - 0.20
```

调参建议：

| 现象 | 建议 |
|---|---|
| 门垛、柱边、窄面进不了 facade | 试 0.10 或 0.12 |
| facade 中家具杂面很多 | 试 0.15 或 0.18 |

### 9.3 `preprocess.normal_max_nn`

默认：

```json
"normal_max_nn": 30
```

作用：

法向估计最多使用的邻域点数量。

一般不优先调。点云特别稀疏时可降低到 20，点云很密且噪声多时可提高到 50。

### 9.4 `preprocess.normal_z_max`

默认：

```json
"normal_z_max": 0.35
```

作用：

判断 facade 候选点。保留满足：

```text
abs(normal.z) <= normal_z_max
```

的点。

调大：

1. 保留更多竖向或接近竖向的点。
2. 可能引入倾斜家具、杂物、斜面。

调小：

1. facade 更纯。
2. 可能丢掉粗糙墙面、窄面、法向估计不准的墙面。

建议范围：

```text
0.25 - 0.45
```

调参建议：

| 现象 | 建议 |
|---|---|
| 墙体候选缺失 | 提高到 0.40 或 0.45 |
| 家具/杂物竖面太多 | 降到 0.25 或 0.30 |

### 9.5 `z_low_percentile` / `z_high_percentile`

默认：

```json
"z_low_percentile": 2.0,
"z_high_percentile": 98.0
```

作用：

按高度分位数裁掉极低和极高点。

调窄：

1. 更强地去掉地面/天花/异常点。
2. 可能丢掉真实低矮或高处墙体结构。

调宽：

1. 保留更多点。
2. 更容易把天花边、地面边、梁侧面带进 facade。

建议：

普通室内：

```text
2 / 98
```

数据干净且想保留更多：

```text
1 / 99
```

噪声高度异常多：

```text
5 / 95
```

### 9.6 `max_facade_points`

默认：

```json
"max_facade_points": 0
```

作用：

限制 facade 点数量。`0` 表示不限制。

用途：

1. 大场景调试时加速。
2. 避免 RANSAC 输入过大。

风险：

随机下采样会影响小结构稳定性。

建议：

小场景或正式跑：

```json
"max_facade_points": 0
```

大场景快速调试：

```json
"max_facade_points": 200000
```

## 10. Beam filter 参数调参

### 10.1 总体原则

beam filter 是为了去掉“只在顶部出现的竖向面”，例如梁侧面。

它不是通用家具过滤器，也不是墙体检测器。它只解决一类问题：

```text
该竖向面主要出现在高处，低/中高度没有支撑，因此不像完整墙体。
```

### 10.2 `beam_filter.enabled`

默认：

```json
"enabled": true
```

建议保持开启。

如果发现门垛、矮墙、局部柱边被误删，可先关闭对比：

```json
"enabled": false
```

### 10.3 `beam_filter.grid_size`

默认：

```json
"grid_size": 0.25
```

作用：

XY 统计栅格尺寸。

调大：

1. 更稳定。
2. 小结构容易被相邻区域混合。

调小：

1. 对局部细节更敏感。
2. 更容易误判。

建议范围：

```text
0.15 - 0.35
```

### 10.4 `max_top_only_span`

默认：

```json
"max_top_only_span": 1.10
```

作用：

如果一个顶部竖向面自身 z 跨度不超过该值，并且没有低/中支撑，就认为可能是梁侧面。

调大：

去梁更激进，但可能误删高处局部墙面。

调小：

去梁更保守。

### 10.5 `high_dominance_ratio`

默认：

```json
"high_dominance_ratio": 0.80
```

作用：

判断一个格子是否主要由高处点组成。

调大：

过滤更保守。

调小：

过滤更激进。

### 10.6 `low_height_ratio` / `mid_height_ratio`

默认：

```json
"low_height_ratio": 0.35,
"mid_height_ratio": 0.70
```

作用：

把当前场景高度范围切成低/中/高三段。

如果楼层高度不标准，或者点云 z 范围包含多层，需要谨慎调整或先分层。

## 11. VecIM RANSAC 参数调参

### 11.1 `facade_ransac_min_points`

默认：

```json
"facade_ransac_min_points": 1000
```

作用：

一个平面 primitive 至少需要多少点支撑。

调小：

1. 能检测更多小平面、薄墙侧面、柱子面。
2. 会增加噪声平面。
3. 候选线更多，后续 ILP 压力更大。

调大：

1. 只保留大墙面。
2. 结果更干净。
3. 容易丢墙垛、短墙、柱子、薄墙侧面。

建议范围：

```text
300 - 1500
```

调参建议：

| 现象 | 建议 |
|---|---|
| 墙垛/柱子/薄墙侧面丢失 | 降到 500 或 300 |
| 杂点平面很多 | 升到 1200 或 1500 |
| 大场景运行太慢 | 升高，同时配合空间分块 |

### 11.2 `facade_ransac_epsilon`

默认：

```json
"facade_ransac_epsilon": 0.02
```

作用：

点到平面的最大内点距离，单位米。

调小：

1. 平面更严格。
2. 近邻墙面不容易混到一起。
3. 粗糙墙面或噪声墙面会碎裂。

调大：

1. 更容易找到平面。
2. 对噪声和粗糙墙面更宽容。
3. 容易把相近平行墙面、家具面、杂面合并进一个 plane。

建议范围：

```text
0.015 - 0.05
```

经验：

本交付参考结果使用 `0.02`，比论文常见的 `0.05` 更严格，主要是为了避免相邻墙面和杂面混入同一个 plane。

### 11.3 `facade_ransac_normal_threshold`

默认：

```json
"facade_ransac_normal_threshold": 0.90
```

作用：

控制平面内点 normal 一致性。

调高：

1. 平面更纯。
2. 粗糙墙或 normal 不稳定区域容易被丢。

调低：

1. 更容易接受粗糙平面。
2. 也更容易接受杂面。

建议范围：

```text
0.85 - 0.95
```

### 11.4 `facade_ransac_cluster_epsilon`

默认：

```json
"facade_ransac_cluster_epsilon": 0.50
```

作用：

RANSAC 平面内点聚类时的空间连接阈值。

调小：

1. 相距较近但不连续的墙面不容易被合并。
2. 结果更细。
3. 可能把同一面墙切碎。

调大：

1. 连续性更强。
2. 更容易把相近墙面/杂面并在一起。

建议范围：

```text
0.20 - 0.80
```

如果出现“比较靠近的两根墙线被合并”，优先尝试降低该参数。

### 11.5 `facade_ransac_probability`

默认：

```json
"facade_ransac_probability": 0.001
```

作用：

控制 RANSAC 漏检最大平面的概率类参数。

一般不优先调。

### 11.6 `facade_ransac_cos_angle`

默认：

```json
"facade_ransac_cos_angle": 0.08
```

作用：

用于约束 facade 平面方向，使检测更偏向竖向墙面。

一般不优先调。除非点云重力方向不可靠或墙面明显倾斜。

### 11.7 `facade_ransac_angle`

默认：

```json
"facade_ransac_angle": 5.0
```

作用：

用于墙面方向规则化的角度阈值，单位度。

调小：

1. 更保留真实斜墙。
2. 平行/正交规则化减弱。

调大：

1. 更强地吸附到规则方向。
2. 可能把真实斜面拉正。

建议范围：

```text
0 - 10
```

如果建筑确实有斜墙，不要把它调太大。

## 12. 规则化和 ILP 参数调参

### 12.1 `regularize_extend_ratio`

默认：

```json
"regularize_extend_ratio": 2.0
```

作用：

候选线延长/规则化相关比例。

一般不优先调。

如果交点不足、候选线段断裂严重，可尝试略微增大。

如果交点太多、候选爆炸，可尝试降低。

### 12.2 `regularize_angle_thred`

默认：

```json
"regularize_angle_thred": 25.0
```

作用：

近似平行/方向相近墙段合并或规则化的角度阈值。

调大：

1. 结果更规整。
2. 细节更容易被合并。
3. 相近墙线可能被错误合并。

调小：

1. 保留更多细节和斜线。
2. 结果可能更碎、更不规则。

建议范围：

```text
10 - 25
```

如果出现“细节墙垛丢失”“相近墙线被并掉”，优先降低到 15 或 10。

### 12.3 `regularize_num_thred`

默认：

```json
"regularize_num_thred": 20.0
```

作用：

合并/规则化时的支撑数量阈值。

调大：

更保守，只合并支撑强的结构。

调小：

更容易合并，结果更简洁，但细节可能丢。

建议范围：

```text
10 - 25
```

### 12.4 `lambda_data_fitting`

默认：

```json
"lambda_data_fitting": 0.50
```

作用：

控制候选线段贴合点云数据的重要性。

调大：

更偏向选择点云支撑强的线。

调小：

数据支撑项影响减弱，结构规则项和复杂度项相对更重要。

一般不优先调。

### 12.5 `lambda_model_coverage`

默认：

```json
"lambda_model_coverage": 0.20
```

作用：

控制模型覆盖点云的能力。

调大：

更倾向于选择能覆盖更多点云的线段。

调小：

覆盖项影响减弱，可能结果更简洁。

### 12.6 `lambda_model_complexity`

默认：

```json
"lambda_model_complexity": 0.30
```

作用：

控制模型复杂度惩罚。这个参数非常重要。

调大：

1. 线更少。
2. 结果更简洁。
3. 小结构、柱子、墙垛、短墙更容易丢。

调小：

1. 线更多。
2. 细节更容易保留。
3. 噪声线和碎线也会变多。

建议范围：

```text
0.10 - 0.50
```

调参建议：

| 现象 | 建议 |
|---|---|
| 小结构被 ILP 筛掉 | 降到 0.20 或 0.15 |
| 结果碎线太多 | 升到 0.40 或 0.50 |
| 大墙完整但细节不足 | 先降到 0.20，再看 debug layered DXF |

### 12.7 `segment_alpha`

默认：

```json
"segment_alpha": 15.0
```

作用：

候选线段评分相关参数。

一般不作为第一优先级调参。只有在 ILP 选择明显不符合点云支撑时，再结合 `segment_selection.cpp` 细看公式。

### 12.8 height lambda 参数

默认：

```json
"height_lambda_data_fitting": 0.50,
"height_lambda_model_coverage": 0.50,
"height_lambda_model_complexity": 0.20
```

本交付主要输出二维 floorplan wireframe，高度重建不是当前主输出。一般不优先调。

## 13. 出现问题时该看哪个中间结果

### 13.1 先看 `scene_prepare_report.json`

重点字段：

```text
original_points
downsampled_points
facade_points_before_beam_filter
facade_points
beam_filter.removed
floor_points
ceiling_points
```

判断：

1. `facade_points` 太少：墙面候选提取过严。
2. `facade_points` 太多：家具/梁/杂点可能太多。
3. `beam_filter.removed` 极大：beam filter 可能过激。

### 13.2 再看 `facade.ply`

这是最重要的人工检查文件。

如果 `facade.ply` 里没有某个墙面，后面无法恢复。

如果 `facade.ply` 里有大量家具竖面，后面容易出错线。

### 13.3 看 `2dsegments`

如果 `facade.ply` 对，但 `2dsegments` 不对，问题在 RANSAC。

优先调：

```text
facade_ransac_min_points
facade_ransac_epsilon
facade_ransac_cluster_epsilon
facade_ransac_normal_threshold
```

### 13.4 看 `segments_initial`

如果 `2dsegments` 对，但 `segments_initial` 乱，问题在候选生成。

可能原因：

1. RANSAC 线太密。
2. 很多近似重合线。
3. 交点太多。
4. 规则化参数过强或过弱。

### 13.5 看 `floorplan`

如果 `segments_initial` 有正确候选，但 `floorplan` 没选上，问题在 ILP 权重。

优先调：

```text
lambda_model_complexity
lambda_data_fitting
lambda_model_coverage
```

### 13.6 看 `vecim_floorplan_layers.dxf`

这是最推荐的调试文件。

三个图层分别代表：

```text
RANSAC_LINES
HYPOTHESIS_SEGMENTS
ILP_SELECTED_FLOORPLAN
```

判断方式：

1. RANSAC 图层没有目标线：前端 facade/RANSAC 问题。
2. RANSAC 有，Hypothesis 没有：候选生成问题。
3. Hypothesis 有，Final 没有：ILP 选择问题。

## 14. 常见问题和调参方案

### 14.1 墙线缺失

可能原因：

1. 该墙面没有进入 `facade.ply`。
2. RANSAC 没检测到该墙面。
3. 候选线段生成时没产生该段。
4. ILP 认为该线支撑弱或复杂度太高，把它筛掉。

排查顺序：

1. 看 `facade.ply`。
2. 看 `2dsegments`。
3. 看 `segments_initial`。
4. 看 `floorplan`。

建议调参：

```json
"voxel_size": 0.02,
"normal_radius": 0.10,
"normal_z_max": 0.40,
"facade_ransac_min_points": 500,
"facade_ransac_epsilon": 0.025,
"lambda_model_complexity": 0.20
```

### 14.2 墙垛、柱子、薄墙侧面丢失

可能原因：

1. voxel 太大。
2. normal 半径太大，小面法向被抹平。
3. RANSAC `min_points` 太高。
4. ILP 复杂度惩罚太强。
5. beam filter 误删。

建议调参：

```json
"voxel_size": 0.02,
"normal_radius": 0.10,
"facade_ransac_min_points": 300,
"facade_ransac_cluster_epsilon": 0.25,
"lambda_model_complexity": 0.15
```

同时可临时测试：

```json
"beam_filter": {
  "enabled": false
}
```

如果关闭 beam filter 后细节回来，说明需要放松 beam filter。

### 14.3 两根相近平行墙线被合并

可能原因：

1. `facade_ransac_epsilon` 太大。
2. `facade_ransac_cluster_epsilon` 太大。
3. `regularize_angle_thred` 太大。
4. 预处理 voxel 太大。

建议调参：

```json
"facade_ransac_epsilon": 0.015,
"facade_ransac_cluster_epsilon": 0.20,
"regularize_angle_thred": 10.0,
"voxel_size": 0.02
```

注意：

不要一次把所有参数都改到极端。建议先只改一个参数，看 `2dsegments` 和 `vecim_floorplan_layers.dxf` 的变化。

### 14.4 杂线太多

可能原因：

1. facade 中家具/杂物竖面太多。
2. RANSAC 太宽松。
3. ILP 复杂度惩罚太低。

建议调参：

```json
"normal_z_max": 0.30,
"facade_ransac_min_points": 1200,
"facade_ransac_epsilon": 0.015,
"lambda_model_complexity": 0.40
```

如果杂线主要来自顶部梁侧面：

```json
"beam_filter": {
  "enabled": true,
  "grid_size": 0.25,
  "high_dominance_ratio": 0.75
}
```

### 14.5 结果太简洁，小结构被吃掉

可能原因：

1. `lambda_model_complexity` 太高。
2. `regularize_angle_thred` 太高。
3. `facade_ransac_min_points` 太高。

建议：

```json
"lambda_model_complexity": 0.15,
"regularize_angle_thred": 10.0,
"facade_ransac_min_points": 500
```

### 14.6 运行太慢

可能原因：

1. facade 点数太多。
2. voxel 太小。
3. RANSAC 参数过细。
4. 大场景一次性运行。

建议：

1. 先看 `scene_prepare_report.json` 中 `facade_points`。
2. 如果超过几十万点，考虑：

```json
"voxel_size": 0.04,
"max_facade_points": 300000,
"facade_ransac_min_points": 1200
```

3. 大场景建议先空间分块，再合并结果。

### 14.7 `Facade.exe` 跑很久没有输出

现象：

`vecim_run.log` 只停在：

```text
Config file loaded.
```

说明 C++ 已启动，但还没有完成 RANSAC 阶段。

处理：

1. 检查 `facade.ply` 点数是否过大。
2. 调大 `voxel_size`。
3. 设置 `max_facade_points` 做快速测试。
4. 检查 facade 中是否有大量杂面。
5. 尽量先用小块点云验证参数。

### 14.8 输出 DXF 是空的

当前 pipeline 默认会把这种情况作为失败处理。

如果看到空结果，检查：

```text
run_summary.json
vecim_run.log
scene/2dsegments
scene/segments_initial
scene/floorplan
```

如果是为了调试失败过程，需要显式加：

```powershell
--allow-failed-vecim-export
```

### 14.9 门窗洞口如何处理

本工程当前主要恢复墙体中心/边界线，不负责精确门窗识别和四线窗绘制。

VecIM 对门窗缺口的有效性体现在：

1. 墙面平面仍然能被 RANSAC 找到。
2. 投影线可以跨过门窗缺口。
3. ILP 可以选择连续墙线。

如果后续要画门窗，需要在本流程之后接入额外模块，例如：

1. 基于语义点云的窗/门点过滤。
2. 按所属墙线做 UV 展开。
3. 在展开图上检测门窗范围。
4. 映射回平面线框。
5. 在 DXF 中用蓝色四线窗/门洞符号绘制。

这不是当前交付版本的核心功能。

## 15. 推荐调参流程

不要一次改很多参数。建议按以下顺序：

### Step 1：固定输入和 run name

复制配置：

```powershell
Copy-Item .\config\default_10ply.json .\config\my_scene.json
```

修改：

```json
"input_cloud": "...",
"run_name": "my_scene_baseline"
```

### Step 2：只跑预处理

```powershell
G:\scantobim\scantocad\.conda\python.exe -B .\run_pipeline.py `
  --config .\config\my_scene.json `
  --skip-vecim
```

检查：

```text
outputs/my_scene_baseline/scene/facade.ply
outputs/my_scene_baseline/scene/scene_prepare_report.json
```

如果 facade 不合理，先调 preprocess 和 beam_filter，不要急着调 VecIM。

### Step 3：跑完整流程

```powershell
G:\scantobim\scantocad\.conda\python.exe -B .\run_pipeline.py `
  --config .\config\my_scene.json
```

检查：

```text
export/vecim_floorplan_preview.png
export/vecim_floorplan_layers.dxf
export/floorplan_wireframe.dxf
```

### Step 4：定位错误阶段

使用 `vecim_floorplan_layers.dxf`：

1. `RANSAC_LINES` 不对：调 facade/RANSAC。
2. `HYPOTHESIS_SEGMENTS` 不对：调规则化/候选生成相关参数。
3. `ILP_SELECTED_FLOORPLAN` 不对：调 ILP 权重。

### Step 5：每次只改一个方向

例如：

第一轮只改 RANSAC：

```json
"facade_ransac_epsilon": 0.015,
"facade_ransac_cluster_epsilon": 0.25
```

第二轮只改 ILP：

```json
"lambda_model_complexity": 0.20
```

第三轮再考虑 preprocess：

```json
"voxel_size": 0.02
```

这样才能知道结果变化来自哪里。

## 16. 推荐参数组合

### 16.1 参考稳定组合

适合当前 10.ply 参考结果：

```json
"voxel_size": 0.03,
"normal_radius": 0.15,
"normal_z_max": 0.35,
"facade_ransac_min_points": 1000,
"facade_ransac_epsilon": 0.02,
"facade_ransac_cluster_epsilon": 0.50,
"facade_ransac_angle": 5.0,
"regularize_angle_thred": 25.0,
"regularize_num_thred": 20.0,
"lambda_model_complexity": 0.30
```

### 16.2 细节优先组合

适合墙垛、柱子、薄墙侧面容易丢的场景：

```json
"voxel_size": 0.02,
"normal_radius": 0.10,
"normal_z_max": 0.40,
"facade_ransac_min_points": 500,
"facade_ransac_epsilon": 0.02,
"facade_ransac_cluster_epsilon": 0.25,
"regularize_angle_thred": 10.0,
"regularize_num_thred": 15.0,
"lambda_model_complexity": 0.15
```

风险：

杂线可能增加，运行更慢。

### 16.3 干净简洁组合

适合杂点多、家具竖面多的场景：

```json
"voxel_size": 0.04,
"normal_radius": 0.15,
"normal_z_max": 0.30,
"facade_ransac_min_points": 1200,
"facade_ransac_epsilon": 0.015,
"facade_ransac_cluster_epsilon": 0.35,
"regularize_angle_thred": 20.0,
"regularize_num_thred": 25.0,
"lambda_model_complexity": 0.40
```

风险：

小结构可能丢。

### 16.4 快速调试组合

适合大点云先看趋势：

```json
"voxel_size": 0.05,
"max_facade_points": 200000,
"facade_ransac_min_points": 1500,
"lambda_model_complexity": 0.40
```

风险：

不能作为最终精度结果，只用于快速判断方向。

## 17. 大场景建议

如果完整大场景直接跑效果变差或耗时过长，原因通常不是单个参数能解决，而是：

1. 点云尺度太大。
2. 不同房间/走廊密度差异大。
3. 家具、梁、柱、门窗、扫描缺失混在一起。
4. RANSAC 会优先找大平面，小结构容易被吞。
5. ILP 全局候选过多，复杂度惩罚会压掉局部细节。

推荐策略：

1. 先做整体主方向对齐。
2. 做空间预划分或固定网格分块。
3. 每个小块单独运行本流程。
4. 对邻块结果做线段对齐、去重和连接。
5. 最后合并输出完整楼层线框。

本交付工程是单场景/单块流程的整理版本。大场景分块调度不在当前交付目录核心内。

## 18. 修改代码时的原则

### 18.1 优先改配置，不改代码

大多数场景问题先从 `config/default_10ply.json` 或复制后的配置文件解决。

### 18.2 Python 层可安全扩展

适合改的地方：

```text
src/scene_preparer.py
src/exporter.py
src/pipeline.py
```

例如：

1. 增加新的 facade 过滤器。
2. 增加额外 debug 图。
3. 增加语义点云过滤。
4. 增加门窗后处理导出。

### 18.3 C++ VecIM 核心谨慎修改

核心文件：

```text
cpp/VecIM_core/Facade/ransac_detection.cpp
cpp/VecIM_core/Facade/hypothesis_generator.cpp
cpp/VecIM_core/Facade/segment_selection.cpp
```

修改后需要重编译：

```powershell
.\scripts\build_vecim_windows.ps1 -VcpkgRoot "G:\vcpkg"
```

并重新验证：

1. `verify_delivery.py`
2. 参考 10.ply
3. 至少一个小场景
4. 至少一个大场景局部块

### 18.4 不要直接覆盖参考文件

保留这些文件用于对照：

```text
reference_scene_prepare_report_10ply.json
reference_vecim_run_10ply.log
reference_vecim_quick_overlay.png
reference_vecim_quick_layers.dxf
```

## 19. 参考结果

参考运行：

```text
G:\scantobim\scantocad\version18_vecim_github_pure\scene_10ply_5_25_20_l3_03_beta_05
```

参考参数：

```text
facade.ransac.angle = 5
facade.regularize.angle_thred = 25
facade.regularize.num_thred = 20
lambda_model_complexity / lambda3 = 0.30
height reconstruction weights = (0.5, 0.5)
```

参考统计：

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

注意：

日志里的 `116 selected segments` 是 VecIM 内部 ILP 选择统计，不等于最终导出的 `scene/floorplan` 文件行数。最终 wireframe 文件中有后处理后的线段数量，参考输出为 38 条。

## 20. 推荐交付给同事的最小使用说明

如果只给同事一个最小运行指令，可以写：

```powershell
cd G:\scantobim\scantocad\deliver_vecim_floorplan_10ply
G:\scantobim\scantocad\.conda\python.exe -B .\scripts\verify_delivery.py
G:\scantobim\scantocad\.conda\python.exe -B .\run_pipeline.py `
  --input-cloud "G:\your\cloud.ply" `
  --run-name "your_run_name"
```

然后查看：

```text
outputs\your_run_name\export\floorplan_wireframe.dxf
outputs\your_run_name\export\vecim_floorplan_layers.dxf
outputs\your_run_name\export\vecim_floorplan_preview.png
outputs\your_run_name\run_summary.json
```

如果结果不好，按这个顺序调：

```text
facade.ply -> 2dsegments -> segments_initial -> floorplan
```

对应参数顺序：

```text
preprocess/beam_filter -> RANSAC -> regularization/hypothesis -> ILP weights
```

## 21. 当前版本边界

当前交付版本能做：

1. 原始点云到 facade/floor/ceiling 输入。
2. RANSAC 墙面平面检测。
3. 候选墙线段生成。
4. ILP 选择最终线框。
5. DXF/SVG/JSON/PNG 输出。
6. 中间结果保留和调试。

当前交付版本不直接做：

1. 完整 IFC/BIM 模型。
2. 门窗精确识别和 CAD 符号绘制。
3. 大场景自动分块与全局合并。
4. 语义点云类别利用。
5. 多楼层自动分层。

这些能力可以在当前 pipeline 外围继续扩展，不建议直接混进 VecIM C++ 核心。
