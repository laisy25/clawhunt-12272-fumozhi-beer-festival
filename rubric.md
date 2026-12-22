# 浮沫志 · 2026 澄川精酿啤酒节 — 验收 rubric

> **给谁**：验收方。逐条判定「是 / 否」；每条给出**反例**（出现即判否）与**对应自动用例**（`tests/test_story.py`，离线可复跑）。
> **判定对象**：`brief.md` 的四部分题包（原始需求 / 输入素材 / 参考成品 / rubric），非业务系统。
> **总条数**：46 条（视觉与动效 V1–V8；功能与交互 F1–F21；定量结果 Q1–Q10；来源合规与可复现 S1–S7）。

## 一、达标线与判定规则

- **P0 硬门槛（44 条）**：V3–V8、F1–F21、Q1–Q10、S1–S7 必须全部为「是」。
- **非 P0（2 条）**：V1（首屏质感/信息层级）、V2（手机视觉气质）允许验收方人工复核，可记「是」或「否」，不影响 P0。
- **通过线**：46 条中「是」≥ 44 且 P0 全「是」→ 通过；任一 P0 为「否」→ 不通过，按对应反例与用例定位返工。
- **复跑**：`python -m pytest -q`（离线 Chromium；期望 47 passed）；数据与设计复核：`python input/generate.py --check`、`python input/design/make_design.py --check`、`python tests/manifest.py --check`。

## 二、视觉与动效（V1–V8）

| 编号 | 判定条件（是 / 否） | 反例（判否） | 对应用例 |
| --- | --- | --- | --- |
| V1 | 1440×960 首屏：品牌顶栏 + 标题 + 六 KPI + 图表卡 + 侧栏齐备，首屏露出图表底部（`chart.bottom ≤ 960`）；6 KPI 一行、12 月份一行、5 tab 一行、8 图例一行；两栏布局，侧栏与图表顶端对齐 | 首屏只见 KPI 不见图表；月份折成两行；侧栏跑进图表下方；出现横向滚动条 | `test_desktop_viewport_layout` |
| V2 | 390 手机：单栏、KPI 2 列、月份 6×2、tab 5 等分、图例换行；图表紧凑 340×430；整页无横滚；触控点令牌可选 | 手机沿用桌面 890 宽导致整页横滚；KPI 挤成一行；月份一列排 12 个；点令牌无反应 | `test_mobile_layout_and_touch` |
| V3 | 五视图图形语言互不相同且各自完整：酒单墙=六边形网格、色阶带=排序色带、配方三角=三元三角、六轴场=平行坐标折线、盲评场=蜂群；任一时刻仅当前视图静态层可见；20 组有序切换终态均正确 | 五视图只有 tab 文案变化、令牌位置相同；切到色阶带仍显示酒单墙的月份列带；静态层叠在一起 | `test_transition_all_pairs` |
| V4 | 酒单墙：8 行 × 12 列对齐；行序 = 酒厂 b1→b8、列序 = 1→12 月；半径 ∝ 盲评分（极夜最大、奶盖最小）；填充 = 酒色 SRM、描边 = 酒厂色；当月列带对齐且唯一 | 行列错位；半径按票数而非盲评分；当月列带画在错误月份；色带把令牌盖住 | `test_menu_geometry_matches_oracle` |
| V5 | 色阶带：96 款按 SRM 升序（同色度票数降序、编号升序）排成 4 行 × 24；每枚令牌下有同色软底色块（96 个）；白/琥珀/红棕/墨黑分界与标签正确；桌面令牌两两不重叠 | 按酒厂或月份排序；软底色块缺失或错色；分界线画在错误位置；令牌重叠成团 | `test_spectrum_geometry_and_chips_match_oracle` |
| V6 | 配方三角：三顶点 = 麦芽/酒花/辅料 100%；令牌位于重心坐标；三组等值网格 + 三组刻度 + 三条轴题注；允许局部重叠，选中令牌置顶；无令牌越出三角形 | 三角顶点写反；令牌落在错误比例位置；网格只画一组；选中令牌被压住看不见 | `test_recipe_geometry_matches_oracle` |
| V7 | 六轴场：6 根轴与刻度定义正确；96 条六顶点折线；当月 8 条 0.95/2.2 高亮、其余 0.16/1.4；96 条透明命中线仅本视图启用 | 折线只有 2 个点或仍画成六边形；轴刻度范围与数据不符；命中线在所有视图都拦截点击 | `test_axes_geometry_matches_oracle` |
| V8 | 盲评场：6 风格行、x = 盲评分线性；同分/近分错层且桌面 96 枚令牌两两不重叠；年度加权均分 89.9 虚线；行标签 `风格 × 款数` + `均分`；极夜最右、奶盖最左 | 令牌挤在同一行互相遮挡；同分仍叠在同一点；参考线画在 90.0 而不是 89.9；行标签与数据不符 | `test_blind_geometry_matches_oracle` |

