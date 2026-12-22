#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""浮沫志 · 2026 澄川精酿啤酒节 — 输入数据生成器（确定性、无外部依赖）。

用法：
  python input/generate.py            # 重建 input/data/* 与 reference/data.js
  python input/generate.py --check    # 只校验现有文件与生成器一致（不写盘）
  python input/generate.py --print    # 打印派生口径与关键读数（设计/复核用）

数据全部为虚构：8 家酒厂 × 12 个月 = 96 款「月度限定」酒。
原始字段：酒名、风格、酒精度 ABV、苦度 IBU、色度 SRM、原麦汁浓度 OG、盲评分、
价格、品鉴票、配方（麦芽 / 酒花 / 辅料，三者恒和为 100）。
月度票数、月度均分、票王、配方均值、名次与年度读数均由口径推导（见 brief.md §4 与 input/data/README.md）。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "input" / "data"
REF = ROOT / "reference"

SEED_NOTE = "固定常量表（非随机）；本文件即唯一数据源"

MONTHS = [
    {"month": 1, "label": "一月", "short": "1月", "days": 31},
    {"month": 2, "label": "二月", "short": "2月", "days": 28},
    {"month": 3, "label": "三月", "short": "3月", "days": 31},
    {"month": 4, "label": "四月", "short": "4月", "days": 30},
    {"month": 5, "label": "五月", "short": "5月", "days": 31},
    {"month": 6, "label": "六月", "short": "6月", "days": 30},
    {"month": 7, "label": "七月", "short": "7月", "days": 31},
    {"month": 8, "label": "八月", "short": "8月", "days": 31},
    {"month": 9, "label": "九月", "short": "9月", "days": 30},
    {"month": 10, "label": "十月", "short": "10月", "days": 31},
    {"month": 11, "label": "十一月", "short": "11月", "days": 30},
    {"month": 12, "label": "十二月", "short": "12月", "days": 31},
]

BREWERIES = [
    {"id": "b1", "name": "泡沫公社", "en": "FLOAT COMMUNE", "short": "泡沫",
     "founded": 2017, "keeper": "陈沫", "color": "#C97C1E",
     "tagline": "把第一口泡沫留给排队的人。"},
    {"id": "b2", "name": "苦昼", "en": "BITTER DAY", "short": "苦昼",
     "founded": 2019, "keeper": "周昼", "color": "#C0503A",
     "tagline": "苦得有理有据。"},
    {"id": "b3", "name": "山雀酿造", "en": "TIT BREWING", "short": "山雀",
     "founded": 2020, "keeper": "林雀", "color": "#6A9440",
     "tagline": "把山里的果子丢进发酵罐。"},
    {"id": "b4", "name": "麦浪", "en": "GRAIN WAVE", "short": "麦浪",
     "founded": 2015, "keeper": "麦禾", "color": "#A98A55",
     "tagline": "麦子是主角，别的都是标点。"},
    {"id": "b5", "name": "白夜", "en": "WHITE NIGHT", "short": "白夜",
     "founded": 2021, "keeper": "白夜", "color": "#2F8A8F",
     "tagline": "越夜越清醒。"},
    {"id": "b6", "name": "松针", "en": "PINE NEEDLE", "short": "松针",
     "founded": 2018, "keeper": "松岩", "color": "#8A63A8",
     "tagline": "松脂、烟雾与火。"},
    {"id": "b7", "name": "野渡", "en": "WILD FERRY", "short": "野渡",
     "founded": 2016, "keeper": "渡野", "color": "#5674B8",
     "tagline": "野菌自己会说话。"},
    {"id": "b8", "name": "半醒", "en": "HALF AWAKE", "short": "半醒",
     "founded": 2022, "keeper": "苏半", "color": "#C86A82",
     "tagline": "再喝半杯就醒。"},
]

STYLES = ["IPA", "世涛", "小麦", "拉格", "酸啤", "赛松"]

