# 浮沫志 · 2026 澄川精酿啤酒节 — 原始需求（brief）

> **题包编号**：ClawHunt #12272 ｜ 场景：图表切换过渡 ｜ 难度：专家 ｜ 题型：Visual Coding（SVG 与动画）
> **给谁**：做题者（R1–R3 与 §4 验收契约）；验收方按 `rubric.md` 与本文件逐条判定。
> **一句话**：用**手写 SVG + 原生 JavaScript**，把「8 家虚构酒厂 × 12 个月 = 96 款月度限定酒」做成一个离线数据故事——同一批 **96 枚六边形令牌**在**酒单墙 / 色阶带 / 配方三角 / 六轴场 / 盲评场**五种视图间连续变形（600ms，可打断、可播放一年、可导出），并在一页里对账六 KPI、12 个月酒单、酒厂/酒款档案、数据表与 SVG/CSV 导出。

---

## 0. 委托背景

「浮沫 FLOAT & FOAM」是虚构的澄川精酿啤酒节主办方。2026 年，8 家酒厂每月各出一款限定酒，共 96 款；每款酒在盲评会上拿到一个盲评分、一张品鉴票数，并公开配方占比（麦芽 / 酒花 / 辅料，三者恒和 100%）、酒精度、苦度、色度、原麦汁浓度与价格。

主办方要一页可离线分发的**年度酒单图鉴**：媒体、酒吧和酒友在同一页上既能看到「整年长什么样」，也能切换看「酒色分布」「配方结构」「六项指标」「盲评分布」，还要能导出海报与数据。数据与文案全部虚构；数据文件与目标参考图见 `input/`。

**三轮演进**：R1 静态五视图与口径 → R2 连续变形与交互（点评：像剪辑，不像翻页）→ R3 导出、分享、手机、无障碍与工程质量（点评：能带走、能上手、能过审）。

---

## 1. 第一轮（R1）：五视图 + 口径 + 年度读数

**交付**：一张离线单页（`index.html` + 本地 CSS/JS，`file://` 直开），默认显示「酒单墙 · 一月」，首屏含：品牌顶栏、标题、六 KPI、图表卡（五视图 tab + 12 个月份按钮 + 播放 + 图例 + 看点）、侧栏（本月看点 / 本月酒单 / 酒厂或酒款档案 / 导出）、数据表、页脚口径与来源。

### 1.1 数据（输入，全部虚构）

`input/data/beers.csv` 96 行 × 16 列（`beer_id, brewery_id, brewery, month, name, style, abv, ibu, srm, og, score, price, votes, malt_pct, hop_pct, adjunct_pct`）；`input/data/breweries.json` 8 家酒厂；`input/data/meta.json` 月份与口径。原始字段只有上列 16 列；其余一律由口径推导。

### 1.2 口径（与 §4 一致）

| 量 | 定义 |
| --- | --- |
| 月度票数 | 当月 8 款 `votes` 之和 |
| 月度均分 | 当月 8 款 `score` 的算术平均，四舍五入 1 位 |
| 年度加权均分 | Σ(`score` × `votes`) ÷ Σ`votes`，四舍五入 1 位（半入） |
| 票王 / 最高分 / 最苦 / 最烈 / 最黑 / 最浅 / 最高原麦汁 / 最高最低价 | 取对应字段极值；并列全部列出、按 `beer_id` 升序 |
| 当月票数 / 盲评名次 | 竞争排名：`1 + 当月严格大于它的款数`（并列同名次、不跳号） |
| 配方 | `malt_pct` / `hop_pct` / `adjunct_pct`，输入数据恒和 100；`recipeLead` = 三者中最大者（并列取 麦芽 > 酒花 > 辅料），卡片显示「X 占比最高」 |
| 色度分区 | 浅金 SRM ≤ 8；琥珀 9–20；红棕 21–40；墨黑 ≥ 41 |
| 色阶带排序 | `srm` 升序 → `votes` 降序 → `beer_id` 升序 |
| 酒厂年度票数名次 | 8 家酒厂按年度票数降序，`1 + 严格大于它的酒厂数` |

