# 配置参考

表盘由一份 `watchface.yaml` 和同目录资产组成。所有路径必须使用相对路径，并留在表盘目录内部。

## 顶层字段

```yaml
version: 1
id: my-face
name: My Face
device: redmi-watch-5
layout: hero
```

- `id`：小写字母、数字和连字符，决定项目 ID 与输出文件名。
- `name`：设备上显示的表盘名称。
- `device`：目前只支持 `redmi-watch-5`。
- `layout`：`hero`、`invert`、`banner`、`poster`、`poster-compact`。

## 布局

| 布局 | 用途 |
|---|---|
| `hero` | 默认布局，时间和日期在上方，步数、心率、电量在下半区 |
| `invert` | 数据卡片在上方，大号时间移到下半区 |
| `banner` | 时间和日期集中在顶部，适合完整角色插画 |
| `poster` | 只保留顶部大号时间，适合已有完整背景的设计 |
| `poster-compact` | 时间在上、日期在下，为角色耳尖等主体留出空间 |

布局槽位由 `src/watchface_ai/profiles/redmi-watch-5.yaml` 定义。顶部窄布局不适合再放数据卡片；校验器会拒绝越界或重叠的组件。

## 配色

```yaml
palette:
  base: "#07110F"
  surface: "#132A25"
  foreground: "#F4EAD8"
  accent: "#FF9B54"
  muted: "#8BA49A"
```

颜色使用 `#RRGGBB`。自定义数字模板会保留自身颜色，不受数字颜色项影响。

## 背景

```yaml
background:
  image: assets/background.png
  scrim: 0.1
  decorations: false
```

- `image`：可选背景图，自动裁切或铺满 `432 × 514`。
- `scrim`：`0–0.9` 的底色遮罩强度。
- `decorations`：是否自动添加渐变、光晕、弧线和顶部短线。完整插画通常设为 `false`。

## 字体与数字模板

```yaml
typography:
  font_file: assets/font.ttf
  digit_template:
    image: assets/digits.jpg
    columns: 5
    rows: 2
    order: "0123456789"
```

- `font_file`：可选 TTF/OTF，影响文字标签和未使用模板时的数字。
- `digit_template`：可选透明字模来源。程序从网格图拆出 0–9，估算并移除背景色，统一字模尺寸。
- 模板单元数量必须等于 10，`order` 必须恰好包含 `0–9` 各一次。
- 模板字模保留自身填充色、描边和阴影，用于所有主画面数字组件。

## 数字组件

```yaml
components:
  time:
    slot: time
    color: foreground
  date:
    slot: date
    color: muted
  metrics:
    - id: steps
      slot: card-left
    - id: heart_rate
      slot: card-right
    - id: battery
      slot: battery
      color: accent
```

- 至少要有 `time` 或 `analog`。
- `date` 可省略。
- `metrics.id` 支持 `steps`、`heart_rate`、`battery`。
- 步数和心率使用 `card-left` 或 `card-right`；电量使用 `battery`。
- 一个槽位只能使用一次。

## 模拟时钟

```yaml
analog:
  center_x: 216
  center_y: 184
  radius: 100
  hour_color: foreground
  minute_color: foreground
  second_color: accent
  show_seconds: true
  smooth: true
  show_dial: false
```

- `show_dial: false` 只绘制指针，适合叠加在已经画好的钟面上。
- `show_dial: true` 会生成透明圆盘、刻度和中心装饰。
- `smooth` 同时控制预览走针与设备的时针、分针平滑参数。
- 模拟时钟与数字时间可以同时存在，也可以省略 `components.time`。

## 圆弧进度

```yaml
arcs:
  - id: steps
    source: steps
    center_x: 216
    center_y: 190
    radius: 97
    thickness: 7
    start_angle: -120
    end_angle: 120
    min_value: 0
    max_value: 10000
    color: accent
    track_color: muted
    flat_caps: false
    render_mode: image_list
```

- `source`：`steps`、`heart_rate`、`battery`。
- `end_angle` 必须大于 `start_angle`。
- 默认最大值分别为 `10000`、`200`、`100`。
- `render_mode: image_list` 为默认且已真机验证的方案，预渲染约 21 个进度档位。
- `render_mode: native` 导出 Mi-Create `widget_arc`；当前 REDMI Watch 5 实测不显示，仅用于实验。

## 帧动画

```yaml
animations:
  - id: orbit
    source: assets/orbit.png
    layer: behind
    fit: contain
    frame_ms: 70
    repeat: 0
    box:
      x: 56
      y: 34
      width: 320
      height: 220
```

- 输入支持 GIF、Animated WebP、APNG 和按自然顺序排列的 PNG 帧目录。
- `layer`：`behind` 在背景与动态数字之间；`front` 在全部数字上方。
- `fit`：`contain`、`cover`、`stretch`。
- `repeat: 0` 表示持续循环。
- REDMI Watch 5 上限：每层 48 帧、总计 60 帧、帧间隔 `40–1000 ms`。
- 当前只支持逐帧切换，不提供任意图层关键帧。

## 静态图像层

```yaml
images:
  - id: sigil
    source: assets/sigil.png
    layer: behind
    fit: contain
    opacity: 0.92
    box:
      x: 24
      y: 458
      width: 44
      height: 44
```

支持 PNG、JPEG 和 WebP。图层顺序为：背景、后方图像、后方动画、卡片文字、动态数字、前方动画、前方图像。

## AOD 常亮

```yaml
aod:
  background: "#000000"
  foreground: "#D8D4CA"
  muted: "#716D65"
  show_date: true
  use_digit_template: false
```

`aod` 存在时生成独立的 `AOD/AOD.fprj`。AOD 只包含纯色背景、时间和可选日期。默认使用普通浅色字模，避免深色自定义模板在黑色背景上不可读。

## 预览数据

```yaml
preview:
  time: "10:08"
  second: 24
  month: 12
  day: 17
  steps: 8421
  heart_rate: 68
  battery: 87
```

这些数据只用于预览、模拟时钟和圆弧进度展示，不会写入真机动态数据源。
