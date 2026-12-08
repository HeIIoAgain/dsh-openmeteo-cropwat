# 贡献指南

提 PR 之前先看一遍这份。

## 环境

| 依赖 | 版本 | 用途 |
|---|---|---|
| Python | 3.10 / 3.11 / 3.12 | 脚本与测试（CI 跑这三档；脚本本身只用标准库） |
| ruff | ≥ 0.6 | 静态检查，CI 与本地同一套规则（见 `pyproject.toml`） |

运行取数**不需要**任何第三方库、API key 或账号；`requirements-dev.txt` 只装开发工具。

## 装依赖并跑测试

```bash
pip install -r requirements-dev.txt
python -m ruff check .
python -m unittest discover -s tests -v
```

单测全部离线：不联网、不发请求，几毫秒跑完。真实取数的验证请看 README 的「验证」一节。

## 目录与职责

```
SKILL.md                  技能正文：Agent 读它决定怎么跑、怎么自检
scripts/fetch_weather.py  唯一实现：站点解析、分段抓取、配额节流、聚合、写 CSV
examples/sites.csv        站点表示例（name/name_cn/lat/lon/alt_m）
tests/test_aggregate.py   聚合与解析的离线单测
tests/test_cli.py         CLI 契约（--version/--help/--dry-run/错误输入）
tests/test_repo_hygiene.py 文档与仓库卫生门禁（占位符、版本号、README 与 --help 一致性）
```

- `scripts/fetch_weather.py` 必须保持**单文件、只用标准库**。这是使用者「下载即跑」的前提，
  不要为了少写几行引入 `requests`、`pandas` 之类的依赖。
- CSV 的列名与单位是与 CROPWAT 的接口。改列名、改单位、改聚合口径（例如把月降水从「合计」
  改成「日均值」）都是破坏性变更，必须在 PR 里单独说明并更新 `CHANGELOG.md`。

## 提交信息

用 Conventional Commits，与仓库现有历史保持一致：

```
feat: 支持断点续跑，跳过已完成的站点
fix: 修正闰年 2 月天数导致 monthly 行 days 偏 1
docs: README 补充 31 站 × 30 年的配额拆分建议
test: 补 --years 跨年边界的用例
chore: 升级 CI 里的 actions/setup-python
```

- 标题一句话说清做了什么，中文或英文都行；
- 正文写「为什么」，不写「改了哪几行」——diff 已经说明了；
- 破坏性变更在类型后加 `!`，并在正文写迁移方式。

## 版本与发版

- 版本号在 `pyproject.toml` 的 `version` 与 `scripts/fetch_weather.py` 的 `__version__`，
  两处必须一致（`tests/test_repo_hygiene.py` 会检查）；
- 打 tag 前先补 `CHANGELOG.md`，tag 格式 `vX.Y.Z`，与该字段一致；
- Release 正文从 `CHANGELOG.md` 对应段落复制。

## 不要提交

- 取数产物：`out/`、`cropwat_weather/`、任何真实站点的 CSV（已在 `.gitignore` 中）；
- 本地缓存与虚拟环境：`__pycache__/`、`.ruff_cache/`、`.venv/`；
- 凭据类文件：`.env`、`*.pem`、`state/`（本工具不需要任何 key，但约定照旧）。

## 数据口径自检

改过聚合逻辑的 PR，请附一次可复现的对照：同一站点、同一时段，改动前后
`cropwat/<站点>.csv` 的差异，以及为什么新口径更对。单站点 30 年约消耗 626 次配额，
免费层每天 10,000 次，够跑十几轮。
