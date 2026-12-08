# dsh-openmeteo-cropwat

把某地多年平均的 12 个月气象统计从 Open-Meteo 归档接口取下来，整理成逐日、逐月、12 个月均值三套 CSV。

[![CI](https://github.com/HeIIoAgain/dsh-openmeteo-cropwat/actions/workflows/ci.yml/badge.svg)](https://github.com/HeIIoAgain/dsh-openmeteo-cropwat/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE) [![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml) [![DSH skill](https://img.shields.io/badge/DeepSeek%20Harness-skill-6f42c1.svg)](SKILL.md)

[English](README.en.md) | 简体中文

> **覆盖什么**：给一组城市名或经纬度，取回 1940 年至当天的逐日气象，聚合成逐日、逐月、12 个月均值三套表。
> **适用环境**：Windows 10 / 11、macOS 12+、Linux；Python **3.10 及以上**，零第三方依赖，不需要 API key、不需要注册。
> **前置条件**：能访问 `archive-api.open-meteo.com` 与 `geocoding-api.open-meteo.com`；内网出口需要代理时，设好标准的 `HTTPS_PROXY` / `HTTP_PROXY`。
> **数据口径**：ECMWF ERA5 / ERA5-Land / IFS 再分析格点（约 9–28 km），**不是气象站实测**。
> **许可**：代码 MIT；气象与地理编码数据另有许可，见第 8 节。

下文命令默认在 Windows PowerShell 下执行；Linux / macOS 把路径换成自己的即可。

## 1. 为什么需要它

Open-Meteo 的历史归档接口免费、免注册，能取 1940 年到今天的逐日气象。但要按城市批量取、按年份拼接、再算成月度和多年月均值，还是得自己写一圈脚本：

- 城市名要先地理编码，旗县、乡镇经常查不到；
- 接口一次只能取一段日期，30 年要拆成多段；
- 免费层有配额，跑一半撞限流就得重来；
- 风速、日照、辐射的单位各不相同，逐日转逐月还要区分「平均」和「合计」。

`dsh-openmeteo-cropwat` 把这段压成一条命令：给城市名或经纬度，它按 5 年一段向 Open-Meteo 归档接口取逐日值，落成逐日、逐月、12 个月均值三套 CSV，外加一份记录数据源与失败项的 `manifest.json`。输入 31 个县，输出就是 31 份 12 行月均值表。

| 步骤 | 手工做 | 本工具 |
|---|---|---|
| 站点定位 | 查地名库 / 地图，抄经纬度与海拔 | 中文城市名自动地理编码，查不到时提示改成显式坐标 |
| 取数 | 按年、按月下载，再拼日期 | 按 5 年分段，一次拿齐 8 个日值变量 |
| 聚合 | 逐月平均，多年同月再平均 | 自动完成，口径固定（均值 vs 合计分开算） |
| 单位 | km/h → km/day、mm/day → mm/month | 输出统一的列名与单位 |
| 合并 | 手工拼几十张表 | 一份合并表，带站点坐标与海拔 |
| 溯源 | 靠记忆和文件名 | `manifest.json` 记数据源、模型、时段、站点与失败项 |

它既是 DeepSeek Harness 技能（`SKILL.md`），也是零依赖的独立命令行脚本——两种用法共用同一份实现。

## 2. 它具体做了什么

```text
城市名 / 坐标 / 站点表 CSV
        │  GeoNames 地理编码（中文可用）
        ▼
Open-Meteo Archive API（按 5 年分段，8 个日值变量）
        │  逐日 → 逐月 → 多年同月平均
        ▼
逐日 CSV · 逐月 CSV · 12 个月均值 CSV · 合并表 · manifest.json
```

| 特性 | 所以呢 |
|---|---|
| 一次请求拿齐 8 个日值变量（最高/最低气温、湿度、风、辐射、日照、降水、ET₀） | 不用拼多个接口，也不用自己对齐日期 |
| 免 key、免注册，纯标准库（Python 3.10+） | 下载即跑，不装环境、不建虚拟环境也能用 |
| 按 5 年分段 + 读剩余配额 + 429 退避 | 30 年单站跑一半不会因为限流整批崩掉 |
| 中文城市名直接可用，`名称@纬度,经度[,海拔]` 兜底 | 旗县、乡镇查不到 GeoNames 时也能精确落点 |
| 输出逐日、逐月、12 个月均值三套 CSV，列名与单位统一 | 直接进表格工具或数据库，不用再换算单位 |
| 单站失败只进 `manifest.json` 的 `failures`，批处理继续 | 31 站里挂 2 个，剩下 29 个照样落地 |

## 3. 安装

### 3.1 方式一：作为 DSH 技能（推荐）

```bash
git clone https://github.com/HeIIoAgain/dsh-openmeteo-cropwat.git "$HOME/.dsh/skills/openmeteo-cropwat"
```

Windows PowerShell：

```powershell
git clone https://github.com/HeIIoAgain/dsh-openmeteo-cropwat.git "$env:USERPROFILE\.dsh\skills\openmeteo-cropwat"
```

目录名必须是 `openmeteo-cropwat`（与 `SKILL.md` 的 `name` 字段一致），否则 DSH 不会加载。重启会话后，技能目录里就能看到它；之后直接说「给呼和浩特取 1991–2020 年的历史气象」即可。

用 Release 里的 zip 时注意：压缩包解开后的顶层目录是 `dsh-openmeteo-cropwat-1.0.0`，放进 `skills` 目录前要改成 `openmeteo-cropwat`，否则同样不会被加载。

### 3.2 方式二：作为命令行工具

```bash
# 直接跑（不需要安装）
git clone https://github.com/HeIIoAgain/dsh-openmeteo-cropwat.git
cd dsh-openmeteo-cropwat
python scripts/fetch_weather.py --help

# 或装成一个命令
pip install "git+https://github.com/HeIIoAgain/dsh-openmeteo-cropwat.git"
openmeteo-cropwat --help
```

要求 Python **3.10+**，运行时零第三方依赖。跑测试与 ruff 才需要 `requirements-dev.txt` 里的开发依赖。

### 3.3 装完先自检

```bash
python scripts/fetch_weather.py --version
```

应打印 `fetch_weather.py 1.0.0`。再跑一次 `--dry-run`，确认站点能解析、配额估算合理——这一步不会发数据请求：

```bash
python scripts/fetch_weather.py --cities "40.8106,111.6522" --dry-run
```

## 4. 怎么用

### 4.1 常用命令

```bash
# 最近 20 个完整年，两座城市（中文名走 GeoNames 地理编码）
python scripts/fetch_weather.py --cities "呼和浩特,包头" --years 20 --out out

# 固定基准期 1991–2020
python scripts/fetch_weather.py --cities "呼和浩特" --start 1991-01-01 --end 2020-12-31 --out out

# 查不到的小地名：显式给坐标，可带海拔
python scripts/fetch_weather.py --cities "阿拉善左旗@38.844,105.668,1051" --years 20 --out out

# 批量：站点表（name / name_cn、lat、lon、alt_m 列都认）
python scripts/fetch_weather.py --sites examples/sites.csv --start 1991-01-01 --end 2020-12-31 --out out

# 先看站点解析对不对、要花多少配额，不发数据请求
python scripts/fetch_weather.py --cities "呼和浩特,包头" --years 20 --dry-run
```

`--years N` 取的是「最近 N 个**完整**日历年」，当年不算完整年；给了 `--years` 就会覆盖 `--start/--end`。

### 4.2 一次真实运行

呼和浩特，1991–2020，默认 `best_match`：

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
finished: 6 request(s), quota cost 626; output at ...\out
```

配额快耗尽时中间会多一行 `quota low (remaining N), waiting Ns`，那是脚本在等窗口重置，不是卡死。

### 4.3 产物结构

每次运行会生成三套 CSV（逐日、逐月、12 个月均值），每套按站点一个文件；另有一份全部站点合并表，和一份 `manifest.json`。

```text
out/
├── daily/<站点>.csv      # 逐日：date,tmax,tmin,rh,wind_kmh,rad_mj,sun_h,rain_mm,et0_mm
├── monthly/<站点>.csv    # 逐月：year,month,days,tmax,tmin,rh,wind_kmd,sun_h,rain_mm,et0_mm
├── cropwat/<站点>.csv    # 12 行月均值：month,tmax,tmin,rh,wind_kmd,sun_h,rain_mm,et0_mm,years
├── cropwat_all.csv       # 全部站点合并，带 name/lat/lon/elev
└── manifest.json         # 数据源、模型、时段、站点清单，失败项在 failures 里
```

聚合口径：

- 逐月表里温度、湿度、风速、日照是**日值平均**，降水与 ET₀ 是**整月合计**；
- 12 个月均值表把多年的同一个月份平均一次，`years` 列记录参与平均的年数；
- 某个月缺数据时该行不会出现，合并表里也能看出是哪个站点少了哪个月。

CSV 用 UTF-8 BOM + CRLF，Excel 双击打开中文不乱码；输出文件名由站点名派生，只替换 `\ / : * ? " < > |` 和空白，所以中文站名在 NTFS / APFS / ext4 上都能用。

### 4.4 数据内容

| 内容 | 逐日列 | 逐月列 | 单位 |
|---|---|---|---|
| 最高 / 最低气温 | `tmax` / `tmin` | `tmax` / `tmin` | °C |
| 相对湿度 | `rh` | `rh` | % |
| 风速 | `wind_kmh` | `wind_kmd` | km/h；km/day |
| 太阳辐射 | `rad_mj` | — | MJ/m² |
| 日照 | `sun_h` | `sun_h` | 小时/天 |
| 降水 | `rain_mm` | `rain_mm` | mm（日合计；月合计） |
| 参考 ET₀ | `et0_mm` | `et0_mm` | mm（日合计；月合计） |

逐日与逐月的风速单位不同，读表时注意；12 个月均值表沿用逐月的单位，另外带一列 `years`。

12 个月均值表是按 CROPWAT 气候模块的字段顺序排的，直接对应关系如下：

| CROPWAT 气候模块 | 输出列 | 单位 |
|---|---|---|
| Max temp | `tmax` | °C |
| Min temp | `tmin` | °C |
| Humidity | `rh` | % |
| Wind | `wind_kmd` | km/day |
| Sunshine | `sun_h` | hours/day |
| Rain | `rain_mm` | mm/month（多年同月合计的均值） |
| ETo（参考） | `et0_mm` | mm/month |

CROPWAT 自己按 FAO-56 重算 ETo，`et0_mm` 用于交叉核对；有效降水由 CROPWAT 按所选方法从 `rain_mm` 推算。两者差几个百分点是正常的，不要拿这个差值当 bug。

## 5. 参数、退出码与配额

### 5.1 参数

| 参数 | 默认 | 说明 |
|---|---|---|
| `--cities` | 空 | 逗号分隔的站点列表，支持 `名称@纬度,经度`、`名称@纬度,经度,海拔`、裸 `纬度,经度`；中英文逗号都认 |
| `--sites` | 空 | 站点表 CSV，列名兼容 `name` / `name_cn` / `中文名` / `城市`、`lat` / `latitude` / `纬度`、`lon` / `longitude` / `经度`、`alt_m` / `elevation` / `海拔` |
| `--start` | `1991-01-01` | 起始日（含） |
| `--end` | `2020-12-31` | 结束日（含） |
| `--years` | `0` | 用「最近 N 个完整日历年」覆盖 `--start/--end`；当年不算完整年 |
| `--model` | `best_match` | `best_match`（覆盖最全、能到当天）或 `era5`（单一数据源、可复现，滞后约 6 天） |
| `--timezone` | `auto` | 逐日聚合用的时区；`auto` 取站点当地时区，也可写 `Asia/Shanghai` |
| `--geocode-lang` | `zh` | 地理编码返回语言 |
| `--out` | `cropwat_weather` | 输出目录，不存在会自动创建 |
| `--pause` | `5` | 每段请求之间的停顿（秒）；脚本还会按剩余配额自动加等 |
| `--dry-run` | 关 | 只解析站点、打印坐标与配额估算，不发数据请求 |
| `--version` | — | 打印版本号 |

环境变量：**不需要任何环境变量，也没有 key**。两点补充：

- 走标准 `HTTPS_PROXY` / `HTTP_PROXY` / `NO_PROXY`（`urllib` 的默认行为），内网出口需要代理时直接设；
- Windows 控制台若把中文站点名显示成问号，设 `PYTHONIOENCODING=utf-8` 即可；CSV 内容不受影响。

### 5.2 退出码

| 退出码 | 含义 |
|---|---|
| `0` | 全部站点成功，产物已写出 |
| `1` | 部分站点失败（产物照写，失败项见 `manifest.json` 的 `failures`），或输入有问题（没给站点、坐标语法错、地理编码查不到——报错在 stderr） |
| `2` | 命令行参数本身不合法（argparse 的标准行为） |

### 5.3 配额规划

免费层 **600 次/分钟、10,000 次/天**；实测约 **21 次调用/站点/年**（30 年单站点 626 次）。

| 规模 | 预估调用 | 建议 |
|---|---|---|
| 1 站 × 30 年 | ~630 | 几分钟 |
| 10 站 × 30 年 | ~6,300 | 一天内 |
| 31 站 × 30 年 | ~19,500 | 分两天，或把基准期缩到 10 年 |
| 31 站 × 10 年 | ~6,500 | 一天内 |

脚本会读响应头的剩余配额，余额低于 100 时等到窗口重置；撞到 429 按 60 秒 × 次数退避，最多 8 次。但单日总量仍需自己规划——它只会「不撞墙」，不会「替你分批」。

## 6. 边界：它不做什么

- **不是气象站实测**。数据来自 ECMWF ERA5 / ERA5-Land / IFS 再分析格点，分辨率约 9–28 km。山区、沿海、地形破碎处的系统偏差能有几度、几十毫米；用于正式分析前，请先与当地站点对照。
- **不产出其它软件的工程文件**。只给气象数据表，不写特定格式的工程文件，也不涉及业务参数和模型设置。
- **不做预测**。只有历史归档（1940-01-01 至当天），没有预报，也没有未来情景。
- **不做偏差校正或降尺度**。格点数据原样输出，不替你做站点校准；需要更细的空间分辨率，得另找数据源或自己处理。
- **不替你规划配额**。免费层的单日总量要自己排，脚本只保证不撞墙。
- **不含任何 key、账号或项目数据**。仓库里没有站点、年份等业务数据，全部由参数传入；换地区都不用改代码。

## 7. 自检与验证

真实数据自检（呼和浩特 1991–2020，`best_match`）：

| 指标 | 本工具输出 | 公开气象值 |
|---|---|---|
| 年降水 | 403.8 mm | 约 400 mm |
| 年均温 | 6.6 °C | 约 6.6 °C |
| 年 ET₀ | 1,086 mm | 约 1,090 mm |

换成 `--model era5` 会是 392.7 mm / 7.5 °C / 1,114 mm——同一地点、不同再分析源，差异在这个量级是正常的；要可复现、可引用就固定用 `era5`，要贴近当天就留在 `best_match`。数值偏离 20% 以上时，先查地理编码是否落错点。

代码侧的自检（需要开发依赖）：

```bash
python -m ruff check .
python -m unittest discover -s tests -v
```

单测全部离线（不发请求），覆盖坐标解析、分词、月度聚合口径（均值 vs 合计）、空值、缺月、CLI 契约与仓库卫生。GitHub Actions 在 Python 3.10 / 3.11 / 3.12 上跑同一套检查，另有一个 job 构建 sdist / wheel 并安装后跑控制台脚本。

## 8. 数据来源、许可与引用

- 气象数据：[Open-Meteo](https://open-meteo.com/)（`archive-api.open-meteo.com`），底层为 ECMWF ERA5 / ERA5-Land / IFS 再分析，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 提供。**再发布结果时请注明 Open-Meteo 与 ECMWF。**
- 地理编码：[GeoNames](https://www.geonames.org/)（`geocoding-api.open-meteo.com`），CC BY 4.0。
- 代码：[MIT](LICENSE) © 2026 HeIIoAgain。

数据本身的许可不属于本仓库的 MIT 许可范围；本仓库只包含取数与聚合代码。论文、报告里引用结果时，把数据来源、模型（`best_match` / `era5`）、基准期一起写上，别人才能复现。

## 9. 常见报错

| 现象 | 原因 | 处理 |
|---|---|---|
| 地理编码查不到 / 匹配到机场 | GeoNames 对旗县、乡镇覆盖差，重名也多 | 改成 `名称@纬度,经度,海拔`，坐标和海拔自己核一遍 |
| 12 个月均值表不足 12 行 | 该时段有月份缺数据 | 看 `manifest.json` 与合并表定位缺哪个月；换 `--model` 或缩短时段 |
| `HTTP Error 429` | 撞免费层限流 | 脚本会按 60 秒 × 次数退避；仍失败就等窗口重置，或分批跑 |
| 输出里提示 `quota low` 后停住 | 剩余配额低于 100，脚本在等窗口重置 | 正常现象，别当卡死；急就把 `--pause` 调大、分批跑 |
| Windows 控制台中文站名显示成问号 | 控制台编码不是 UTF-8 | `set PYTHONIOENCODING=utf-8`；CSV 内容不受影响 |
| 内网/代理环境请求超时 | 没走代理 | 设 `HTTPS_PROXY` / `HTTP_PROXY` / `NO_PROXY`，`urllib` 默认认这些变量 |
| 早于 1940 的日期报 400 | 归档接口的范围是 1940-01-01 起 | 把 `--start` 调到 1940 之后 |

## 下载与许可

- 版本包与发行说明：[Release v1.0.0](https://github.com/HeIIoAgain/dsh-openmeteo-cropwat/releases/tag/v1.0.0)
- 代码许可：[MIT](LICENSE) © 2026 HeIIoAgain；气象与地理数据许可见第 8 节。

---

English version: [README.en.md](README.en.md)
