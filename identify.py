# -*- coding: utf-8 -*-
"""题目指纹：从 brief.md 与 input/data/ 计算三列 SHA-256；可传入其他同结构题包核对精确重复。

用法：
    python identify.py                 # 输出本包 brief / data / key 三列 SHA-256（JSON）
    python identify.py ../另一题包     # 若 brief / data / key 有相同项，打印匹配并退出 1
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_FILES = ["input/data/breweries.json", "input/data/meta.json", "input/data/beers.csv"]
THEME = "浮沫志 · 2026 澄川精酿啤酒节（虚构酒厂 × 12 个月酒单；五视图：酒单墙/色阶带/配方三角/六轴场/盲评场）"


def identify(root):
    root = Path(root)
    brief = root / "brief.md"
    files = [root / rel for rel in DATA_FILES]
    if not brief.is_file() or not all(p.is_file() for p in files):
        raise ValueError("需要 brief.md 与 input/data/{breweries.json,meta.json,beers.csv}")
    b = hashlib.sha256(brief.read_bytes()).hexdigest()
    d = hashlib.sha256(b"".join(p.read_bytes() for p in files)).hexdigest()
    k = hashlib.sha256((b + d).encode("ascii")).hexdigest()
    return {"theme": THEME, "brief": b, "data": d, "key": k}


if __name__ == "__main__":
    current = identify(ROOT)
    bad = False
    matches = []
    for other in sys.argv[1:]:
        try:
            found = identify(Path(other))
        except ValueError as e:
            print(other, "无匹配（结构不匹配，跳过）：", e)
            continue
        same = [k for k in ("brief", "data", "key") if current[k] == found[k]]
        if same:
            bad = True
            matches.append({"other": other, "same": same})
            print(other, "命中相同指纹：", ", ".join(same))
        else:
            print(other, "无匹配")
    print(json.dumps(current, indent=2, ensure_ascii=False))
    if bad:
        print("重复命中：", json.dumps(matches, ensure_ascii=False))
        sys.exit(1)
