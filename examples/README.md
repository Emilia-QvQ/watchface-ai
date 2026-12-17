# 示例索引

所有构建产物写入 `build/`，不要手工修改。以下“已验证”指已经在 REDMI Watch 5 真机上确认。

| 目录 | 显示名称 | 功能 | 状态 |
|---|---|---|---|
| `midnight-pulse` | Midnight Pulse | 数字时间、日期、步数、心率、电量 | 已验证 |
| `orbit-signal` | Orbit Signal | 24 帧循环轨道动画、数字信息 | 已验证 |
| `prism-aod` | Prism AOD | `invert`、透明徽标、独立 AOD | 已验证 |
| `meridian-analog` | Meridian Analog | 纯模拟时钟、秒针、平滑走针 | 已验证 |
| `activity-orbit` | Activity Orbit | 模拟时钟、步数/心率/电量圆弧、AOD | 已验证 |
| `digit-template-demo` | Navy Gold Digits | 自定义 0–9 数字模板、`banner`、AOD | 待真机验收 |

## 常用命令

```powershell
watchface-ai validate examples/digit-template-demo/watchface.yaml
watchface-ai preview examples/digit-template-demo/watchface.yaml
watchface-ai build examples/digit-template-demo/watchface.yaml --compiler $env:MICREATE_COMPILER
```

个人角色图片和测试背景不属于公开示例。数字模板示例只包含通用的深海军蓝、金色阴影 0–9 字模。