## 三、功能与交互（F1–F21）

| 编号 | 判定条件（是 / 否） | 反例（判否） | 对应用例 |
| --- | --- | --- | --- |
| F1 | `file://` 离线直开：仅加载本地 index.html/styles.css/data.js/engine.js/app.js，零外部请求、零控制台报错；CSP 生效；无内联脚本/样式 | 任何 http(s) 请求、CDN 字体、控制台报错；放宽 CSP 到 `unsafe-inline`；有内联脚本 | `test_offline_boot_no_network` |
| F2 | 默认态 = 酒单墙 · 一月、空选中；六 KPI 数字与副文案逐字正确；默认档案 = 年度票王酒厂（山雀酿造）；本月酒单 8 行、票王晨雾；播放未按下 | KPI 用近似值或占位；默认就压暗其余令牌；档案显示错酒厂；默认月份不是一月 | `test_default_state_and_kpis` |
| F3 | 点令牌：选中该款 + 月份定位到发布月 + 聚焦其酒厂；hash 写为 `#view=…&month=…&brewery=…&beer=…`；再点同一令牌取消（保留月份）；档案切到酒款 | 点令牌只变高亮不换月；再点无法取消；hash 不更新；档案仍显示酒厂 | `test_mark_click_selects_beer_and_month` |
| F4 | 点图例：选中/切换/取消酒厂；本厂 12 款 `opacity 1` 且 `selected`，其余 `0.18`；档案切到该厂并显示票数名次、均分、最高分、票王、风格构成、配方均值 | 图例只能选不能取消；选 b2 却只高亮 b1；其余令牌不变暗；档案字段缺失 | `test_legend_selection_and_focus_opacity` |
| F5 | 点本月酒单行选款；Esc 清除选中并回到默认档案；月份保持不变；再点同行取消；酒款档案字段（ABV/IBU/SRM/OG/评分/价格/票数/当月名次/配方）逐项正确 | 点行不选中；Esc 连月份一起清空；清除后档案停留在旧酒款；名次非竞争排名 | `test_reselect_esc_and_row_click_clear` |
| F6 | 悬停令牌出 tooltip：酒厂·酒款、风格、月份、英文厂名、8 项读数、配方；移出隐藏；色阶带亦可悬停 | tooltip 缺字段或数值错；移出后仍悬浮；tooltip 遮挡导致无法点击令牌 | `test_tooltip_content_and_hide` |
| F7 | 键盘：`1–5` 切视图、`←/→` 切月、`Space`/`P` 播放暂停、`Esc` 清除；tablist `←/→/Home/End` 移焦并切换；月份 radiogroup `←/→/Home/End`；焦点可见 | 按键只在输入框生效；切视图后焦点丢失；radiogroup 方向键不动月份；按钮上按 Space 触发两次播放 | `test_keyboard_tabs_months_and_shortcuts` |
| F8 | 月份切换：酒单墙仅当月色带移动、96 枚令牌不动；标题/看点/按钮/酒单/色带同步；几何与 oracle 一致 | 换月时令牌乱飞；色带不跟；标题月份不更新；酒单仍显示上月 | `test_menu_month_band_switching` |
| F9 | 视图切换 600ms、easeOutCubic；150ms 位置进度 ≈ 0.42–0.75、450ms > 0.88；520ms 仍在动、620ms 收束；中帧严格位于起终点之间 | 切换瞬时完成；用线性而非 easeOutCubic（150ms 进度 0.25 左右）；520ms 已收束；终态与 oracle 不符 | `test_transition_view_timing_and_easing` |
| F10 | 六边形 ↔ 六轴折线：同一批 `<path>` 从闭合六边形插值到六顶点开折线；`fill-opacity` 1→0；回程反向；150ms 时 `fill-opacity` 在 0.3–0.7 | 切到六轴场时重建 DOM 或瞬间跳变；折线直接替换六边形；fill 不淡出；回程不闭合 | `test_transition_morph_to_axes_and_back` |
| F11 | 打断：补间中途切视图从当前帧继续（首帧位移 < 25% 全程）；连续快速切换后终态 = 最后目标；收束后 600ms 几何不变（无残留 rAF） | 打断时跳回起点或跳到终点；快速切 3 次后状态与最后点击不符；收束后令牌继续漂移 | `test_transition_interruption_and_rapid_switch` |
| F12 | 播放：1× 1500ms、2× 750ms、0.5× 3000ms 每月；12→1 循环；暂停即停；手动切月重置节拍；按钮文案/`aria-pressed` 同步 | 速度切换不生效；不循环；暂停后仍推进；手动切月后立即跳月；按钮文字不变 | `test_play_pause_speed_and_loop` |
| F13 | `prefers-reduced-motion: reduce`：所有切换瞬时（0ms、`animating=false`）；播放仍以 1200ms/月推进 | 减少动态下仍有补间；播放直接停止；连点两次后状态错乱 | `test_reduced_motion_instant` |
| F14 | 深链：合法 `view/month/brewery/beer` 正确恢复；`beer` 自动带出 `brewery`；非法值逐项回退并写回规范 hash；外部改 hash（`hashchange`）生效且写回规范 | 非法 month 报错或保持 99；beer 合法但 brewery 不联动；非法 hash 不写回；hashchange 无反应 | `test_hash_deeplink_and_invalid_fallback` |
| F15 | 复制链接：写入含 hash 的完整 URL 并提示；剪贴板被拒时降级 `execCommand`；仍失败提示手动复制 | 复制的是不带 hash 的首页；剪贴板失败静默无提示；toast 不出现 | `test_copy_link_and_fallback` |
| F16 | 选中酒款在五视图一致：仅选中款 `opacity 1`、其余 `0.15`；选中款线宽 2.8（令牌）/3.2（六轴），其余 1.4/1.5；选中令牌在 `#mark-layer` 末尾（置顶） | 切换视图后选中丢失；其余令牌仍满透明；选中款被压在下面；线宽不分选中/未选中 | `test_selection_highlight_all_views` |
| F17 | 静态层交叉淡入淡出：100ms 时旧/新静态层透明度互补（和 ≈ 1）、均未到 0/1；色带随视图淡出/淡入；600ms 后只余当前层 | 静态层瞬间硬切；两层同时为 1 叠字；色带在色阶带仍可见 | `test_static_layer_crossfade` |
| F18 | 数据表：默认折叠；展开 13 列 × 96 行、逐格 = oracle；再点收起；`aria-expanded`/`aria-controls` 同步 | 默认展开；行序错乱；少列/多列；单元格格式与 oracle 不一致；无法收起 | `test_data_table_matches_oracle` |
| F19 | 尺寸变化（1440→900→390→1440）：保留视图/月份/选中/hash；瞬时重排不补间；三档几何均对 oracle；无整页横滚 | resize 后状态丢失；仍跑 600ms 补间；390 下仍用桌面几何；出现整页横滚 | `test_resize_relayout` |
| F20 | 无障碍：`lang=zh-CN`；skip link→`#main`；唯一 h1；tablist/tab、radiogroup/radio、`aria-selected/checked/pressed/expanded` 同步；图表 `role=img` + labelledby + desc；≥2 个 `aria-live`；按钮均有文本；表格有 caption；`:focus-visible` 可见 | 只有 div 无角色；`aria-selected` 不随 tab 更新；图表无替代文本；tab 焦点不可见；skip link 不可见 | `test_accessibility_contract` |
| F21 | 六轴场真实鼠标点击命中线可选款并定位发布月；再点同线取消；档案/hash/几何同步 | 六轴场只能靠图例选款，点线无反应；点中别的线；再点不取消 | `test_axes_line_click` |