# 每行 = (酒名, 风格, ABV%, IBU, SRM, OG°P, 盲评分, 价格元, 品鉴票, 麦芽%, 酒花%)；辅料% = 100 − 麦芽 − 酒花。
# 月份 = 行在厂牌内的序号（1..12）；全部为虚构常量。
BEERS = {
    "b1": [
        ("晨雾", "小麦", 4.8, 12, 5, 11.2, 91.8, 28, 2460, 72, 10),
        ("午后", "拉格", 4.6, 16, 4, 10.8, 88.6, 26, 1880, 80, 12),
        ("纸飞机", "IPA", 5.8, 48, 8, 14.2, 89.4, 36, 1620, 72, 16),
        ("白衬衫", "小麦", 4.4, 10, 6, 10.6, 86.8, 26, 1040, 74, 9),
        ("长椅", "拉格", 4.2, 14, 4, 10.2, 87.6, 24, 980, 82, 10),
        ("橘子汽水", "赛松", 5.6, 26, 6, 12.8, 90.2, 34, 1420, 68, 14),
        ("旧磁带", "IPA", 6.2, 56, 9, 15.0, 90.6, 38, 1560, 66, 20),
        ("春分", "小麦", 4.6, 11, 5, 11.0, 92.4, 28, 1760, 70, 10),
        ("屋檐", "拉格", 4.0, 18, 4, 9.8, 86.2, 24, 860, 82, 11),
        ("蝉鸣", "酸啤", 4.8, 9, 7, 10.6, 88.2, 32, 1120, 70, 9),
        ("晚风", "IPA", 6.0, 52, 8, 14.6, 91.0, 36, 1640, 68, 19),
        ("小满", "世涛", 7.6, 38, 32, 16.4, 90.4, 42, 1480, 68, 14),
    ],
    "b2": [
        ("苦丁", "IPA", 6.8, 72, 10, 16.2, 88.8, 42, 1520, 48, 44),
        ("铅灰", "IPA", 7.2, 82, 11, 17.0, 88.6, 44, 1380, 46, 46),
        ("深井", "世涛", 8.6, 54, 42, 19.4, 90.2, 48, 1260, 52, 38),
        ("黑潮", "世涛", 11.6, 72, 66, 24.6, 91.2, 62, 1680, 50, 42),
        ("铁锚", "IPA", 8.2, 96, 12, 18.6, 93.2, 46, 1560, 46, 48),
        ("灰烬", "赛松", 6.0, 34, 8, 13.4, 87.4, 38, 920, 50, 42),
        ("铁幕", "世涛", 9.4, 62, 50, 21.0, 89.6, 52, 1180, 52, 40),
        ("重炮", "IPA", 8.0, 88, 14, 18.4, 90.8, 48, 1340, 44, 48),
        ("锈钉", "酸啤", 5.2, 12, 7, 12.0, 79.6, 36, 640, 46, 10),
        ("暗涌", "IPA", 7.0, 78, 10, 16.8, 89.8, 42, 1280, 46, 46),
        ("夜航", "世涛", 8.8, 58, 46, 20.2, 90.0, 50, 1140, 52, 38),
        ("长夜", "赛松", 6.4, 38, 7, 13.8, 86.4, 36, 760, 50, 42),
    ],
    "b3": [
        ("青穗", "酸啤", 4.6, 10, 5, 10.2, 89.2, 30, 1280, 54, 12),
        ("山桃", "小麦", 4.8, 12, 6, 11.2, 90.6, 28, 1460, 56, 12),
        ("雾松", "赛松", 6.2, 30, 7, 13.6, 91.4, 38, 1620, 52, 16),
        ("野莓", "酸啤", 5.0, 9, 8, 10.8, 90.8, 32, 1380, 50, 12),
        ("溪石", "小麦", 4.6, 11, 6, 11.0, 92.4, 28, 1780, 56, 12),
        ("青梅", "酸啤", 4.8, 10, 7, 10.4, 91.6, 30, 1540, 52, 11),
        ("云雾", "赛松", 6.8, 34, 8, 14.4, 95.6, 40, 1980, 51, 16),
        ("刺梨", "小麦", 5.2, 13, 5, 11.8, 90.4, 30, 1780, 55, 12),
        ("山楂", "酸啤", 5.4, 10, 9, 11.4, 89.8, 34, 1220, 48, 10),
        ("松露", "赛松", 7.2, 32, 9, 15.2, 91.8, 42, 1680, 52, 15),
        ("稻花", "小麦", 4.4, 11, 4, 10.6, 88.4, 28, 1160, 56, 12),
        ("山谷", "酸啤", 5.6, 10, 8, 11.6, 90.0, 34, 1300, 50, 11),
    ],
    "b4": [
        ("初雪", "拉格", 3.8, 12, 3, 9.2, 84.6, 22, 1120, 88, 9),
        ("麦芽糖", "小麦", 4.6, 10, 6, 11.4, 86.4, 26, 1240, 84, 10),
        ("金色池塘", "拉格", 4.4, 16, 4, 10.6, 87.2, 24, 1360, 86, 11),
        ("青麦", "赛松", 5.8, 26, 7, 13.2, 87.8, 34, 1080, 82, 12),
        ("晨露", "拉格", 3.2, 10, 3, 8.6, 85.8, 22, 960, 88, 9),
        ("麦垛", "小麦", 4.8, 12, 6, 11.8, 86.0, 26, 1040, 84, 10),
        ("黄铜", "拉格", 4.8, 22, 5, 11.6, 88.0, 28, 1180, 85, 11),
        ("谷仓", "赛松", 6.4, 30, 8, 14.2, 88.6, 36, 1160, 80, 13),
        ("稻草人", "小麦", 5.0, 11, 5, 11.8, 87.0, 26, 1000, 84, 10),
        ("原野", "拉格", 4.2, 18, 4, 10.2, 88.2, 24, 1220, 86, 11),
        ("云朵", "小麦", 4.4, 9, 7, 11.6, 86.6, 26, 980, 84, 11),
        ("冬麦", "拉格", 4.6, 20, 5, 11.2, 87.4, 26, 1100, 86, 11),
    ],
    "b5": [
        ("月光", "小麦", 4.8, 12, 5, 11.6, 91.2, 30, 1620, 62, 14),
        ("白噪", "IPA", 6.4, 58, 9, 15.6, 92.2, 40, 1500, 60, 24),
        ("青柠", "酸啤", 4.6, 9, 6, 10.4, 89.6, 32, 1240, 58, 12),
        ("凌晨四点", "拉格", 4.2, 14, 4, 10.0, 88.4, 26, 1080, 66, 14),
        ("霓虹", "赛松", 6.6, 32, 7, 14.0, 91.4, 38, 1580, 60, 20),
        ("露台", "小麦", 4.6, 10, 6, 11.2, 89.2, 28, 1260, 62, 13),
        ("气泡", "酸啤", 5.2, 9, 7, 11.0, 90.0, 34, 1360, 58, 12),
        ("极夜", "世涛", 10.2, 58, 62, 22.8, 96.8, 68, 2140, 60, 18),
        ("午夜电台", "IPA", 7.4, 76, 11, 17.4, 92.6, 44, 1700, 58, 24),
        ("晚课", "赛松", 5.8, 28, 8, 13.0, 89.8, 36, 1180, 60, 20),
        ("雨夜", "酸啤", 5.0, 10, 8, 10.8, 90.4, 32, 1300, 56, 12),
        ("初白", "小麦", 4.4, 11, 5, 10.8, 88.8, 28, 1020, 62, 13),
    ],
    "b6": [
        ("松塔", "世涛", 7.8, 42, 34, 17.6, 89.4, 44, 1480, 56, 28),
        ("松风", "赛松", 6.2, 30, 7, 13.6, 92.4, 38, 1640, 56, 30),
        ("松脂", "IPA", 7.8, 96, 11, 17.8, 92.8, 46, 1420, 48, 46),
        ("松烟", "世涛", 9.0, 56, 48, 20.6, 91.6, 50, 1320, 54, 32),
        ("篝火", "赛松", 6.8, 36, 8, 14.8, 88.6, 40, 1140, 54, 30),
        ("雪线", "世涛", 8.4, 48, 40, 19.2, 90.4, 48, 1380, 56, 30),
        ("木屋", "赛松", 6.0, 28, 7, 13.2, 89.0, 36, 1060, 56, 28),
        ("炭火", "世涛", 9.8, 66, 56, 22.4, 92.0, 56, 1600, 52, 34),
        ("冷杉", "IPA", 7.6, 84, 12, 17.6, 92.2, 44, 1580, 48, 44),
        ("山火", "赛松", 7.0, 38, 9, 15.0, 89.2, 40, 1120, 54, 30),
        ("夜猎", "世涛", 10.4, 60, 58, 23.2, 93.4, 58, 1760, 52, 32),
        ("霜降", "赛松", 6.6, 34, 8, 14.2, 90.2, 38, 1200, 54, 30),
    ],
    "b7": [
        ("渡口", "酸啤", 5.6, 10, 8, 11.8, 91.8, 34, 1520, 48, 10),
        ("芦苇", "赛松", 6.4, 26, 7, 13.8, 90.6, 38, 1300, 50, 12),
        ("石阶", "酸啤", 4.8, 11, 6, 10.4, 89.8, 32, 1180, 48, 9),
        ("野菌", "酸啤", 5.8, 9, 10, 12.2, 95.6, 42, 1780, 46, 10),
        ("河湾", "小麦", 4.6, 11, 5, 11.0, 88.8, 28, 1040, 50, 11),
        ("老桥", "赛松", 6.8, 28, 8, 14.6, 91.2, 38, 1460, 48, 12),
        ("渡鸦", "酸啤", 5.4, 12, 9, 11.2, 90.4, 34, 1380, 46, 10),
        ("雨林", "酸啤", 6.0, 10, 11, 12.6, 92.0, 42, 1480, 44, 11),
        ("摆渡", "赛松", 6.6, 30, 7, 14.2, 89.4, 38, 1160, 48, 12),
        ("滩涂", "酸啤", 5.2, 9, 8, 11.0, 90.0, 34, 1280, 46, 10),
        ("蒲草", "小麦", 4.4, 10, 5, 10.6, 87.6, 28, 920, 50, 11),
        ("归舟", "赛松", 6.2, 24, 6, 13.4, 89.0, 36, 1080, 50, 12),
    ],
    "b8": [
        ("早安", "拉格", 3.4, 8, 4, 8.8, 85.2, 24, 880, 86, 8),
        ("半糖", "小麦", 4.2, 10, 6, 10.6, 84.4, 26, 760, 62, 12),
        ("浅眠", "拉格", 4.0, 14, 5, 9.8, 86.2, 24, 920, 86, 10),
        ("气泡水", "小麦", 4.4, 11, 7, 11.0, 85.8, 26, 840, 62, 13),
        ("午后梦", "赛松", 5.8, 24, 8, 12.8, 86.8, 34, 980, 60, 15),
        ("奶盖", "世涛", 6.4, 22, 28, 15.2, 78.4, 42, 320, 55, 10),
        ("桂花", "小麦", 4.6, 10, 6, 11.4, 86.4, 28, 1080, 60, 12),
        ("白桃", "拉格", 4.2, 12, 5, 10.2, 85.0, 26, 900, 64, 11),
        ("米香", "小麦", 4.8, 11, 7, 11.8, 85.6, 28, 1020, 60, 13),
        ("微醺", "拉格", 4.6, 16, 4, 11.2, 86.6, 26, 1000, 66, 12),
        ("冬眠", "世涛", 10.8, 46, 52, 23.0, 88.2, 56, 1180, 54, 14),
        ("回笼", "小麦", 5.0, 12, 8, 12.0, 87.0, 28, 960, 60, 13),
    ],
}


