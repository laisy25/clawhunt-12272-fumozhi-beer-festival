# 证据摘要（evidence/summary.md）

> 浮沫志 · 2026 澄川精酿啤酒节（ClawHunt #12272）｜ 2026-12-22 ｜ Windows 11 x64 + Python 3.14.0 + pytest 9.2.0 + Playwright 1.62.0 + Chromium 151（headless，`offline=True`，`file://`）

## 1. 实跑结果

| 检查 | 命令 | 结果 | 证据 |
| --- | --- | --- | --- |
| 数据复现 | `python input/generate.py --check` | OK：4 个文件一致；`beers.csv` sha256 `e90158d6…` | `tests.txt` 前段 / 复跑 |
| 设计稿复现 | `python input/design/make_design.py --check` | `[ok]` 2 个文件逐字节一致 | `tests.txt` |
| 自动验收（本地） | `python -m pytest -q` | **47 passed**（约 2 分钟；离线 Chromium） | `tests.txt` |
| 自动验收（fresh clone） | `git clone` 后 `python -m pytest -q` | **47 passed** | `fresh-clone.txt`、`tests.txt` 末段 |
| 清单校验 | `python tests/manifest.py --check` | `[ok]` 与磁盘一致 | 复跑 |
| 去重 | `python tests/cross_check.py` | 与同批 5 包逐文件 0 个相同；视图标签交集空；18 主题词 0 命中；结论：不重复 | `cross-check.txt` |
| 指纹 | `python identify.py` | brief / data / key 三列 SHA-256 | `identify.txt` |
| 独立 oracle | `python tests/dump_oracle.py` | 年度/月度/酒厂读数 + 60 条看点 + 边界样例 | `oracle.txt` |

## 2. 证据索引

- `tests.txt`：本机完整 pytest 原始输出（47 dots + `47 passed`）+ fresh clone 输出（追加）。
- `fresh-clone.txt`：clone 地址、commit、4 条命令与输出。
- `repro.txt`：一键复跑命令与预期末四行。
- `oracle.txt`：独立复算读数（60 条看点、五视图几何口径、CSV/表格核验、边界样例）。
- `identify.txt` / `cross-check.txt`：三列指纹；逐文件 SHA-256、视图标签、主题专属词去重报告。
- `MANIFEST.sha256`：除 `.git`/缓存/`tmp` 与 `tests.txt`/`fresh-clone.txt`/自身外全部文件的 SHA-256；`manifest.py --check` 一致。
- 截图（1440×960，DPR1）：`desktop-menu.png`（默认态）、`desktop-spectrum.png`、`desktop-recipe.png`、`desktop-axes.png`、`desktop-blind.png`（以上均为默认月 1 / 空选中；截图前切换视图与月份按 `capture_evidence.py`）、`desktop-selected.png`（酒单墙 · 四月 · 选中黑潮）。
- 手机整页（390×844，DPR2）：`mobile-menu-full.png`、`mobile-blind-full.png`。
- 导出（1200×840）：`export-menu-m1.svg`、`export-spectrum-m3.svg`、`export-recipe-m7.svg`、`export-axes-m8.svg`、`export-blind-m11.svg`、`export-axes-selected.svg`（六轴场 · 八月 · 选中极夜）；`export-sample.csv`（97 行 × 16 列，BOM + CRLF + 全引号；与 `oracle.csv_text()` 逐字节相同）。

## 3. 已实跑 vs 未实跑（如实声明）

- **已实跑**：Windows 11 x64；Python 3.14.0；pytest 9.2.0；Playwright 1.62.0；Chromium 151.0.7922.34（headless，`offline=True`，`file://`）；桌面 1440×960、手机 390×844@2、中宽 900×800、紧凑 340×430 布局；虚拟时钟（600/420/260ms 补间、打断、播放 1500/750/3000ms、减少动态 1200ms）；导出 SVG 独立打开（bbox > 1100×700）；CSV 逐字节；fresh clone 全量复跑。
- **未实跑**：Linux / macOS；Firefox / WebKit；真机（iOS/Android）；读屏器；Docker 容器与云 CI；其他 Chromium 版本；真实性能基准（首屏耗时 / 帧率）。参考成品无平台相关代码；跨环境最小冒烟见 `README.md` §七，不提供未跑环境的“实跑记录”。

## 4. 关键读数（供验收对照）

- 年度：96 款 / 8 厂 / 12 月；总票 124,200；加权均分 89.9；最高分 96.8（白夜·极夜）；票王 2,460（泡沫公社·晨雾）；最苦 96（苦昼·铁锚、松针·松脂 并列）；最烈 11.6（苦昼·黑潮）；最黑 SRM 66 / 最高 OG 24.6（黑潮）；最浅 SRM 3（麦浪·初雪、晨露）；最低分 78.4 / 最低票 320（半醒·奶盖）。
- 月度票数：11,880 / 11,160 / 10,620 / 10,200 / 10,020 / 9,340 / 10,780 / 12,160 / 9,180 / 9,880 / 10,080 / 8,900（合计 124,200）。
- 色区：浅金 67 / 琥珀 16 / 红棕 4 / 墨黑 8。
- 几何误差：五视图 × 桌面/紧凑/导出三档，逐标记（中心/半径/6 顶点/透明度/线宽）与独立 oracle 误差 ≤ 0.02px。
- 布局：酒单墙/色阶带/盲评场桌面 96 枚令牌两两不重叠；手机 `scrollWidth == 390`、`svgW 300–360`、`svgH == 430`；桌面首屏 `chart.bottom ≈ 935 ≤ 960`。
