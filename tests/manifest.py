# -*- coding: utf-8 -*-
"""证据清单：为除 .git/缓存/tmp 与两份会变化的实跑日志之外的仓库文件生成 SHA-256 清单。

用法（包根）：
    python tests/manifest.py --write   # 写 evidence/MANIFEST.sha256
    python tests/manifest.py --check   # 校验磁盘与清单一致
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "evidence" / "MANIFEST.sha256"
EXCLUDE_DIRS = {".git", "__pycache__", ".pytest_cache", "tmp", ".venv", "node_modules"}
EXCLUDE_REL = {"evidence/tests.txt", "evidence/fresh-clone.txt", "evidence/MANIFEST.sha256"}


def files():
    out = []
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT).as_posix()
        if any(part in EXCLUDE_DIRS for part in Path(rel).parts):
            continue
        if rel in EXCLUDE_REL:
            continue
        out.append((rel, p))
    return out


def digest(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build() -> str:
    lines = ["# 浮沫志 · 2026 澄川精酿啤酒节 — 证据清单（sha256  相对路径）"]
    for rel, p in files():
        lines.append("%s  %s" % (digest(p), rel))
    return "\n".join(lines) + "\n"


def parse(text: str):
    out = {}
    for ln in text.splitlines():
        if not ln.strip() or ln.startswith("#"):
            continue
        parts = ln.split("  ", 1)
        if len(parts) == 2:
            out[parts[1]] = parts[0]
    return out


def main() -> int:
    if "--write" in sys.argv:
        MANIFEST.write_text(build(), encoding="utf-8", newline="\n")
        n = len(parse(build()))
        print("[ok] 已写入 evidence/MANIFEST.sha256（%d 个文件）" % n)
        return 0
    if not MANIFEST.is_file():
        print("[fail] 缺 evidence/MANIFEST.sha256；先运行 python tests/manifest.py --write")
        return 1
    want = parse(MANIFEST.read_text(encoding="utf-8"))
    cur = dict((rel, digest(p)) for rel, p in files())
    missing = sorted(set(want) - set(cur))
    extra = sorted(set(cur) - set(want))
    changed = sorted(rel for rel in set(want) & set(cur) if want[rel] != cur[rel])
    if missing or extra or changed:
        print("[fail] MANIFEST 与磁盘不一致：缺 %d、多 %d、变 %d" % (len(missing), len(extra), len(changed)))
        for rel in (missing + extra + changed)[:12]:
            print("  -", rel)
        return 1
    print("[ok] MANIFEST.sha256 与磁盘一致（%d 个文件）" % len(cur))
    return 0


if __name__ == "__main__":
    sys.exit(main())
