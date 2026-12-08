# Changelog

本文件格式遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，
版本号遵循 [Semantic Versioning](https://semver.org/lang/zh-CN/)。

## [Unreleased]

## [1.0.0] - 2026-12-08

首个公开版本：把 Open-Meteo 历史气象取数与 CROPWAT 气候表聚合做成一个零依赖的
DeepSeek Harness 技能 / 命令行工具。

### Added

- **技能 `openmeteo-cropwat`**：`SKILL.md` 定义取数工作流（解析站点 → 规划配额 →
  分段抓取 → 聚合 → 自检），写明 CROPWAT 字段对应、免费配额换算与数据边界。
- **`scripts/fetch_weather.py`**：单文件、纯标准库（Python 3.10+），提供
  `--cities` / `--sites` / `--start` / `--end` / `--years` / `--model` / `--timezone` /
  `--geocode-lang` / `--out` / `--pause` / `--dry-run` / `--version`。
  - 站点写法：`城市名`、`名称@纬度,经度`、`名称@纬度,经度,海拔`、裸 `纬度,经度`；
    城市名走 GeoNames 地理编码，找不到时给出「显式给坐标」的提示而不是静默猜点。
  - 请求按 5 年分段，段间默认停 5 秒；读响应头的剩余配额，余额低于 100 时主动等到窗口重置；
    撞到 429 按 60s × 次数退避，最多重试 8 次。
  - 单个站点失败只记入 `manifest.json` 的 `failures`，不中断整批。
- **输出**：`daily/<站点>.csv`（逐日 9 列）、`monthly/<站点>.csv`（逐月 10 列）、
  `cropwat/<站点>.csv`（12 行月均值）、`cropwat_all.csv`（多站点合并）、`manifest.json`
  （数据源、模型、时段、站点清单、失败项）。CSV 为 UTF-8 BOM + CRLF，Excel 直接打开不乱码。
- **聚合口径**：温度/湿度/风速/日照取日值算术平均，降水与 ET₀ 取月合计；
  多年的同月再取平均得到 12 行气候表，`years` 列记录参与平均的年数。
- **工程化**：中文/英文 README、MIT LICENSE（含数据来源与许可说明）、CHANGELOG、
  贡献指南、安全策略、`.editorconfig`、`.gitignore`（挡 `out/`、缓存、`.env`、`*.pem`）、
  CI（Python 3.10/3.11/3.12 跑 ruff + 离线单测 + CLI 冒烟，另起 job 构建 sdist/wheel
  并安装后跑控制台脚本）、dependabot、GitHub 协作模板。
- **测试**：离线单测覆盖坐标解析、分词、月度聚合（均值与合计的口径）、空值处理、
  年数缺月、CLI 契约（`--version` / `--help` / `--dry-run` / 错误输入）与仓库卫生
  （占位符、文档与 `--help` 的一致性、版本号一致性、示例站点表可解析）。

### Notes

- 仓库名 `dsh-openmeteo-cropwat` 沿用 DSH 生态 `dsh-<功能>` 的命名；技能名保持
  `openmeteo-cropwat`，与 `SKILL.md` 的 `name` 字段一致——目录名必须相同，否则 DSH 不会加载。
- 数据是再分析格点（约 9–28 km），不是气象站实测；用于灌溉规划或科研前请与当地站点对照。
- 气象数据由 Open-Meteo 提供（CC BY 4.0），地理编码来自 GeoNames（CC BY 4.0），
  不属于本仓库 MIT 许可范围；再发布结果时请保留署名。

[1.0.0]: https://github.com/HeIIoAgain/dsh-openmeteo-cropwat/releases/tag/v1.0.0