**六 KPI（固定文案）**：年度总品鉴票 `124,200`（8 家酒厂 · 96 款月度限定）；加权盲评均分 `89.9`；年度最高分 `96.8`（白夜·极夜）；年度票王 `2,460`（泡沫公社·晨雾）；年度最苦 `96`（苦昼·铁锚、松针·松脂 并列）；年度最烈 `11.6`（苦昼·黑潮）。

### 1.3 五视图

同一批 **96 枚令牌**（每款酒一枚，`<path data-testid="mark">`）在五种视图里只改几何与样式，不重建 DOM。视图名、副标题、提示语与 `data-view` 见 `tokens.json` / `reference/engine.js`。

| 视图 | 几何与编码 |
| --- | --- |
| **酒单墙** `menu` | 8 行（酒厂 b1→b8）× 12 列（月份 1→12）的六边形杯垫网格；半径 ∝ 盲评分（78.4→5.4px，96.8→10.0px，紧凑 4.2–6.9）；填充 = 酒色 SRM；描边 = 酒厂色；当月整列浅琥珀色带（`#month-band`）。 |
| **色阶带** `spectrum` | 96 款按色阶带排序铺成 4 行 × 24 款；填充 = 酒色；每枚令牌背后有同色度软底色块（96 个 `<rect>`）；色区分界（SRM 9 / 21 / 41）画竖虚线并标注「SRM 9 琥珀 / SRM 21 红棕 / SRM 41 墨黑」；行左标 `SRM 起–止` 与 `第 a–b 名`；半径 ∝ 品鉴票（320→6.2px，2,460→8.8px，紧凑 4.0–5.2）。当月 8 款满透明、其余 0.34。 |
| **配方三角** `recipe` | 等边**三元图**（ternary）：左下 = 麦芽 100%，右下 = 酒花 100%，上 = 辅料 100%；令牌位置 = 重心坐标 `(malt·A + hop·B + adj·C)/100`；三组等值网格（20/40/60/80）分别平行于对边；底边刻度「酒花 HOP % →」、左腰「麦芽 MALT %」、右腰「辅料 ADJ %」；半径 ∝ 品鉴票（3.8–5.4px，紧凑 2.6–3.4）；允许局部重叠，选中令牌置顶（移到 `#mark-layer` 末尾）。当月 8 款满透明、其余 0.34。 |
| **六轴场** `axes` | **平行坐标**（6 根竖轴）：酒精度 3–12、苦度 0–100、色度 0–70、原麦汁 8–26、盲评分 76–100、品鉴票 0–2,600；每款酒 = 6 顶点折线（六边形令牌的 6 个顶点分别插值到 6 根轴的取值点）；填充透明、描边 = 酒厂色；当月 8 条 `opacity 0.95` / 线宽 2.2，其余 `0.16` / 1.4；另设 96 条透明命中线（`data-testid="mark-hit"`，`stroke-width 14`，仅本视图启用）。 |
| **盲评场** `blind` | 6 行 = 6 种风格（IPA / 世涛 / 小麦 / 拉格 / 酸啤 / 赛松，固定顺序）；x = 盲评分（76–100）线性；同一行内按 `(score, beer_id)` 排序后贪心错层（桌面 5 层偏移 `0, ±11, ±22`、间隙 1.8；紧凑 5 层 `0, ±9, ±18`、间隙 0.8）；半径 ∝ 品鉴票（4.2–5.0px，紧凑 3.2–4.0）；行标签 = `风格 × 款数` 与 `均分 x.x`；竖向虚线 = 年度加权均分 89.9。当月 8 款满透明、其余 0.3。 |

> 半径语义：**酒单墙 ∝ 盲评分**（一眼找高分），**色阶带 / 配方三角 / 盲评场 ∝ 品鉴票**（一眼找热门），**六轴场半径 0**（六顶点即读数）。所有映射公式见 `reference/engine.js` 与 `tests/oracle.py`（两处独立实现、逐标记对账）。

