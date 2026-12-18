# 楼板短边回归测试

此测试在临时目录生成一个带 **0.01 mm 共线短边**的 2 m × 1 m × 0.2 m `IfcSlab`，运行转换器后从 `.skp` 独立读取面和面积。预期结果：没有被跳过的楼板面，回读总表面积与源网格差异小于 `0.00001 m²`。

macOS / Linux 示例：

```bash
TEST_DIR="$(mktemp -d)"
BLENDER="/Applications/Blender.app/Contents/MacOS/Blender"
PYTHON="converter/.venv/bin/python"

"$BLENDER" --factory-startup --background \
  --python-exit-code 1 \
  --python tests/create_slab_fixture.py -- "$TEST_DIR/slab.blend"
"$PYTHON" converter/convert.py "$TEST_DIR/slab.blend" \
  --blender "$BLENDER" \
  --output-dir "$TEST_DIR"
"$PYTHON" tests/verify_slab_fixture.py \
  "$TEST_DIR/slab_SU.skp"
```

样例文件与转换结果均不会写入仓库。测试依赖 Blender、Python 3.12+ 以及按主 README 安装的 OpenSKP 依赖。