## 四、定量结果（Q1–Q10）

| 编号 | 判定条件（是 / 否） | 反例（判否） | 对应用例 |
| --- | --- | --- | --- |
| Q1 | 数据完整：96 行 = 8 厂 × 12 月、编号唯一、字段在范围内、配方三列恒和 100、风格覆盖 6 种；`generate.py --check` 一致；`data.js` 仅含原始字段 | 行数不是 96；某月缺厂；配方和 101；`data.js` 混入派生字段；`--check` 失败 | `test_data_integrity_and_months` |
| Q2 | 极值与并列：票王 B1-01 2,460；最高分 B5-08 96.8；最苦 B2-05/B6-03 并列 96；最烈/最黑/最高 OG = B2-04；最浅 SRM 3 = B4-01/B4-05；最低分 B8-06 78.4；三月票王并列 1,620；竞争名次 1,1,3… | 极值算错；并列未列出；竞争名次写成 1,2,3；配方均值四舍五入和偏离 100 超过 0.3 | `test_oracle_extremes_ties_and_recipe_sum` |
| Q3 | 年度读数：总票 124,200、加权均分 89.9、最高分 96.8、票王 2,460、最苦 96、最烈 11.6；月度票数序列与 12 个月合计可复算；CSV 16 列 / 97 行 / 表头；看点样例逐字 | 加权均分算成算术平均（89.4 左右）；总票 ≠ 124,200；CSV 列数不对；票数无千分位 | `test_oracle_formats_and_kpis` |
| Q4 | 60 条看点（数据层）：5 视图 × 12 月全部以月份开头、含各自视图口径、互不重复；每月 8 款合计出现在酒单看点 | 某视图文案缺口径；两条重复；月份错位；合计与 8 款之和不符 | `test_oracle_insights_all_views` |
| Q5 | 页面 60 条看点：逐视图 × 逐月与 oracle **逐字一致**；标题/副标题/提示/live 区同步；动画收束后 `animT=1` | 看点与 oracle 差一个标点或数字；切月后文案未更新；标题月份错 | `test_insights_match_oracle_all_views` |
| Q6 | 12 个月酒单（行序/竞争名次/票数/评分）+ 8 家酒厂档案（票数名次/均分/最高分/票王/风格构成/配方均值）+ 4 个边界酒款档案逐字段 = oracle | 酒单按编号而非票数排；并列名次跳号；档案字段算错；边界款名次错 | `test_month_list_and_brewery_profiles` |
| Q7 | 导出 SVG（色阶带/配方三角/六轴场/盲评场 + 六轴选中）：96 枚令牌几何（`data-cx/cy/r/verts/kind/opacity/fill-opacity/stroke-width`）= oracle 的 1200×620 导出布局；六轴为 6 点折线；当月高亮与选中透明度正确 | 导出少令牌；几何与页面/规格不一致；六轴导出成六边形；选中态透明度没进导出 | `test_export_svg_all_views_and_selection` |
| Q8 | 导出 SVG（酒单墙 · 一月）：1200×840、96 标记、色带、8 厂图例、月份、标题/来源/虚构/MIT；元素白名单内、无禁用内容；可独立打开渲染（bbox > 1100×700） | 缺色带或图例；含 `<image>`/`href`/`url(`/`style=`/脚本；打开报错；宽高不是 1200×840 | `test_export_svg_menu` |
| Q9 | 导出 CSV 逐字节 = oracle：BOM + CRLF + 全字段引号、16 列 × 97 行、B2-04 行精确；与视图/月份/选中无关（重复导出字节相同） | 缺 BOM；LF 而非 CRLF；字段未加引号；随视图变化；行序按月份而非 b1→b8 | `test_export_csv_exact` |
| Q10 | 手机紧凑几何（340×430）与桌面同源：五视图 96 枚令牌顶点均在画布内、逐标记 = oracle、无整页横滚；表格卡内横滚且行数 96 | 手机用另一套坐标导致与 oracle 不符；令牌出界；整页横滚；表格撑破卡片 | `test_mobile_layout_and_touch` |