def half_up(x: float) -> int:
    """非负半入取整（避免银行家舍入）。"""
    return int(x + 0.5)


def round1(x: float) -> float:
    return half_up(x * 10 + 1e-9) / 10.0


def build_rows() -> list[dict]:
    rows: list[dict] = []
    for b in BREWERIES:
        for i, tup in enumerate(BEERS[b["id"]], start=1):
            name, style, abv, ibu, srm, og, score, price, votes, malt, hop = tup
            adjunct = 100 - malt - hop
            rows.append({
                "beer_id": f"{b['id'].upper()}-{i:02d}",
                "brewery_id": b["id"],
                "brewery": b["name"],
                "month": i,
                "name": name,
                "style": style,
                "abv": round(float(abv), 1),
                "ibu": int(ibu),
                "srm": int(srm),
                "og": round(float(og), 1),
                "score": round(float(score), 1),
                "price": int(price),
                "votes": int(votes),
                "malt_pct": int(malt),
                "hop_pct": int(hop),
                "adjunct_pct": int(adjunct),
            })
    return rows


def csv_text(rows: list[dict]) -> str:
    cols = ["beer_id", "brewery_id", "brewery", "month", "name", "style", "abv", "ibu", "srm",
            "og", "score", "price", "votes", "malt_pct", "hop_pct", "adjunct_pct"]
    lines = [",".join(cols)]
    for r in rows:
        lines.append(",".join([
            r["beer_id"], r["brewery_id"], r["brewery"], str(r["month"]), r["name"], r["style"],
            f"{r['abv']:.1f}", str(r["ibu"]), str(r["srm"]), f"{r['og']:.1f}", f"{r['score']:.1f}",
            str(r["price"]), str(r["votes"]), str(r["malt_pct"]), str(r["hop_pct"]), str(r["adjunct_pct"]),
        ]))
    return "\n".join(lines) + "\n"