### 1.4 侧栏与数据表

- **本月看点**：按当前视图与月份给出 1 段看点（60 条 = 5 视图 × 12 月，文案与数字见 §4.6）。
- **本月酒单**：当月 8 款按品鉴票降序（并列按编号升序），显示竞争名次、酒名、酒厂 · 风格、票数、盲评分；点击行选中该款。
- **酒厂 / 酒款档案**：未选时显示「年度票王酒厂」（山雀酿造，年度票数 18,180 第 1）；点图例显示该酒厂（票数/名次/均分/最高分/票王/风格构成/配方均值）；点酒款显示酒款档案（风格/月份/ABV/IBU/SRM/OG/盲评分/价格/品鉴票/当月名次/配方与占比最高项）。默认选中为空，不压暗图表。
- **数据表**：默认折叠；展开 13 列 × 96 行（编号→酒款→酒厂→月份→风格→酒精度%→苦度 IBU→色度 SRM→原麦汁 °P→盲评分→价格→品鉴票→配方 麦/花/辅），按 b1→b8 × 1→12 升序；手机上表格在卡片内横滚。

---

## 2. 第二轮（R2）：连续变形、播放、选择与深链

**客户点评**：五视图若只是「翻页」，就是五张静态图。「切换时令牌要像被同一只手拨过去」；并且要能自动播放一年、键盘可用、可分享到具体状态。

1. **连续变形**：同一批 96 个 `<path>`。视图切换 600ms；月份切换 420ms；仅选中变化 260ms；`easeOutCubic`（`1−(1−t)³`）。六边形 ↔ 六边形时 6 个顶点直接插值（半径、透明度、线宽同步插值）；六边形 ↔ 六轴折线时 6 个顶点从「六边形顶点」插值到「六轴取值点」，`fill-opacity` 1↔0、路径在闭合/开折线间切换；令牌的填充色/描边色在切换时直接取目标语义色。`body[data-anim-t]` 暴露当前缓动进度（0→1），`body[data-animating]` 暴露是否在补间。
2. **可打断**：补间中途再次切换时，从当前插值帧继续（不跳回起点、不闪烁）；连续快速切换后终态 = 最后目标；收束后无残留 rAF（再等 600ms 几何不变）。
3. **播放一年**：`▶ 播放一年` / `⏸ 暂停`；速度 0.5× / 1× / 2× = 3000 / 1500 / 750 ms 每月；12 月 → 1 月循环；手动改月/切视图/选中会重置节拍；暂停即停；`prefers-reduced-motion: reduce` 时切换瞬时（0ms）、播放 1200ms/月。
4. **选中与聚焦**：点令牌 = 选中该款酒 + 把月份定位到它的发布月 + 聚焦其酒厂；再点同一令牌 = 取消（保留月份）；点图例 = 选中/取消该酒厂；Esc = 清除选中；点本月酒单行 = 选中该款。选中态：选中款 `opacity 1`、其余 `0.15`（选中酒厂则本厂 12 款 `1`、其余 `0.18`）；选中令牌描边加粗（令牌 2.8 / 六轴 3.2）并**置顶**；选中酒厂时六轴场本厂 12 条线宽 2.6。
5. **悬停提示**：悬停任一令牌（六轴场悬停命中线）显示 tooltip：酒厂·酒款、风格、月份、英文厂名、ABV、IBU、SRM、OG、盲评分、价格、品鉴票、配方（麦/花/辅）；移出隐藏；tooltip 不拦截鼠标。
6. **键盘**：图表区（`tabindex=0`）聚焦时 `1–5` 切视图、`←/→` 切月、`Space`/`P` 播放暂停、`Esc` 清除；视图 tablist 支持 `←/→/Home/End` 并移动焦点；月份 radiogroup 支持 `←/→/Home/End`；焦点可见（`:focus-visible` 2px 琥珀深色描边）。
7. **深链**：`#view=<menu|spectrum|recipe|axes|blind>&month=<1-12>[&brewery=<b1..b8>][&beer=<B1-01..B8-12>]`；`beer` 合法时 `brewery` 自动取其酒厂；非法值逐项回退（view→menu、month→1、brewery/beer 丢弃）并**写回规范 hash**；页面内状态变化只用 `history.replaceState`，不堆历史；外部改 hash（`hashchange`）生效。
8. **图例与月份**：8 家酒厂图例（色点 + 名称）可点击，`aria-pressed` 同步；12 个月份按钮（中文月 + 英文缩写）`role=radio`，`aria-checked` 同步；当前月高亮。