## 五、来源合规与可复现（S1–S7）

| 编号 | 判定条件（是 / 否） | 反例（判否） | 对应用例 |
| --- | --- | --- | --- |
| S1 | 素材来源与授权：全部原创虚构；无真实酒厂/真实生产数据/个人信息/第三方受限素材；MIT 授权覆盖 AI 模型训练、评测与改写加工；`SOURCES.md` 逐文件映射 | 使用真实品牌/真实销量数据；素材无授权或仅限非商用；缺训练/改写授权；`LICENSE` 不是 MIT | `test_sources_license_and_compliance` |
| S2 | 设计稿与 tokens 一致：`make_design.py --check` 逐字节一致；1440×960 / 390×844 存在；8 酒厂色、SRM 10 档、动效/几何常量与引擎/CSS 一致；`design-notes.md` 说明五视图与参考图 | 设计稿与成品不符；tokens 与 CSS/JS 色值不一致；缺少目标参考图；设计稿靠手工改图 | `test_design_assets_and_tokens` |
| S3 | 输入可追溯：`generate.py` 是唯一数据源、`--check` 一致；`beers.csv` 与 `data.js` 同源；原始 16 列与 oracle 一致 | 手改 CSV 与生成器不一致；`data.js` 与 CSV 行不同；随机数或时间依赖导致不可复现 | `test_data_reproducible_from_generator` |
| S4 | 不与其他单重复：三列指纹（brief/data/key）齐全；与同批 5 包逐文件 0 个相同；视图标签交集为空；18 个主题专属词在他包 0 个出现 | 与 #12274/#12275/#12277/#12278/#11679 任一文件逐字节相同；复用同批视图标签；出现他包主题词（岚城/青岚/鹭湾/银幕等） | `test_identify_and_dedup` |
| S5 | 四部分齐全且同处一仓库：`brief.md`（三轮 + 验收契约）、`input/`（数据/设计/生成器）、`reference/`（可运行成品）、`rubric.md`；README/许可证/测试/证据目录齐备 | 只有方案没有题包；四部分散落多个仓库；缺 rubric 或缺参考成品 | `test_four_parts_present` |
| S6 | 证据包完整：`tests.txt`（≥40 passed、0 failed）、`fresh-clone.txt`、`oracle.txt`（60 看点 + 读数）、`identify.txt`、`cross-check.txt`、6 张桌面截图 + 2 张手机整页、6 份导出 SVG、CSV 样例、`summary.md`、`repro.txt`；`manifest.py --check` 一致 | 无实跑日志或日志非 UTF-8；截图/导出缺失；清单与磁盘不符；fresh clone 未复跑 | `test_evidence_bundle` |
| S7 | README 可复跑、限制如实：启动方式、最小验收读数、四部分导览、五条验收对照、复跑命令、干净环境与依赖、跨环境/未验证范围、Docker/CI 声明、工期与修改边界 | README 只有宣传语；无复跑命令；把未验证的 Linux/Firefox/真机写成已测；承诺 Docker/CI | `test_readme_acceptance_and_commands` |

