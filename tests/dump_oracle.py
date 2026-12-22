# -*- coding: utf-8 -*-
"""导出独立 oracle 的读数与 60 条看点，写入 evidence/oracle.txt（复核用）。

用法（包根）： python tests/dump_oracle.py
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import oracle as O  # noqa: E402


def main() -> int:
    out = []
    out.append("浮沫志 · 2026 澄川精酿啤酒节 — 独立 oracle 读数（只读 input/data/，不引用 reference/ 代码）")
    out.append("生成：python tests/dump_oracle.py；复算：python -c \"import sys;sys.path.insert(0,'tests');import oracle\"")
    out.append("")
    out.append("== 年度读数（6 KPI） ==")
    k = O.KPI
    out.append("款数 %d | 酒厂 %d | 年度总票 %s | 加权盲评均分 %s" % (k["beer_count"], k["brewery_count"], O.fmt_int(k["total_votes"]), O.fmt1(k["weighted_score"])))
    out.append("最高分 %s（%s）" % (O.fmt1(k["top_score"]["value"]), k["top_score"]["names"]))
    out.append("年度票王 %s 票（%s）" % (O.fmt_int(k["vote_king"]["value"]), k["vote_king"]["names"]))
    out.append("最苦 %d IBU（%s）" % (k["bitter"]["value"], k["bitter"]["names"]))
    out.append("最烈 %s%%vol（%s）" % (O.fmt1(k["strongest"]["value"]), k["strongest"]["names"]))
    out.append("最黑 SRM %d（%s） | 最浅 SRM %d（%s） | 最高原麦汁 %s°P（%s）" % (
        k["darkest"]["value"], k["darkest"]["names"], O.EXT["lightest_srm"]["value"], O.join_names(O.EXT["lightest_srm"]["rows"]),
        O.fmt1(O.EXT["strongest_og"]["value"]), O.join_names(O.EXT["strongest_og"]["rows"])))
    out.append("最高价 ¥%d（%s） | 最低价 ¥%d（%s） | 最低分 %s（%s）" % (
        O.EXT["price_max"]["value"], O.join_names(O.EXT["price_max"]["rows"]),
        O.EXT["price_min"]["value"], O.join_names(O.EXT["price_min"]["rows"]),
        O.fmt1(O.EXT["low_score"]["value"]), O.join_names(O.EXT["low_score"]["rows"])))
    out.append("")
    out.append("== 月度读数（8 款/月） ==")
    for m in range(1, 13):
        mm = O.MONTHLY[m]
        out.append("m%02d | 票 %5s | 均分 %s | 票王 %s | 评分最高 %s | 最苦 %s | 最黑 SRM %d | 最浅 SRM %d | 浅金 %d/琥珀 %d/红棕 %d/墨黑 %d" % (
            m, O.fmt_int(mm["votes_total"]), O.fmt1(mm["avg_score"]),
            O.ext_text(mm["vote_ext"], O.fmt_int(mm["vote_ext"]["value"]) + " 票"),
            O.ext_text(mm["score_ext"], O.fmt1(mm["score_ext"]["value"]) + " 分"),
            O.ext_text(mm["bitter_ext"], str(mm["bitter_ext"]["value"]) + " IBU"),
            mm["dark_ext"]["value"], mm["light_ext"]["value"],
            mm["zones"]["light"], mm["zones"]["amber"], mm["zones"]["brown"], mm["zones"]["black"]))
    out.append("")
    out.append("== 酒厂档案（8 家） ==")
    for b in O.BREWERIES:
        s = O.BREWERY_SUMMARY[b["id"]]
        out.append("%s %s | 票 %s（第 %d） | 均分 %s | 最高分 %s %s | 票王 %s（%s 票） | 风格 %s | 配方均值 麦 %s%%/花 %s%%/辅 %s%%" % (
            s["id"], s["name"], O.fmt_int(s["votes"]), s["votes_rank"], O.fmt1(s["mean_score"]),
            O.fmt1(s["best_score"]), "、".join(r["name"] for r in s["best_beers"]),
            "、".join(r["name"] for r in s["vote_kings"]), O.fmt_int(s["vote_king_votes"]),
            " · ".join("%s %d" % (x["style"], x["count"]) for x in s["styles"]),
            O.fmt1(s["recipe_mean"]["malt"]), O.fmt1(s["recipe_mean"]["hop"]), O.fmt1(s["recipe_mean"]["adj"])))
    out.append("")
    out.append("== 看点（60 条，5 视图 × 12 月；与页面 insight 逐字一致） ==")
    for v in O.VIEWS:
        out.append("-- %s（%s）" % (O.VIEW_LABELS[v], v))
        for m in range(1, 13):
            out.append("[%02d] %s" % (m, O.insight(m, v)))
    out.append("")
    out.append("== 色阶带排序（SRM 升序 → 同色度票数降序 → 编号） ==")
    out.append(" ".join("%s(SRM%d,%d票)" % (r["beer_id"], r["srm"], r["votes"]) for r in O.ribbon_order()))
    out.append("")
    out.append("== CSV / 数据表 ==")
    csvb = O.csv_text().encode("utf-8")
    out.append("CSV 字节 %d；sha256 %s；列 %d；行 97（表头 + 96）；BOM + CRLF + 全引号" % (len(csvb), hashlib.sha256(csvb).hexdigest(), len(O.CSV_COLUMNS)))
    out.append("数据表 %d 行 × %d 列；表头 %s" % (len(O.table_rows()), len(O.TABLE_HEADERS), " | ".join(O.TABLE_HEADERS)))
    out.append("")
    out.append("== 边界样例（rubric §六） ==")
    out.append("B1-01 晨雾 票王 2,460；B5-08 极夜 最高分 96.8 / 最高价 68；B2-04 黑潮 最烈 11.6 / 最黑 66 / 最高 OG 24.6；")
    out.append("B2-05 铁锚 & B6-03 松脂 并列最苦 96；B4-01 初雪 & B4-05 晨露 并列最浅 SRM 3；B8-06 奶盖 最低分 78.4 / 最低票 320；")
    out.append("B4-05 晨露 最低 ABV 3.2；B8-01 早安 最低 IBU 8；B1-08/B3-05/B6-02 并列 92.4；B1-02/B2-02/B4-08/B6-05 并列 88.6；")
    out.append("三月票王并列 B1-03/B3-03（各 1,620）；一月评分并列 B1-01/B7-01（各 91.8）；十二月最苦并列 B1-12/B2-12（各 38）；")
    out.append("六月最浅 B1-06/B4-06/B5-06 并列 SRM 6；十月最浅 B4-10/B8-10 并列 SRM 4；八月最浅 B1-08/B3-08/B8-08 并列 SRM 5；")
    out.append("配方恒和 100：全部 96 行；三元均值四舍五入和允许 ±0.3。")
    text = "\n".join(out) + "\n"
    (ROOT / "evidence" / "oracle.txt").write_text(text, encoding="utf-8", newline="\n")
    print("已写 evidence/oracle.txt（%d 行，%d 字符）" % (len(out), len(text)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
