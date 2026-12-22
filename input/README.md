# 输入素材（input/）

本目录是做题者拿到的全部输入：虚构数据、设计 token 与目标参考图、确定性生成器。**不要手改生成产物**；改 `generate.py` 的常量表后重跑即可。

```
input/
├── generate.py              # 唯一数据源（确定性；--check 逐字节校验 4 个产物）
├── README.md                # 本文件
├── data/
│   ├── beers.csv            # 96 行 × 16 列原始字段（8 厂 × 12 月）
│   ├── breweries.json       # 8 家虚构酒厂（名称/英文/主理人/建厂年/定色/一句话）
│   ├── meta.json            # 题目、月份、风格、单位与虚构声明
│   └── README.md            # 数据字典 + 全部口径 + 边界样例
└── design/
    ├── tokens.json          # 颜色 / 酒厂色 / SRM 10 档 / 字体 / 布局 / 动效 / 几何常量
    ├── design-notes.md      # 视觉系统、五视图图形语言与实现约定
    ├── design-desktop.png   # 1440×960 目标参考图（默认态：酒单墙 · 一月）
    ├── design-mobile.png    # 390×844 目标参考图
    └── make_design.py       # 从参考成品默认视图重建参考图；--check 逐字节校验
```

## 使用顺序（做题者）

1. 读 `brief.md`（三轮需求 + §4 验收契约）与 `rubric.md`（判定标准）。
2. 读 `input/data/README.md` 的字段与口径，核对 `beers.csv`。
3. 看 `input/design/design-notes.md` + 两张目标参考图 + `tokens.json`，确定视觉与动效参数。
4. 用 `reference/`（参考成品）与 `tests/oracle.py` 对账自己的实现；`tests/test_story.py` 可作验收预检。

## 复跑（包根）

```bash
python input/generate.py --check           # 4 个产物与生成器一致
python input/generate.py --print           # 打印年度/月度/酒厂读数
python input/design/make_design.py --check # 两张参考图与参考成品默认视图逐字节一致
```

## 说明

- 数据全部虚构：8 家酒厂（泡沫公社 / 苦昼 / 山雀酿造 / 麦浪 / 白夜 / 松针 / 野渡 / 半醒）× 12 个月 = 96 款「月度限定」；无真实生产数据、真实品牌、个人信息。
- 参考图是**参考成品默认视图的截图**（自产素材，不是外部设计稿）；`make_design.py` 依赖 Playwright + Chromium（headless，离线）。
- 原始字段只有 `beers.csv` 的 16 列；月度读数、票王、名次、配方均值、年度读数、色区、看点等全部由口径实时推导（见 `data/README.md` 与 `brief.md` §4）。