---

## 3. 第三轮（R3）：带走、手机、无障碍与工程

**客户点评**：媒体要能直接拿走一张海报和一张表；手机要能看；平台要能过审。

1. **导出 SVG**：`导出当前视图 SVG` → `fumo-2026-<view>-m<month>.svg`。1200×840 自包含海报：顶条、标题「浮沫志.」、副标题、右上「视图 · 月份」与「已选 …／8 家酒厂 × 12 个月 = 96 款月度限定」、当前视图静态层与当月色带、**96 枚令牌**（含 `data-key / data-beer / data-brewery / data-month / data-kind / data-cx / data-cy / data-r / data-opacity / data-selected / data-verts`）、8 家酒厂图例、来源与虚构声明、MIT 行。只允许元素 `svg / title / desc / g / rect / line / text / path / circle`；禁止 `<script>`、`<image>`、`foreignObject`、`href`、`url(`、`style=`、外链字体与 `NaN/undefined`；可独立用浏览器打开。
2. **导出 CSV**：`导出数据 CSV` → `fumo-2026-beers.csv`；表头 + 96 行 × 16 列，UTF-8 BOM、CRLF、**所有字段加引号**；顺序 b1-01 → b8-12；与视图/月份/选中无关；逐字节稳定。
3. **复制链接**：`复制链接` 把含 hash 的完整 URL 写入剪贴板并提示；剪贴板不可用时降级（`execCommand('copy')`），仍失败则提示手动复制；状态区与 toast 反馈。
4. **手机（390×844）**：单栏；KPI 2 列；图表紧凑布局（宽 = 容器宽 ≈ 340，高 430）；月份 6×2；tab 5 等分；图例换行；表格卡内横滚、整页 `scrollWidth == 390`；触控点击令牌可选；无整页横滚。
5. **响应式**：宽度 < 700 触发紧凑几何；桌面 1440×960 下首屏完整露出图表底部（`chart.bottom ≤ 960`）；尺寸变化保留状态与 hash、瞬时重排、不触发补间；≥ 721 单栏/两栏按断点切换（≤1000 单栏、>1000 两栏）。
6. **无障碍**：`lang=zh-CN`；跳转链接 `#main`；唯一 `h1`；tablist/tab、radiogroup/radio、`aria-selected`/`aria-checked`/`aria-pressed`/`aria-expanded` 同步；图表 `role="img"` + `aria-labelledby` + 长 `desc`；`aria-live` 状态区；按钮均有可见文本；表格含 `caption`；焦点可见。
7. **严格 CSP**：`default-src 'none'; style-src 'self'; script-src 'self'; img-src 'self' data:`；无内联脚本、无内联 `style=` 属性、无外部字体/图片/库/网络请求；`file://` 断网可开；控制台零报错。
8. **工程质量**：确定性数据生成器（`python input/generate.py --check`）、目标参考图可复现（`python input/design/make_design.py --check`）、清单校验（`python tests/manifest.py --check`）、独立 oracle 与离线测试（`python -m pytest -q`）。

---

## 4. 验收契约（可自动核对的硬约定）

### 4.1 DOM 与状态

