#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一键复跑：数据 / 设计稿 / 清单 / 指纹 / 去重 + 47 项离线验收。

用法（包根）：
    python run_all.py              # 全跑（约 2–3 分钟；离线）
    python run_all.py --skip-pytest  # 只跑数据/设计/清单/指纹/去重（数秒）
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SI = subprocess.STARTUPINFO()
SI.dwFlags |= subprocess.STARTF_USESHOWWINDOW
FLAGS = 0x00000200 | 0x08000000  # CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW


def run(cmd, timeout=600):
    r = subprocess.run([sys.executable, *cmd], cwd=str(ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", creationflags=FLAGS, startupinfo=SI, timeout=timeout)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main() -> int:
    skip = "--skip-pytest" in sys.argv
    steps = [
        ("数据复现", ["input/generate.py", "--check"]),
        ("设计稿复现", ["input/design/make_design.py", "--check"]),
        ("清单校验", ["tests/manifest.py", "--check"]),
        ("题目指纹", ["identify.py"]),
        ("批内去重", ["tests/cross_check.py"]),
    ]
    if not skip:
        steps.append(("自动验收（47 项离线）", ["-m", "pytest", "-q"]))
    failed = 0
    for name, cmd in steps:
        rc, out = run(cmd)
        tail = "\n".join([ln for ln in out.strip().splitlines() if ln.strip()][-4:])
        print(f"===== {name}（python {' '.join(cmd)}） → exit {rc} =====")
        print(tail)
        print()
        if rc != 0:
            failed += 1
    print("全部通过：数据/设计/清单/指纹/去重" + ("" if skip else " + 47 passed") if failed == 0 else f"{failed} 步失败")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