## 六、验收原文对照（ClawHunt #12272 五条）

| 验收原文 | 本包落点 | 判定要点 |
| --- | --- | --- |
| 1 | 一道完整的「图表切换过渡·Visual Coding SVG 与动画·专家」题：原始需求、输入素材、参考成品、rubric 四部分齐全，放一个目录/仓库 | `brief.md`（三轮 + §4 契约）、`input/`（数据/设计/生成器）、`reference/`（离线成品）、`rubric.md`；README 导览；同一 git 仓库 | S5、V3、Q1；`test_four_parts_present`、`test_data_reproducible_from_generator` |
| 2 | 参考成品能在干净环境启动运行，与原始需求逐条对应，达可交付水准 | 离线成品（零构建/零网络/零第三方库）；`evidence/tests.txt` 47 passed；五视图截图、6 份导出、CSV 样例、oracle 读数；README 最小验收步骤 | F1、F9–F13、Q5–Q10、V4–V8；`test_offline_boot_no_network` 等 30+ 用例 |
| 3 | rubric 对视觉、功能、定量结果各有可判定（是/否）的达标条件 | `rubric.md` 46 条（V8 / F21 / Q10 / S7）+ 每条反例 + 验收原文对照 + 边界样例 + P0 达标线；全部映射到真实用例 | 本节表格与 §一；`test_rubric_has_yes_no_items_in_three_families_and_test_mapping` |
| 4 | 附素材来源与授权说明（覆盖训练并允许改写） | `SOURCES.md`（逐文件 → 生成脚本 → 授权条款）+ `LICENSE`（MIT + 训练/评测/改写附加说明）；全部虚构原创；无外部素材 | S1、S2、S3；`test_sources_license_and_compliance`、`test_design_assets_and_tokens` |
| 5 | 属指定场景与题型，不与其他单重复 | 场景 = 图表切换过渡（五视图连续变形）；题型 = Visual Coding SVG 与动画（专家）；`evidence/cross-check.txt`：与同批 5 包逐文件 0 相同、视图交集空、18 主题词 0 命中 | S4；`test_identify_and_dedup` |

