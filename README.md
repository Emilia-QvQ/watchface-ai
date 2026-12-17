# watchface-ai

面向 AI 创作的 REDMI Watch 5 表盘工程层。AI 编辑声明式 `watchface.yaml` 和素材，程序负责校验、布局、预览、生成数字字模、导出 Mi-Create 工程并调用编译器。

当前工具已经在真机上验证数字信息、帧动画、透明图层、AOD、模拟时钟和进度圆弧。完整记录见 [兼容性与验证](docs/COMPATIBILITY.md)。

## 快速开始

需要 Python 3.11 或更新版本。

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
```

检查环境和编译器：

```powershell
watchface-ai doctor
```

验证并预览表盘：

```powershell
watchface-ai validate examples/midnight-pulse/watchface.yaml
watchface-ai preview examples/midnight-pulse/watchface.yaml
```

导出 Mi-Create 工程：

```powershell
watchface-ai export examples/midnight-pulse/watchface.yaml
```

编译最终 `.face`：

```powershell
$env:MICREATE_COMPILER = "C:\path\to\compile.exe"
watchface-ai build examples/midnight-pulse/watchface.yaml --compiler $env:MICREATE_COMPILER
```

尚未安装本包时，可在仓库根目录用模块入口运行：

```powershell
$env:PYTHONPATH = "src"
python -m watchface_ai.cli preview examples/midnight-pulse/watchface.yaml
```

默认输出位于 `build/<表盘 id>/`。生成的文件不要手工修改，修改 YAML 或源资产后重新构建。

## 命令

| 命令 | 作用 |
|---|---|
| `doctor` | 检查 Python、内置设备配置和可选编译路径 |
| `validate` | 校验 Schema、资产、布局、安全区和组件冲突 |
| `preview` | 输出首帧 PNG；动画输出 GIF 与接触表；AOD 输出独立预览 |
| `export` | 生成 `.fprj`、PNG 资源、数字字模和 AOD 子工程 |
| `build` | 导出工程、调用 Mi-Create 编译器并写入独立表盘 ID |

使用 `watchface-ai --version` 查看版本。

## AI 工作流

AI 只需要编辑：

1. `watchface.yaml`：名称、布局、配色、组件、动画和预览数据。
2. 表盘目录内的资产：背景、角色、图标、动画、字体或数字模板。

工作循环：

```text
修改 YAML 或资产
→ validate
→ preview
→ 查看图片或 GIF
→ 修正布局与视觉问题
→ build
→ AstroBox 安装并真机验收
```

AI 不应直接修改生成目录里的 `.fprj`、XML、数字图片或 `.face`。完整字段和 YAML 示例见 [配置参考](docs/CONFIGURATION.md)。

## 支持能力

- 数字时间、日期、步数、心率和电量。
- `hero`、`invert`、`banner`、`poster`、`poster-compact` 布局。
- 模拟时针、分针、可选秒针、平滑走针和仅指针叠加。
- 步数、心率、电量圆弧进度。
- GIF、Animated WebP、APNG 和 PNG 帧序列动画。
- 透明静态图像层、前后层级、裁切与透明度。
- 独立 AOD 常亮时间和可选日期。
- 自定义 TTF/OTF 字体与网格数字模板。
- 单个表盘独立 9 位 ID，避免安装冲突。

## 文档

- [配置参考](docs/CONFIGURATION.md)：所有顶层字段、组件、限制和 YAML 示例。
- [兼容性与验证](docs/COMPATIBILITY.md)：真机结果、已知限制和安装安全。
- [开发说明](docs/DEVELOPMENT.md)：数据流、模块职责、测试和新增功能约定。
- [示例索引](examples/README.md)：全部示例、能力和真机状态。

## 项目结构

```text
src/watchface_ai/       运行时代码与内置设备配置
examples/               可构建的表盘示例与资产
docs/                   配置、兼容性和开发文档
tests/                  单元测试与编译器集成测试
build/                  生成的预览、工程和表盘，不手工编辑
.tmp/                   临时研究与兼容性探针，不进入交付
```

## 验证

```powershell
python -m pytest -q
```

设置 `MICREATE_COMPILER` 后，编译器集成测试也会运行。真机检查清单和未验收组合记录在 [兼容性与验证](docs/COMPATIBILITY.md)。

## 边界

- 仅面向 REDMI Watch 5；其他型号需要新增设备配置和真机验证。
- 动画是逐帧切图，不是任意图层关键帧。
- Mi-Create 的 `widget_arc` 当前机型不显示，圆弧默认使用图片列表。
- `.face` 通过 AstroBox 安装不在自动流程内。
- 不保存、不询问、不输出 AuthKey 或账号凭据。
