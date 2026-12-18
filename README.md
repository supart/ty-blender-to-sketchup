# TY Blender to SketchUp

把 Blender 建筑模型转换为可编辑的 SketchUp 模型，并在转换过程中检查常见的几何丢失问题。

[![Version](https://img.shields.io/badge/version-0.1.0-blue)](https://github.com/supart/ty-blender-to-sketchup/releases/tag/v0.1.0)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**中文为主，English summary below.**

## 项目详情

这是一个用于建筑模型交付的 Codex Skill，附带可选的本地转换器。它帮助你把 Blender、FBX、GLB、glTF 或 OBJ 模型转成 SketchUp 2017 `.skp`，并追查转换过程中的几何丢失。对于 IFC 属性标记为 `IfcSlab` 的楼板，转换器会清理近重合顶点与退化边，并在写出时丢面则中止转换。

本项目的重点是可核验的几何交付：转换完成后回读 `.skp`，检查文件健康状态和被跳过的面，并按任务需要比较关键构件的实际几何。报告和群组数量可辅助排错，但不代表建筑模型已完整通过验收。

- **版本：** 0.1.0
- **项目类型：** Codex Skill + 可选本地转换器
- **主要用途：** Blender 建筑模型转 SketchUp、诊断几何丢失、核对导出结果
- **许可：** MIT（OpenSKP 及其依赖保留各自许可）

## 项目内容

- `SKILL.md`：Codex Skill。指导模型确认导出范围、区分源模型与转换器问题，并对关键几何做实际回读核验。
- `converter/`：随本项目提供的本地转换脚本，可将 Blender、FBX、GLB、glTF 或 OBJ 转为 SketchUp 2017 `.skp`。
- `converter/vendor/`：OpenSKP 1.11.0 的 Python wheel 及其 MIT 许可证。转换器使用 OpenSKP 写入及回读 SketchUp 文件。

本项目来自建筑模型转换与校核经验。转换器对 IFC 属性标记为 `IfcSlab` 的楼板执行近重合顶点合并、退化边清理和三角化；若写出阶段仍跳过该楼板的面，会停止转换并报告对象名称，避免悄悄交付缺面的文件。导出报告还会列出其他被跳过的面，其他 IFC 类和没有 IFC 标记的构件仍应按任务需要进行几何核对。

## 安装 Skill

将仓库克隆到 Codex 的 Skill 目录：

```bash
git clone https://github.com/supart/ty-blender-to-sketchup.git \
  "${CODEX_HOME:-$HOME/.codex}/skills/ty-blender-to-sketchup"
```

也可以下载仓库，并把 `SKILL.md` 和 `agents/openai.yaml` 放在 `ty-blender-to-sketchup/` 子目录中：

```text
$CODEX_HOME/skills/ty-blender-to-sketchup/
```

未设置 `CODEX_HOME` 时使用 `~/.codex/skills/ty-blender-to-sketchup/`。之后可显式调用 `$ty-blender-to-sketchup`；自动发现也保持开启。

## 安装与使用

需要已安装的 Blender、64 位 Python 3.12+ 和网络连接以安装 Python 依赖。Blender 从后台运行，脚本会禁用 `.blend` 文件自动执行的脚本。

### Windows

1. 安装 Blender 和 Python 3.12。
2. 运行 `converter/01_Setup.cmd`。
3. 将 `.blend`、`.fbx`、`.glb`、`.gltf` 或 `.obj` 文件拖到 `converter/02_Convert.cmd`，也可在命令行将文件路径作为参数传入。

转换结果和 `.report.txt` 报告保存在源文件旁；已有同名输出时会使用递增编号，不覆盖旧文件。

### macOS / Linux

在仓库根目录运行：

```bash
python3 -m venv converter/.venv
converter/.venv/bin/python -m pip install \
  converter/vendor/openskp-1.11.0-py3-none-any.whl Pillow
converter/.venv/bin/python converter/convert.py "/path/to/model.blend"
```

如 Blender 不在 `PATH` 中，可通过 `--blender "/path/to/blender"` 指定可执行文件。使用 `--mode keep` 可关闭常规平面溶解，以便排查几何差异；`--mode plain` 不导出贴图。楼板防退化处理在这些模式下仍会执行。

## 验收边界

先查看输出报告里的群组、面数、健康检查和跳过面列表。它们是排错线索，不足以单独证明建筑完整。对用户指出的楼层、楼板、洞口、门窗或立面，应读取 SU 中实际几何，比较位置、尺寸、面积、厚度和洞口；必要时在 SketchUp 桌面程序里打开模型检查。

转换器目前只对带有 `IfcClass=IfcSlab` 属性的楼板采用防退化处理和跳面失败保护。普通 Blender 对象即使名字含有“楼板”也不会自动套用该专用流程；遇到缺面应依照 Skill 定位具体原因，再修改适用的转换逻辑并复核，不能仅把差异记入报告。

这个工具转换的是网格与部分基础材质，不会完整复现 Blender 的灯光、动画、程序材质、法线贴图和复杂透明效果。SketchUp 桌面程序未包含在本项目中。

## 回归测试

仓库包含一个极短边楼板回归样例，测试楼板清理、SketchUp 写入以及回读面积。测试需要 Blender 和已安装依赖的 Python 环境；生成物写入临时目录，不提交模型文件。见 [`tests/README.md`](tests/README.md)。

已在 Blender 5.2.1 / OpenSKP 1.11.0 下验证：通用样板转换为 6 个群组、42 个面且无跳面；0.01 mm 短边楼板回归测试无跳面、无开边，表面积误差约 `0.000006 m²`。其他 Blender 版本与 SketchUp 桌面界面尚未逐一测试。

## 发布包范围

上传内容包含 Skill、通用转换脚本、Windows 启动脚本和 OpenSKP wheel 及许可证。原压缩包中的样板模型、生成的 `.skp`，以及面向某个住宅项目的补建脚本不在本仓库中；这些不是通用 Skill 的依赖，也避免把项目资产误当成示例发布。

## 许可

本项目的 Skill 与 TY 转换脚本按 MIT License 发布，见 [LICENSE](LICENSE)。第三方 OpenSKP 组件仍受其随附的 MIT 许可证约束，详见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

## 版本记录

当前版本为 **0.1.0**。版本变更记录见 [CHANGELOG.md](CHANGELOG.md)。

## English

**TY Blender to SketchUp** is a Codex Skill and an optional local converter for editable SketchUp 2017 models. It focuses on diagnosing geometry lost during export and verifying the geometry written to the `.skp` file.

The converter supports Blender, FBX, GLB, glTF, and OBJ inputs. IFC objects tagged as `IfcSlab` receive near-duplicate vertex cleanup and triangulation; conversion stops if any faces on such a slab are skipped. Other objects still require task-specific geometry checks. The package includes OpenSKP 1.11.0 under its original MIT license. See the Chinese sections above for setup, scope, and validation details.

Current version: **0.1.0**.