- `body`：`data-view`（五个值之一）、`data-month`（1–12）、`data-brewery`（`b1..b8` 或空）、`data-beer`（`B1-01..B8-12` 或空）、`data-animating`（`true/false`）、`data-playing`、`data-anim-t`（0→1）、`data-ready="true"`。
- `[data-testid="mark"]` 恰 96 个，带 `data-key / data-beer / data-brewery / data-month / data-kind(hex|poly) / data-cx / data-cy / data-r / data-opacity / data-selected / data-poly / data-verts`（`verts` 为 6 组 `x,y`，按角度 `-90°+60°i` 或六轴 i 的顺序）。
- `#month-band`（`<rect data-testid="month-band">`）在酒单墙为当月列带、色阶带为当月行带，其余视图 `opacity=0`；`[data-testid="static-<view>"]` 五组静态层，仅当前视图 `opacity=1`，切换时互补交叉淡入淡出。
- `[data-testid="mark-hit"]` 恰 96 条透明命中线，仅六轴场 `display` 非 none。
- 文本/标题/提示/看点/档案/酒单：`#chart-title` = `视图名 · 月份`；`[data-testid="view-eyebrow"]` = `视图 n / 5`；`view-subtitle` / `view-hint` / `insight` / `live-status` 与 §4.6 一致。
- `[data-testid="month-btn"][data-month]` 12 个（`role=radio`）；`[data-testid="view-tab"][data-view]` 5 个（`role=tab`）；`[data-testid="legend-item"][data-brewery]` 8 个；`[data-testid="month-row"][data-beer]` 8 个；`[data-testid="profile"]` 带 `data-kind="brewery|beer"`、`data-id`；`[data-testid="kpi-total|kpi-weighted|kpi-top|kpi-voteking|kpi-bitter|kpi-strong"]` 与 `-sub`。

### 4.2 五视图几何常量

| 视图 | 关键常量（桌面 / 紧凑） |
| --- | --- |
| 酒单墙 | 左 104/52、右 W−16/W−6、上 62/40、下 H−30/H−22；列宽 (right−left)/12；行高 (bottom−top)/8；六边形半径 5.4–10.0 / 4.2–6.9；色带 `x=colX(month)−colW/2+6`（紧凑 +1）、`y=top−8`（紧凑 −6）、`w=colW−12`（紧凑 −2）、`h=bottom−top+12`（紧凑 +10）、`rx=14/8`。 |
| 色阶带 | 左 106/54、右 W−20/W−8、上 78/58、下 H−58/H−40；行高 (bottom−top)/4；每行 24 款；`x=left+(col+0.5)·pitch`；`y=top+(row+0.5)·rowH`；半径 6.2–8.8 / 4.0–5.2；软底色块 `x=colX−pitch/2+4`、`w=pitch−8`、`y=rowY−11`、`h=22`、`rx=8`（紧凑 +0.8 / −1.6 / −10 / 20 / rx 6）。 |
| 配方三角 | A = (0.19W, 372)（紧凑 46, 368）；B = (0.81W, 372)（紧凑 W−46, 368）；C = (W/2, 56)（紧凑 W/2, 68）；重心坐标；半径 3.8–5.4 / 2.6–3.4。 |
| 六轴场 | x0 = 108/58、x1 = W−34/W−18、top = 96/76、bottom = H−46/H−38；轴间距 (x1−x0)/5；`y=bottom−norm(v,min,max)·(bottom−top)`；DIMS 顺序与定义见 `engine.js` / `oracle.py`。 |
| 盲评场 | 左 104/56、右 W−26/W−8、上 66/46、下 H−46/H−32；行高 (bottom−top)/6；`x=left+norm(score,76,100)·(right−left)`；`rowY=top+(row+0.5)·rowH`；半径 4.2–5.0 / 3.2–4.0；错层偏移 `0,±11,±22` / `0,±9,±18`，间隙 1.8 / 0.8。 |

> 精确到 0.01px 的期望值由 `tests/oracle.py::layout` 给出（与 `reference/engine.js::layout` 独立实现、逐标记对账，容差 0.02px）。颜色：SRM 10 档（≤4/7/10/14/19/25/33/42/54/≥55）；酒厂 8 色见 `tokens.json`。

### 4.3 动效