def build_meta() -> dict:
    return {
        "story": "浮沫志 · 2026 澄川精酿啤酒节",
        "publisher": "浮沫 FLOAT & FOAM（虚构）",
        "festival": "2026 澄川精酿啤酒节 · 年度酒单",
        "range": "2026-01 至 2026-12（8 家酒厂 × 12 个月 = 96 款月度限定）",
        "unit": "品鉴票（票）；酒精度 %vol；苦度 IBU；色度 SRM；原麦汁 °P；价格 元/330ml",
        "months": MONTHS,
        "styles": STYLES,
        "note": "全部酒厂、酒款、评分、票数与文案均为虚构合成，仅用于出题与评测；不含任何真实商业数据或个人信息。",
        "seed_note": SEED_NOTE,
    }


def data_js_text(breweries: list[dict], meta: dict, rows: list[dict]) -> str:
    payload = {"meta": meta, "breweries": breweries, "rows": rows}
    body = json.dumps(payload, ensure_ascii=False, indent=2)
    return (
        "// 由 input/generate.py 生成；请勿手改。\n"
        "// 原始字段：beer_id / brewery_id / month / name / style / abv / ibu / srm / og / score / price / votes /\n"
        "//           malt_pct / hop_pct / adjunct_pct（三者恒和为 100）；\n"
        "// 月度读数、票王、名次、配方均值、年度读数由 reference/engine.js 按 brief.md §4 推导。\n"
        "window.STORY_DATA = " + body + ";\n"
    )


