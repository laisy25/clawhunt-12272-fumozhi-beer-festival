# -*- coding: utf-8 -*-
"""浮沫志 · 2026 澄川精酿啤酒节 — 独立 oracle。

只读 input/data/（beers.csv / breweries.json / meta.json），用 Python 重新实现 brief.md §4 的全部口径、
60 条看点文案、CSV、数据表，以及五视图的目标几何（含色阶带排序、盲评场贪心错层）。
不 import reference/ 下任何文件；测试把页面读数与 oracle 逐项对账。
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "input" / "data"

# ---- 与 brief.md §4 一致的常量 ----
VIEWS = ["menu", "spectrum", "recipe", "axes", "blind"]
VIEW_LABELS = {"menu": "酒单墙", "spectrum": "色阶带", "recipe": "配方三角", "axes": "六轴场", "blind": "盲评场"}
VIEW_SUBTITLES = {
    "menu": "8 家酒厂 × 12 个月 · 96 枚六边形杯垫",
    "spectrum": "96 款按色度 SRM 升序排成的色带",
    "recipe": "麦芽 / 酒花 / 辅料 三元配方",
    "axes": "六项指标的平行坐标",
    "blind": "六种风格 · 按盲评分聚散",
}
VIEW_HINTS = {
    "menu": "行 = 酒厂，列 = 月份；六边形半径 ∝ 盲评分，填充色 = 酒色 SRM；点月份看整列高亮",
    "spectrum": "按色度 SRM 升序（同色度按品鉴票降序），每行 24 款；填充色 = 酒色，软底 = 同色度色块；半径 ∝ 品鉴票；当月 8 款高亮",
    "recipe": "等边三角形三顶点 = 麦芽 / 酒花 / 辅料 100%；三组等值网格读三元配方；允许局部重叠，选中即置顶",
    "axes": "6 根轴 = 酒精度 / 苦度 / 色度 / 原麦汁 / 盲评分 / 品鉴票；每款酒 = 1 条六顶点折线；当月 8 条高亮",
    "blind": "6 行 = 6 种风格；x = 盲评分（76–100），虚线 = 年度加权均分 89.9；半径 ∝ 品鉴票；同分自动错层",
}
STYLES = ["IPA", "世涛", "小麦", "拉格", "酸啤", "赛松"]
MONTH_LABELS = ["一月", "二月", "三月", "四月", "五月", "六月", "七月", "八月", "九月", "十月", "十一月", "十二月"]
MONTH_SHORT = ["1月", "2月", "3月", "4月", "5月", "6月", "7月", "8月", "9月", "10月", "11月", "12月"]
BREWERY_COLORS = {
    "b1": "#C97C1E", "b2": "#C0503A", "b3": "#6A9440", "b4": "#A98A55",
    "b5": "#2F8A8F", "b6": "#8A63A8", "b7": "#5674B8", "b8": "#C86A82",
}
SRM_BUCKETS = [
    (4, "#F2D98C"), (7, "#EDC465"), (10, "#E2A63A"), (14, "#CC8424"), (19, "#B36A22"),
    (25, "#96501F"), (33, "#7A3B1D"), (42, "#5B2A1A"), (54, "#3D1D14"), (10 ** 6, "#26130F"),
]
SRM_ZONES = [("light", "浅金", 0, 8), ("amber", "琥珀", 9, 20), ("brown", "红棕", 21, 40), ("black", "墨黑", 41, 10 ** 6)]
DIMS = [
    {"key": "abv", "label": "酒精度 ABV", "min": 3.0, "max": 12.0, "ticks": [4, 6, 8, 10, 12], "kind": "num"},
    {"key": "ibu", "label": "苦度 IBU", "min": 0.0, "max": 100.0, "ticks": [0, 25, 50, 75, 100], "kind": "int"},
    {"key": "srm", "label": "色度 SRM", "min": 0.0, "max": 70.0, "ticks": [0, 20, 40, 60], "kind": "int"},
    {"key": "og", "label": "原麦汁 OG", "min": 8.0, "max": 26.0, "ticks": [8, 12, 16, 20, 24], "kind": "num"},
    {"key": "score", "label": "盲评分", "min": 76.0, "max": 100.0, "ticks": [80, 85, 90, 95, 100], "kind": "num1"},
    {"key": "votes", "label": "品鉴票", "min": 0.0, "max": 2600.0, "ticks": [0, 500, 1000, 1500, 2000, 2500], "kind": "int"},
]
SCORE_MIN, SCORE_MAX = 78.4, 96.8
VOTES_MIN, VOTES_MAX_DATA = 320, 2460
SRM_MIN, SRM_MAX = 3, 66
BLIND_MIN, BLIND_MAX = 76, 100
REF_VOTES = 1500
REF_SCORE = 89.9
COMPACT_BREAKPOINT = 700
EXPORT_W, EXPORT_H, EXPORT_CHART_H, EXPORT_OFFSET_Y = 1200, 840, 620, 150
CSV_COLUMNS = ["beer_id", "brewery_id", "brewery", "month", "name", "style", "abv", "ibu", "srm",
               "og", "score", "price", "votes", "malt_pct", "hop_pct", "adjunct_pct"]
TABLE_HEADERS = ["编号", "酒款", "酒厂", "月份", "风格", "酒精度%", "苦度 IBU", "色度 SRM", "原麦汁 °P",
                 "盲评分", "价格(元)", "品鉴票", "配方(麦/花/辅)"]


# ---------------------------------------------------------------------------
# 基础读数
# ---------------------------------------------------------------------------
def half_up(x: float) -> int:
    return math.floor(x + 0.5 + 1e-9)


def round1(x: float) -> float:
    return half_up(x * 10 + 1e-9) / 10.0


def fmt1(x: float) -> str:
    return f"{float(x):.1f}"


def fmt_int(n: int) -> str:
    return f"{int(n):,}"


def norm(v: float, lo: float, hi: float) -> float:
    return max(0.0, min(1.0, (v - lo) / (hi - lo)))


def _load():
    breweries = json.loads((DATA / "breweries.json").read_text(encoding="utf-8"))["breweries"]
    meta = json.loads((DATA / "meta.json").read_text(encoding="utf-8"))
    with (DATA / "beers.csv").open(encoding="utf-8", newline="") as fh:
        raw = list(csv.DictReader(fh))
    return breweries, meta, raw


def srm_color(srm: int) -> str:
    for max_v, fill in SRM_BUCKETS:
        if srm <= max_v:
            return fill
    return SRM_BUCKETS[-1][1]


def srm_zone(srm: int) -> str:
    for key, _label, lo, hi in SRM_ZONES:
        if lo <= srm <= hi:
            return key
    return "black"


def name_of(row) -> str:
    return f"{row['brewery']}·{row['name']}"


def join_names(rows) -> str:
    return "、".join(name_of(r) for r in rows)


def ext_text(ext, val_str: str) -> str:
    rows = ext["rows"]
    return join_names(rows) + "（" + ("各 " if len(rows) > 1 else "") + val_str + "）"


def pick(rows, key, fn):
    best = fn(r[key] for r in rows)
    picked = sorted([r for r in rows if r[key] == best], key=lambda r: r["beer_id"])
    return {"value": best, "rows": picked}


BREWERIES, META, RAW = _load()
BREWERY_BY_ID = {b["id"]: b for b in BREWERIES}
BREWERY_IDX = {b["id"]: i for i, b in enumerate(BREWERIES)}

ROWS = []
for r in RAW:
    row = {
        "beer_id": r["beer_id"], "brewery_id": r["brewery_id"], "brewery": r["brewery"],
        "month": int(r["month"]), "name": r["name"], "style": r["style"],
        "abv": float(r["abv"]), "ibu": int(r["ibu"]), "srm": int(r["srm"]), "og": float(r["og"]),
        "score": float(r["score"]), "price": int(r["price"]), "votes": int(r["votes"]),
        "malt_pct": int(r["malt_pct"]), "hop_pct": int(r["hop_pct"]), "adjunct_pct": int(r["adjunct_pct"]),
    }
    row["key"] = row["beer_id"]
    row["color"] = BREWERY_COLORS.get(row["brewery_id"], "#999999")
    row["srm_color"] = srm_color(row["srm"])
    row["zone"] = srm_zone(row["srm"])
    row["month_label"] = MONTH_LABELS[row["month"] - 1]
    row["srm_zone"] = row["zone"]
    ROWS.append(row)

ROW_BY_KEY = {r["beer_id"]: r for r in ROWS}
BY_MONTH = {m: [r for r in ROWS if r["month"] == m] for m in range(1, 13)}
BY_BREWERY = {b["id"]: [r for r in ROWS if r["brewery_id"] == b["id"]] for b in BREWERIES}


def _extreme(rows, key, fn):
    return pick(rows, key, fn)


# ---- 月度读数 ----
MONTHLY = {}
for m in range(1, 13):
    rows = BY_MONTH[m]
    votes_total = sum(r["votes"] for r in rows)
    avg = round1(sum(r["score"] for r in rows) / len(rows))
    votes_sorted = sorted(rows, key=lambda r: (-r["votes"], r["beer_id"]))
    distinct = []
    for r in votes_sorted:
        if r["votes"] not in distinct:
            distinct.append(r["votes"])
    second_votes = distinct[1] if len(distinct) > 1 else None
    second_rows = sorted([r for r in rows if r["votes"] == second_votes], key=lambda r: r["beer_id"]) if second_votes is not None else []
    zones = {"light": 0, "amber": 0, "brown": 0, "black": 0}
    for r in rows:
        zones[r["zone"]] += 1
    MONTHLY[m] = {
        "month": m, "label": MONTH_LABELS[m - 1], "short": MONTH_SHORT[m - 1], "rows": rows,
        "votes_total": votes_total, "avg_score": avg,
        "vote_ext": _extreme(rows, "votes", max),
        "score_ext": _extreme(rows, "score", max),
        "low_ext": _extreme(rows, "score", min),
        "bitter_ext": _extreme(rows, "ibu", max),
        "strong_ext": _extreme(rows, "abv", max),
        "dark_ext": _extreme(rows, "srm", max),
        "light_ext": _extreme(rows, "srm", min),
        "hop_ext": _extreme(rows, "hop_pct", max),
        "adj_ext": _extreme(rows, "adjunct_pct", max),
        "malt_ext": _extreme(rows, "malt_pct", max),
        "second_votes": second_votes, "second_rows": second_rows,
        "above_ref": sum(1 for r in rows if r["votes"] > REF_VOTES),
        "above90": sum(1 for r in rows if r["score"] > 90),
        "below85": sum(1 for r in rows if r["score"] < 85),
        "zones": zones,
        "recipe_mean": {
            "malt": round1(sum(r["malt_pct"] for r in rows) / len(rows)),
            "hop": round1(sum(r["hop_pct"] for r in rows) / len(rows)),
            "adj": round1(sum(r["adjunct_pct"] for r in rows) / len(rows)),
        },
    }

TOTAL_VOTES = sum(r["votes"] for r in ROWS)
WEIGHTED_SCORE = round1(sum(r["score"] * r["votes"] for r in ROWS) / TOTAL_VOTES)

EXT = {
    "vote_king": _extreme(ROWS, "votes", max),
    "top_score": _extreme(ROWS, "score", max),
    "low_score": _extreme(ROWS, "score", min),
    "bitter": _extreme(ROWS, "ibu", max),
    "strongest": _extreme(ROWS, "abv", max),
    "lightest": _extreme(ROWS, "abv", min),
    "darkest": _extreme(ROWS, "srm", max),
    "lightest_srm": _extreme(ROWS, "srm", min),
    "strongest_og": _extreme(ROWS, "og", max),
    "price_max": _extreme(ROWS, "price", max),
    "price_min": _extreme(ROWS, "price", min),
}


def kpis():
    return {
        "beer_count": len(ROWS),
        "brewery_count": len(BREWERIES),
        "total_votes": TOTAL_VOTES,
        "weighted_score": WEIGHTED_SCORE,
        "top_score": {"value": EXT["top_score"]["value"], "names": join_names(EXT["top_score"]["rows"])},
        "vote_king": {"value": EXT["vote_king"]["value"], "names": join_names(EXT["vote_king"]["rows"])},
        "bitter": {"value": EXT["bitter"]["value"], "names": join_names(EXT["bitter"]["rows"])},
        "strongest": {"value": EXT["strongest"]["value"], "names": join_names(EXT["strongest"]["rows"])},
        "darkest": {"value": EXT["darkest"]["value"], "names": join_names(EXT["darkest"]["rows"])},
    }


KPI = kpis()


# ---- 酒厂档案 ----
def _brewery_summaries():
    out = {}
    votes_by = {b["id"]: sum(r["votes"] for r in BY_BREWERY[b["id"]]) for b in BREWERIES}
    for b in BREWERIES:
        rows = BY_BREWERY[b["id"]]
        votes = votes_by[b["id"]]
        best = _extreme(rows, "score", max)
        king = _extreme(rows, "votes", max)
        styles = []
        for st in STYLES:
            c = sum(1 for r in rows if r["style"] == st)
            if c:
                styles.append({"style": st, "count": c})
        out[b["id"]] = {
            "id": b["id"], "name": b["name"], "en": b["en"], "short": b["short"], "color": b["color"],
            "keeper": b["keeper"], "founded": b["founded"], "tagline": b["tagline"],
            "beer_count": len(rows), "votes": votes,
            "votes_rank": 1 + sum(1 for x in votes_by.values() if x > votes),
            "mean_score": round1(sum(r["score"] for r in rows) / len(rows)),
            "best_beers": best["rows"], "best_score": best["value"],
            "vote_kings": king["rows"], "vote_king_votes": king["value"],
            "styles": styles,
            "recipe_mean": {
                "malt": round1(sum(r["malt_pct"] for r in rows) / len(rows)),
                "hop": round1(sum(r["hop_pct"] for r in rows) / len(rows)),
                "adj": round1(sum(r["adjunct_pct"] for r in rows) / len(rows)),
            },
        }
    return out


BREWERY_SUMMARY = _brewery_summaries()
BREWERY_VOTE_LEADER = sorted(BREWERIES, key=lambda b: (-BREWERY_SUMMARY[b["id"]]["votes"], b["id"]))[0]

STYLE_STATS = []
for st in STYLES:
    rows = [r for r in ROWS if r["style"] == st]
    STYLE_STATS.append({
        "style": st, "count": len(rows),
        "mean_score": round1(sum(r["score"] for r in rows) / len(rows)),
        "votes": sum(r["votes"] for r in rows),
    })


# ---- 当月酒单 / 酒款档案 ----
def monthly_list(month: int):
    rows = sorted(BY_MONTH[month], key=lambda r: (-r["votes"], r["beer_id"]))
    return [{"row": r, "rank": 1 + sum(1 for x in rows if x["votes"] > r["votes"])} for r in rows]


def beer_summary(beer_id: str):
    row = ROW_BY_KEY[beer_id]
    month_rows = BY_MONTH[row["month"]]
    pair = [("麦芽", row["malt_pct"]), ("酒花", row["hop_pct"]), ("辅料", row["adjunct_pct"])]
    lead = pair[0]
    for p in pair:
        if p[1] > lead[1]:
            lead = p
    return {
        "id": row["beer_id"], "name": row["name"], "brewery_id": row["brewery_id"], "brewery": row["brewery"],
        "style": row["style"], "month": row["month"], "month_label": row["month_label"],
        "abv": row["abv"], "ibu": row["ibu"], "srm": row["srm"], "og": row["og"],
        "score": row["score"], "price": row["price"], "votes": row["votes"],
        "malt": row["malt_pct"], "hop": row["hop_pct"], "adj": row["adjunct_pct"],
        "votes_rank": 1 + sum(1 for x in month_rows if x["votes"] > row["votes"]),
        "score_rank": 1 + sum(1 for x in month_rows if x["score"] > row["score"]),
        "recipe_lead": lead[0], "recipe_lead_pct": lead[1],
    }


# ---------------------------------------------------------------------------
# 60 条看点（5 视图 × 12 月）——与 engine.js monthInsight 逐字一致
# ---------------------------------------------------------------------------
def insight(month: int, view: str) -> str:
    m = MONTHLY[month]
    M = m["label"]
    if view == "menu":
        ve, se, be = m["vote_ext"], m["score_ext"], m["bitter_ext"]
        return (M + "酒单：8 款新酒，合计 " + fmt_int(m["votes_total"]) + " 票，均分 " + fmt1(m["avg_score"]) +
                "；票王 " + ext_text(ve, fmt_int(ve["value"]) + " 票") +
                "；评分最高 " + ext_text(se, fmt1(se["value"]) + " 分") +
                "；最苦 " + ext_text(be, str(be["value"]) + " IBU") + "。")
    if view == "spectrum":
        z = m["zones"]
        le, de = m["light_ext"], m["dark_ext"]
        return (M + "色度：8 款覆盖 SRM " + str(le["value"]) + "–" + str(de["value"]) +
                "；浅金 " + str(z["light"]) + " / 琥珀 " + str(z["amber"]) + " / 红棕 " + str(z["brown"]) + " / 墨黑 " + str(z["black"]) +
                "；最浅 " + ext_text(le, "SRM " + str(le["value"])) +
                "，最深 " + ext_text(de, "SRM " + str(de["value"])) + "。")
    if view == "recipe":
        rm = m["recipe_mean"]
        he, ae, me = m["hop_ext"], m["adj_ext"], m["malt_ext"]
        return (M + "配方：8 款麦芽均值 " + fmt1(rm["malt"]) + "%、酒花均值 " + fmt1(rm["hop"]) + "%、辅料均值 " + fmt1(rm["adj"]) +
                "；最偏酒花 " + ext_text(he, str(he["value"]) + "%") +
                "，最偏辅料 " + ext_text(ae, str(ae["value"]) + "%") +
                "，最偏麦芽 " + ext_text(me, str(me["value"]) + "%") + "。")
    if view == "axes":
        be, ste, se = m["bitter_ext"], m["strong_ext"], m["score_ext"]
        le, de = m["light_ext"], m["dark_ext"]
        return (M + "六轴：8 款中苦度最高 " + ext_text(be, str(be["value"]) + " IBU") +
                "、酒精度最高 " + ext_text(ste, fmt1(ste["value"]) + "%") +
                "、盲评分最高 " + ext_text(se, fmt1(se["value"]) + " 分") +
                "；色度跨度 SRM " + str(le["value"]) + "–" + str(de["value"]) + "。")
    if view == "blind":
        se, lo = m["score_ext"], m["low_ext"]
        return (M + "盲评场：8 款均分 " + fmt1(m["avg_score"]) +
                "；最高 " + ext_text(se, fmt1(se["value"]) + " 分") +
                "，最低 " + ext_text(lo, fmt1(lo["value"]) + " 分") +
                "；" + str(m["above90"]) + " 款高于 90 分，" + str(m["below85"]) + " 款低于 85 分。")
    return ""


# ---------------------------------------------------------------------------
# CSV / 数据表
# ---------------------------------------------------------------------------
def csv_cell(v) -> str:
    return '"' + str(v).replace('"', '""') + '"'


def csv_text() -> str:
    lines = [",".join(csv_cell(c) for c in CSV_COLUMNS)]
    for r in ROWS:
        vals = [r["beer_id"], r["brewery_id"], r["brewery"], r["month"], r["name"], r["style"],
                fmt1(r["abv"]), r["ibu"], r["srm"], fmt1(r["og"]), fmt1(r["score"]), r["price"],
                r["votes"], r["malt_pct"], r["hop_pct"], r["adjunct_pct"]]
        lines.append(",".join(csv_cell(v) for v in vals))
    return "\ufeff" + "\r\n".join(lines) + "\r\n"


def table_rows():
    out = []
    for r in ROWS:
        out.append([r["beer_id"], r["name"], r["brewery"], r["month_label"], r["style"], fmt1(r["abv"]),
                    str(r["ibu"]), str(r["srm"]), fmt1(r["og"]), fmt1(r["score"]), str(r["price"]),
                    fmt_int(r["votes"]), f"{r['malt_pct']}/{r['hop_pct']}/{r['adjunct_pct']}"])
    return out


def ribbon_order():
    """色阶带排序：SRM 升序 → 同色度品鉴票降序 → 编号升序。"""
    return sorted(ROWS, key=lambda r: (r["srm"], -r["votes"], r["beer_id"]))


# ---------------------------------------------------------------------------
# 五视图目标几何（与 reference/engine.js 的 layout 逐项一致）
# ---------------------------------------------------------------------------
def _hex_verts(cx, cy, r):
    out = []
    for i in range(6):
        a = -math.pi / 2 + i * math.pi / 3
        out.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return out


def _pack(items, center_y, offsets, gap):
    """items: [{id, x, r}]；与 engine.js 相同的贪心错层。返回 [{id,x,y,r}]。"""
    rows = [[] for _ in offsets]
    items = sorted(items, key=lambda it: (it["x"], it["id"]))
    out = []
    for it in items:
        chosen = -1
        for k, off in enumerate(offsets):
            ok = all(abs(p["x"] - it["x"]) >= p["r"] + it["r"] + gap for p in rows[k])
            if ok:
                chosen = k
                break
        if chosen < 0:
            best, best_count = 0, 10 ** 9
            for j in range(len(offsets)):
                c = sum(1 for p in rows[j] if abs(p["x"] - it["x"]) < p["r"] + it["r"] + gap)
                if c < best_count:
                    best_count, best = c, j
            chosen = best
        y = center_y + offsets[chosen]
        rows[chosen].append({"x": it["x"], "r": it["r"]})
        out.append({"id": it["id"], "x": it["x"], "y": y, "r": it["r"]})
    return out


def _opacity(state, row, view):
    if state["beer"]:
        return 1.0 if row["beer_id"] == state["beer"] else 0.15
    if state["brewery"]:
        return 1.0 if row["brewery_id"] == state["brewery"] else 0.18
    if view == "menu":
        return 1.0
    if view in ("spectrum", "recipe"):
        return 1.0 if row["month"] == state["month"] else 0.34
    if view == "blind":
        return 1.0 if row["month"] == state["month"] else 0.3
    if view == "axes":
        return 0.95 if row["month"] == state["month"] else 0.16
    return 1.0


def _selected(state, row):
    if state["beer"]:
        return row["beer_id"] == state["beer"]
    if state["brewery"]:
        return row["brewery_id"] == state["brewery"]
    return False


def layout(state, W: float, H: float, compact: bool | None = None):
    """返回 {marks: {key: {...}}, band: {...}, compact: bool}。"""
    if compact is None:
        compact = W < COMPACT_BREAKPOINT
    view = state["view"]
    month = state["month"]
    marks = {}
    band = {"x": 0.0, "y": 0.0, "w": 0.0, "h": 0.0, "rx": 0.0, "opacity": 0.0}

    def finish(row, kind, cx, cy, r, verts):
        sel = _selected(state, row)
        if view == "axes":
            if state["beer"]:
                sw = 3.2 if sel else 1.5
            elif state["brewery"]:
                sw = 2.6 if sel else 1.5
            else:
                sw = 2.2 if row["month"] == month else 1.4
        else:
            sw = 2.8 if sel else 1.4
        marks[row["beer_id"]] = {
            "kind": kind, "cx": cx, "cy": cy, "r": r, "verts": verts,
            "opacity": _opacity(state, row, view),
            "fill_opacity": 0.0 if kind == "poly" else 1.0,
            "selected": sel, "fill": row["srm_color"], "stroke": row["color"],
            "stroke_width": sw, "brewery": row["brewery_id"], "month": row["month"],
        }

    if view == "menu":
        left = 52 if compact else 104
        right = W - (6 if compact else 16)
        top = 40 if compact else 62
        bottom = H - (22 if compact else 30)
        col_w = (right - left) / 12.0
        row_h = (bottom - top) / 8.0
        r_min, r_max = (4.2, 6.9) if compact else (5.4, 10.0)
        band = {
            "x": left + (month - 0.5) * col_w - col_w / 2 + (1 if compact else 6),
            "y": top - (6 if compact else 8),
            "w": col_w - (2 if compact else 12),
            "h": bottom - top + (10 if compact else 12),
            "rx": 8.0 if compact else 14.0, "opacity": 1.0,
        }
        for r in ROWS:
            cx = left + (r["month"] - 0.5) * col_w
            cy = top + (BREWERY_IDX[r["brewery_id"]] + 0.5) * row_h
            rr = r_min + (r_max - r_min) * norm(r["score"], SCORE_MIN, SCORE_MAX)
            finish(r, "hex", cx, cy, rr, _hex_verts(cx, cy, rr))
    elif view == "spectrum":
        left = 54 if compact else 106
        right = W - (8 if compact else 20)
        top = 58 if compact else 78
        bottom = H - (40 if compact else 58)
        row_h = (bottom - top) / 4.0
        pitch = (right - left) / 24.0
        r_min, r_max = (4.0, 5.2) if compact else (6.2, 8.8)
        for k, r in enumerate(ribbon_order()):
            cx = left + (k % 24 + 0.5) * pitch
            cy = top + (k // 24 + 0.5) * row_h
            rr = r_min + (r_max - r_min) * norm(r["votes"], VOTES_MIN, VOTES_MAX_DATA)
            finish(r, "hex", cx, cy, rr, _hex_verts(cx, cy, rr))
    elif view == "recipe":
        A = (46.0, 368.0) if compact else (W * 0.19, 372.0)
        B = ((W - 46.0), 368.0) if compact else (W * 0.81, 372.0)
        C = (W / 2.0, 68.0) if compact else (W / 2.0, 56.0)
        r_min, r_max = (2.6, 3.4) if compact else (3.8, 5.4)
        for r in ROWS:
            cx = (r["malt_pct"] * A[0] + r["hop_pct"] * B[0] + r["adjunct_pct"] * C[0]) / 100.0
            cy = (r["malt_pct"] * A[1] + r["hop_pct"] * B[1] + r["adjunct_pct"] * C[1]) / 100.0
            rr = r_min + (r_max - r_min) * norm(r["votes"], VOTES_MIN, VOTES_MAX_DATA)
            finish(r, "hex", cx, cy, rr, _hex_verts(cx, cy, rr))
    elif view == "axes":
        x0 = 58.0 if compact else 108.0
        x1 = W - (18.0 if compact else 34.0)
        top = 76.0 if compact else 96.0
        bottom = H - (38.0 if compact else 46.0)
        for r in ROWS:
            verts = []
            for i, dim in enumerate(DIMS):
                ax = x0 + i * (x1 - x0) / (len(DIMS) - 1)
                ay = bottom - norm(r[dim["key"]], dim["min"], dim["max"]) * (bottom - top)
                verts.append((ax, ay))
            cx = sum(v[0] for v in verts) / len(verts)
            cy = sum(v[1] for v in verts) / len(verts)
            finish(r, "poly", cx, cy, 0.0, verts)
    elif view == "blind":
        left = 56.0 if compact else 104.0
        right = W - (8.0 if compact else 26.0)
        top = 46.0 if compact else 66.0
        bottom = H - (32.0 if compact else 46.0)
        row_h = (bottom - top) / 6.0
        r_min, r_max = (3.2, 4.0) if compact else (4.2, 5.0)
        offsets = [0, -9, 9, -18, 18] if compact else [0, -11, 11, -22, 22]
        gap = 0.8 if compact else 1.8
        for si, st in enumerate(STYLES):
            items = []
            for r in ROWS:
                if r["style"] != st:
                    continue
                rr = r_min + (r_max - r_min) * norm(r["votes"], VOTES_MIN, VOTES_MAX_DATA)
                items.append({"id": r["beer_id"], "x": left + norm(r["score"], BLIND_MIN, BLIND_MAX) * (right - left), "r": rr})
            packed = _pack(items, top + (si + 0.5) * row_h, offsets, gap)
            for it in packed:
                r = ROW_BY_KEY[it["id"]]
                finish(r, "hex", it["x"], it["y"], it["r"], _hex_verts(it["x"], it["y"], it["r"]))

    return {"marks": marks, "band": band, "compact": compact}


# ---- 辅助：与页面默认值一致的初始状态 ----
DEFAULT_STATE = {"view": "menu", "month": 1, "brewery": "", "beer": ""}


def state(view="menu", month=1, brewery="", beer=""):
    return {"view": view, "month": month, "brewery": brewery, "beer": beer}


if __name__ == "__main__":
    print("KPI:", json.dumps(KPI, ensure_ascii=False))
    print("总票:", TOTAL_VOTES, "加权均分:", WEIGHTED_SCORE, "行数:", len(ROWS))
    for v in VIEWS:
        print("—", v, "一月:", insight(1, v))
    print("月度票数:", [MONTHLY[m]["votes_total"] for m in range(1, 13)])
    print("色阶带前 5:", [(r["beer_id"], r["srm"], r["votes"]) for r in ribbon_order()[:5]])
    print("色阶带末 3:", [(r["beer_id"], r["srm"], r["votes"]) for r in ribbon_order()[-3:]])