| 事件 | 时长 | 缓动 | 备注 |
| --- | --- | --- | --- |
| 切视图 | 600ms | easeOutCubic | 六边形↔六轴折线；`fill-opacity` 1↔0；静态层与色带互补交叉淡入淡出 |
| 换月份 | 420ms | easeOutCubic | 酒单墙只动色带；其余视图令牌透明度/位置按目标切换 |
| 仅选中断 | 260ms | easeOutCubic | 透明度/线宽/置顶；Esc 同 |
| 播放 | 1500ms/月（1×）、750ms（2×）、3000ms（0.5×） | — | 减少动态 1200ms/月；12→1 循环 |
| 减少动态 | 0ms | — | `prefers-reduced-motion: reduce` 时全部瞬时 |

### 4.4 文案格式

- 标题：`<视图名> · <中文月份>`（如 `酒单墙 · 一月`）。
- 看点 60 条：模板见 `reference/engine.js::monthInsight` 与 `tests/oracle.py::insight`（逐字一致；并列加「各」：`（各 1,620 票）`）。
- KPI 及副文案、档案字段、酒单行文本、tooltip、Pill/图例文案见 `reference/` 与 `tests/test_story.py` 断言。
- 数字格式：千分位整数 `124,200`；1 位小数 `89.9 / 11.6 / 64.3`；票数 `2,460 票`；色度 `SRM 66`；苦度 `72 IBU`；酒精度 `11.6%vol`；原麦汁 `24.6°P`；价格 `¥62 / 330ml`。

### 4.5 导出与响应式

- 导出 SVG 几何 = `layout(state, 1200, 620, compact=false)` 平移到 y=150，外加 0–150 顶栏与 770–840 图例/页脚；`data-kind` 六轴为 `poly` 其余 `hex`；`data-opacity` 与页面同规则；六轴选中线 `3.2`、其余 `1.5`。
- 导出 CSV：见 §3.2；`tests/oracle.py::csv_text` 为逐字节标准。
- 断点：`W<700` 紧凑（H=430）；`>1000` 两栏（图表 + 320 侧栏）；`≤1000` 单栏；`≤720` 手机单栏/KPI 2 列/月份 6×2/tab 5 等分；`≤1180` KPI 3 列。

### 4.6 不做清单（范围外）

不做后端/数据库/账号/登录/多用户/接口；不做真实数据或真实酒厂/品牌；不做爬虫与实时数据；不依赖第三方图表库/字体/图片/CDN；不要求 Docker、云 CI、原生 App、Firefox/WebKit 或真机适配；不做暗色主题、多语言、音效或 3D。参考成品为纯静态离线单页。

---

## 5. 输入素材与交付物

- **输入素材**：`input/data/`（96 行数据 + 8 酒厂 + meta + 数据字典与全部口径）、`input/design/`（`tokens.json`、`design-notes.md`、1440×960 与 390×844 目标参考图、`make_design.py`）、`input/generate.py`（确定性生成器）、`input/README.md`。
- **参考成品**：`reference/`（`index.html`、`styles.css`、`data.js`、`engine.js`、`app.js`；零构建、零网络、无第三方库；`file://` 直开）。
- **验收 rubric**：`rubric.md`（V/F/Q/S 四族 37 条是/否 + 反例 + 验收原文对照 + 需求→用例映射 + P0 达标线 + 边界样例）。
- **验证**：`tests/`（独立 oracle + 离线 Playwright 套件 + 证据/清单/去重脚本）、`evidence/`（实跑日志、截图、导出样例、指纹、去重、清单）。
- **授权**：全部内容原创虚构，MIT；见 `SOURCES.md` 与 `LICENSE`（覆盖 AI 模型训练、评测与改写加工）。

---

## 6. 验收方式（一句话）

题包四部分齐全 → `python input/generate.py --check` + `python input/design/make_design.py --check` + `python -m pytest -q`（离线 Chromium，全绿）→ 对照 `rubric.md` 逐条判定、按 `evidence/` 复核；参考成品在干净环境用近期桌面 Chromium 打开 `reference/index.html` 即可验收。