### 验收 2「逐条对应需求」编号映射（R1–R3 → 成品 → 用例）

| 需求条目 | 成品落点（文件 / 字段） | 用例 |
| --- | --- | --- |
| R1.1 数据与口径（月度票数/均分、加权均分、极值、竞争名次、配方、色区） | `reference/engine.js::buildModel / kpis`；`input/data/README.md` | `test_oracle_extremes_ties_and_recipe_sum`、`test_oracle_formats_and_kpis` |
| R1.2 五视图（酒单墙/色阶带/配方三角/六轴场/盲评场） | `engine.js::layout` + `app.js::applyFrame`；`data-view` | `test_menu_geometry_matches_oracle`、`test_spectrum_geometry_and_chips_match_oracle`、`test_recipe_geometry_matches_oracle`、`test_axes_geometry_matches_oracle`、`test_blind_geometry_matches_oracle` |
| R1.3 六 KPI / 本月酒单 / 酒厂&酒款档案 / 数据表 | `index.html` KPI；`app.js::fillKpis / renderMonthList / renderProfile`；`engine.js::tableRows` | `test_default_state_and_kpis`、`test_month_list_and_brewery_profiles`、`test_data_table_matches_oracle` |
| R1.4 60 条看点 | `engine.js::monthInsight`；`tests/oracle.py::insight` | `test_oracle_insights_all_views`、`test_insights_match_oracle_all_views` |
| R2.1 连续变形（600/420/260ms、easeOutCubic、六边形↔六轴折线）与打断 | `app.js::startAnim / lerpFrame / setState`；`body[data-anim-t]` | `test_transition_view_timing_and_easing`、`test_transition_morph_to_axes_and_back`、`test_transition_interruption_and_rapid_switch`、`test_transition_all_pairs` |
| R2.2 播放、速度、循环、暂停、减少动态 | `app.js::togglePlay / scheduleTick`；`prefers-reduced-motion` | `test_play_pause_speed_and_loop`、`test_reduced_motion_instant` |
| R2.3 选中/图例/酒单行/Esc/tooltip/键盘/深链/图例与月份状态 | `app.js::toggleBeer / toggleBrewery / clearSelection / tooltipHtml / onGlobalKey / parseHash` | `test_mark_click_selects_beer_and_month`、`test_legend_selection_and_focus_opacity`、`test_reselect_esc_and_row_click_clear`、`test_tooltip_content_and_hide`、`test_keyboard_tabs_months_and_shortcuts`、`test_hash_deeplink_and_invalid_fallback`、`test_hashchange_applies`、`test_selection_highlight_all_views`、`test_axes_line_click` |
| R3.1 导出 SVG / CSV、复制链接 | `app.js::buildExportSvg / exportCsv / copyLink`；`engine.js::csvText` | `test_export_svg_menu`、`test_export_svg_all_views_and_selection`、`test_export_csv_exact`、`test_copy_link_and_fallback` |
| R3.2 手机 390、响应式重排、无障碍、严格 CSP | `styles.css` 断点；`index.html` 语义/aria/CSP；`app.js::relayout` | `test_mobile_layout_and_touch`、`test_desktop_viewport_layout`、`test_resize_relayout`、`test_accessibility_contract`、`test_offline_boot_no_network` |
| R3.3 数据/设计可复现、证据、去重、文档 | `generate.py`、`make_design.py`、`manifest.py`、`cross_check.py`、`identify.py`、`evidence/`、README/SOURCES | `test_data_reproducible_from_generator`、`test_design_assets_and_tokens`、`test_evidence_bundle`、`test_identify_and_dedup`、`test_sources_license_and_compliance`、`test_readme_acceptance_and_commands`、`test_four_parts_present` |

