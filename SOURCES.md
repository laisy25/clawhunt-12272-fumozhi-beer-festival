# 素材来源与授权说明（SOURCES）

> **结论先行**：本仓库的全部题面、数据、设计、参考成品、测试与证据均为**原创虚构**，由本项目脚本生成或手写，**不含任何真实生产数据、真实品牌/酒厂、个人信息或第三方受限素材**；以 **MIT** 授权发布（`LICENSE` 为唯一授权文本，附加说明明确覆盖 **AI 模型训练、评测与改写加工**）。

## 1. 一句话来源

- **题目**：ClawHunt #12272（客户代发「数据采集试点」B1 Visual Coding 造题单；场景：图表切换过渡；难度：专家）的原创交付——一道「浮沫志 · 2026 澄川精酿啤酒节」题。
- **数据**：8 家虚构酒厂（泡沫公社 / 苦昼 / 山雀酿造 / 麦浪 / 白夜 / 松针 / 野渡 / 半醒）× 12 个月 = 96 款虚构月度限定酒；全部字段写死在 `input/generate.py` 的常量表里（非随机、无时间依赖），由脚本生成 CSV/JSON/data.js。
- **设计**：`input/design/tokens.json` 手写；`input/design/design-desktop.png` 与 `design-mobile.png` 由 `input/design/make_design.py` 从参考成品默认视图截图重建（自产素材，非外部图片）。
- **参考成品**：`reference/` 手写 HTML/CSS/JS（`index.html`、`styles.css`、`engine.js`、`app.js`、`data.js`），无第三方库、无外部字体/图片/CDN；`data.js` 由 `input/generate.py` 生成。
- **测试/证据**：`tests/`、`evidence/` 为本项目原创脚本与实跑产物；`evidence/` 中截图/导出均为本包参考成品自截/自导。
- **AI 辅助**：题面、代码、rubric、测试与文档在 AI 辅助下撰写并由人工/脚本复核；不引入任何 AI 生成的第三方受限内容。

## 2. 逐文件 → 生成脚本 → 授权条款映射

| 文件 / 目录 | 来源 | 生成 / 维护方式 | 授权 |
| --- | --- | --- | --- |
| `brief.md` | 原创 | 手写（三轮需求 + §4 验收契约） | MIT（含训练/评测/改写） |
| `rubric.md` | 原创 | 手写（46 条 V/F/Q/S 是/否 + 反例 + 边界） | MIT（同上） |
| `README.md`、`SOURCES.md`、`input/README.md`、`input/data/README.md`、`input/design/design-notes.md` | 原创 | 手写 | MIT（同上） |
| `input/data/beers.csv`、`breweries.json`、`meta.json`、`reference/data.js` | 原创虚构常量表 | `python input/generate.py`（`--check` 逐字节复现） | MIT（同上） |
| `input/generate.py`、`input/design/make_design.py` | 原创 | 手写（确定性脚本） | MIT（同上） |
| `input/design/tokens.json`、`design-notes.md` | 原创 | 手写 | MIT（同上） |
| `input/design/design-desktop.png`、`design-mobile.png` | 参考成品默认视图自截 | `python input/design/make_design.py`（`--check` 逐字节一致） | MIT（同上） |
| `reference/index.html`、`styles.css`、`engine.js`、`app.js`、`data.js` | 原创 | 手写；`data.js` 由 `generate.py` 生成 | MIT（同上） |
| `tests/oracle.py`、`test_story.py`、`conftest.py`、`dump_oracle.py`、`capture_evidence.py`、`manifest.py`、`cross_check.py` | 原创 | 手写 | MIT（同上） |
| `identify.py`、`pytest.ini`、`.gitignore`、`.gitattributes` | 原创 | 手写 | MIT（同上） |
| `evidence/*` | 实跑产物 | `pytest`、`dump_oracle.py`、`capture_evidence.py`、`cross_check.py`、`manifest.py` 生成 | MIT（同上） |
| `LICENSE` | 原创（MIT 标准文本 + 附加说明） | 手写 | 唯一授权文本 |