# ---------------------------------------------------------------------------
# 自检：关键边界（极值、并列、配方和、覆盖度）必须成立
# ---------------------------------------------------------------------------

def sanity(rows: list[dict]) -> list[str]:
    problems: list[str] = []
    if len(rows) != 96:
        problems.append(f"行数 {len(rows)} != 96")
    if sorted({r["beer_id"] for r in rows}) != sorted(f"B{b}-{m:02d}" for b in range(1, 9) for m in range(1, 13)):
        problems.append("beer_id 覆盖不是 8 厂 × 12 月")
    for r in rows:
        if r["malt_pct"] + r["hop_pct"] + r["adjunct_pct"] != 100:
            problems.append(f"{r['beer_id']} 配方和 != 100")
        if r["adjunct_pct"] <= 0:
            problems.append(f"{r['beer_id']} 辅料 <= 0")
        if r["style"] not in STYLES:
            problems.append(f"{r['beer_id']} 风格未知 {r['style']}")
    for m in range(1, 13):
        if sum(1 for r in rows if r["month"] == m) != 8:
            problems.append(f"月 {m} 不是 8 款")
    # 关键极值与并列（与 brief.md §4 / 看点文案一致）
    by_votes = sorted(rows, key=lambda r: (-r["votes"], r["beer_id"]))
    if (by_votes[0]["beer_id"], by_votes[0]["votes"]) != ("B1-01", 2460):
        problems.append(f"票王应为 B1-01 2,460，实际 {by_votes[0]['beer_id']} {by_votes[0]['votes']}")
    if sum(1 for r in rows if r["votes"] == 2460) != 1:
        problems.append("票王不唯一")
    by_score = sorted(rows, key=lambda r: (-r["score"], r["beer_id"]))
    if (by_score[0]["beer_id"], by_score[0]["score"]) != ("B5-08", 96.8) or sum(1 for r in rows if r["score"] == 96.8) != 1:
        problems.append("最高分应唯一为 B5-08 96.8")
    if [r["beer_id"] for r in rows if r["score"] == 95.6] != ["B3-07", "B7-04"]:
        problems.append("95.6 应为 B3-07/B7-04 并列")
    if sorted(r["beer_id"] for r in rows if r["score"] == 92.4) != ["B1-08", "B3-05", "B6-02"]:
        problems.append("92.4 应为 B1-08/B3-05/B6-02 三并列")
    if sorted(r["beer_id"] for r in rows if r["score"] == 88.6) != ["B1-02", "B2-02", "B4-08", "B6-05"]:
        problems.append("88.6 应为 B1-02/B2-02/B4-08/B6-05 四并列")
    if sorted(r["beer_id"] for r in rows if r["score"] == 90.8) != ["B2-08", "B3-04"]:
        problems.append("90.8 应为 B2-08/B3-04 并列")
    if by_score[-1]["score"] != 78.4 or by_score[-1]["beer_id"] != "B8-06":
        problems.append("最低分应为 B8-06 78.4")
    if sorted(r["beer_id"] for r in rows if r["ibu"] == 96) != ["B2-05", "B6-03"]:
        problems.append("最苦 96 IBU 应为 B2-05/B6-03 并列")
    if sum(1 for r in rows if r["ibu"] == 8) != 1 or next(r for r in rows if r["ibu"] == 8)["beer_id"] != "B8-01":
        problems.append("最低苦度应唯一为 B8-01 8 IBU")
    if (next(r for r in rows if r["abv"] == max(x["abv"] for x in rows))["beer_id"]) != "B2-04":
        problems.append("最烈应为 B2-04")
    if sum(1 for r in rows if r["abv"] == 11.6) != 1:
        problems.append("最烈不唯一")
    if [r["beer_id"] for r in rows if r["abv"] == 3.2] != ["B4-05"]:
        problems.append("最低酒精度应为 B4-05 3.2")
    if [r["beer_id"] for r in rows if r["srm"] == 66] != ["B2-04"]:
        problems.append("最黑应为 B2-04 SRM 66")
    if sorted(r["beer_id"] for r in rows if r["srm"] == 3) != ["B4-01", "B4-05"]:
        problems.append("最浅应为 B4-01/B4-05 并列 SRM 3")
    if [r["beer_id"] for r in rows if r["og"] == 24.6] != ["B2-04"]:
        problems.append("最高原麦汁应为 B2-04 24.6")
    if [r["beer_id"] for r in rows if r["price"] == 68] != ["B5-08"]:
        problems.append("最高价应为 B5-08 68 元")
    if sorted(r["beer_id"] for r in rows if r["price"] == 22) != ["B4-01", "B4-05"]:
        problems.append("最低价应为 B4-01/B4-05 并列 22 元")
    if sum(r["votes"] for r in rows) != 124200:
        problems.append(f"总票应为 124,200，实际 {sum(r['votes'] for r in rows)}")
    # 月度边界：三月票王并列；一月评分并列；十二月最苦并列
    m3 = sorted([r for r in rows if r["month"] == 3], key=lambda r: (-r["votes"], r["beer_id"]))
    if [r["beer_id"] for r in m3 if r["votes"] == m3[0]["votes"]] != ["B1-03", "B3-03"]:
        problems.append("三月票王应为 B1-03/B3-03 并列 1,620")
    m1 = sorted([r for r in rows if r["month"] == 1], key=lambda r: (-r["score"], r["beer_id"]))
    if [r["beer_id"] for r in m1 if r["score"] == m1[0]["score"]] != ["B1-01", "B7-01"]:
        problems.append("一月评分最高应为 B1-01/B7-01 并列 91.8")
    m12 = sorted([r for r in rows if r["month"] == 12], key=lambda r: (-r["ibu"], r["beer_id"]))
    if [r["beer_id"] for r in m12 if r["ibu"] == m12[0]["ibu"]] != ["B1-12", "B2-12"]:
        problems.append("十二月最苦应为 B1-12/B2-12 并列 38")
    return problems