## 七、边界样例（验收时优先抽查）1. **并列极值**：最苦 96 IBU = 苦昼·铁锚（B2-05）与 松针·松脂（B6-03）；最浅 SRM 3 = 麦浪·初雪（B4-01）与 麦浪·晨露（B4-05）；最低价 22 元同此两款 → 文案必须写「各 / 并列」。
2. **评分并列**：95.6 = 山雀·云雾 / 野渡·野菌；92.4 = 泡沫·春分 / 山雀·溪石 / 松针·松风；90.8 = 苦昼·重炮 / 山雀·野莓；88.6 = 泡沫·午后 / 苦昼·铅灰 / 麦浪·谷仓 / 松针·篝火。
3. **月度并列**：三月票王 1,620 票 = 泡沫·纸飞机 / 山雀·雾松；一月最高分 91.8 = 泡沫·晨雾 / 野渡·渡口；十二月最苦 38 IBU = 泡沫·小满 / 苦昼·长夜；六月最浅 SRM 6 三款并列。
4. **单点边界**：B2-04 黑潮 = 最烈 11.6 + 最黑 66 + 最高 OG 24.6；B5-08 极夜 = 最高分 96.8 + 最高价 68；B1-01 晨雾 = 票王 2,460；B8-06 奶盖 = 最低分 78.4 + 最低票 320；B4-05 晨露 = 最低 ABV 3.2；B8-01 早安 = 最低 IBU 8。
5. **三元边界**：B4-01 初雪 = 88/9/3（最靠麦芽角）；B2-05 铁锚 = 46/48/6（最靠酒花角）；B7-08 雨林 = 44/11/45（最靠辅料角）；任一行三项恒和 100。
6. **色区边界**：SRM 8/9（浅金/琥珀）、20/21（琥珀/红棕）、40/41（红棕/墨黑）各取数据中实测款（如 B3-09 山楂 9 琥珀；B4-01 3 浅金；B6-01 34 红棕；B2-04 66 墨黑）。
7. **盲评场错层**：酸啤 90.0 三款（山谷 B3-12 / 气泡 B5-07 / 滩涂 B7-10）与 89.8 两款（山楂 B3-09 / 石阶 B7-03）必须错层；极夜 96.8 与 夜猎 93.4 不得与邻点重叠。
8. **选中断言**：选 B5-08 后切五视图，仅 B5-08 满透明；axes 线宽 3.2、其余 1.5；令牌视图 2.8、其余 1.4；B5-08 在 `#mark-layer` 末尾。
9. **月份边界**：1 月 ↔ 12 月循环；12 月 8 款中 0 款越过 1,500 票线（文案「0 款」）；3 月票王并列（文案「各 1,620 票」）。
10. **导出边界**：酒单墙导出含色带、其余视图不含；六轴场导出为 6 点折线（`fill-opacity=0`）；所有导出无 `style=`/`href`/`url(`/`<image>`/`<script>`。
11. **深链边界**：`#view=blind&month=13&brewery=b2&beer=NOPE` → 回退 `#view=blind&month=1&brewery=b2`；`#view=axes&month=8&beer=B5-08` → 规范写为 `…&brewery=b5&beer=B5-08`。
12. **插值边界**：切视图 150ms 时 `anim-t ≈ 0.58`；切到六轴场 150ms 时 `fill-opacity ≈ 0.58` 且 `d` 已是开折线；520ms 仍 `animating=true`，620ms 收束；打断首帧位移 < 全程 25%。

## 七b、定量断言编号清单（供逐条勾选；文件 + 字段落点）

