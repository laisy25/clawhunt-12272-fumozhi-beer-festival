# -*- coding: utf-8 -*-
"""生成证据包：桌面/手机截图、五视图导出 SVG、CSV 样例。

用法（包根）： python tests/capture_evidence.py
产物写入 evidence/：
  desktop-menu.png / desktop-spectrum.png / desktop-recipe.png / desktop-axes.png / desktop-blind.png / desktop-selected.png（1440×960）
  mobile-menu-full.png / mobile-blind-full.png（390×844，DPR2 整页）
  export-menu-m1.svg / export-spectrum-m3.svg / export-recipe-m7.svg / export-axes-m8.svg / export-blind-m11.svg / export-axes-selected.svg
  export-sample.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
EV = ROOT / "evidence"
APP = (ROOT / "reference" / "index.html").as_uri()


def wait_idle(page):
    page.wait_for_selector('body[data-animating="false"]', state="attached", timeout=8000)
    page.wait_for_timeout(180)


def click_view(page, view):
    page.locator(f'[data-testid="view-tab"][data-view="{view}"]').click()
    wait_idle(page)


def click_month(page, month):
    page.locator(f'[data-testid="month-btn"][data-month="{month}"]').click()
    wait_idle(page)


def export_svg(page, name):
    with page.expect_download() as dl:
        page.locator('[data-testid="export-svg"]').click()
    dl.value.save_as(str(EV / name))
    print("  svg", name, (EV / name).stat().st_size, "bytes")


def main() -> int:
    EV.mkdir(exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        # ---------- 桌面 1440×960 ----------
        ctx = browser.new_context(viewport={"width": 1440, "height": 960}, offline=True, accept_downloads=True)
        page = ctx.new_page()
        errs = []
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(APP)
        page.wait_for_selector('body[data-ready="true"]', state="attached", timeout=10000)
        page.wait_for_timeout(450)
        page.screenshot(path=str(EV / "desktop-menu.png"))
        print("  png desktop-menu.png")
        # 五视图导出（默认月 1 与各视图目标月）
        export_svg(page, "export-menu-m1.svg")
        click_view(page, "spectrum")
        page.screenshot(path=str(EV / "desktop-spectrum.png"))
        click_month(page, 3)
        export_svg(page, "export-spectrum-m3.svg")
        click_view(page, "recipe")
        page.screenshot(path=str(EV / "desktop-recipe.png"))
        click_month(page, 7)
        export_svg(page, "export-recipe-m7.svg")
        click_view(page, "axes")
        page.screenshot(path=str(EV / "desktop-axes.png"))
        click_month(page, 8)
        export_svg(page, "export-axes-m8.svg")
        # 选中态：六轴场选极夜
        page.locator('[data-testid="mark"][data-key="B5-08"]').dispatch_event("click")
        wait_idle(page)
        export_svg(page, "export-axes-selected.svg")
        click_view(page, "blind")
        page.screenshot(path=str(EV / "desktop-blind.png"))
        click_month(page, 11)
        export_svg(page, "export-blind-m11.svg")
        # 选中态截图（酒单墙 · 黑潮）
        click_view(page, "menu")
        page.locator('[data-testid="mark"][data-key="B2-04"]').click()
        wait_idle(page)
        page.screenshot(path=str(EV / "desktop-selected.png"))
        print("  png desktop-selected.png")
        # CSV 样例
        with page.expect_download() as dl:
            page.locator('[data-testid="export-csv"]').click()
        dl.value.save_as(str(EV / "export-sample.csv"))
        print("  csv export-sample.csv", (EV / "export-sample.csv").stat().st_size, "bytes")
        assert not errs, f"桌面截图出现错误：{errs}"
        ctx.close()

        # ---------- 手机 390×844，DPR2 整页 ----------
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, offline=True, is_mobile=True,
                                  has_touch=True, device_scale_factor=2)
        page = ctx.new_page()
        errs = []
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(APP)
        page.wait_for_selector('body[data-ready="true"]', state="attached", timeout=10000)
        page.wait_for_timeout(450)
        page.screenshot(path=str(EV / "mobile-menu-full.png"), full_page=True)
        print("  png mobile-menu-full.png")
        click_view(page, "blind")
        page.screenshot(path=str(EV / "mobile-blind-full.png"), full_page=True)
        print("  png mobile-blind-full.png")
        assert not errs, f"手机截图出现错误：{errs}"
        ctx.close()
        browser.close()
    print("证据截图与导出已写入 evidence/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