def print_summary(rows: list[dict]) -> None:
    total_votes = sum(r["votes"] for r in rows)
    wscore = round1(sum(r["score"] * r["votes"] for r in rows) / total_votes)
    print(f"总票 {total_votes:,} | 加权均分 {wscore:.1f} | 行数 {len(rows)}")
    for m in range(1, 13):
        mr = [r for r in rows if r["month"] == m]
        votes = sum(r["votes"] for r in mr)
        avg = round1(sum(r["score"] for r in mr) / len(mr))
        top = sorted(mr, key=lambda r: (-r["votes"], r["beer_id"]))
        tsv = top[0]["votes"]
        kings = "、".join(f"{r['brewery']}·{r['name']}" for r in top if r["votes"] == tsv)
        sc = sorted(mr, key=lambda r: (-r["score"], r["beer_id"]))
        top_sc = "、".join(f"{r['brewery']}·{r['name']}" for r in sc if r["score"] == sc[0]["score"])
        bt = sorted(mr, key=lambda r: (-r["ibu"], r["beer_id"]))
        top_bt = "、".join(f"{r['brewery']}·{r['name']}" for r in bt if r["ibu"] == bt[0]["ibu"])
        print(f"m{m:02d} | 票 {votes:5d} | 均分 {avg:.1f} | 票王 {kings} {tsv} | 评分 {top_sc} {sc[0]['score']:.1f} | 最苦 {top_bt} {bt[0]['ibu']}")
    print("\nbrewery | votes | mean | top beer")
    for b in BREWERIES:
        br = [r for r in rows if r["brewery_id"] == b["id"]]
        v = sum(r["votes"] for r in br)
        mean = round1(sum(r["score"] for r in br) / len(br))
        best = sorted(br, key=lambda r: (-r["score"], r["beer_id"]))[0]
        print(f"{b['id']} {b['name']} | {v:5d} | {mean:.1f} | {best['name']} {best['score']:.1f}")