| 编号 | 定量断言 | 阈值 / 数值 | 落点（文件::字段/属性） | 用例 |
| --- | --- | --- | --- | --- |
| A1 | 五视图逐标记几何 = oracle | 中心/半径/6 顶点/透明度/线宽误差 ≤ 0.02px（桌面 890×460、紧凑 340×430、导出 1200×620） | `reference/engine.js::layout` ↔ `tests/oracle.py::layout`；`mark[data-cx/cy/r/verts/opacity]` | 五视图几何 5 项 + `test_transition_all_pairs` + `test_export_svg_all_views_and_selection` |
| A2 | 20 组有序视图切换终态 | 20/20 与 oracle 一致；仅当前静态层 opacity=1；kind 仅 axes 为 poly | `body[data-view]`、`[data-testid="static-*"]`、`mark[data-kind]` | `test_transition_all_pairs` |
| A3 | 过渡时长与缓动 | 600ms / 420ms / 260ms；150ms 进度 0.42–0.75；450ms > 0.88；520ms 仍动；620ms 收束 | `app.js::DURATION`、`body[data-anim-t]`、`mark[data-cx/cy]` | `test_transition_view_timing_and_easing` |
| A4 | 打断与无残留 | 打断首帧位移 < 全程 25%；收束后 600ms 几何不变 | `app.js::startAnim/setState`；`body[data-animating]` | `test_transition_interruption_and_rapid_switch` |
| A5 | 六边形↔六轴 morph | 150ms `fill-opacity` ∈ 0.3–0.7；axes 5 个 L、无 Z、r=0；回程闭合 r>0 | `mark[data-kind/fill-opacity/d/r]` | `test_transition_morph_to_axes_and_back` |
| A6 | 播放节拍与循环 | 1× 1500ms、2× 750ms、0.5× 3000ms/月；12→1；减少动态 1200ms/月、切换 0ms | `app.js::PLAY_MS/REDUCED_PLAY_MS`；`body[data-month]` | `test_play_pause_speed_and_loop`、`test_reduced_motion_instant` |
| A7 | 色阶带排序与软底 | 96 款 = 4×24；排序 `(SRM↑, 票数↓, 编号↑)`；软底 rect 96；分界 3 条 | `engine.js::ribbonOrder`；`static-spectrum rect/line` | `test_spectrum_geometry_and_chips_match_oracle` |
| A8 | 盲评场错层 | 桌面 96 枚两两不重叠（间距 ≥ r₁+r₂−0.05）；同分 90.0 三款同 x 三 y | `engine.js::packLane`；`mark[data-cx/cy/r]` | `test_blind_geometry_matches_oracle` |
| A9 | 导出 SVG 定量 | 96 标记；1200×840；逐标记 = oracle（1200×620）；仅白名单元素；bbox > 1100×700 | `app.js::buildExportSvg`；`svg path[data-testid="mark"]` | `test_export_svg_menu`、`test_export_svg_all_views_and_selection` |
| A10 | 导出 CSV 定量 | 97 行 × 16 列；BOM + CRLF + 全引号；逐字节 = oracle；与状态无关 | `engine.js::csvText`；`export-sample.csv` | `test_export_csv_exact` |
| A11 | 数据/看定量 | 总票 124,200；加权均分 89.9；12 个月票数序列；60 条看点逐字 = oracle | `engine.js::kpis/monthInsight`；`visible text` | `test_oracle_formats_and_kpis`、`test_insights_match_oracle_all_views` |
| A12 | 布局/手机定量 | 1440：`chart.bottom ≤ 960`、`wrapW 850–950`、6 KPI 一行；390：`scrollW=390`、`svgW 300–360`、`svgH=430` | `styles.css` 断点；`app.js::measure`；`body.scrollWidth` | `test_desktop_viewport_layout`、`test_mobile_layout_and_touch`、`test_resize_relayout` |

## 八、复核方式

1. `git clone` 仓库或解压交付包；按 `README.md`「最小启动验收」用近期桌面 Chromium 打开 `reference/index.html`（断网亦可）。
2. 数据/设计/清单复核：`python input/generate.py --check`、`python input/design/make_design.py --check`、`python tests/manifest.py --check`、`python identify.py`、`python tests/cross_check.py`。
3. 自动验收：`pip install pytest==9.2.0 playwright==1.62.0 pillow` + `python -m playwright install chromium`；`python -m pytest -q` → 期望 **47 passed**（离线 `file://`，Chromium headless；Windows 11 + Python 3.14 实跑，`evidence/tests.txt`）。
4. 对照本表逐条判「是 / 否」；P0 任一「否」即不通过。视觉气质项 V1/V2 由验收方人工确认。证据与读数的对应关系见 `evidence/summary.md` 与 `evidence/oracle.txt`。