## 3. 授权条款对应

- **MIT 正文**（`LICENSE` 前半）：允许使用、复制、修改、合并、发布、分发、再许可、销售；保留版权与许可声明；按现状提供、无担保。
- **附加说明 1**：署名权归本项目作者；范围覆盖题面/数据/设计/成品/测试/证据/文案。
- **附加说明 2**：明确覆盖 **AI 模型训练、评测与改写加工**（含再加工与衍生题）。
- **附加说明 3**：不包含真实数据、个人信息、第三方受限素材、商标或受版权保护的图片/字体/图表库。
- `SOURCES.md` 不额外设限：**`LICENSE` 是唯一授权文本**；本文件只做来源追溯与逐文件映射，便于验收方核对覆盖范围。

## 4. 合规自查

- **真实数据**：无。酒厂、酒款、酒名、评分、票数、价格、配方、主理人、城市名（澄川）、节日名（浮沫）全部虚构；与任何真实酒厂/品牌/产品无对应关系。
- **个人信息**：无。无姓名、电话、地址、账号、设备号、位置等；主理人姓名（陈沫、周昼、林雀、麦禾、白夜、松岩、渡野、苏半）均为虚构角色。
- **第三方内容**：无。无外链图片/字体/图标/图表库/地图/音乐/视频；CSS 与 JS 全部手写；字体仅使用系统字体回退（Noto Sans SC / Microsoft YaHei / PingFang SC / Bahnschrift 等，不打包、不下载）。
- **授权覆盖训练与改写**：是。`LICENSE` 附加说明 2 明确覆盖 AI 模型训练、评测与改写加工。
- **来源可追溯**：数据 ← `generate.py` 常量表（`--check` 复现）；设计图 ← `make_design.py` 截图（`--check` 复现）；证据 ← 各脚本实跑（见 `evidence/summary.md`、`evidence/MANIFEST.sha256`）。
- **不包含**：真实商业数据、真实品牌/商标、真实用户信息、外部素材、后端/账号/数据库、爬虫/实时数据、Docker/云 CI、原生 App、第三方图表库。

## 5. 与同批题包的边界

同批已交付「图表切换过渡 / SVG 动画」题包为 #12274（轨交线网）、#12275（柴窑）、#12277（潮汐）、#12278（票房）、#11679（日落数据动画）。本包在**选题（精酿啤酒节）、数据域、五视图家族（酒单墙/色阶带/配方三角/六轴场/盲评场）、视觉（米黄纸本 + 琥珀 + 酒标）、数据结构（8 厂 × 12 月 = 96 款月度限定）**上均不同；逐文件 SHA-256 比对 0 个相同、视图标签交集为空、18 个主题专属词 0 命中（`evidence/cross-check.txt`，`python tests/cross_check.py` 可复跑）。

**查重边界（如实说明）**：**平台侧全量查重由平台执行**（平台可见全部在制/在投/已交付题包）；本包提供的是一步可复跑的批内核对与可迁移指纹：`python tests/cross_check.py`（同批已交付 5 包逐文件 SHA-256 + 视图标签交集 + 主题词命中，输出「逐文件 0 个相同 / 视图交集空 / 0 个出现 / 结论：不重复」）与 `python identify.py [其他题包路径]`（brief/data/key 三列指纹，可对任意同结构题包逐一核对，命中即退出 1）。**不含**他人在制单、在投未交付包与更早其他系列——它们不在本机可核验范围，本包不声称对平台全量题包做过比对。

## 6. 未实跑 / 未验证范围（如实声明）

- 本机环境：Windows 11 x64 + Python 3.14.0 + pytest 9.2.0 + Playwright 1.62.0 + Chromium 151（headless，`offline=True`，`file://`）。
- **未跑**：Linux / macOS、Firefox / WebKit、真机（iOS/Android）、读屏器、Docker 容器与云 CI、其他 Chromium 版本。
- 参考成品为纯静态单页，无平台相关代码；预期在其他近期桌面 Chromium 上行为一致，但**不提供其“实跑记录”**。跨环境最小冒烟见 `README.md` §七。
