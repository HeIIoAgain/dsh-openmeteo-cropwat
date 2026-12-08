# dsh-openmeteo-cropwat

一条命令把 Open-Meteo 的历史气象抓下来，聚合成 CROPWAT 气候 / ETo 模块能直接录入的 12 个月均值表。

[![CI](https://github.com/HeIIoAgain/dsh-openmeteo-cropwat/actions/workflows/ci.yml/badge.svg)](https://github.com/HeIIoAgain/dsh-openmeteo-cropwat/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE) [![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml) [![DSH skill](https://img.shields.io/badge/DeepSeek%20Harness-skill-6f42c1.svg)](SKILL.md)

[English](README.en.md) | 简体中文

## 它解决什么问题

CROPWAT 的气候模块要的是「某地多年平均的 12 个月」：最高 / 最低气温、相对湿度、风速（km/day）、
日照小时、月降水、参考 ET₀。这些数气象年鉴里有，但一个省几十个县挨个查、抄、换单位，
几天就没了；换一版数据源或基准期，全部重来。

这个工具把这件事压成一条命令：给城市名或经纬度，它按 5 年一段向 Open-Meteo 归档接口取逐日值，
落成逐日、逐月、CROPWAT 三份 CSV，外加一份记录数据源与失败项的 `manifest.json`。
输入 31 个县，输出就是 31 张能直接粘进 CROPWAT 的 12 行表。
它既是 DeepSeek Harness 技能（`SKILL.md`），也是零依赖的独立命令行脚本。

## 边界（它不做什么）

- **不是气象站实测**。数据来自 ECMWF ERA5 / ERA5-Land / IFS 再分析格点，分辨率约 9–28 km。
  山区、沿海、地形破碎处的系统偏差能有几度、几十毫米；用于灌溉规划或科研前，请先与当地站点对照。
- **不产出 CROPWAT 工程文件**。只给气候表，不写 `.PEM` / `.CRM`，不涉及作物、土壤、灌溉制度。
  在 CROPWAT 里的终点是「Climate/ETo → 录入 → 降雨、温度、湿度、风速、日照」这一步。
- **不做预测**。只有历史归档（1940-01-01 至当天），没有预报，也没有未来情景。
- **不重算 ET₀**。`et0_mm` 直接取 API 的 FAO-56 参考值，用于交叉核对；CROPWAT 会用它自己的方法
  从气候表重算，两者差几个百分点是正常的，不要拿这个差值当 bug。
- **不替你规划配额**。免费层每天 10,000 次调用，31 站 × 30 年约 19,500 次——脚本会自己节流，
  但「今天跑不跑得完」得你定。

## 特性

| 特性 | 所以呢 |
|---|---|
| 一次请求拿齐 8 个日值变量（气温、湿度、风、辐射、日照、降水、ET₀） | 不用拼多个接口，也不用自己对齐日期 |
| 免 key、免注册，纯标准库（Python 3.10+） | 下载即跑，不装环境、不建虚拟环境也能用 |
| 按 5 年分段 + 读剩余配额 + 429 退避 | 30 年单站跑一半不会因为限流整批崩掉 |
| 中文城市名直接可用，`名称@纬度,经度[,海拔]` 兜底 | 旗县、乡镇查不到 GeoNames 时也能精确落点 |
| 输出就是 CROPWAT 的 12 行月均值（列名、单位已对齐） | 复制粘贴进气候模块，不用再换算单位 |
| 单站失败只进 `manifest.json` 的 `failures`，批处理继续 | 31 站里挂 2 个，剩下 29 个照样落地 |

## 安装

### 方式一：作为 DSH 技能（推荐）

```bash
git clone https://github.com/HeIIoAgain/dsh-openmeteo-cropwat.git "$HOME/.dsh/skills/openmeteo-cropwat"
```

Windows PowerShell：

```powershell
git clone https://github.com/HeIIoAgain/dsh-openmeteo-cropwat.git "$env:USERPROFILE\.dsh\skills\openmeteo-cropwat"
```

目录名必须是 `openmeteo-cropwat`（与 `SKILL.md` 的 `name` 一致），否则 DSH 不会加载。重启会话后，
技能目录里就能看到它；之后直接说「给呼和浩特准备 CROPWAT 气候表」即可。

### 方式二：作为命令行工具

```bash
# 直接跑（不需要安装）
git clone https://github.com/HeIIoAgain/dsh-openmeteo-cropwat.git
cd dsh-openmeteo-cropwat
python scripts/fetch_weather.py --help

# 或装成一个命令
pip install "git+https://github.com/HeIIoAgain/dsh-openmeteo-cropwat.git"
openmeteo-cropwat --help
```

要求 Python **3.10+**，运行时零第三方依赖。

## 用法

```bash
# 最近 20 个完整年，两座城市（中文名走 GeoNames 地理编码）
python scripts/fetch_weather.py --cities "呼和浩特,包头" --years 20 --out out

# CROPWAT 常用的 1991–2020 基准期
python scripts/fetch_weather.py --cities "呼和浩特" --start 1991-01-01 --end 2020-12-31 --out out

# 查不到的小地名：显式给坐标，可带海拔
python scripts/fetch_weather.py --cities "阿拉善左旗@38.844,105.668,1051" --years 20 --out out

# 批量：站点表（name / name_cn、lat、lon、alt_m 列都认）
python scripts/fetch_weather.py --sites examples/sites.csv --start 1991-01-01 --end 2020-12-31 --out out

# 先看站点解析对不对、要花多少配额，不发数据请求
python scripts/fetch_weather.py --cities "呼和浩特,包头" --years 20 --dry-run
```

一个真实跑出来的片段（呼和浩特，1991–2020，默认 `best_match`）：

```text
$ python scripts/fetch_weather.py --cities "呼和浩特@40.8106,111.6522,1051" --start 1991-01-01 --end 2020-12-31 --out out
1 site(s), 1991-01-01 ~ 2020-12-31, model=best_match, timezone=auto
estimated quota cost ~630 calls (free tier: 10,000/day, 600/minute; the script paces itself)
[1/1] 呼和浩特
    1991-01-01 ~ 1995-12-31: 1826 days
    1996-01-01 ~ 2000-12-31: 1827 days
    2001-01-01 ~ 2005-12-31: 1826 days
    2006-01-01 ~ 2010-12-31: 1826 days
    2011-01-01 ~ 2015-12-31: 1826 days
    2016-01-01 ~ 2020-12-31: 1827 days
    done: 10958 days, 360 months, 12 normal rows
finished: 6 request(s), quota cost 626; output at /path/to/out
```

配额快耗尽时中间会多一行 `quota low (remaining N), waiting Ns`，那是脚本在等窗口重置，不是卡死。

产物长这样：

```text
$ head -3 out/cropwat/呼和浩特.csv
month,tmax,tmin,rh,wind_kmd,sun_h,rain_mm,et0_mm,years
1,-5.34,-17.43,51.29,171.08,8.62,3.54,24.15,30
2,-0.03,-13.05,45.08,202.65,9.24,5.69,38.45,30
```

完整 12 行就是 CROPWAT 气候模块要的那张表，`years=30` 表示 30 年平均；
某个月缺数据时该行不会出现，`cropwat_all.csv` 里也能看出是哪个站点少了哪个月。

### 输出结构

```text
out/
├── daily/<站点>.csv      # 逐日：date,tmax,tmin,rh,wind_kmh,rad_mj,sun_h,rain_mm,et0_mm
├── monthly/<站点>.csv    # 逐月：year,month,days,tmax,tmin,rh,wind_kmd,sun_h,rain_mm,et0_mm
├── cropwat/<站点>.csv    # 12 行月均值：month,tmax,tmin,rh,wind_kmd,sun_h,rain_mm,et0_mm,years
├── cropwat_all.csv       # 全部站点合并，带 name/lat/lon/elev
└── manifest.json         # 数据源、模型、时段、站点清单，失败项在 failures 里
```

`monthly` 里温度、湿度、风速、日照是日值平均，降水与 ET₀ 是整月合计；`cropwat` 再把多年的
同一个月份平均一次。CSV 用 UTF-8 BOM + CRLF，Excel 双击打开中文不乱码。

### 与 CROPWAT 的字段对应

| CROPWAT 气候模块 | 输出列 | 单位 |
|---|---|---|
| Max temp | `tmax` | °C |
| Min temp | `tmin` | °C |
| Humidity | `rh` | % |
| Wind | `wind_kmd` | km/day |
| Sunshine | `sun_h` | hours/day |
| Rain | `rain_mm` | mm/month（该月合计的多年均值） |
| ETo（参考） | `et0_mm` | mm/month |

## 参数 / 退出码 / 环境变量

| 参数 | 默认 | 说明 |
|---|---|---|
| `--cities` | 空 | 逗号分隔的站点列表，支持 `名称@纬度,经度`、`名称@纬度,经度,海拔`、裸 `纬度,经度`；中英文逗号都认 |
| `--sites` | 空 | 站点表 CSV，列名兼容 `name` / `name_cn` / `中文名` / `城市`、`lat` / `latitude` / `纬度`、`lon` / `longitude` / `经度`、`alt_m` / `elevation` / `海拔` |
| `--start` | `1991-01-01` | 起始日（含） |
| `--end` | `2020-12-31` | 结束日（含） |
| `--years` | `0` | 用「最近 N 个**完整**日历年」覆盖 `--start/--end`；当年不算完整年 |
| `--model` | `best_match` | `best_match`（覆盖最全、能到当天）或 `era5`（单一数据源、可复现，滞后约 6 天） |
| `--timezone` | `auto` | 逐日聚合用的时区；`auto` 取站点当地时区，也可写 `Asia/Shanghai` |
| `--geocode-lang` | `zh` | 地理编码返回语言 |
| `--out` | `cropwat_weather` | 输出目录，不存在会自动创建 |
| `--pause` | `5` | 每段请求之间的停顿（秒）；脚本还会按剩余配额自动加等 |
| `--dry-run` | 关 | 只解析站点、打印坐标与配额估算，不发数据请求 |
| `--version` | — | 打印版本号 |

退出码：

| 退出码 | 含义 |
|---|---|
| `0` | 全部站点成功，产物已写出 |
| `1` | 部分站点失败（产物照写，失败项见 `manifest.json` 的 `failures`），或输入有问题（没给站点、坐标语法错、地理编码查不到——报错在 stderr） |
| `2` | 命令行参数本身不合法（argparse 的标准行为） |

环境变量：**不需要任何环境变量，也没有 key**。两点补充：

- 走标准 `HTTPS_PROXY` / `HTTP_PROXY` / `NO_PROXY`（`urllib` 的默认行为），内网出口需要代理时直接设；
- Windows 控制台若把中文站点名显示成问号，设 `PYTHONIOENCODING=utf-8` 即可；CSV 内容不受影响。

## 配额规划

免费层 **600 次/分钟、10,000 次/天**；实测约 **21 次调用/站点/年**（30 年单站点 626 次）。

| 规模 | 预估调用 | 建议 |
|---|---|---|
| 1 站 × 30 年 | ~630 | 几分钟 |
| 10 站 × 30 年 | ~6,300 | 一天内 |
| 31 站 × 30 年 | ~19,500 | 分两天，或把基准期缩到 10 年 |
| 31 站 × 10 年 | ~6,500 | 一天内 |

脚本会读响应头的剩余配额，余额低于 100 时等到窗口重置；撞到 429 按 60 秒 × 次数退避，
最多 8 次。但单日总量仍需自己规划——它只会「不撞墙」，不会「替你分批」。

## 平台支持

| 平台 | 状态 |
|---|---|
| Windows 10 / 11 | ✅ 主用环境；中文站点名、BOM CSV 在 Excel 里直接可用 |
| macOS 12+ | ✅ Python 3.10+，无需额外依赖 |
| Linux（glibc / musl） | ✅ CI 在 Ubuntu 上跑的就是这套 |

- 只用标准库（`urllib` / `csv` / `json` / `argparse`），没有编译依赖、没有平台分支；
- 输出文件名由站点名派生（`slug()` 只替换 `\ / : * ? " < > |` 和空白），中文名在 NTFS / APFS / ext4 上都能用。

## 数据来源与署名

- 气象数据：[Open-Meteo](https://open-meteo.com/)（`archive-api.open-meteo.com`），底层为 ECMWF
  ERA5 / ERA5-Land / IFS 再分析，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 提供。
  **再发布结果时请注明 Open-Meteo 与 ECMWF。**
- 地理编码：[GeoNames](https://www.geonames.org/)（`geocoding-api.open-meteo.com`），CC BY 4.0。
- 数据本身的许可不属于本仓库的 MIT 许可范围；本仓库只包含取数与聚合代码。

## 验证

```bash
python -m ruff check .
python -m unittest discover -s tests -v
```

单测全部离线（不发请求），覆盖坐标解析、分词、月度聚合口径（均值 vs 合计）、空值、缺月、
CLI 契约与仓库卫生。真实数据自检（呼和浩特 1991–2020，`best_match`）：

| 指标 | 本工具输出 | 公开气候值 |
|---|---|---|
| 年降水 | 403.8 mm | 约 400 mm |
| 年均温 | 6.6 °C | 约 6.6 °C |
| 年 ET₀ | 1,086 mm | 约 1,090 mm |

换成 `--model era5` 会是 392.7 mm / 7.5 °C / 1,114 mm——同一地点、不同再分析源，
差异在这个量级是正常的；要可复现、可引用就固定用 `era5`，要贴近当天就留在 `best_match`。

## 许可

[MIT](LICENSE) © 2026 HeIIoAgain