def write_all() -> dict[str, str]:
    rows = build_rows()
    meta = build_meta()
    files = {
        "input/data/breweries.json": json.dumps({"breweries": BREWERIES}, ensure_ascii=False, indent=2) + "\n",
        "input/data/meta.json": json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
        "input/data/beers.csv": csv_text(rows),
        "reference/data.js": data_js_text(BREWERIES, meta, rows),
    }
    for rel, text in files.items():
        p = ROOT / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="\n")
    return files


def check_all() -> tuple[bool, list[str]]:
    rows = build_rows()
    meta = build_meta()
    expect = {
        "input/data/breweries.json": json.dumps({"breweries": BREWERIES}, ensure_ascii=False, indent=2) + "\n",
        "input/data/meta.json": json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
        "input/data/beers.csv": csv_text(rows),
        "reference/data.js": data_js_text(BREWERIES, meta, rows),
    }
    bad = []
    for rel, text in expect.items():
        p = ROOT / rel
        if not p.exists():
            bad.append(f"缺文件 {rel}")
            continue
        if p.read_text(encoding="utf-8").replace("\r\n", "\n") != text:
            bad.append(f"内容不一致 {rel}")
    return (not bad), bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--print", action="store_true")
    args = ap.parse_args()
    rows = build_rows()
    problems = sanity(rows)
    if args.check:
        ok, bad = check_all()
        if problems:
            print("数据自检失败：")
            for p in problems:
                print("  -", p)
        if ok and not problems:
            print("OK: input/data/* 与 reference/data.js 均与生成器一致（4 个文件）")
            print(f"beers.csv sha256 = {hashlib.sha256(csv_text(rows).encode()).hexdigest()}")
            return 0
        for b in bad:
            print("  -", b)
        return 1
    write_all()
    print("已写入 input/data/breweries.json、input/data/meta.json、input/data/beers.csv、reference/data.js")
    if problems:
        print("数据自检失败：")
        for p in problems:
            print("  -", p)
        return 1
    if args.print:
        print_summary(rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
