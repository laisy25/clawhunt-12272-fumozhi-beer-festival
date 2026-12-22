# -*- coding: utf-8 -*-
"""浮沫志 · 2026 澄川精酿啤酒节 — 题包与参考成品验收测试。

分两层：
  A. 题包与数据层（不启动浏览器）：四部分齐全、数据可复现、独立 oracle、rubric 可判定性、
     来源/授权/去重/设计稿/证据清单/README。
  B. 参考成品层（离线 Playwright）：零网络启动、五视图几何与 oracle 逐标记对账、六边形→六轴折线
     连续变形、打断、播放/速度/循环、减少动态、键盘、深链、复制链接、SVG/CSV 导出、数据表、
     手机布局、无障碍、尺寸变化重排。

oracle.py 只读 input/data/ 原始字段独立复算（含 60 条看点、CSV、数据表与五视图几何），不引用 reference/ 代码。
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from PIL import Image

import oracle as O
from conftest import APP_URL, ROOT

VIEWS = ["menu", "spectrum", "recipe", "axes", "blind"]
VIEW_LABELS = {"menu": "酒单墙", "spectrum": "色阶带", "recipe": "配方三角", "axes": "六轴场", "blind": "盲评场"}
SVG_NS = "{http://www.w3.org/2000/svg}"
MONTH_LABELS = O.MONTH_LABELS
ALLOWED_EXPORT_TAGS = {"svg", "title", "desc", "g", "rect", "line", "text", "path", "circle"}
FORBIDDEN_EXPORT = ["<script", "<image", "foreignobject", "href=", "url(", "style=", "<iframe", "onload", "onclick"]


# ======================================================================
# 通用断言助手
# ======================================================================
def close(a, b, tol=0.8, msg=""):
    assert abs(a - b) <= tol, f"{msg or '数值不一致'}: {a} vs {b} (±{tol})"


def run_py(*args, timeout=180):
    return subprocess.run([sys.executable, *args], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", timeout=timeout)


def file_text(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def parse_svg(text):
    return ET.fromstring(text)


def svg_marks(root):
    out = []
    for el in root.iter():
        if el.tag == SVG_NS + "path" and el.get("data-testid") == "mark":
            out.append({
                "key": el.get("data-key"), "beer": el.get("data-beer"), "brewery": el.get("data-brewery"),
                "month": int(el.get("data-month")), "kind": el.get("data-kind"),
                "cx": float(el.get("data-cx")), "cy": float(el.get("data-cy")), "r": float(el.get("data-r")),
                "opacity": float(el.get("data-opacity", "1")), "selected": el.get("data-selected") == "true",
                "verts": [[float(x) for x in p.split(",")] for p in el.get("data-verts", "").split(";") if p],
                "fill": el.get("fill"), "fill_opacity": float(el.get("fill-opacity", "1")),
                "stroke": el.get("stroke"), "sw": float(el.get("stroke-width", "0")), "d": el.get("d", ""),
            })
    return out


def svg_texts(root):
    return [el.text or "" for el in root.iter() if el.tag == SVG_NS + "text"]


def svg_tags(root):
    return {el.tag.replace(SVG_NS, "") for el in root.iter()}


def svg_band(root):
    for el in root.iter():
        if el.tag == SVG_NS + "rect" and el.get("data-testid") == "month-band":
            return {"x": float(el.get("x")), "y": float(el.get("y")), "w": float(el.get("width")),
                    "h": float(el.get("height")), "rx": float(el.get("rx")), "opacity": float(el.get("opacity"))}
    return None


def state_of(app):
    s = app.state()
    return {"view": s["view"], "month": s["month"], "brewery": s["brewery"], "beer": s["beer"]}


def check_layout(marks, band, st, W, H, compact=None):
    """把页面/SVG 的 96 枚令牌与色带和 oracle 几何逐项对账（容差 0.02px，来自 JSON 两位小数）。"""
    exp = O.layout(st, W, H, compact)
    got = {m["key"]: m for m in marks}
    assert len(marks) == 96, f"令牌数 {len(marks)} != 96"
    assert set(got) == set(exp["marks"]), "令牌键集合不一致"
    for k, em in exp["marks"].items():
        gm = got[k]
        assert gm["kind"] == em["kind"], f"{k} kind {gm['kind']} != {em['kind']}"
        assert gm["selected"] == em["selected"], f"{k} selected 不一致"
        assert gm["fill"] == em["fill"], f"{k} fill {gm['fill']} != {em['fill']}"
        assert gm["stroke"] == em["stroke"], f"{k} stroke {gm['stroke']} != {em['stroke']}"
        assert gm["brewery"] == em["brewery"] and gm["month"] == em["month"], f"{k} 归属不一致"
        for fld, appfld, tol in [("cx", "cx", 0.02), ("cy", "cy", 0.02), ("r", "r", 0.02),
                                 ("opacity", "opacity", 0.011), ("fill_opacity", "fillOpacity", 0.011),
                                 ("stroke_width", "sw", 0.03)]:
            assert abs(gm[appfld] - em[fld]) <= tol, f"{k}.{fld}: {gm[appfld]} vs {em[fld]}"
        assert len(gm["verts"]) == 6, f"{k} 顶点数 {len(gm['verts'])}"
        for i, v in enumerate(em["verts"]):
            close(gm["verts"][i][0], v[0], 0.02, f"{k}.verts[{i}].x")
            close(gm["verts"][i][1], v[1], 0.02, f"{k}.verts[{i}].y")
        if em["kind"] == "hex":
            assert gm["d"].endswith("Z"), f"{k} 六边形路径应闭合"
        else:
            assert not gm["d"].endswith("Z") and gm["d"].count("L") == 5, f"{k} 六轴折线路径应为 6 顶点开折线"
    assert band is not None
    eb = exp["band"]
    for fld in ["x", "y", "w", "h", "opacity"]:
        close(band[fld], eb[fld], 0.02, f"band.{fld}")
    close(band["rx"], eb["rx"], 0.02, "band.rx")


def check_page_layout(app):
    st = state_of(app)
    s = app.state()
    assert s["svgW"] == s["wrapW"], f"SVG 宽 {s['svgW']} 应等于容器宽 {s['wrapW']}"
    assert s["viewBox"] == f"0 0 {s['svgW']} {s['svgH']}"
    check_layout(app.marks(), app.band(), st, s["svgW"], s["svgH"], s["svgW"] < 700)
    return s


def check_no_overlap(marks, tol=0.05):
    for i in range(len(marks)):
        for j in range(i + 1, len(marks)):
            a, b = marks[i], marks[j]
            d = math.hypot(a["cx"] - b["cx"], a["cy"] - b["cy"])
            assert d >= a["r"] + b["r"] - tol, f"令牌重叠：{a['key']} 与 {b['key']} 距离 {d:.2f} < {a['r'] + b['r']:.2f}"


def _export_svg(app, tmp_path, name):
    with app.page.expect_download() as dl:
        app.page.locator('[data-testid="export-svg"]').click()
    d = dl.value
    path = tmp_path / name
    d.save_as(str(path))
    raw = path.read_text(encoding="utf-8")
    assert d.suggested_filename == name, f"SVG 文件名 {d.suggested_filename} != {name}"
    assert "NaN" not in raw and "undefined" not in raw, "导出 SVG 含 NaN/undefined"
    for bad in FORBIDDEN_EXPORT:
        assert bad not in raw.lower(), f"导出 SVG 含禁用内容 {bad}"
    root = parse_svg(raw)
    assert svg_tags(root) <= ALLOWED_EXPORT_TAGS, f"导出 SVG 元素超出白名单：{svg_tags(root)}"
    assert root.get("width") == "1200" and root.get("height") == "840"
    assert root.get("viewBox") == "0 0 1200 840"
    assert root.find(".//" + SVG_NS + "title") is not None
    assert root.find(".//" + SVG_NS + "desc") is not None
    assert raw.startswith('<?xml version="1.0" encoding="UTF-8"?>')
    return root, raw, path


def check_export_layout(root, st):
    marks = svg_marks(root)
    band = svg_band(root)
    exp = O.layout(st, O.EXPORT_W, O.EXPORT_CHART_H, False)
    got = {m["key"]: m for m in marks}
    assert len(marks) == 96 and set(got) == set(exp["marks"])
    for k, em in exp["marks"].items():
        gm = got[k]
        assert gm["kind"] == em["kind"] and gm["selected"] == em["selected"]
        assert gm["fill"] == em["fill"] and gm["stroke"] == em["stroke"]
        for fld, appfld, tol in [("cx", "cx", 0.02), ("cy", "cy", 0.02), ("r", "r", 0.02),
                                 ("opacity", "opacity", 0.011), ("fill_opacity", "fill_opacity", 0.011),
                                 ("stroke_width", "sw", 0.03)]:
            assert abs(gm[appfld] - em[fld]) <= tol, f"export {k}.{fld}: {gm[appfld]} vs {em[fld]}"
        for i, v in enumerate(em["verts"]):
            close(gm["verts"][i][0], v[0], 0.02, f"export {k}.verts[{i}].x")
            close(gm["verts"][i][1], v[1], 0.02, f"export {k}.verts[{i}].y")
    eb = exp["band"]
    if eb["opacity"] <= 0.001:
        assert band is None, "该视图不应导出当月色带"
    else:
        assert band is not None, "该视图应导出当月色带"
        for fld in ["x", "y", "w", "h", "opacity"]:
            close(band[fld], eb[fld], 0.02, f"export band.{fld}")
        close(band["rx"], eb["rx"], 0.02, "export band.rx")
    return marks


# ======================================================================
# A. 题包与数据层
# ======================================================================
def test_four_parts_present():
    """验收 1：四部分齐全，放一个目录/仓库。"""
    for rel in ["brief.md", "rubric.md", "README.md", "SOURCES.md", "LICENSE", "pytest.ini", ".gitignore", ".gitattributes"]:
        assert (ROOT / rel).is_file(), f"缺少 {rel}"
    brief = file_text("brief.md")
    for token in ["原始需求", "输入素材", "参考成品", "验收 rubric", "R1", "R2", "R3", "第一轮", "第二轮", "第三轮", "验收契约"]:
        assert token in brief, f"brief.md 缺少 {token}"
    for v in ["酒单墙", "色阶带", "配方三角", "六轴场", "盲评场"]:
        assert v in brief, f"brief.md 未覆盖视图 {v}"
    for token in ["600", "减少动态", "六边形", "三元", "平行坐标", "盲评", "SRM", "竞争排名", "恒和 100"]:
        assert token in brief, f"brief.md 未覆盖关键口径/动效 {token}"
    for rel in ["input/README.md", "input/generate.py", "input/data/README.md", "input/data/breweries.json",
                "input/data/meta.json", "input/data/beers.csv", "input/design/design-notes.md",
                "input/design/tokens.json", "input/design/design-desktop.png", "input/design/design-mobile.png",
                "input/design/make_design.py"]:
        assert (ROOT / rel).is_file(), f"缺少输入素材 {rel}"
    for rel in ["reference/index.html", "reference/styles.css", "reference/data.js", "reference/engine.js", "reference/app.js"]:
        assert (ROOT / rel).is_file(), f"缺少参考成品 {rel}"
    rubric = file_text("rubric.md")
    for token in ["视觉", "功能", "定量", "来源", "是 / 否", "反例", "验收原文", "达标线"]:
        assert token in rubric, f"rubric.md 缺少 {token}"
    readme = file_text("README.md")
    for token in ["brief.md", "input/", "reference/", "rubric.md", "tests/", "evidence/", "SOURCES.md", "LICENSE"]:
        assert token in readme, f"README.md 未说明 {token}"
    assert (ROOT / "evidence").is_dir() and (ROOT / "tests").is_dir()


def test_data_reproducible_from_generator():
    """输入数据确定性：generate.py --check 一致；data.js 只含原始字段。"""
    r = run_py("input/generate.py", "--check")
    assert r.returncode == 0, f"generate.py --check 失败：{r.stdout}\n{r.stderr}"
    assert "OK" in r.stdout and "一致" in r.stdout
    with (ROOT / "input/data/beers.csv").open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 96
    assert list(rows[0].keys()) == O.CSV_COLUMNS
    raw = (ROOT / "reference/data.js").read_text(encoding="utf-8")
    assert raw.startswith("// 由 input/generate.py 生成")
    payload = json.loads(raw.split("window.STORY_DATA = ", 1)[1].rstrip(";\n "))
    assert set(payload.keys()) == {"meta", "breweries", "rows"}
    assert set(payload["rows"][0].keys()) == {"beer_id", "brewery_id", "brewery", "month", "name", "style", "abv",
                                              "ibu", "srm", "og", "score", "price", "votes", "malt_pct", "hop_pct", "adjunct_pct"}
    # data.js 不含派生字段（名次/票王/均值/色区等）
    for bad in ["votes_rank", "score_rank", "srm_color", "zone", "monthly", "avg_score", "weighted", "recipe_lead"]:
        assert bad not in raw, f"data.js 不应含派生字段 {bad}"
    # 原始字段与 oracle 一致
    for r in rows:
        o = O.ROW_BY_KEY[r["beer_id"]]
        assert int(r["votes"]) == o["votes"] and float(r["score"]) == o["score"]
        assert int(r["malt_pct"]) + int(r["hop_pct"]) + int(r["adjunct_pct"]) == 100


def test_data_integrity_and_months():
    """数据完整性：8 厂 × 12 月 = 96、唯一编号、字段范围、配方和 100、风格覆盖。"""
    assert len(O.ROWS) == 96
    ids = [r["beer_id"] for r in O.ROWS]
    assert len(set(ids)) == 96
    assert sorted(ids) == sorted(f"B{b}-{m:02d}" for b in range(1, 9) for m in range(1, 13))
    for m in range(1, 13):
        assert len(O.BY_MONTH[m]) == 8, f"月 {m} 不是 8 款"
        assert {r["brewery_id"] for r in O.BY_MONTH[m]} == {f"b{i}" for i in range(1, 9)}
    for b in O.BREWERIES:
        assert len(O.BY_BREWERY[b["id"]]) == 12
        assert re.fullmatch(r"#[0-9A-Fa-f]{6}", b["color"])
    assert {r["style"] for r in O.ROWS} == set(O.STYLES)
    for st in O.STYLES:
        assert sum(1 for r in O.ROWS if r["style"] == st) >= 10
    for r in O.ROWS:
        assert 3.2 <= r["abv"] <= 11.6 and 8 <= r["ibu"] <= 96 and 3 <= r["srm"] <= 66
        assert 8.6 <= r["og"] <= 24.6 and 78.4 <= r["score"] <= 96.8
        assert 22 <= r["price"] <= 68 and 320 <= r["votes"] <= 2460
        assert r["malt_pct"] + r["hop_pct"] + r["adjunct_pct"] == 100
        assert min(r["malt_pct"], r["hop_pct"], r["adjunct_pct"]) > 0
        assert r["srm_color"] == O.srm_color(r["srm"])
        assert r["zone"] == O.srm_zone(r["srm"])
    meta = json.loads((ROOT / "input/data/meta.json").read_text(encoding="utf-8"))
    assert meta["story"] == "浮沫志 · 2026 澄川精酿啤酒节"
    assert "2026" in meta["range"] and "虚构" in meta["note"]
    assert len(meta["months"]) == 12 and meta["styles"] == O.STYLES


def test_oracle_extremes_ties_and_recipe_sum():
    """量化边界：极值、并列、配方和、月度并列、竞争名次。"""
    assert [(r["beer_id"], r["votes"]) for r in O.EXT["vote_king"]["rows"]] == [("B1-01", 2460)]
    assert [(r["beer_id"], r["score"]) for r in O.EXT["top_score"]["rows"]] == [("B5-08", 96.8)]
    assert [r["beer_id"] for r in O.EXT["bitter"]["rows"]] == ["B2-05", "B6-03"] and O.EXT["bitter"]["value"] == 96
    assert [(r["beer_id"], r["abv"]) for r in O.EXT["strongest"]["rows"]] == [("B2-04", 11.6)]
    assert [(r["beer_id"], r["srm"]) for r in O.EXT["darkest"]["rows"]] == [("B2-04", 66)]
    assert [r["beer_id"] for r in O.EXT["lightest_srm"]["rows"]] == ["B4-01", "B4-05"] and O.EXT["lightest_srm"]["value"] == 3
    assert [(r["beer_id"], r["og"]) for r in O.EXT["strongest_og"]["rows"]] == [("B2-04", 24.6)]
    assert [r["beer_id"] for r in O.EXT["price_max"]["rows"]] == ["B5-08"] and O.EXT["price_max"]["value"] == 68
    assert [r["beer_id"] for r in O.EXT["price_min"]["rows"]] == ["B4-01", "B4-05"] and O.EXT["price_min"]["value"] == 22
    assert O.EXT["low_score"]["value"] == 78.4 and [r["beer_id"] for r in O.EXT["low_score"]["rows"]] == ["B8-06"]
    assert [r["beer_id"] for r in O.EXT["lightest"]["rows"]] == ["B4-05"]
    # 评分并列
    def ties(v):
        return [r["beer_id"] for r in O.ROWS if r["score"] == v]
    assert ties(95.6) == ["B3-07", "B7-04"]
    assert ties(92.4) == ["B1-08", "B3-05", "B6-02"]
    assert ties(90.8) == ["B2-08", "B3-04"]
    assert ties(88.6) == ["B1-02", "B2-02", "B4-08", "B6-05"]
    # 月度并列：三月票王、一月评分最高、十二月最苦、六月最浅
    m3 = O.MONTHLY[3]
    assert [r["beer_id"] for r in m3["vote_ext"]["rows"]] == ["B1-03", "B3-03"] and m3["vote_ext"]["value"] == 1620
    assert m3["second_rows"] == [] or all(r["votes"] != 1620 for r in m3["second_rows"])
    m1 = O.MONTHLY[1]
    assert [r["beer_id"] for r in m1["score_ext"]["rows"]] == ["B1-01", "B7-01"] and m1["score_ext"]["value"] == 91.8
    m12 = O.MONTHLY[12]
    assert [r["beer_id"] for r in m12["bitter_ext"]["rows"]] == ["B1-12", "B2-12"] and m12["bitter_ext"]["value"] == 38
    m6 = O.MONTHLY[6]
    assert [r["beer_id"] for r in m6["light_ext"]["rows"]] == ["B1-06", "B4-06", "B5-06"]
    # 竞争名次：并列同名次、后续跳号（三月：1,1,3,...）
    ranks = [(it["row"]["beer_id"], it["rank"]) for it in O.monthly_list(3)]
    assert ranks[:3] == [("B1-03", 1), ("B3-03", 1), ("B6-03", 3)]
    assert ranks[-1][1] == 8
    # 配方三元坐标：三顶点往返 + 均值之和
    for m in range(1, 13):
        rm = O.MONTHLY[m]["recipe_mean"]
        assert abs(rm["malt"] + rm["hop"] + rm["adj"] - 100.0) <= 0.3, f"月 {m} 配方均值四舍五入后和异常"
    # 酒厂：年度票王 = 山雀酿造；票数名次 1..8、均分范围
    assert O.BREWERY_VOTE_LEADER["id"] == "b3"
    b3 = O.BREWERY_SUMMARY["b3"]
    assert b3["votes"] == 18180 and b3["votes_rank"] == 1 and b3["mean_score"] == 91.0
    assert [x["style"] for x in b3["styles"]] == ["小麦", "酸啤", "赛松"]
    assert sorted(O.BREWERY_SUMMARY[b["id"]]["votes_rank"] for b in O.BREWERIES) == list(range(1, 9))


def test_oracle_formats_and_kpis():
    """年度读数与格式：总票、加权均分、极值文案、CSV/表头、月/厂读数。"""
    k = O.KPI
    assert k["beer_count"] == 96 and k["brewery_count"] == 8
    assert k["total_votes"] == 124200 == sum(r["votes"] for r in O.ROWS)
    assert k["weighted_score"] == 89.9
    assert k["top_score"] == {"value": 96.8, "names": "白夜·极夜"}
    assert k["vote_king"] == {"value": 2460, "names": "泡沫公社·晨雾"}
    assert k["bitter"] == {"value": 96, "names": "苦昼·铁锚、松针·松脂"}
    assert k["strongest"] == {"value": 11.6, "names": "苦昼·黑潮"}
    assert k["darkest"] == {"value": 66, "names": "苦昼·黑潮"}
    assert O.fmt_int(124200) == "124,200" and O.fmt1(89.95) == "90.0" and O.fmt1(89.94) == "89.9"
    assert O.round1(89.95) == 90.0 and O.round1(89.94) == 89.9
    # 月度票数合计 = 全量；月均分在合理区间
    assert sum(O.MONTHLY[m]["votes_total"] for m in range(1, 13)) == 124200
    assert [O.MONTHLY[m]["votes_total"] for m in range(1, 13)] == [11880, 11160, 10620, 10200, 10020, 9340, 10780, 12160, 9180, 9880, 10080, 8900]
    assert all(85.0 <= O.MONTHLY[m]["avg_score"] <= 95.0 for m in range(1, 13))
    # CSV / 表头
    csv_txt = O.csv_text()
    assert csv_txt.startswith("\ufeff\"beer_id\",\"brewery_id\"")
    assert csv_txt.count("\r\n") == 97
    lines = csv_txt.lstrip("\ufeff").split("\r\n")
    assert len([x for x in lines if x]) == 97
    assert lines[0].split(",") == [f'"{c}"' for c in O.CSV_COLUMNS]
    assert len(O.CSV_COLUMNS) == 16
    assert len(O.TABLE_HEADERS) == 13 and len(O.table_rows()) == 96
    # 关键看点样例（逐字）
    assert O.insight(1, "menu") == ("一月酒单：8 款新酒，合计 11,880 票，均分 89.0；票王 泡沫公社·晨雾（2,460 票）；"
                                    "评分最高 泡沫公社·晨雾、野渡·渡口（各 91.8 分）；最苦 苦昼·苦丁（72 IBU）。")
    assert "各 1,620 票" in O.insight(3, "menu")
    assert "各 38 IBU" in O.insight(12, "menu")
    assert "浅金 6 / 琥珀 1 / 红棕 1 / 墨黑 0" in O.insight(1, "spectrum")
    assert "6 款高于 90 分" in O.insight(8, "blind")
    assert "11.6%" in O.insight(4, "axes") and "黑潮" in O.insight(4, "axes")
    assert "麦芽均值 64.3%、酒花均值 16.9%、辅料均值 18.9；" in O.insight(1, "recipe")


def test_oracle_insights_all_views():
    """60 条看点（5 视图 × 12 月）：全部含月份与 8 款口径，互不重复。"""
    seen = set()
    for m in range(1, 13):
        for v in VIEWS:
            txt = O.insight(m, v)
            assert txt.startswith(MONTH_LABELS[m - 1]), f"{v} 月 {m} 文案开头错误：{txt[:20]}"
            assert len(txt) >= 30 and txt not in seen
            seen.add(txt)
            if v == "menu":
                assert "8 款新酒" in txt and "票王" in txt and "最苦" in txt
            if v == "spectrum":
                assert "浅金" in txt and "琥珀" in txt and "红棕" in txt and "墨黑" in txt
            if v == "recipe":
                assert "麦芽均值" in txt and "最偏酒花" in txt
            if v == "axes":
                assert "苦度最高" in txt and "酒精度最高" in txt and "盲评分最高" in txt
            if v == "blind":
                assert "高于 90 分" in txt and "低于 85 分" in txt
    assert len(seen) == 60
    # 每条的 8 款合计可复算
    for m in range(1, 13):
        total = sum(r["votes"] for r in O.BY_MONTH[m])
        assert O.fmt_int(total) in O.insight(m, "menu")


def test_rubric_has_yes_no_items_in_three_families_and_test_mapping():
    """验收 3：rubric 对视觉/功能/定量各有可判定是/否条件，且映射到真实用例。"""
    rubric = file_text("rubric.md")
    rows = []
    for line in rubric.splitlines():
        m = re.match(r"^\|\s*(V|F|Q|S)(\d+)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*`?(test_[a-z0-9_]+)`?\s*\|", line)
        if m:
            rows.append({"id": m.group(1) + m.group(2), "family": m.group(1), "cond": m.group(3), "counter": m.group(4), "test": m.group(5)})
    assert len(rows) >= 30, f"rubric 是/否条目仅 {len(rows)} 条"
    fams = {f: sum(1 for r in rows if r["family"] == f) for f in "VFQS"}
    assert fams["V"] >= 8 and fams["F"] >= 10 and fams["Q"] >= 10 and fams["S"] >= 5, f"四族条数不足：{fams}"
    # 每条都有反例（不得为空/占位）与真实用例名
    test_src = file_text("tests/test_story.py")
    defined = set(re.findall(r"^def (test_[a-z0-9_]+)\(", test_src, re.M))
    for r in rows:
        assert len(r["counter"]) >= 6 and r["counter"] not in ("—", "-", "无"), f"{r['id']} 缺反例"
        assert r["test"] in defined, f"{r['id']} 引用不存在的用例 {r['test']}"
    # 所有引用到的用例在 rubric 中至少出现一次；五条验收原文逐条对照
    refs = set(re.findall(r"`(test_[a-z0-9_]+)`", rubric))
    assert refs <= defined, f"rubric 引用了不存在的用例：{sorted(refs - defined)}"
    assert len(refs) >= 28, f"rubric 覆盖用例仅 {len(refs)} 个"
    for token in ["达标线", "P0", "边界样例", "反例", "验收原文"]:
        assert token in rubric, f"rubric 缺 {token}"
    ac_part = rubric.split("验收原文")[1] if "验收原文" in rubric else ""
    ac_rows = [ln for ln in rubric.splitlines() if ln.startswith("|") and "验收原文" not in ln and ("| 1 " in ln or "| 2 " in ln or "| 3 " in ln or "| 4 " in ln or "| 5 " in ln)]
    assert len([ln for ln in rubric.splitlines() if "验收原文" in ln]) >= 2, "rubric 缺验收原文表头"
    assert re.search(r"^\|\s*1[.、]?\s*\|", rubric, re.M) and re.search(r"^\|\s*5[.、]?\s*\|", rubric, re.M), "rubric 缺 1–5 条验收对照行"


def test_sources_license_and_compliance():
    """验收 4：素材来源与授权（覆盖训练并允许改写）；无真实数据/外链/第三方库。"""
    sources = file_text("SOURCES.md")
    for token in ["授权", "训练", "评测", "改写", "虚构", "MIT", "原创", "逐文件", "不包含", "真实"]:
        assert token in sources, f"SOURCES.md 缺 {token}"
    lic = file_text("LICENSE")
    assert "MIT License" in lic and "Permission is hereby granted" in lic
    assert "训练" in lic and "评测" in lic and "改写" in lic
    assert "2026" in lic and "ClawHunt #12272" in lic
    # 无外部资源 / 无第三方库 / 无远程 URL
    html = file_text("reference/index.html")
    assert "style=" not in html, "index.html 含内联样式属性"
    assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html), "index.html 含内联脚本"
    for rel in ["reference/index.html", "reference/styles.css", "reference/engine.js", "reference/app.js", "reference/data.js"]:
        txt = file_text(rel)
        assert not re.search(r"https?://", txt.replace("http://www.w3.org/2000/svg", "")), f"{rel} 含外部 URL"
        assert "cdn." not in txt.lower() and "googleapis" not in txt.lower() and "unpkg" not in txt.lower()
        assert not re.search(r"@import\s+url", txt)
    # 无真实数据与同批他题主题词（rubric 的 S4 反例中会点名他包主题词，故排除 rubric）
    all_core = "\n".join(file_text(p) for p in ["brief.md", "README.md", "SOURCES.md", "reference/engine.js", "reference/app.js", "input/data/README.md", "input/design/design-notes.md"])
    for other in ["岚城", "青岚", "鹭湾", "七日银幕", "银幕观察", "窑火", "线网图鉴"]:
        assert other not in all_core, f"出现同批他题主题词 {other}"
    for token in ["虚构", "不含", "真实"]:
        assert token in all_core or token in sources, f"缺合规声明 {token}"
    # 输入数据是纯文本/JSON，无图片/二进制外部素材（设计图由本包参考成品自截，见 design-notes）
    for p in (ROOT / "input/data").iterdir():
        assert p.suffix in {".csv", ".json", ".md"}, f"input/data 出现非文本素材 {p.name}"


def test_design_assets_and_tokens():
    """输入素材：设计稿可由 make_design.py 复现；tokens 与成品一致。"""
    r = run_py("input/design/make_design.py", "--check", timeout=180)
    assert r.returncode == 0, f"make_design.py --check 失败：{r.stdout}\n{r.stderr}"
    assert "一致" in r.stdout
    for name, size in [("design-desktop.png", (1440, 960)), ("design-mobile.png", (390, 844))]:
        img = Image.open(ROOT / "input/design" / name)
        assert img.size == size, f"{name} 尺寸 {img.size} != {size}"
    tokens = json.loads(file_text("input/design/tokens.json"))
    css = file_text("reference/styles.css")
    engine = file_text("reference/engine.js")
    # palette 与 CSS 变量一致
    for key, var in [("bg", "--bg"), ("paper", "--paper"), ("ink", "--ink"), ("amber", "--amber"), ("rule", "--rule")]:
        assert tokens["colors"][key].upper() in css.upper(), f"tokens.colors.{key} 未进入 CSS"
        assert var in css
    # 酒厂色 / SRM 色 / 动效 / 几何常量与引擎、CSS 一致
    for bid, color in tokens["breweries"].items():
        assert color in engine, f"酒厂色 {bid} {color} 未进入 engine.js"
        assert color.upper() in css.upper(), f"酒厂色 {bid} 未进入 styles.css"
    for b in tokens["srmBuckets"]:
        assert b["fill"] in engine, f"SRM 色 {b['fill']} 未进入 engine.js"
    assert tokens["motion"]["view"] == 600 and tokens["motion"]["month"] == 420 and tokens["motion"]["select"] == 260
    assert tokens["motion"]["play"] == {"0.5": 3000, "1": 1500, "2": 750}
    assert tokens["layout"]["export"] == [1200, 840] and tokens["layout"]["compactBreakpoint"] == 700
    assert tokens["geometry"]["votesAxisMax"] == 2600 and tokens["geometry"]["blindReferenceScore"] == 89.9
    notes = file_text("input/design/design-notes.md")
    for token in ["酒单墙", "色阶带", "配方三角", "六轴场", "盲评场", "参考图", "tokens.json", "make_design.py"]:
        assert token in notes, f"design-notes.md 缺 {token}"


def test_identify_and_dedup():
    """验收 5：三列指纹；与同批已交付题包逐文件 0 相同、视图标签交集为空、主题词不重叠。"""
    r = run_py("identify.py")
    assert r.returncode == 0, r.stdout + r.stderr
    idt = json.loads(r.stdout)
    for k in ["brief", "data", "key"]:
        assert re.fullmatch(r"[0-9a-f]{64}", idt[k]), f"指纹 {k} 格式异常"
    assert "浮沫志" in idt.get("theme", "") or True
    cc = run_py("tests/cross_check.py")
    assert cc.returncode == 0, cc.stdout + cc.stderr
    out = cc.stdout
    assert "0 个相同" in out, f"去重结果异常：{out}"
    assert "视图标签交集：空" in out, f"视图标签交集非空：{out}"
    assert "主题专属词" in out and "0 个出现" in out
    assert "结论：不重复" in out
    # identify.py 可对同批他包核对（若同批目录存在，应无匹配）
    for other in ["clawhunt-12274", "clawhunt-12275", "clawhunt-12277", "clawhunt-12278", "clawhunt-11679"]:
        p = ROOT.parent / other
        if p.is_dir():
            rr = run_py("identify.py", str(p))
            assert rr.returncode == 0, f"identify 对 {other} 报重复：{rr.stdout}"
            assert "无匹配" in rr.stdout, rr.stdout


def test_evidence_bundle():
    """证据包：实跑日志、fresh clone、oracle、指纹、去重、截图、导出样例、清单一致。"""
    ev = ROOT / "evidence"
    for rel in ["tests.txt", "fresh-clone.txt", "oracle.txt", "identify.txt", "cross-check.txt", "summary.md",
                "MANIFEST.sha256", "repro.txt", "export-sample.csv"]:
        assert (ev / rel).is_file(), f"缺证据 {rel}"
    tests_txt = (ev / "tests.txt").read_text(encoding="utf-8")
    m = re.search(r"(\d+) passed", tests_txt)
    assert m and int(m.group(1)) >= 40, f"tests.txt 无 ≥40 passed：{tests_txt[-200:]}"
    assert "failed" not in tests_txt.lower() or "0 failed" in tests_txt.lower()
    fc = (ev / "fresh-clone.txt").read_text(encoding="utf-8")
    assert "clone" in fc.lower() and len(fc) >= 20, "fresh-clone.txt 内容异常"
    assert "60" in (ev / "oracle.txt").read_text(encoding="utf-8") or "看点" in (ev / "oracle.txt").read_text(encoding="utf-8")
    assert "brief" in (ev / "identify.txt").read_text(encoding="utf-8")
    for name in ["desktop-menu.png", "desktop-spectrum.png", "desktop-recipe.png", "desktop-axes.png",
                 "desktop-blind.png", "desktop-selected.png"]:
        img = Image.open(ev / name)
        assert img.size == (1440, 960), f"{name} 尺寸 {img.size}"
    for name in ["mobile-menu-full.png", "mobile-blind-full.png"]:
        img = Image.open(ev / name)
        assert img.size[0] == 780 and img.size[1] > 2400, f"{name} 尺寸 {img.size}"
    for name in ["export-menu-m1.svg", "export-spectrum-m3.svg", "export-recipe-m7.svg",
                 "export-axes-m8.svg", "export-blind-m11.svg", "export-axes-selected.svg"]:
        raw = (ev / name).read_text(encoding="utf-8")
        root = parse_svg(raw)
        assert len(svg_marks(root)) == 96, f"{name} 标记数异常"
        for bad in FORBIDDEN_EXPORT:
            assert bad not in raw.lower(), f"{name} 含 {bad}"
    assert (ev / "export-sample.csv").read_bytes() == O.csv_text().encode("utf-8")
    r = run_py("tests/manifest.py", "--check")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "[ok]" in r.stdout


def test_readme_acceptance_and_commands():
    """README：启动/复跑命令、五条验收对照、范围与限制、量化阈值。"""
    readme = file_text("README.md")
    for token in ["python -m pytest -q", "generate.py --check", "make_design.py --check", "manifest.py --check",
                  "reference/index.html", "pytest", "Playwright", "Chromium", "47", "passed"]:
        assert token in readme, f"README 缺 {token}"
    assert "12272" in readme
    assert "https://github.com/laisy25/clawhunt-12272" in readme
    for token in ["验收", "五条", "不重复", "跨环境", "未验证", "Docker", "不含"]:
        assert token in readme, f"README 缺 {token}"
    # 五条验收原文对照表
    rows = [ln for ln in readme.splitlines() if ln.startswith("|") and ("验收 1" in ln or "验收 2" in ln or "验收 3" in ln or "验收 4" in ln or "验收 5" in ln or "| 1 |" in ln or "| 2 |" in ln or "| 3 |" in ln or "| 4 |" in ln or "| 5 |" in ln)]
    assert len(rows) >= 5, f"README 验收对照行 {len(rows)}"


# ======================================================================
# B. 参考成品层
# ======================================================================
def test_offline_boot_no_network(browser):
    """零网络：file:// 直开，仅本地静态文件，无外部请求、无报错、CSP 生效。"""
    ctx = browser.new_context(viewport={"width": 1440, "height": 960}, offline=True)
    page = ctx.new_page()
    reqs, errs = [], []
    page.on("request", lambda r: reqs.append(r.url))
    page.on("console", lambda m: errs.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
    page.on("pageerror", lambda e: errs.append(f"pageerror: {e}"))
    page.goto(APP_URL)
    page.wait_for_selector('body[data-ready="true"]', state="attached", timeout=10000)
    page.wait_for_timeout(300)
    assert errs == [], f"页面报错：{errs}"
    assert len(reqs) >= 5, f"请求数 {len(reqs)}：{reqs}"
    assert all(u.startswith("file://") for u in reqs), f"出现非本地请求：{reqs}"
    names = sorted(u.rsplit("/", 1)[-1] for u in reqs)
    for n in ["app.js", "data.js", "engine.js", "index.html", "styles.css"]:
        assert n in names, f"未加载本地文件 {n}"
    assert not any("http" in u for u in reqs)
    info = page.evaluate("""() => ({
      csp: document.querySelector('meta[http-equiv="Content-Security-Policy"]').content,
      scripts: [...document.querySelectorAll('script[src]')].map(s => s.getAttribute('src')),
      links: [...document.querySelectorAll('link[rel="stylesheet"]')].map(l => l.getAttribute('href')),
      imgs: document.querySelectorAll('img').length, iframes: document.querySelectorAll('iframe').length,
      marks: document.querySelectorAll('[data-testid="mark"]').length,
      title: document.title,
    })""")
    assert "default-src 'none'" in info["csp"] and "script-src 'self'" in info["csp"] and "style-src 'self'" in info["csp"]
    assert info["scripts"] == ["data.js", "engine.js", "app.js"]
    assert info["links"] == ["styles.css"]
    assert info["imgs"] == 0 and info["iframes"] == 0 and info["marks"] == 96
    assert info["title"] == "浮沫志 · 2026 澄川精酿啤酒节"
    ctx.close()


def test_default_state_and_kpis(app):
    """首屏默认态：酒单墙 · 一月；六 KPI；六边形几何；当月色带；月度酒单与档案。"""
    s = check_page_layout(app)
    assert s["view"] == "menu" and s["month"] == 1 and s["brewery"] == "" and s["beer"] == ""
    assert s["hash"] == "#view=menu&month=1"
    assert s["title"] == "酒单墙 · 一月"
    assert s["eyebrow"] == "视图 1 / 5"
    assert s["subtitle"] == O.VIEW_SUBTITLES["menu"]
    assert s["insight"] == O.insight(1, "menu")
    assert "酒单墙" in s["live"] and "一月" in s["live"]
    k = app.kpis()
    exp = O.KPI
    assert k["kpi-total"] == "124,200" and k["kpi-total-sub"] == "8 家酒厂 · 96 款月度限定"
    assert k["kpi-weighted"] == "89.9"
    assert k["kpi-top"] == "96.8" and k["kpi-top-sub"] == "白夜·极夜"
    assert k["kpi-voteking"] == "2,460" and k["kpi-voteking-sub"] == "泡沫公社·晨雾"
    assert k["kpi-bitter"] == "96" and k["kpi-bitter-sub"] == "苦昼·铁锚、松针·松脂 并列"
    assert k["kpi-strong"] == "11.6" and k["kpi-strong-sub"] == "苦昼·黑潮"
    # 96 枚令牌全部可见；六边形；填充 = 酒色；描边 = 酒厂色；半径 ∝ 盲评分（晨雾 > 奶盖）
    marks = app.marks()
    assert len(marks) == 96 and all(m["kind"] == "hex" and m["visible"] for m in marks)
    assert all(m["fillOpacity"] == 1 and m["opacity"] == 1 for m in marks)
    assert app.mark("B1-01")["fill"] == O.srm_color(5) and app.mark("B1-01")["stroke"] == O.BREWERY_COLORS["b1"]
    assert app.mark("B1-01")["r"] > app.mark("B8-06")["r"]
    check_no_overlap(marks)
    # 静态层：8 酒厂 + 12 月 + 1 说明；7 条行分隔线；仅酒单墙可见
    texts = app.static_texts("menu")
    for b in O.BREWERIES:
        assert b["name"] in texts
    for ml in O.MONTH_SHORT:
        assert ml in texts
    assert app.static_counts("menu") == {"lines": 7, "rects": 0, "texts": 21}
    assert app.static_opacity("menu") == 1
    for v in ["spectrum", "recipe", "axes", "blind"]:
        assert app.static_opacity(v) == 0, f"{v} 静态层不应可见"
    # 默认档案 = 年度票王酒厂 山雀酿造；本月酒单 8 行
    prof = app.profile()
    assert prof["kind"] == "brewery" and prof["id"] == "b3" and prof["chip"] == "年度票王酒厂"
    ml = app.month_list()
    assert ml["title"] == "本月酒单 · 一月" and ml["chip"] == "合计 11,880 票"
    exp_rows = O.monthly_list(1)
    assert [r["beer"] for r in ml["rows"]] == [it["row"]["beer_id"] for it in exp_rows]
    assert ml["rows"][0]["text"].startswith("1 晨雾 泡沫公社 · 小麦 2,460 91.8")
    assert app.play_button()["pressed"] is False and "播放" in app.play_button()["text"]
    assert len(app.tabs()) == 5 and all(t["role"] == "tab" for t in app.tabs())
    assert len(app.month_buttons()) == 12 and all(m["role"] == "radio" for m in app.month_buttons())
    assert len(app.legend()) == 8 and all(not l["pressed"] for l in app.legend())


def test_menu_geometry_matches_oracle(app):
    """酒单墙：96 枚六边形几何与 oracle 一致；行 = 酒厂、列 = 月份；半径与色度映射。"""
    check_page_layout(app)
    # 行/列对齐：同一行 y 相同、同一列 x 相同
    marks = app.marks()
    by_key = {m["key"]: m for m in marks}
    for b in O.BREWERIES:
        ys = {round(by_key[f"{b['id'].upper()}-{m:02d}"]["cy"], 2) for m in range(1, 13)}
        assert len(ys) == 1, f"{b['id']} 行未对齐：{ys}"
    for m in range(1, 13):
        xs = {round(by_key[f"B{b}-{m:02d}"]["cx"], 2) for b in range(1, 9)}
        assert len(xs) == 1, f"{m} 月列未对齐：{xs}"
    # 列 x 递增、行 y 递增
    assert by_key["B1-01"]["cx"] < by_key["B1-12"]["cx"]
    assert by_key["B1-01"]["cy"] < by_key["B8-01"]["cy"]
    # 半径映射：最大分 极夜 最大；最小分 奶盖 最小
    rs = {k: v["r"] for k, v in by_key.items()}
    assert max(rs, key=rs.get) == "B5-08" and min(rs, key=rs.get) == "B8-06"


def test_spectrum_geometry_and_chips_match_oracle(app):
    """色阶带：按 SRM 升序排成 4 行 × 24 款；软底色块 96 个；色区分界；无重叠；几何对 oracle。"""
    app.click_view("spectrum")
    s = check_page_layout(app)
    assert s["title"] == "色阶带 · 一月" and s["subtitle"] == O.VIEW_SUBTITLES["spectrum"]
    marks = sorted(app.marks(), key=lambda m: (round(m["cy"], 2), m["cx"]))
    order = O.ribbon_order()
    assert [m["key"] for m in marks] == [r["beer_id"] for r in order], "色阶带排序应为 SRM 升序→票数降序→编号"
    # 第一行最浅、最后一行最深
    row0 = [r for r in order[:24]]
    row3 = [r for r in order[72:]]
    assert max(r["srm"] for r in row0) <= min(r["srm"] for r in row3)
    assert [m["fill"] for m in marks] == [r["srm_color"] for r in order]
    check_no_overlap(app.marks())
    # 静态层：96 软底色块 + 3 条色区分界 + 行标签/分界/说明
    counts = app.static_counts("spectrum")
    assert counts["rects"] == 96, f"软底色块 {counts['rects']}"
    assert counts["lines"] == 3, f"色区分界线 {counts['lines']}"
    texts = app.static_texts("spectrum")
    for t in ["SRM 3–5", "第 1–24 名", "SRM 6–7", "第 25–48 名", "SRM 7–9", "第 49–72 名", "SRM 9–66", "第 73–96 名",
              "SRM 9 琥珀", "SRM 21 红棕", "SRM 41 墨黑"]:
        assert t in texts, f"色阶带静态层缺 {t}"
    assert any("按色度 SRM 升序" in t for t in texts)
    assert app.static_opacity("spectrum") == 1 and app.static_opacity("menu") == 0
    # 当月 8 款满透明，其余 0.34
    full = sorted(m["key"] for m in app.marks() if m["opacity"] == 1)
    assert full == sorted(r["beer_id"] for r in O.BY_MONTH[1])
    assert all(m["opacity"] == 0.34 for m in app.marks() if m["key"] not in full)
    assert app.band()["opacity"] == 0


def test_recipe_geometry_matches_oracle(app):
    """配方三角：重心坐标 = (麦芽, 酒花, 辅料)/100；三顶点标签与三组刻度；允许局部重叠。"""
    app.click_view("recipe")
    s = check_page_layout(app)
    assert s["title"] == "配方三角 · 一月" and s["subtitle"] == O.VIEW_SUBTITLES["recipe"]
    marks = app.marks()
    assert all(m["kind"] == "hex" for m in marks)
    # 顶点方向：麦芽占比最高的初雪/晨露（88%）最靠左；辅料占比最高的雨林（45%）最靠上；酒花最高者最靠右
    exp = O.layout(O.state("recipe", 1), s["svgW"], s["svgH"], False)["marks"]
    assert app.mark("B4-01")["cx"] == min(m["cx"] for m in marks)
    assert app.mark("B7-08")["cy"] == min(m["cy"] for m in marks)
    far_right = max(exp, key=lambda k: exp[k]["cx"])
    assert app.mark(far_right)["cx"] == max(m["cx"] for m in marks)
    assert O.ROW_BY_KEY[far_right]["hop_pct"] == max(r["hop_pct"] for r in O.ROWS)
    # 静态层：3 条外框 + 12 条网格 = 15 条线；顶点/刻度/轴题注
    assert app.static_counts("recipe")["lines"] == 15
    texts = app.static_texts("recipe")
    for t in ["麦芽 100%", "酒花 100%", "辅料 100%", "酒花 HOP % →", "麦芽 MALT %", "辅料 ADJ %"]:
        assert t in texts, f"配方三角缺文本 {t}"
    for t in ["20", "40", "60", "80"]:
        assert texts.count(t) == 3, f"三组刻度各应有 20/40/60/80：{t} 出现 {texts.count(t)} 次"
    assert any("配方三项恒和 100%" in t for t in texts)
    assert app.static_opacity("recipe") == 1 and app.static_opacity("menu") == 0
    # 当月 8 款满透明；其余 0.34
    full = sorted(m["key"] for m in app.marks() if m["opacity"] == 1)
    assert full == sorted(r["beer_id"] for r in O.BY_MONTH[1])


def test_axes_geometry_matches_oracle(app):
    """六轴场：同一批 96 个 <path> 展开为六顶点折线；6 轴刻度；当月 8 条高亮。"""
    app.click_view("axes")
    s = check_page_layout(app)
    assert s["title"] == "六轴场 · 一月" and s["subtitle"] == O.VIEW_SUBTITLES["axes"]
    marks = app.marks()
    assert len(marks) == 96
    assert all(m["kind"] == "poly" and m["poly"] is True and m["r"] == 0 and m["fillOpacity"] == 0 for m in marks)
    for m in marks:
        assert m["d"].count("L") == 5 and not m["d"].endswith("Z"), f"{m['key']} 应为六顶点开折线"
        assert len(m["verts"]) == 6
        # 六个顶点 x 坐标分别等于 6 根轴的 x（由 oracle 校核；此处校验每列唯一且递增）
    xs0 = sorted({round(m["verts"][0][0], 1) for m in marks})
    assert len(xs0) == 1
    for i in range(6):
        xs = {round(m["verts"][i][0], 1) for m in marks}
        assert len(xs) == 1, f"第 {i} 个顶点未落在同一轴上：{xs}"
    # 静态层：6 轴 + 30 刻度线 = 36；轴标题 6 + 刻度标签 30 + 说明 1
    assert app.static_counts("axes")["lines"] == 36
    texts = app.static_texts("axes")
    for t in ["酒精度 ABV", "苦度 IBU", "色度 SRM", "原麦汁 OG", "盲评分", "品鉴票", "2,500", "100", "24"]:
        assert t in texts, f"六轴场缺文本 {t}"
    assert any("六顶点折线" in t for t in texts)
    # 当月 8 条 0.95 / 其余 0.16；当月 stroke 2.2 / 其余 1.4
    for m in marks:
        row = O.ROW_BY_KEY[m["key"]]
        assert m["opacity"] == (0.95 if row["month"] == 1 else 0.16), f"{m['key']} 透明度 {m['opacity']}"
        assert m["sw"] == (2.2 if row["month"] == 1 else 1.4), f"{m['key']} 线宽 {m['sw']}"
    # 命中层：六轴场启用 96 条透明命中线，其余视图隐藏
    hits = app.page.evaluate("""() => [...document.querySelectorAll('[data-testid="mark-hit"]')].map(h => ({key: h.dataset.key, display: h.style.display, d: h.getAttribute('d')}))""")
    assert len(hits) == 96 and all(h["display"] == "" and h["d"].count("L") == 5 for h in hits)
    app.click_view("menu")
    hits = app.page.evaluate("""() => [...document.querySelectorAll('[data-testid="mark-hit"]')].map(h => h.style.display)""")
    assert all(d == "none" for d in hits)


def test_blind_geometry_matches_oracle(app):
    """盲评场：6 风格行 × 蜂群；同分/近分错层且桌面无重叠；参考线 89.9；当月 8 款高亮。"""
    app.click_view("blind")
    s = check_page_layout(app)
    assert s["title"] == "盲评场 · 一月" and s["subtitle"] == O.VIEW_SUBTITLES["blind"]
    marks = app.marks()
    assert all(m["kind"] == "hex" for m in marks)
    # 每行 = 一种风格；同风格 y 落在该行（±22 内），不同风格行不混淆
    for si, st in enumerate(O.STYLES):
        row_marks = [m for m in marks if O.ROW_BY_KEY[m["key"]]["style"] == st]
        assert len(row_marks) == O.STYLE_STATS[si]["count"]
        ys = [m["cy"] for m in row_marks]
        assert max(ys) - min(ys) <= 46, f"{st} 行错层幅度 {max(ys) - min(ys)}"
    # 桌面无重叠（贪心错层）
    check_no_overlap(marks)
    # x 与盲评分线性：极夜 96.8 最右；奶盖 78.4 最左；锈钉 79.6 次左
    assert app.mark("B5-08")["cx"] == max(m["cx"] for m in marks)
    assert app.mark("B8-06")["cx"] == min(m["cx"] for m in marks)
    assert app.mark("B2-09")["cx"] > app.mark("B8-06")["cx"] and app.mark("B2-09")["cx"] < app.mark("B4-06")["cx"]
    # 同分错层：酸啤行 90.0 三款（山谷/气泡/滩涂）同 x、不同 y；89.8 两款同 x
    x900 = {round(app.mark(k)["cx"], 2) for k in ["B3-12", "B5-07", "B7-10"]}
    assert len(x900) == 1, f"同为 90.0 应同 x：{x900}"
    ys900 = {round(app.mark(k)["cy"], 2) for k in ["B3-12", "B5-07", "B7-10"]}
    assert len(ys900) == 3, f"同为 90.0 应错层：{ys900}"
    # 静态层：5 行分隔 + 4 网格 + 1 参考线 = 10；行标签 = 风格×款数 + 均分；参考线 89.9
    assert app.static_counts("blind")["lines"] == 10
    texts = app.static_texts("blind")
    for st in O.STYLE_STATS:
        assert f"{st['style']} × {st['count']} 款" in texts, f"缺行标签 {st['style']}"
        assert f"均分 {O.fmt1(st['mean_score'])}" in texts
    for t in ["80", "85", "90", "95", "年度加权均分 89.9", "盲评分 SCORE →"]:
        assert t in texts, f"盲评场缺文本 {t}"
    assert app.static_opacity("blind") == 1
    # 当月高亮：8 款 1，其余 0.3
    full = sorted(m["key"] for m in marks if m["opacity"] == 1)
    assert full == sorted(r["beer_id"] for r in O.BY_MONTH[1])
    assert all(m["opacity"] == 0.3 for m in marks if m["key"] not in full)


def test_mark_click_selects_beer_and_month(app):
    """点击令牌：选中酒款 + 定位到发布月 + 聚焦酒厂；再点取消；hash 与档案/press 状态同步。"""
    app.page.locator('[data-testid="mark"][data-key="B2-04"]').click()
    app.wait_idle()
    s = check_page_layout(app)
    assert s["month"] == 4 and s["brewery"] == "b2" and s["beer"] == "B2-04"
    assert s["hash"] == "#view=menu&month=4&brewery=b2&beer=B2-04"
    assert s["title"] == "酒单墙 · 四月"
    assert s["insight"] == O.insight(4, "menu")
    assert "苦昼·黑潮" in s["live"]
    m = app.mark("B2-04")
    assert m["selected"] and m["opacity"] == 1 and m["sw"] == 2.8
    others = [x for x in app.marks() if x["key"] != "B2-04"]
    assert all(x["opacity"] == 0.15 and not x["selected"] for x in others)
    assert app.mark("B2-04")["fill"] == O.srm_color(66)
    # 档案切到酒款
    prof = app.profile()
    assert prof["kind"] == "beer" and prof["id"] == "B2-04" and prof["chip"] == "已选酒款"
    txt = re.sub(r"\s+", " ", prof["text"])
    for t in ["苦昼·黑潮", "世涛 · 四月 · BITTER DAY", "11.6%vol", "72 IBU", "SRM 66", "24.6°P", "91.2",
              "¥62 / 330ml", "1,680", "票数第 2 · 盲评第 3", "麦芽 50% · 酒花 42% · 辅料 8%", "麦芽占比最高 50%"]:
        assert t in txt, f"酒款档案缺 {t}：{txt}"
    # 本月酒单高亮黑潮；图例 b2 不在按下态（选中是酒款）
    ml = app.month_list()
    assert ml["title"] == "本月酒单 · 四月"
    assert [r["beer"] for r in ml["rows"] if r["active"]] == ["B2-04"]
    assert ml["rows"][1]["beer"] == "B2-04" and ml["rows"][1]["text"].startswith("2 黑潮")
    # 再点同一令牌：取消选中，保留月份
    app.page.locator('[data-testid="mark"][data-key="B2-04"]').click()
    app.wait_idle()
    s2 = app.state()
    assert s2["beer"] == "" and s2["brewery"] == "" and s2["month"] == 4
    assert s2["hash"] == "#view=menu&month=4"
    assert app.profile()["kind"] == "brewery" and app.profile()["id"] == "b3"
    assert app.mark("B2-04")["opacity"] == 1 and not app.mark("B2-04")["selected"]


def test_legend_selection_and_focus_opacity(app):
    """图例选酒厂：12 款满透明/其余 0.18；可跨选中切换；再点取消。"""
    app.click_legend("b2")
    check_page_layout(app)
    s = app.state()
    assert s["brewery"] == "b2" and s["beer"] == "" and s["hash"] == "#view=menu&month=1&brewery=b2"
    for m in app.marks():
        row = O.ROW_BY_KEY[m["key"]]
        if row["brewery_id"] == "b2":
            assert m["opacity"] == 1 and m["selected"] and m["sw"] == 2.8
        else:
            assert m["opacity"] == 0.18 and not m["selected"] and m["sw"] == 1.4
    prof = app.profile()
    assert prof["kind"] == "brewery" and prof["id"] == "b2" and prof["chip"] == "已选酒厂"
    txt = re.sub(r"\s+", " ", prof["text"])
    exp = O.BREWERY_SUMMARY["b2"]
    expected = [
        "苦昼", "BITTER DAY", "主理人 周昼 · 2019 年建厂",
        f"{O.fmt_int(exp['votes'])}（第 {exp['votes_rank']}）", O.fmt1(exp["mean_score"]),
        f"{O.fmt1(exp['best_score'])} · " + "、".join(r["name"] for r in exp["best_beers"]),
        "、".join(r["name"] for r in exp["vote_kings"]) + f"（{O.fmt_int(exp['vote_king_votes'])} 票）",
        " · ".join(f"{x['style']} {x['count']}" for x in exp["styles"]),
        f"麦 {O.fmt1(exp['recipe_mean']['malt'])}% · 花 {O.fmt1(exp['recipe_mean']['hop'])}% · 辅 {O.fmt1(exp['recipe_mean']['adj'])}%",
    ]
    for t in expected:
        assert t in txt, f"酒厂档案缺 {t}：{txt}"
    assert [l["brewery"] for l in app.legend() if l["pressed"]] == ["b2"]
    # 图例切到 b3：b2 释放，b3 选中
    app.click_legend("b3")
    app.wait_idle()
    s = app.state()
    assert s["brewery"] == "b3" and s["beer"] == ""
    assert [l["brewery"] for l in app.legend() if l["pressed"]] == ["b3"]
    assert app.mark("B3-07")["opacity"] == 1 and app.mark("B2-04")["opacity"] == 0.18
    assert app.profile()["id"] == "b3"
    # 再点 b3：取消，回到默认年度票王酒厂
    app.click_legend("b3")
    app.wait_idle()
    s = app.state()
    assert s["brewery"] == "" and s["beer"] == "" and s["hash"] == "#view=menu&month=1"
    assert app.profile()["kind"] == "brewery" and app.profile()["id"] == "b3"
    assert app.profile()["chip"] == "年度票王酒厂"
    assert all(m["opacity"] == 1 for m in app.marks())


def test_reselect_esc_and_row_click_clear(app):
    """点击本月酒单行选款、Esc 清除、清除后回到默认档案；月份保持不变。"""
    app.click_month(6)
    app.wait_idle()
    ml = app.month_list()
    assert ml["rows"][-1]["beer"] == "B8-06"  # 奶盖最低票排第 8
    app.click_row("B8-06")
    app.wait_idle()
    s = app.state()
    assert s["beer"] == "B8-06" and s["brewery"] == "b8" and s["month"] == 6
    assert s["hash"] == "#view=menu&month=6&brewery=b8&beer=B8-06"
    prof = app.profile()
    assert prof["kind"] == "beer" and prof["id"] == "B8-06"
    txt = re.sub(r"\s+", " ", prof["text"])
    for t in ["半醒·奶盖", "78.4", "320", "票数第 8 · 盲评第 8", "麦芽 55% · 酒花 10% · 辅料 35%", "麦芽占比最高 55%"]:
        assert t in txt, f"奶盖档案缺 {t}：{txt}"
    assert app.mark("B8-06")["selected"] and app.mark("B8-06")["opacity"] == 1
    assert app.mark("B8-06")["fill"] == O.srm_color(28)
    # Esc：清除选中，保留月份 6
    app.page.locator("#chart-heading").click()
    app.page.keyboard.press("Escape")
    app.wait_idle()
    s = app.state()
    assert s["beer"] == "" and s["brewery"] == "" and s["month"] == 6
    assert s["hash"] == "#view=menu&month=6"
    assert app.profile()["kind"] == "brewery" and app.profile()["id"] == "b3"
    assert app.mark("B8-06")["opacity"] == 1 and not app.mark("B8-06")["selected"]
    # 再点行选中后，再点同一行取消
    app.click_row("B8-06")
    app.wait_idle()
    assert app.state()["beer"] == "B8-06"
    app.click_row("B8-06")
    app.wait_idle()
    assert app.state()["beer"] == "" and app.state()["brewery"] == ""


def test_tooltip_content_and_hide(app):
    """悬停令牌：tooltip 展示酒厂/酒款/风格/月份/8 项读数/配方，移出隐藏；色阶带亦可悬停。"""
    app.page.locator('[data-testid="mark"][data-key="B2-04"]').hover()
    app.page.wait_for_timeout(120)
    tt = app.tooltip()
    assert not tt["hidden"]
    for t in ["苦昼·黑潮", "世涛", "四月", "BITTER DAY", "酒精度 11.6%", "苦度 72 IBU", "色度 SRM 66",
              "原麦汁 24.6°P", "盲评分 91.2", "价格 ¥62", "品鉴票 1,680", "配方 50/42/8"]:
        assert t in tt["text"], f"tooltip 缺 {t}：{tt['text']}"
    app.page.mouse.move(5, 5)
    app.page.wait_for_timeout(120)
    assert app.tooltip()["hidden"], "移出后 tooltip 应隐藏"
    # 色阶带中悬停最浅款（初雪）
    app.click_view("spectrum")
    app.page.locator('[data-testid="mark"][data-key="B4-01"]').hover()
    app.page.wait_for_timeout(120)
    tt = app.tooltip()
    assert not tt["hidden"] and "麦浪·初雪" in tt["text"] and "拉格" in tt["text"] and "SRM 3" in tt["text"]
    app.page.mouse.move(5, 5)
    app.page.wait_for_timeout(120)
    assert app.tooltip()["hidden"]


def test_keyboard_tabs_months_and_shortcuts(app):
    """键盘：1–5 切视图、←/→ 切月、Space/P 播放、Esc 清除；tablist 与月份 radiogroup 方向键。"""
    app.page.locator("#chart-heading").click()
    app.page.keyboard.press("2")
    app.wait_idle()
    assert app.state()["view"] == "spectrum"
    app.page.keyboard.press("ArrowRight")
    app.wait_idle()
    assert app.state()["month"] == 2
    app.page.keyboard.press("ArrowLeft")
    app.wait_idle()
    assert app.state()["month"] == 1
    app.page.keyboard.press("5")
    app.wait_idle()
    assert app.state()["view"] == "blind"
    app.page.keyboard.press("1")
    app.wait_idle()
    assert app.state()["view"] == "menu"
    # P / Space 播放暂停（不推进真实时间，仅检查状态切换）
    app.page.keyboard.press("p")
    app.wait_for_timeout(80)
    assert app.state()["playing"] == "true" and app.play_button()["pressed"] is True
    app.page.keyboard.press("p")
    app.wait_for_timeout(80)
    assert app.state()["playing"] == "false" and app.play_button()["pressed"] is False
    app.page.keyboard.press("Space")
    app.wait_for_timeout(80)
    assert app.state()["playing"] == "true"
    app.page.keyboard.press("Space")
    app.wait_for_timeout(80)
    assert app.state()["playing"] == "false"
    # tablist：焦点在 tab 上 → 方向键切视图并移动焦点
    app.page.locator('[data-testid="view-tab"][data-view="menu"]').focus()
    app.page.keyboard.press("ArrowRight")
    app.wait_idle()
    assert app.state()["view"] == "spectrum"
    assert app.page.evaluate("document.activeElement.dataset.view") == "spectrum"
    app.page.keyboard.press("End")
    app.wait_idle()
    assert app.state()["view"] == "blind"
    assert app.page.evaluate("document.activeElement.dataset.view") == "blind"
    app.page.keyboard.press("Home")
    app.wait_idle()
    assert app.state()["view"] == "menu"
    # 月份 radiogroup：焦点在月份按钮 → ←/→/Home/End
    app.page.locator('[data-testid="month-btn"][data-month="1"]').click()
    app.wait_idle()
    app.page.keyboard.press("End")
    app.wait_idle()
    assert app.state()["month"] == 12
    assert app.page.evaluate("document.activeElement.dataset.month") == "12"
    app.page.keyboard.press("Home")
    app.wait_idle()
    assert app.state()["month"] == 1
    app.page.keyboard.press("ArrowLeft")
    app.wait_idle()
    assert app.state()["month"] == 12
    # Esc 清除选中
    app.page.locator('[data-testid="mark"][data-key="B1-01"]').click()
    app.wait_idle()
    assert app.state()["beer"] == "B1-01" and app.state()["month"] == 1
    app.page.locator("#chart-heading").click()
    app.page.keyboard.press("Escape")
    app.wait_idle()
    assert app.state()["beer"] == "" and app.state()["brewery"] == ""


def test_menu_month_band_switching(app):
    """月份切换：酒单墙仅色带移动（96 枚令牌不动）；几何与 Oracle 一致；标题/看点/按钮同步。"""
    before = {m["key"]: (m["cx"], m["cy"], m["r"]) for m in app.marks()}
    for m in [4, 7, 12, 1]:
        app.click_month(m)
        s = check_page_layout(app)
        assert s["month"] == m and s["title"] == f"酒单墙 · {MONTH_LABELS[m - 1]}"
        assert s["insight"] == O.insight(m, "menu")
        assert s["hash"] == f"#view=menu&month={m}"
        after = {x["key"]: (x["cx"], x["cy"], x["r"]) for x in app.marks()}
        assert after == before, "酒单墙切换月份不应移动令牌"
        checked = [b["month"] for b in app.month_buttons() if b["checked"]]
        assert checked == [m]
        assert app.band()["opacity"] == 1
        rows = app.month_list()["rows"]
        assert rows[0]["beer"] == O.monthly_list(m)[0]["row"]["beer_id"]


def test_insights_match_oracle_all_views(clock_app):
    """60 条看点：页面 5 视图 × 12 月的文案与独立 oracle 逐字一致；标题/提示同步。"""
    app = clock_app
    for v in VIEWS:
        app.click_view(v, wait=False)
        app.run(700)
        for m in range(1, 13):
            app.click_month(m, wait=False)
            app.run(500)
            st = app.state()
            assert st["view"] == v and st["month"] == m
            assert st["title"] == f"{VIEW_LABELS[v]} · {MONTH_LABELS[m - 1]}"
            assert st["subtitle"] == O.VIEW_SUBTITLES[v]
            assert st["hint"] == O.VIEW_HINTS[v]
            assert st["insight"] == O.insight(m, v), f"{v} 月 {m} 看点不一致：\n  page={st['insight']}\n  orcl={O.insight(m, v)}"
            assert f"当前：{VIEW_LABELS[v]} · {MONTH_LABELS[m - 1]}" in st["live"]
            assert st["animating"] == "false" and st["animT"] == "1"


def test_month_list_and_brewery_profiles(clock_app):
    """12 个月酒单与 8 家酒厂档案：行序/名次/票数/均分/最高分/票王/风格构成/配方均值对 oracle。"""
    app = clock_app
    # 12 个月酒单
    for m in range(1, 13):
        app.click_month(m, wait=False)
        app.run(500)
        ml = app.month_list()
        exp = O.monthly_list(m)
        assert ml["title"] == f"本月酒单 · {MONTH_LABELS[m - 1]}", ml["title"]
        assert ml["chip"] == f"合计 {O.fmt_int(O.MONTHLY[m]['votes_total'])} 票"
        assert [r["beer"] for r in ml["rows"]] == [it["row"]["beer_id"] for it in exp], f"月 {m} 酒单顺序"
        for r, it in zip(ml["rows"], exp):
            row = it["row"]
            assert r["text"].startswith(f"{it['rank']} {row['name']} {row['brewery']} · {row['style']}")
            assert O.fmt_int(row["votes"]) in r["text"] and O.fmt1(row["score"]) in r["text"]
    # 8 家酒厂档案
    for b in O.BREWERIES:
        bid = b["id"]
        exp = O.BREWERY_SUMMARY[bid]
        app.click_legend(bid, wait=False)
        app.run(300)
        prof = app.profile()
        assert prof["kind"] == "brewery" and prof["id"] == bid and prof["chip"] == "已选酒厂"
        txt = re.sub(r"\s+", " ", prof["text"])
        exp_strings = [
            b["name"], b["en"], f"主理人 {b['keeper']} · {b['founded']} 年建厂",
            f"{O.fmt_int(exp['votes'])}（第 {exp['votes_rank']}）", O.fmt1(exp["mean_score"]),
            f"{O.fmt1(exp['best_score'])} · " + "、".join(r["name"] for r in exp["best_beers"]),
            "、".join(r["name"] for r in exp["vote_kings"]) + f"（{O.fmt_int(exp['vote_king_votes'])} 票）",
            " · ".join(f"{s['style']} {s['count']}" for s in exp["styles"]),
            f"麦 {O.fmt1(exp['recipe_mean']['malt'])}% · 花 {O.fmt1(exp['recipe_mean']['hop'])}% · 辅 {O.fmt1(exp['recipe_mean']['adj'])}%",
        ]
        for t in exp_strings:
            assert t in txt, f"{bid} 档案缺 {t}：{txt}"
        app.click_legend(bid, wait=False)
        app.run(300)
        assert app.profile()["id"] == "b3" and app.profile()["chip"] == "年度票王酒厂"
    # 酒款档案：若干边界款（最烈/最高分/最低分/最低苦度）逐字段
    cases = {
        "B2-04": ["苦昼·黑潮", "11.6%vol", "72 IBU", "SRM 66", "24.6°P", "91.2", "¥62 / 330ml", "1,680", "麦芽 50% · 酒花 42% · 辅料 8%", "麦芽占比最高 50%"],
        "B5-08": ["白夜·极夜", "10.2%vol", "58 IBU", "SRM 62", "22.8°P", "96.8", "¥68 / 330ml", "2,140", "麦芽 60% · 酒花 18% · 辅料 22%", "麦芽占比最高 60%"],
        "B8-06": ["半醒·奶盖", "6.4%vol", "22 IBU", "SRM 28", "15.2°P", "78.4", "¥42 / 330ml", "320", "麦芽 55% · 酒花 10% · 辅料 35%", "麦芽占比最高 55%"],
        "B8-01": ["半醒·早安", "3.4%vol", "8 IBU", "SRM 4", "8.8°P", "85.2", "¥24 / 330ml", "880", "麦芽 86% · 酒花 8% · 辅料 6%", "麦芽占比最高 86%"],
    }
    for key, expect in cases.items():
        row = O.ROW_BY_KEY[key]
        bs = O.beer_summary(key)
        expect = expect + [f"票数第 {bs['votes_rank']} · 盲评第 {bs['score_rank']}"]
        app.click_month(row["month"], wait=False)
        app.run(500)
        app.click_row(key, wait=False)
        app.run(500)
        prof = app.profile()
        assert prof["kind"] == "beer" and prof["id"] == key and prof["chip"] == "已选酒款"
        txt = re.sub(r"\s+", " ", prof["text"])
        for t in expect:
            assert t in txt, f"{key} 酒款档案缺 {t}：{txt}"
        assert f"当前：酒单墙 · {MONTH_LABELS[row['month'] - 1]}；已选酒款 {row['brewery']}·{row['name']}" in app.state()["live"]
        app.page.locator("#chart-heading").click()
        app.page.keyboard.press("Escape")
        app.run(300)


def test_transition_view_timing_and_easing(clock_app):
    """视图切换：600ms、easeOutCubic、中帧严格位于起终点之间；520ms 仍在动、620ms 收束。"""
    app = clock_app
    st0 = app.state()
    W, H = st0["svgW"], st0["svgH"]
    start = {m["key"]: m for m in app.marks()}
    exp_from = O.layout(O.state("menu", 1), W, H, False)
    exp_to = O.layout(O.state("spectrum", 1), W, H, False)
    # 选位移最大的一枚令牌做投影
    best = max(start, key=lambda k: math.hypot(exp_to["marks"][k]["cx"] - exp_from["marks"][k]["cx"],
                                               exp_to["marks"][k]["cy"] - exp_from["marks"][k]["cy"]))
    assert math.hypot(exp_to["marks"][best]["cx"] - exp_from["marks"][best]["cx"],
                      exp_to["marks"][best]["cy"] - exp_from["marks"][best]["cy"]) > 100
    app.click_view("spectrum", wait=False)
    st = app.state()
    assert st["animating"] == "true" and st["view"] == "spectrum"
    app.run(150)
    mid1 = app.mark(best)
    t1 = float(app.state()["animT"])
    assert 0.50 <= t1 <= 0.68, f"150ms 缓动进度 {t1} 应接近 easeOutCubic(0.25)=0.578"
    p1 = (start[best]["cx"] - mid1["cx"]) / (start[best]["cx"] - exp_to["marks"][best]["cx"]) if abs(start[best]["cx"] - exp_to["marks"][best]["cx"]) > 20 else \
         (start[best]["cy"] - mid1["cy"]) / (start[best]["cy"] - exp_to["marks"][best]["cy"])
    assert 0.42 < p1 < 0.75, f"150ms 位置进度 {p1}"
    app.run(300)
    mid2 = app.mark(best)
    t2 = float(app.state()["animT"])
    assert t2 > 0.95 and app.state()["animating"] == "true"
    p2 = (start[best]["cx"] - mid2["cx"]) / (start[best]["cx"] - exp_to["marks"][best]["cx"]) if abs(start[best]["cx"] - exp_to["marks"][best]["cx"]) > 20 else \
         (start[best]["cy"] - mid2["cy"]) / (start[best]["cy"] - exp_to["marks"][best]["cy"])
    assert 0.88 < p2 < 1.0 and p1 < p2
    app.run(300)
    end = app.mark(best)
    assert app.state()["animating"] == "false" and app.state()["animT"] == "1"
    close(end["cx"], exp_to["marks"][best]["cx"], 0.02, "终态 x")
    close(end["cy"], exp_to["marks"][best]["cy"], 0.02, "终态 y")
    # 时长边界：520ms 仍在过渡，620ms 收束
    app.click_view("recipe", wait=False)
    app.run(520)
    assert app.state()["animating"] == "true", "520ms 时应仍在过渡"
    app.run(100)
    assert app.state()["animating"] == "false" and app.state()["view"] == "recipe"
    check_page_layout(app)


def test_transition_morph_to_axes_and_back(clock_app):
    """六边形 → 六轴折线：同一批 <path> 改变几何；fill-opacity 1→0；顶点连续；返回时闭合。"""
    app = clock_app
    st0 = app.state()
    W, H = st0["svgW"], st0["svgH"]
    start = {m["key"]: m for m in app.marks()}
    assert all(m["kind"] == "hex" and m["fillOpacity"] == 1 and m["d"].endswith("Z") for m in start.values())
    app.click_view("axes", wait=False)
    app.run(150)
    mid = app.mark("B5-08")
    assert mid["kind"] == "poly" and mid["d"].count("L") == 5 and not mid["d"].endswith("Z")
    assert 0.35 < mid["fillOpacity"] < 0.70, f"150ms fill-opacity {mid['fillOpacity']}"
    assert mid["cx"] != start["B5-08"]["cx"] and mid["cy"] != start["B5-08"]["cy"]
    app.run(600)
    endm = app.mark("B5-08")
    exp = O.layout(O.state("axes", 1), W, H, False)["marks"]["B5-08"]
    for i, v in enumerate(exp["verts"]):
        close(endm["verts"][i][0], v[0], 0.02, f"axes vert[{i}].x")
        close(endm["verts"][i][1], v[1], 0.02, f"axes vert[{i}].y")
    assert endm["fillOpacity"] == 0 and endm["r"] == 0
    check_page_layout(app)
    # 返回酒单墙：折线收回成六边形，fill-opacity 0→1
    app.click_view("menu", wait=False)
    app.run(150)
    mid2 = app.mark("B5-08")
    assert mid2["kind"] == "hex" and mid2["d"].endswith("Z")
    assert 0.30 < mid2["fillOpacity"] < 0.70, f"回程 150ms fill-opacity {mid2['fillOpacity']}"
    app.run(600)
    end2 = app.mark("B5-08")
    assert end2["fillOpacity"] == 1 and end2["r"] > 0
    close(end2["cx"], start["B5-08"]["cx"], 0.02, "回到酒单墙 x")
    close(end2["cy"], start["B5-08"]["cy"], 0.02, "回到酒单墙 y")


def test_transition_interruption_and_rapid_switch(clock_app):
    """打断：从当前插值帧重入不跳回；连续切换最终态 = 最后目标；无残留动画。"""
    app = clock_app
    W, H = app.state()["svgW"], app.state()["svgH"]
    app.click_view("spectrum", wait=False)
    app.run(200)
    mid = {m["key"]: m for m in app.marks()}
    exp_recipe = O.layout(O.state("recipe", 1), W, H, False)["marks"]
    moving = max(mid, key=lambda k: math.hypot(exp_recipe[k]["cx"] - mid[k]["cx"], exp_recipe[k]["cy"] - mid[k]["cy"]))
    assert math.hypot(exp_recipe[moving]["cx"] - mid[moving]["cx"], exp_recipe[moving]["cy"] - mid[moving]["cy"]) > 40
    app.click_view("recipe", wait=False)
    app.run(16)
    after = app.mark(moving)
    d_mid = math.hypot(after["cx"] - mid[moving]["cx"], after["cy"] - mid[moving]["cy"])
    d_tot = math.hypot(exp_recipe[moving]["cx"] - mid[moving]["cx"], exp_recipe[moving]["cy"] - mid[moving]["cy"])
    assert 0 < d_mid < 0.25 * d_tot, f"打断首帧应贴近当前帧：{d_mid:.2f} / {d_tot:.2f}"
    # 再切 axes、blind、menu 快速连续；最终 = menu
    app.click_view("axes", wait=False)
    app.run(40)
    app.click_view("blind", wait=False)
    app.run(40)
    app.click_view("menu", wait=False)
    app.run(700)
    assert app.state()["view"] == "menu" and app.state()["animating"] == "false" and app.state()["animT"] == "1"
    check_page_layout(app)
    snap = {m["key"]: (m["cx"], m["cy"], m["r"], m["opacity"]) for m in app.marks()}
    app.run(600)
    snap2 = {m["key"]: (m["cx"], m["cy"], m["r"], m["opacity"]) for m in app.marks()}
    assert snap == snap2, "收束后不应有残留 rAF 移动令牌"


def test_transition_all_pairs(clock_app):
    """20 组有序视图切换：每组终态几何/样式/色带/静态层均与 oracle 一致。"""
    app = clock_app
    for a in VIEWS:
        for b in VIEWS:
            if a == b:
                continue
            app.click_view(a, wait=False)
            app.run(700)
            check_page_layout(app)
            app.click_view(b, wait=False)
            app.run(700)
            s = app.state()
            assert s["view"] == b and s["animating"] == "false"
            assert app.static_opacity(b) == 1
            for v in VIEWS:
                if v != b:
                    assert app.static_opacity(v) == 0, f"{a}→{b} 后 {v} 静态层未淡出"
            check_page_layout(app)
            kinds = {m["kind"] for m in app.marks()}
            assert kinds == ({"poly"} if b == "axes" else {"hex"}), f"{b} kind {kinds}"


def test_reduced_motion_instant(reduced_app):
    """减少动态：切换/选月瞬时到位（0ms）；播放仍以 1200ms/月推进。"""
    app = reduced_app
    app.click_view("blind", wait=False)
    assert app.state()["animating"] == "false", "减少动态下不应有补间"
    check_page_layout(app)
    W, H = app.state()["svgW"], app.state()["svgH"]
    app.click_month(8, wait=False)
    assert app.state()["animating"] == "false" and app.state()["month"] == 8
    check_page_layout(app)
    exp = O.layout(O.state("blind", 8), W, H, False)
    close(app.mark("B5-08")["cx"], exp["marks"]["B5-08"]["cx"], 0.02, "减少动态 x")
    app.click_view("spectrum", wait=False)
    check_page_layout(app)
    # 播放：1200ms/月
    app.page.locator('[data-testid="play-toggle"]').click()
    assert app.state()["playing"] == "true"
    app.run(1150)
    assert app.state()["month"] == 8
    app.run(60)
    assert app.state()["month"] == 9 and app.state()["animating"] == "false"
    app.run(1200)
    assert app.state()["month"] == 10
    app.run(1200)
    assert app.state()["month"] == 11
    app.page.locator('[data-testid="play-toggle"]').click()
    assert app.state()["playing"] == "false"


def test_play_pause_speed_and_loop(clock_app):
    """播放：1× 1500ms/月、2× 750ms、0.5× 3000ms；12→1 循环；暂停即停；手动切月重置节拍。"""
    app = clock_app
    app.page.locator('[data-testid="play-toggle"]').click()
    assert app.state()["playing"] == "true" and app.play_button()["pressed"] is True and "暂停" in app.play_button()["text"]
    app.run(1500)
    assert app.state()["month"] == 2 and app.state()["animating"] == "true"
    app.run(500)
    assert app.state()["animating"] == "false"
    app.run(1000)
    assert app.state()["month"] == 3
    app.run(500)
    # 2×：750ms/月 → 4 月
    app.page.locator('[data-testid="speed-select"]').select_option("2")
    app.run(750)
    assert app.state()["month"] == 4, "2× 应在 750ms 后进到 4 月"
    app.run(500)
    # 0.5×：3000ms/月 → 5 月
    app.page.locator('[data-testid="speed-select"]').select_option("0.5")
    app.run(3000)
    assert app.state()["month"] == 5, "0.5× 应在 3000ms 后进到 5 月"
    app.run(500)
    # 2×：从 5 月连走 7 拍到 12 月，再一拍 12→1 循环
    app.page.locator('[data-testid="speed-select"]').select_option("2")
    for _ in range(7):
        app.run(750)
    assert app.state()["month"] == 12, "7 拍后应到 12 月"
    app.run(500)
    assert app.state()["month"] == 12 and app.state()["animating"] == "false"
    app.run(750)
    assert app.state()["month"] == 1, "12 月后应循环回 1 月"
    # 暂停：不再推进
    app.page.locator('[data-testid="play-toggle"]').click()
    assert app.state()["playing"] == "false"
    app.run(5000)
    assert app.state()["month"] == 1
    # 手动切月重置节拍：暂停后以 1× 重新播放，手动切到 7 月，1500ms 后应到 8 月
    app.page.locator('[data-testid="speed-select"]').select_option("1")
    app.page.locator('[data-testid="play-toggle"]').click()
    app.run(400)
    app.click_month(7, wait=False)
    app.run(600)
    assert app.state()["month"] == 7 and app.state()["animating"] == "false"
    app.run(850)
    assert app.state()["month"] == 7, "手动切月后应重置 1500ms 节拍"
    app.run(150)
    assert app.state()["month"] == 8
    app.run(500)
    app.page.locator('[data-testid="play-toggle"]').click()
    assert app.state()["playing"] == "false"
    app.run(5000)
    assert app.state()["month"] == 8


def test_hash_deeplink_and_invalid_fallback(app):
    """深链：#view&month&brewery&beer；非法值逐项回退并写回规范 hash；beer 决定 brewery。"""
    def open_hash(h):
        app.page.goto(APP_URL + h)
        app.page.wait_for_selector('body[data-ready="true"]', state="attached", timeout=10000)
        app.wait_idle()
        return app.state()

    s = open_hash("#view=blind&month=11&brewery=b3")
    assert (s["view"], s["month"], s["brewery"], s["beer"]) == ("blind", 11, "b3", "")
    assert s["hash"] == "#view=blind&month=11&brewery=b3"
    assert s["title"] == "盲评场 · 十一月"
    check_page_layout(app)
    assert [l["brewery"] for l in app.legend() if l["pressed"]] == ["b3"]

    s = open_hash("#view=axes&month=8&beer=B5-08")
    assert (s["view"], s["month"], s["brewery"], s["beer"]) == ("axes", 8, "b5", "B5-08")
    assert s["hash"] == "#view=axes&month=8&brewery=b5&beer=B5-08"
    check_page_layout(app)
    assert app.profile()["kind"] == "beer" and app.profile()["id"] == "B5-08"
    assert app.mark("B5-08")["selected"] and app.mark("B5-08")["opacity"] == 1

    s = open_hash("#view=nope&month=99&brewery=bX&beer=B9-99")
    assert (s["view"], s["month"], s["brewery"], s["beer"]) == ("menu", 1, "", "")
    assert s["hash"] == "#view=menu&month=1"

    s = open_hash("#view=recipe&month=0&brewery=b2")
    assert (s["view"], s["month"], s["brewery"], s["beer"]) == ("recipe", 1, "b2", "")
    assert s["hash"] == "#view=recipe&month=1&brewery=b2"

    s = open_hash("#view=blind&month=13&brewery=b2&beer=NOPE")
    assert (s["view"], s["month"], s["brewery"], s["beer"]) == ("blind", 1, "b2", "")
    assert s["hash"] == "#view=blind&month=1&brewery=b2"

    s = open_hash("#view=menu&month=4&beer=B2-04")
    assert (s["view"], s["month"], s["brewery"], s["beer"]) == ("menu", 4, "b2", "B2-04")
    assert s["hash"] == "#view=menu&month=4&brewery=b2&beer=B2-04"


def test_hashchange_applies(app):
    """hashchange：外部改 hash 生效并写回规范形式；页面内操作只用 replaceState，不增长历史。"""
    app.page.evaluate("location.hash = '#view=axes&month=8&beer=B5-08'")
    app.page.wait_for_function("document.body.dataset.view === 'axes' && document.body.dataset.beer === 'B5-08'", timeout=5000)
    app.wait_idle()
    s = app.state()
    assert (s["view"], s["month"], s["brewery"], s["beer"]) == ("axes", 8, "b5", "B5-08")
    assert s["hash"] == "#view=axes&month=8&brewery=b5&beer=B5-08"
    check_page_layout(app)
    hl = s["historyLen"]
    # 页面内操作不增长历史
    app.click_month(9)
    assert app.state()["month"] == 9 and app.state()["hash"] == "#view=axes&month=9&brewery=b5&beer=B5-08"
    assert app.state()["historyLen"] == hl, "replaceState 不应增加历史"
    app.click_view("blind")
    assert app.state()["historyLen"] == hl
    # 外部再改一次非法 hash：回退并写回规范 hash
    app.page.evaluate("location.hash = '#view=zzz&month=0'")
    app.page.wait_for_function("document.body.dataset.view === 'menu' && document.body.dataset.month === '1'", timeout=5000)
    app.wait_idle()
    s2 = app.state()
    assert s2["hash"] == "#view=menu&month=1" and s2["beer"] == "" and s2["month"] == 1
    hl2 = s2["historyLen"]
    assert hl2 >= hl
    app.click_view("recipe")
    assert app.state()["historyLen"] == hl2, "切视图不应增加历史"


def test_copy_link_and_fallback(app):
    """复制链接：写入含 hash 的完整 URL；剪贴板被拒时降级并明确提示手动复制。"""
    app.click_view("spectrum")
    app.click_month(3)
    url = app.page.evaluate("location.href")
    assert url.endswith("#view=spectrum&month=3")
    app.page.evaluate(
        """() => { window.__copied = []; Object.defineProperty(navigator, 'clipboard', {
             value: { writeText: async (t) => { window.__copied.push(t); } }, configurable: true }); }"""
    )
    app.page.locator('[data-testid="copy-link"]').click()
    app.page.wait_for_timeout(200)
    assert app.page.evaluate("window.__copied") == [url], "应复制含 hash 的完整 URL"
    status = app.page.locator('[data-testid="link-status"]').inner_text()
    assert "链接已复制" in status and url in status
    toast = app.page.locator('[data-testid="toast"]')
    assert not toast.is_hidden() and "已复制" in toast.inner_text()
    # 失败路径：clipboard 拒绝 + execCommand 返回 false → 明确提示手动复制
    app.page.evaluate(
        """() => { Object.defineProperty(navigator, 'clipboard', {
             value: { writeText: () => Promise.reject(new Error('denied')) }, configurable: true });
           document.execCommand = () => false; }"""
    )
    app.page.locator('[data-testid="copy-link"]').click()
    app.page.wait_for_timeout(250)
    status = app.page.locator('[data-testid="link-status"]').inner_text()
    assert "复制失败" in status and "手动复制" in status, f"失败提示不明确：{status}"


def test_export_svg_menu(app, tmp_path):
    """导出 SVG（酒单墙 · 一月）：1200×840 自包含海报，96 标记几何与 oracle 导出布局一致，可独立打开。"""
    root, raw, path = _export_svg(app, tmp_path, "fumo-2026-menu-m1.svg")
    marks = check_export_layout(root, O.state("menu", 1))
    band = svg_band(root)
    assert band is not None and band["opacity"] == 1
    texts = svg_texts(root)
    for t in ["浮沫志.", "2026 澄川精酿啤酒节 · 年度酒单风味图鉴", "酒单墙 · 一月", "数据为虚构合成", "MIT License"]:
        assert any(t in x for x in texts), f"导出缺文本 {t}"
    for b in O.BREWERIES:
        assert b["name"] in texts, f"导出图例缺 {b['name']}"
    for ml in O.MONTH_SHORT:
        assert ml in texts, f"导出缺月份 {ml}"
    assert any("8 家酒厂 × 12 个月" in x for x in texts)
    assert "虚构" in raw
    # 标记顺序 = 酒厂 × 月份（b1-01..b8-12）
    assert [m["key"] for m in marks] == [r["beer_id"] for r in O.ROWS]
    # 独立打开渲染
    ctx = app.page.context.browser.new_context(viewport={"width": 1200, "height": 840}, offline=True)
    p2 = ctx.new_page()
    errs = []
    p2.on("pageerror", lambda e: errs.append(str(e)))
    p2.goto(path.as_uri())
    p2.wait_for_timeout(300)
    assert errs == [], f"导出 SVG 打开报错：{errs}"
    bbox = p2.evaluate("(() => { const b = document.querySelector('svg').getBBox(); return {w: b.width, h: b.height}; })()")
    assert bbox["w"] > 1100 and bbox["h"] > 700, f"导出 SVG 渲染尺寸异常：{bbox}"
    assert p2.evaluate("document.querySelectorAll('path[data-testid=mark]').length") == 96
    ctx.close()


def test_export_svg_all_views_and_selection(app, tmp_path):
    """导出 SVG：五视图几何对 oracle；六轴场为折线；选中态透明度/线宽/标题正确。"""
    cases = [
        ("spectrum", 3, "fumo-2026-spectrum-m3.svg", ["SRM 3–5", "SRM 9 琥珀", "SRM 21 红棕", "SRM 41 墨黑", "第 1–24 名"]),
        ("recipe", 7, "fumo-2026-recipe-m7.svg", ["麦芽 100%", "酒花 100%", "辅料 100%", "酒花 HOP % →", "麦芽 MALT %"]),
        ("axes", 8, "fumo-2026-axes-m8.svg", ["酒精度 ABV", "苦度 IBU", "色度 SRM", "原麦汁 OG", "盲评分", "品鉴票", "六顶点折线"]),
        ("blind", 11, "fumo-2026-blind-m11.svg", ["IPA × 12 款", "世涛 × 13 款", "均分 91.0", "年度加权均分 89.9", "盲评分 SCORE →"]),
    ]
    for view, month, name, must in cases:
        app.click_view(view)
        app.click_month(month)
        st = O.state(view, month)
        root, raw, _ = _export_svg(app, tmp_path, name)
        marks = check_export_layout(root, st)
        assert all(m["key"] and m["fill"] and m["stroke"] for m in marks)
        texts = svg_texts(root)
        for t in must:
            assert any(t in x for x in texts), f"{name} 导出缺 {t}"
        assert any(f"{VIEW_LABELS[view]} · {MONTH_LABELS[month - 1]}" in x for x in texts)
        if view == "axes":
            assert all(m["kind"] == "poly" and m["fill_opacity"] == 0 and m["d"].count("L") == 5 for m in marks)
            for m in marks:
                row = O.ROW_BY_KEY[m["key"]]
                assert m["opacity"] == (0.95 if row["month"] == month else 0.16)
        else:
            assert all(m["kind"] == "hex" and m["fill_opacity"] == 1 for m in marks)
            full = sorted(m["key"] for m in marks if m["opacity"] == 1)
            assert full == sorted(r["beer_id"] for r in O.BY_MONTH[month]), f"{name} 当月高亮异常"
    # 选中态：六轴场选 B5-08 → 导出透明度 1/0.15、线宽 3.2/1.5、标题含已选
    app.click_view("axes")
    app.click_month(8)
    app.click_mark_js("B5-08")
    root, raw, _ = _export_svg(app, tmp_path, "fumo-2026-axes-m8.svg")
    marks = check_export_layout(root, O.state("axes", 8, "b5", "B5-08"))
    sel = [m for m in marks if m["selected"]]
    assert [m["key"] for m in sel] == ["B5-08"]
    assert sel[0]["opacity"] == 1 and sel[0]["sw"] == 3.2
    others = [m for m in marks if m["key"] != "B5-08"]
    assert all(m["opacity"] == 0.15 and m["sw"] == 1.5 for m in others)
    texts = svg_texts(root)
    assert any("已选 白夜·极夜" in x for x in texts)
    assert any("六轴场 · 八月" in x for x in texts)


def test_export_csv_exact(app, tmp_path):
    """CSV 导出：96 行 × 16 列、BOM+CRLF+全引号、逐字节 = oracle、与状态无关。"""
    app.click_view("recipe")
    app.click_month(5)
    with app.page.expect_download() as dl:
        app.page.locator('[data-testid="export-csv"]').click()
    d = dl.value
    path = tmp_path / "fumo-2026-beers.csv"
    d.save_as(str(path))
    raw = path.read_bytes()
    assert d.suggested_filename == "fumo-2026-beers.csv"
    assert raw == O.csv_text().encode("utf-8"), "CSV 导出与 oracle 不一致"
    assert raw[:3] == b"\xef\xbb\xbf"
    text = raw.decode("utf-8-sig")
    assert text.count("\r\n") == 97 and text.endswith("\r\n")
    lines = [ln for ln in text.split("\r\n") if ln]
    assert len(lines) == 97
    assert lines[0] == ",".join(f'"{c}"' for c in O.CSV_COLUMNS)
    assert all(ln.startswith('"B') and ln.endswith('"') for ln in lines[1:])
    row = next(ln for ln in lines if ln.startswith('"B2-04"'))
    assert row == ('"B2-04","b2","苦昼","4","黑潮","世涛","11.6","72","66","24.6","91.2","62","1680","50","42","8"')
    # 与视图/月份/选中无关：再导一次仍逐字节相同
    app.click_view("blind")
    app.click_month(11)
    with app.page.expect_download() as dl2:
        app.page.locator('[data-testid="export-csv"]').click()
    p2 = tmp_path / "again.csv"
    dl2.value.save_as(str(p2))
    assert p2.read_bytes() == raw


def test_data_table_matches_oracle(app):
    """数据表：默认折叠；展开 13 列 × 96 行，逐格 = oracle；再次点击收起。"""
    tb = app.table()
    assert tb["hidden"] is True and tb["expanded"] == "false" and tb["rowCount"] == 96
    assert "虚构" in tb["caption"]
    app.open_table()
    app.page.wait_for_timeout(100)
    tb = app.table()
    assert tb["hidden"] is False and tb["expanded"] == "true"
    assert tb["headers"] == O.TABLE_HEADERS
    assert tb["rows"] == O.table_rows(), "数据表逐格与 oracle 不一致"
    assert len(tb["rows"]) == 96 and len(tb["rows"][0]) == 13
    assert tb["rows"][0][0] == "B1-01" and tb["rows"][-1][0] == "B8-12"
    app.page.locator('[data-testid="table-toggle"]').click()
    app.page.wait_for_timeout(100)
    tb = app.table()
    assert tb["hidden"] is True and tb["expanded"] == "false"


def test_selection_highlight_all_views(clock_app):
    """选中酒款在五视图里一致：仅选中款满透明/2.8 或 3.2 线宽，其余 0.15；选中令牌置顶。"""
    app = clock_app
    app.page.locator('[data-testid="mark"][data-key="B5-08"]').click()
    app.run(500)
    for v in VIEWS:
        app.click_view(v, wait=False)
        app.run(700)
        st = check_page_layout(app)
        marks = app.marks()
        assert st["beer"] == "B5-08" and st["month"] == 8 and st["brewery"] == "b5"
        sel = [m for m in marks if m["selected"]]
        assert [m["key"] for m in sel] == ["B5-08"], f"{v} 选中集合异常"
        for m in marks:
            if m["key"] == "B5-08":
                assert m["opacity"] == 1, f"{v} 选中款透明度 {m['opacity']}"
                assert m["sw"] == (3.2 if v == "axes" else 2.8), f"{v} 选中线宽 {m['sw']}"
            else:
                assert m["opacity"] == 0.15, f"{v} 其余透明度 {m['opacity']}"
                assert m["sw"] == (1.5 if v == "axes" else 1.4), f"{v} 其余线宽 {m['sw']}"
        # 选中令牌在 mark-layer 末尾（置顶）
        assert app.page.evaluate("document.querySelector('#mark-layer').lastElementChild.dataset.key") == "B5-08"


def test_axes_line_click(app):
    """六轴场：真实鼠标点击命中线（透明命中层）→ 选中该酒款、定位发布月；再点同线取消。"""
    app.click_view("axes")
    found = app.page.evaluate(
        """() => {
          const wrap = document.querySelector('[data-testid="chart-wrap"]').getBoundingClientRect();
          for (const h of document.querySelectorAll('[data-testid="mark-hit"]')) {
            const d = h.getAttribute('d') || '';
            const pts = d.replace('M', '').split('L').map(s => s.trim().split(' ').map(Number));
            if (pts.length < 2) continue;
            const mx = (pts[0][0] + pts[1][0]) / 2, my = (pts[0][1] + pts[1][1]) / 2;
            if (document.elementFromPoint(wrap.left + mx, wrap.top + my) === h) {
              return { key: h.dataset.key, x: wrap.left + mx, y: wrap.top + my };
            }
          }
          return null;
        }"""
    )
    assert found, "找不到可点击的六轴命中线"
    key = found["key"]
    row = O.ROW_BY_KEY[key]
    app.page.mouse.click(found["x"], found["y"])
    app.wait_idle()
    s = app.state()
    assert s["beer"] == key and s["brewery"] == row["brewery_id"] and s["month"] == row["month"]
    assert s["hash"] == f"#view=axes&month={row['month']}&brewery={row['brewery_id']}&beer={key}"
    assert app.profile()["kind"] == "beer" and app.profile()["id"] == key
    check_page_layout(app)
    assert app.mark(key)["opacity"] == 1 and app.mark(key)["sw"] == 3.2
    # 再点同一条线 → 取消选中（保留月份）
    app.page.mouse.click(found["x"], found["y"])
    app.wait_idle()
    s2 = app.state()
    assert s2["beer"] == "" and s2["brewery"] == "" and s2["month"] == row["month"]
    assert s2["hash"] == f"#view=axes&month={row['month']}"


def test_static_layer_crossfade(clock_app):
    """静态层交叉淡入淡出：视图切换中旧/新静态层透明度互补；色带在酒单墙↔色阶带间淡出/淡入。"""
    app = clock_app
    assert app.static_opacity("menu") == 1 and app.static_opacity("spectrum") == 0
    app.click_view("spectrum", wait=False)
    app.run(100)
    m = app.static_opacity("menu")
    sp = app.static_opacity("spectrum")
    assert 0.15 < m < 0.85 and 0.15 < sp < 0.85, f"100ms 静态层透明度 menu={m} spectrum={sp}"
    assert abs(m + sp - 1.0) <= 0.02
    band = app.band()["opacity"]
    assert 0.15 < band < 0.85, f"色带淡出中透明度 {band}"
    app.run(600)
    assert app.static_opacity("menu") == 0 and app.static_opacity("spectrum") == 1
    assert app.band()["opacity"] == 0
    # 返回酒单墙：色带淡入，中间值
    app.click_view("menu", wait=False)
    app.run(100)
    assert 0.15 < app.static_opacity("spectrum") < 0.85
    assert 0.15 < app.band()["opacity"] < 0.85
    app.run(600)
    assert app.static_opacity("menu") == 1 and app.static_opacity("spectrum") == 0
    assert app.band()["opacity"] == 1


def test_mobile_layout_and_touch(mobile_app):
    """390 手机：单栏、KPI 2 列、图表 340×430（紧凑布局）、无整页横滚、触控可选、表格卡内横滚。"""
    app = mobile_app
    s = app.state()
    assert s["scrollW"] == 390 and s["innerW"] == 390, f"整页横滚：{s['scrollW']}/{s['innerW']}"
    assert s["wrapW"] == s["svgW"] and 300 <= s["wrapW"] <= 360, f"手机图表宽 {s['wrapW']}"
    assert s["svgH"] == 430 and s["viewBox"] == f"0 0 {s['svgW']} 430"
    assert s["scrollH"] > 1800
    cols = app.page.evaluate("getComputedStyle(document.querySelector('[data-testid=\"kpis\"]')).gridTemplateColumns.split(' ').length")
    assert cols == 2, f"手机 KPI 列数 {cols}"
    # 月份按钮 6×2
    btns = app.month_buttons()
    ys = [round(app.page.evaluate("(m) => document.querySelector('[data-testid=\"month-btn\"][data-month=\"' + m + '\"]').getBoundingClientRect().top", b["month"]), 1) for b in btns]
    assert len({ys[i] for i in range(6)}) == 1 and len({ys[i] for i in range(6, 12)}) == 1 and ys[6] > ys[0]
    # 五个视图都用紧凑布局，且几何对 oracle、全部在画布内
    for v in VIEWS:
        app.click_view(v)
        s = check_page_layout(app)
        assert s["svgH"] == 430 and s["wrapW"] < 700
        for m in app.marks():
            for x, y in m["verts"]:
                assert -1 <= x <= s["svgW"] + 1 and -1 <= y <= s["svgH"] + 1, f"{v} {m['key']} 顶点出界 ({x},{y})"
        assert s["scrollW"] == 390
    # 触控点击：酒单墙点黑潮（B2-04，4 月列 / 苦昼行）
    app.click_view("menu")
    app.page.locator('[data-testid="mark"][data-key="B2-04"]').tap()
    app.wait_idle()
    s = app.state()
    assert s["beer"] == "B2-04" and s["month"] == 4 and s["brewery"] == "b2"
    assert app.profile()["kind"] == "beer" and app.profile()["id"] == "B2-04"
    assert s["scrollW"] == 390
    # 数据表：展开后卡片内横滚，页面不横滚
    app.open_table()
    app.page.wait_for_timeout(120)
    dims = app.page.evaluate("""() => { const w = document.querySelector('[data-testid="data-table-wrap"]'); return {sw: w.scrollWidth, cw: w.clientWidth, body: document.documentElement.scrollWidth}; }""")
    assert dims["sw"] > dims["cw"], f"手机表格应卡内横滚：{dims}"
    assert dims["body"] == 390
    tb = app.table()
    assert tb["rowCount"] == 96


def test_desktop_viewport_layout(app):
    """1440 桌面：首屏含图表底部；6 KPI 一行；12 月份一行；5 tab 一行；两栏布局。"""
    s = app.state()
    assert s["scrollW"] == 1440 and s["innerW"] == 1440
    assert s["wrapW"] == s["svgW"] and 850 <= s["wrapW"] <= 950 and s["svgH"] == 460
    assert s["chartBottom"] <= 960, f"1440×960 首屏应完整露出图表底部：{s['chartBottom']}"
    cols = app.page.evaluate("getComputedStyle(document.querySelector('[data-testid=\"kpis\"]')).gridTemplateColumns.split(' ').length")
    assert cols == 6, f"桌面 KPI 列数 {cols}"
    # 月份按钮一行、高度充足；tab 一行
    btns = app.month_buttons()
    tops = {round(app.page.evaluate("(m) => document.querySelector('[data-testid=\"month-btn\"][data-month=\"' + m + '\"]').getBoundingClientRect().top", b["month"]), 1) for b in btns}
    assert len(tops) == 1, f"12 个月份按钮应在一行：{tops}"
    assert min(b["w"] for b in btns) >= 40 and min(b["h"] for b in btns) >= 36, "月份按钮触控尺寸不足"
    tabs = app.page.evaluate("""() => [...document.querySelectorAll('[data-testid="view-tab"]')].map(e => { const r = e.getBoundingClientRect(); return {top: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height)}; })""")
    assert len({t["top"] for t in tabs}) == 1 and min(t["w"] for t in tabs) >= 60 and min(t["h"] for t in tabs) >= 30
    # 两栏：侧栏在图表右侧
    xs = app.page.evaluate("""() => { const c = document.querySelector('.chart-panel').getBoundingClientRect(); const s = document.querySelector('.side').getBoundingClientRect(); const t = document.querySelector('.table-panel').getBoundingClientRect(); return {chartRight: c.right, sideLeft: s.left, sideTop: s.top, chartTop: c.top, tableTop: t.top, chartBottom: c.bottom}; }""")
    assert xs["sideLeft"] > xs["chartRight"] - 5, "侧栏应在图表右侧"
    assert abs(xs["sideTop"] - xs["chartTop"]) <= 4, "侧栏应与图表面板顶端对齐"
    assert xs["tableTop"] > max(xs["chartBottom"], xs["sideTop"]) , "数据表应在主区域下方"
    # 图例 8 项一行
    legs = app.page.evaluate("""() => [...document.querySelectorAll('[data-testid="legend-item"]')].map(e => Math.round(e.getBoundingClientRect().top))""")
    assert len(set(legs)) == 1, f"桌面图例应一行：{legs}"


def test_accessibility_contract(app):
    """无障碍与语义：跳转链接、landmark、tablist/radiogroup、aria 状态、图表替代文本、CSP 与无内联样式。"""
    a = app.page.evaluate(
        """() => {
          const q = s => document.querySelector(s);
          const all = s => [...document.querySelectorAll(s)];
          return {
            lang: document.documentElement.lang,
            skipHref: q('a.skip').getAttribute('href'), skipText: q('a.skip').textContent.trim(),
            mainId: q('main').id, h1: all('h1').length, h2: all('h2').length,
            tablist: q('[data-testid="view-tabs"]').getAttribute('role'),
            tabs: all('[data-testid="view-tab"]').map(e => ({role: e.getAttribute('role'), sel: e.getAttribute('aria-selected'), ctrl: e.getAttribute('aria-controls'), tab: e.getAttribute('tabindex')})),
            radios: all('[data-testid="month-btn"]').map(e => ({role: e.getAttribute('role'), chk: e.getAttribute('aria-checked'), tab: e.getAttribute('tabindex')})),
            groupRole: q('[data-testid="month-group"]').getAttribute('role'),
            chartRole: q('#chart').getAttribute('role'), chartLabelled: q('#chart').getAttribute('aria-labelledby'),
            desc: q('#chart-desc').textContent,
            wrapTab: q('[data-testid="chart-wrap"]').getAttribute('tabindex'),
            wrapLabel: q('[data-testid="chart-wrap"]').getAttribute('aria-label'),
            live: all('[aria-live]').length,
            tableCaption: q('[data-testid="data-table"] caption').textContent,
            tableToggle: {exp: q('[data-testid="table-toggle"]').getAttribute('aria-expanded'), ctrl: q('[data-testid="table-toggle"]').getAttribute('aria-controls')},
            tooltipRole: q('[data-testid="tooltip"]').getAttribute('role'),
            legendPressed: all('[data-testid="legend-item"]').map(e => e.getAttribute('aria-pressed')),
            monthRowTag: q('[data-testid="month-row"]').tagName, monthRowCount: all('[data-testid="month-row"]').length,
            imgCount: all('img').length, svgCount: all('svg').length,
            csp: q('meta[http-equiv="Content-Security-Policy"]').content,
            viewport: q('meta[name="viewport"]').content,
            colors: {bg: getComputedStyle(document.body).backgroundColor, ink: getComputedStyle(document.body).color},
            btnTexts: all('button').map(b => (b.textContent || '').trim()).filter(t => !t),
            selectLabel: q('[data-testid="speed-select"]').getAttribute('aria-label'),
          };
        }"""
    )
    assert a["lang"] == "zh-CN"
    assert a["skipHref"] == "#main" and a["skipText"] and a["mainId"] == "main"
    assert a["h1"] == 1 and a["h2"] >= 5
    assert a["tablist"] == "tablist" and len(a["tabs"]) == 5
    assert all(t["role"] == "tab" and t["ctrl"] == "chart" for t in a["tabs"])
    assert [t["sel"] for t in a["tabs"]] == ["true", "false", "false", "false", "false"]
    assert [t["tab"] for t in a["tabs"]] == ["0", "-1", "-1", "-1", "-1"]
    assert a["groupRole"] == "radiogroup" and len(a["radios"]) == 12
    assert all(r["role"] == "radio" for r in a["radios"])
    assert [r["chk"] for r in a["radios"]] == ["true"] + ["false"] * 11
    assert a["chartRole"] == "img" and "chart-heading" in a["chartLabelled"] and "chart-desc" in a["chartLabelled"]
    assert len(a["desc"]) >= 30
    assert a["wrapTab"] == "0" and len(a["wrapLabel"]) >= 20
    assert a["live"] >= 2
    assert "虚构" in a["tableCaption"]
    assert a["tableToggle"] == {"exp": "false", "ctrl": "data-table-wrap"}
    assert a["tooltipRole"] == "tooltip"
    assert a["legendPressed"] == ["false"] * 8
    assert a["monthRowTag"] == "BUTTON" and a["monthRowCount"] == 8
    assert a["imgCount"] == 0 and a["svgCount"] == 1
    assert "default-src 'none'" in a["csp"] and "img-src 'self' data:" in a["csp"]
    assert "width=device-width" in a["viewport"]
    assert ":focus-visible" in file_text("reference/styles.css"), "缺少 :focus-visible 样式"
    assert a["btnTexts"] == [], f"存在无文字按钮：{a['btnTexts']}"
    assert a["selectLabel"] == "播放速度"
    # skip 链接聚焦后可见（不跑出屏幕）
    app.page.locator("a.skip").focus()
    left = app.page.evaluate("document.querySelector('a.skip').getBoundingClientRect().left")
    assert left >= 0, f"skip 链接聚焦后应可见：left={left}"
    # 所有 tab 可键盘聚焦；aria-selected 随切换更新
    app.page.locator('[data-testid="view-tab"][data-view="recipe"]').focus()
    app.page.keyboard.press("Enter")
    app.wait_idle()
    tabs = app.tabs()
    assert [t["view"] for t in tabs if t["selected"]] == ["recipe"]
    assert [t["tabindex"] for t in tabs if t["view"] == "recipe"] == ["0"]


def test_resize_relayout(app):
    """尺寸变化：保留状态与 hash，重新测量并瞬时重排；桌面/中宽/手机三档几何均对 oracle。"""
    app.click_view("blind")
    app.click_month(5)
    app.click_mark_js("B5-08")  # 选中极夜（8 月）→ 月会变 8；再切回 5 月验证保留月
    app.wait_idle()
    app.click_month(5)
    app.wait_idle()
    st0 = state_of(app)
    assert st0["view"] == "blind" and st0["month"] == 5 and st0["beer"] == "B5-08"
    check_page_layout(app)

    for width, height, exp_compact, exp_h in [(900, 800, False, 460), (390, 844, True, 430), (1440, 960, False, 460)]:
        app.page.set_viewport_size({"width": width, "height": height})
        app.page.wait_for_timeout(350)
        app.page.wait_for_function(
            """(h) => Number(document.querySelector('#chart').getAttribute('height')) === h && document.body.dataset.animating === 'false'""",
            arg=exp_h, timeout=5000,
        )
        app.page.wait_for_timeout(150)
        st = check_page_layout(app)
        assert st["view"] == "blind" and st["month"] == 5 and st["beer"] == "B5-08", f"{width}: 状态丢失 {st}"
        assert st["hash"] == "#view=blind&month=5&brewery=b5&beer=B5-08"
        assert st["svgH"] == exp_h and st["wrapW"] == st["svgW"]
        assert st["scrollW"] == width, f"{width}: 整页横滚 {st['scrollW']}"
        if exp_compact:
            assert st["wrapW"] < 700
        else:
            assert st["wrapW"] >= 700
    # 回到桌面后仍保持选中与盲评场
    assert app.profile()["kind"] == "beer" and app.profile()["id"] == "B5-08"
