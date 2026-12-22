# -*- coding: utf-8 -*-
"""去重复核：与同批已交付的「图表切换过渡 / SVG 动画」题包逐文件比对 + 视图标签 + 主题专属词。

用法：
    python tests/cross_check.py                 # 打印去重报告（仓库外无同批目录时回退读 evidence/cross-check.txt）
    python tests/cross_check.py --out evidence/cross-check.txt   # 同时写入证据文件

比对算法：
  1) 逐文件 SHA-256：本包内容文件（brief/rubric/README/SOURCES/LICENSE/input/reference/tests/identify.py，
     排除 .git、evidence、__pycache__、.pytest_cache、tmp 与三份通用配置 .gitignore/.gitattributes/pytest.ini）
     与每个同批题包的对应文件求 SHA-256，同哈希才计「逐字节相同」。
  2) 视图标签集合交集：本包 5 个视图标签 vs 同批各包 5 个视图标签（见下表，取自各包 README/engine）。
  3) 主题专属词：本包 18 个主题词是否出现在同批各包的 brief.md / README.md / reference/engine.js。
范围边界：只比对同批已交付的 5 包（他人未交付/在制题包不在本机可核验范围）。
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SIBLINGS = [
    ("clawhunt-12274", "岚城轨交", ["线网图", "断面负荷", "通勤冲积", "潮汐差", "满载榜"]),
    ("clawhunt-12275", "青岚柴窑", ["窑膛", "窑火", "窑期", "窑温", "成色"]),
    ("clawhunt-12277", "鹭湾潮汐", ["年轮", "潮线", "潮历", "潮位", "温潮"]),
    ("clawhunt-12278", "春节档票房", ["日榜", "走势", "份额", "价座", "名次"]),
    ("clawhunt-11679", "年度日落数据动画", ["日落数据动画"]),
]
OURS = ["酒单墙", "色阶带", "配方三角", "六轴场", "盲评场"]
OUR_THEME_WORDS = ["浮沫志", "澄川", "精酿", "啤酒", "酒厂", "酒单", "酒花", "麦芽", "品鉴票", "苦度",
                   "原麦汁", "杯垫", "酒标", "SRM", "色阶带", "配方三角", "六轴场", "盲评场"]
EXCLUDE_DIRS = {".git", "evidence", "__pycache__", ".pytest_cache", "tmp", ".venv", "node_modules"}
EXCLUDE_NAMES = {".gitignore", ".gitattributes", "pytest.ini", "MANIFEST.sha256"}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def content_files(root: Path) -> dict[str, str]:
    out = {}
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root)
        if any(part in EXCLUDE_DIRS for part in rel.parts):
            continue
        if p.name in EXCLUDE_NAMES:
            continue
        out[rel.as_posix()] = sha(p)
    return out


def run() -> str:
    ours = content_files(ROOT)
    lines = []
    lines.append("去重复核 · 浮沫志 · 2026 澄川精酿啤酒节（ClawHunt #12272）")
    lines.append("")
    lines.append("一、比对范围")
    present = [(name, theme, labels) for name, theme, labels in SIBLINGS if (ROOT.parent / name).is_dir()]
    lines.append("  同批已交付 %d 包：%s" % (len(present), " / ".join(n for n, _, _ in present)))
    lines.append("  边界：不含他人在制单、在投未交付包与更早其他系列；只对本机可核验的同批已交付包逐文件比对。")
    lines.append("")
    lines.append("二、逐文件 SHA-256")
    lines.append("  本包内容文件 %d 个（排除 .git/evidence/缓存/tmp 与通用配置文件）。" % len(ours))
    total_other = 0
    identical = []
    for name, theme, labels in present:
        other = ROOT.parent / name
        theirs = content_files(other)
        total_other += len(theirs)
        common = sorted(set(ours) & set(theirs))
        same = [rel for rel in common if ours[rel] == theirs[rel]]
        for rel in same:
            identical.append((name, rel))
        lines.append("  - %s（%s）：他包 %d 个文件、同名文件 %d 个，逐字节相同 %d 个" % (name, theme, len(theirs), len(common), len(same)))
    lines.append("  逐文件 SHA-256：%d 个相同（本包 %d 个内容文件 × 他包共 %d 个文件；同哈希才计相同）" % (len(identical), len(ours), total_other))
    if identical:
        for name, rel in identical:
            lines.append("    ! 相同：%s/%s" % (name, rel))
    lines.append("")
    lines.append("三、视图标签交集")
    other_labels = []
    for name, theme, labels in present:
        other_labels.extend(labels)
    inter = sorted(set(OURS) & set(other_labels))
    lines.append("  本包：%s" % "、".join(OURS))
    lines.append("  他包：%s" % "、".join(other_labels))
    lines.append("  视图标签交集：%s" % ("空" if not inter else "、".join(inter)))
    lines.append("")
    lines.append("四、主题专属词")
    hits = []
    for name, theme, labels in present:
        other = ROOT.parent / name
        blob = ""
        for rel in ["brief.md", "README.md", "reference/engine.js"]:
            p = other / rel
            if p.is_file():
                blob += "\n" + p.read_text(encoding="utf-8", errors="ignore")
        for w in OUR_THEME_WORDS:
            if w in blob:
                hits.append((name, w))
    lines.append("  本包 %d 个主题词：%s" % (len(OUR_THEME_WORDS), "、".join(OUR_THEME_WORDS)))
    lines.append("  他包命中：%d 个出现" % len(hits) + (("（" + "、".join("%s:%s" % h for h in hits) + "）") if hits else ""))
    lines.append("")
    ok = not identical and not inter and not hits
    lines.append("结论：%s" % ("不重复" if ok else "存在重复"))
    return "\n".join(lines) + "\n"


def main() -> int:
    out = run()
    if "--out" in sys.argv:
        idx = sys.argv.index("--out")
        target = Path(sys.argv[idx + 1]) if idx + 1 < len(sys.argv) else ROOT / "evidence" / "cross-check.txt"
        target.write_text(out, encoding="utf-8", newline="\n")
    print(out, end="")
    return 0 if "结论：不重复" in out else 1


if __name__ == "__main__":
    sys.exit(main())
