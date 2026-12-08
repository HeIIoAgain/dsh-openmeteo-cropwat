---
name: openmeteo-cropwat
description: 按城市批量采集 Open-Meteo 历史气象数据，输出逐日/逐月序列和 CROPWAT 气候模块可直接录入的 12 个月均值表（Tmax/Tmin/RH/风/日照/降水/ET₀）。
whenToUse: 需要为 CROPWAT（或任何 ET₀/灌溉需水计算）准备某地多年气候数据时使用；也适合单纯批量下载城市逐日气象。
---

# Open-Meteo → CROPWAT 气象数据

用 Open-Meteo 归档接口（`best_match`，1940 至今、日值变量最全、免费无需 key）批量取城市气象，聚合出 CROPWAT 气候/ETo 模块需要的月度表。

## 快速开始

```bash
# 城市名会自动地理编码（中文可用）
python scripts/fetch_weather.py --cities "呼和浩特,包头" --start 1991-01-01 --end 2020-12-31 --out out

# 最近 20 个完整年
python scripts/fetch_weather.py --cities "呼和浩特" --years 20 --out out

# 地理编码找不到的小地名，显式给坐标；也可带海拔
python scripts/fetch_weather.py --cities "阿拉善左旗@38.844,105.668" --start 1991-01-01 --end 2020-12-31 --out out

# 已有站点表（兼容 name/name_cn、lat、lon、alt_m 列）
python scripts/fetch_weather.py --sites examples/sites.csv --start 2001-01-01 --end 2020-12-31 --out out

# 先看看站点解析对不对、要花多少配额
python scripts/fetch_weather.py --cities "呼和浩特,包头" --years 20 --dry-run
```

## 参数要点

- `--model`：默认 `best_match`（覆盖最全、能到当天）；要单一数据源、可复现就传 `era5`（滞后约 6 天，但 1940 起全部日值变量都有）。
- `--start/--end`：CROPWAT 惯用 30 年（1991–2020）或 20 年；时段越短越快。
- `--timezone`：默认 `auto`，按站点当地时区切日；需要固定时区时传 `Asia/Shanghai` 等。
- `--geocode-lang`：地理编码返回语言，默认 `zh`。
- `--pause`：分段间停顿，默认 5 秒；脚本还会读响应头的剩余配额，快耗尽时自动等待。
- `--dry-run`：只解析站点、打印坐标和配额估算。

站点写法：`城市名`、`名称@纬度,经度`、`名称@纬度,经度,海拔`、裸 `纬度,经度` 都行；逗号中英文均可。

## 输出结构

```
out/
  daily/<站点>.csv      逐日：date,tmax,tmin,rh,wind_kmh,rad_mj,sun_h,rain_mm,et0_mm
  monthly/<站点>.csv    逐月：year,month,days,tmax,tmin,rh,wind_kmd,sun_h,rain_mm,et0_mm
  cropwat/<站点>.csv    12 行月均值：month,tmax,tmin,rh,wind_kmd,sun_h,rain_mm,et0_mm,years
  cropwat_all.csv       所有站点合并（带 name/lat/lon/elev）
  manifest.json         数据源、模型、时段、站点清单（失败项在 failures 里）
```

## 与 CROPWAT 的对应

| CROPWAT 气候模块字段 | 输出列 | 单位 |
|---|---|---|
| Max temp | `tmax` | °C |
| Min temp | `tmin` | °C |
| Humidity | `rh` | % |
| Wind | `wind_kmd` | km/day |
| Sunshine | `sun_h` | hours/day |
| Rain | `rain_mm` | mm/month（该月合计的多年均值） |
| ETo（参考） | `et0_mm` | mm/month |

CROPWAT 会自己按 FAO-56 算 ETo，`et0_mm` 用于核对；有效降水由 CROPWAT 按所选方法从 `rain_mm` 推算。

## 约束与注意

- 免费额度：600 次/分钟、10000 次/天；折合约 **21 次调用/站点/年**（实测 30 年单站点 626 次）。按此换算：
  - 31 省 × 30 年 ≈ **1.95 万次**，超过每日上限 → 分两天跑，或把时段缩到 10 年（6,500 次，一天能跑完）。
  - 脚本会按月分段、读响应头自动等待配额，撞到 429 也会退避重试，但单日总量仍要自己规划。
- 数据是再分析格点（约 9–28 km），不是气象站实测；山区、沿海小站会有系统偏差。
- 范围 1940-01-01 至当天；早于 1940 会直接 400。
- 地理编码来自 GeoNames，旗县、乡镇常查不到或匹配到机场，建议直接给坐标。
- 输出为 CSV（UTF-8 BOM，Excel 可直接打开）；需要 .PEM/.CRM 等 CROPWAT 工程文件时，另用负责写工程文件的工具生成。
- 单个站点失败不会中断整批：错误写入 `manifest.json` 的 `failures`，进程退出码为 1。

## 完成后的自检基准

1. `cropwat/<站点>.csv` 应有 12 行（缺月份说明该时段缺数据）。
2. `manifest.json` 里每个站点的 `days` 应约等于年数 × 365（30 年 = 10958）。
3. 抽一个月核对：`monthly` 的 `rain_mm` 合计与 `daily` 同月降水合计一致。
4. 数值合理性：呼和浩特 1991–2020 应约 **年降水 400 mm、年均温 6.6 °C、年 ET₀ 1090 mm**；若偏离 20% 以上，先查地理编码是否落错点。
