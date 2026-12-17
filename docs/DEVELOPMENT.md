# 开发说明

## 数据流

```text
watchface.yaml
  → Pydantic Schema 校验
  → 读取设备配置、字体和数字模板
  → 计算数字、模拟指针、圆弧、图像和动画图层
  → 渲染首帧、GIF 与帧接触表
  → 写入 .fprj、PNG 资源和 AOD 子工程
  → Mi-Create compile.exe
  → 写入独立 9 位表盘 ID
```

## 模块职责

| 模块 | 职责 |
|---|---|
| `spec.py` | 用户配置 Schema 与字段验证 |
| `profile.py` | 设备槽位、数据源、布局和动画上限 |
| `layout.py` | 主表盘场景编排与安全区/碰撞检查 |
| `fonts.py` | 字体、普通字模和自定义数字模板缩放 |
| `digit_template.py` | 从网格图拆分透明数字字模 |
| `render.py` | 静态层、数字、模拟时钟、圆弧和动画预览 |
| `aod.py` | AOD 场景、渲染与 FPRJ 导出 |
| `micreate.py` | 主工程资源与 `.fprj` XML 导出 |
| `compiler.py` | 调用闭源编译器并写入项目 ID |
| `cli.py` | 命令行入口与工具链自检 |

## 本地验证

```powershell
$env:PYTHONPATH = "src"
python -m watchface_ai.cli doctor
python -m pytest -q
```

运行真实编译器集成测试：

```powershell
$env:MICREATE_COMPILER = "C:\path\to\Mi-Create\compiler\compile.exe"
python -m pytest -q
```

也可执行完整示例构建：

```powershell
python -m watchface_ai.cli build examples/midnight-pulse/watchface.yaml --compiler $env:MICREATE_COMPILER
```

## 目录约定

- `src/watchface_ai/`：运行时代码和内置设备配置。
- `examples/`：可直接验证、预览和编译的示例。
- `docs/`：配置、兼容性和开发文档。
- `tests/`：与源码分离的自动化测试。
- `build/`：生成的预览、FPRJ 工程、资源和 `.face`，不手工编辑。
- `.tmp/`：研究、兼容性探针和临时依赖，不进入交付。

不要手工修改生成目录中的 FPRJ 或图片。需要调整表盘时修改 YAML 或源资产后重新构建。

## 添加功能

1. 先扩展 `spec.py`，保持未知字段默认拒绝。
2. 在布局或专用模块中生成确定性场景数据。
3. 用同一个场景对象驱动预览和 FPRJ 导出，避免两套逻辑。
4. 添加单元测试，并为镜像到设备的结构增加真实编译器集成测试。
5. 新能力先在 `.tmp` 探针和示例中验证，再做真机测试和文档更新。

Mi-Create 源码仅用于兼容性研究。运行时代码不导入其 Qt 工程类，也不复制第三方闭源编译器。
