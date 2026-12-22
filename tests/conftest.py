# -*- coding: utf-8 -*-
"""Playwright 夹具与页面读取助手。

约定：
  - 页面用 file:// 打开 reference/index.html，浏览器上下文 offline=True（零网络）。
  - 每个测试结束断言未出现 console.error / pageerror。
  - 动画与播放测试使用 Playwright Clock（install → pause → run_for），不依赖真实等待。
"""
from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
APP_URL = (ROOT / "reference" / "index.html").as_uri()


class App:
    def __init__(self, page, errors, clock=False):
        self.page = page
        self.errors = errors
        self.clock = clock

    # ---------- 导航 ----------
    def goto(self, hash_=""):
        self.page.goto(APP_URL + hash_)
        self.page.wait_for_selector('body[data-ready="true"]', state="attached", timeout=10000)
        return self

    def run(self, ms):
        assert self.clock, "run() 只用于 clock 夹具"
        self.page.clock.run_for(ms)
        return self

    def wait_for_timeout(self, ms):
        self.page.wait_for_timeout(ms)
        return self

    def wait_idle(self, timeout=8000):
        self.page.wait_for_selector('body[data-animating="false"]', state="attached", timeout=timeout)
        return self

    def click_view(self, view, wait=True):
        self.page.locator(f'[data-testid="view-tab"][data-view="{view}"]').click()
        if wait:
            self.wait_idle()
        return self

    def click_month(self, month, wait=True):
        self.page.locator(f'[data-testid="month-btn"][data-month="{month}"]').click()
        if wait:
            self.wait_idle()
        return self

    def click_legend(self, brewery, wait=True):
        self.page.locator(f'[data-testid="legend-item"][data-brewery="{brewery}"]').click()
        if wait:
            self.wait_idle()
        return self

    def click_row(self, beer, wait=True):
        self.page.locator(f'[data-testid="month-row"][data-beer="{beer}"]').click()
        if wait:
            self.wait_idle()
        return self

    def click_mark_js(self, key, wait=True):
        """在 SVG 令牌上派发 click（用于配方三角等允许重叠的视图；真实鼠标点击另有用例覆盖）。"""
        self.page.evaluate(
            """(k) => { const el = document.querySelector('[data-testid="mark"][data-key="' + k + '"]');
                 el.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, view: window })); }""",
            key,
        )
        if wait:
            self.wait_idle()
        return self

    # ---------- 读取 ----------
    def state(self):
        return self.page.evaluate(
            """() => {
              const b = document.body;
              const q = (s) => document.querySelector(s);
              const r = q('[data-testid="chart-wrap"]').getBoundingClientRect();
              return {
                ready: b.dataset.ready, view: b.dataset.view, month: Number(b.dataset.month),
                brewery: b.dataset.brewery, beer: b.dataset.beer,
                animating: b.dataset.animating, playing: b.dataset.playing, animT: b.dataset.animT,
                hash: location.hash, title: q('[data-testid="chart-title"]').textContent,
                subtitle: q('[data-testid="view-subtitle"]').textContent,
                eyebrow: q('[data-testid="view-eyebrow"]').textContent,
                hint: q('[data-testid="view-hint"]').textContent,
                insight: q('[data-testid="insight"]').textContent,
                live: q('[data-testid="live-status"]').textContent,
                chartDesc: q('#chart-desc').textContent,
                scrollW: document.documentElement.scrollWidth,
                scrollH: document.documentElement.scrollHeight,
                innerW: window.innerWidth,
                svgW: Number(q('#chart').getAttribute('width')),
                svgH: Number(q('#chart').getAttribute('height')),
                viewBox: q('#chart').getAttribute('viewBox'),
                wrapW: Math.round(q('[data-testid="chart-wrap"]').clientWidth),
                wrapH: Math.round(q('[data-testid="chart-wrap"]').clientHeight),
                chartBottom: Math.round(r.bottom),
                historyLen: history.length,
              };
            }"""
        )

    def marks(self):
        return self.page.evaluate(
            """() => [...document.querySelectorAll('[data-testid="mark"]')].map(m => {
              const verts = (m.dataset.verts || '').split(';').filter(Boolean).map(p => p.split(',').map(Number));
              return {
                key: m.dataset.key, beer: m.dataset.beer, brewery: m.dataset.brewery, month: Number(m.dataset.month),
                cx: Number(m.dataset.cx), cy: Number(m.dataset.cy), r: Number(m.dataset.r),
                opacity: Number(m.dataset.opacity), selected: m.dataset.selected === 'true',
                kind: m.dataset.kind, poly: m.dataset.poly === '1', verts,
                fill: m.getAttribute('fill'), fillOpacity: Number(m.getAttribute('fill-opacity')),
                stroke: m.getAttribute('stroke'), sw: Number(m.getAttribute('stroke-width')),
                d: m.getAttribute('d'), visible: m.dataset.visible === 'true',
              };
            })"""
        )

    def mark(self, key):
        for m in self.marks():
            if m["key"] == key:
                return m
        raise AssertionError(f"找不到令牌 {key}")

    def band(self):
        return self.page.evaluate(
            """() => { const r = document.querySelector('#month-band'); return {
              x: Number(r.getAttribute('x')), y: Number(r.getAttribute('y')),
              w: Number(r.getAttribute('width')), h: Number(r.getAttribute('height')),
              rx: Number(r.getAttribute('rx')), opacity: Number(r.getAttribute('opacity')) }; }"""
        )

    def static_texts(self, view):
        return self.page.evaluate(
            """(v) => { const g = document.querySelector(`[data-testid="static-${v}"]`); return g ? [...g.querySelectorAll('text')].map(t => t.textContent) : []; }""",
            view,
        )

    def static_counts(self, view):
        return self.page.evaluate(
            """(v) => { const g = document.querySelector(`[data-testid="static-${v}"]`); return g ? {lines: g.querySelectorAll('line').length, rects: g.querySelectorAll('rect').length, texts: g.querySelectorAll('text').length} : null; }""",
            view,
        )

    def static_opacity(self, view):
        return self.page.evaluate(
            """(v) => { const g = document.querySelector(`[data-testid="static-${v}"]`); return g ? Number(g.getAttribute('opacity')) : null; }""",
            view,
        )

    def kpis(self):
        return self.page.evaluate(
            """() => Object.fromEntries([...document.querySelectorAll('[data-testid^="kpi-"]')].map(e => [e.dataset.testid, e.textContent]))"""
        )

    def legend(self):
        return self.page.evaluate(
            """() => [...document.querySelectorAll('[data-testid="legend-item"]')].map(e => ({
              brewery: e.dataset.brewery, name: e.querySelector('.legend-name').textContent,
              pressed: e.getAttribute('aria-pressed') === 'true', active: e.classList.contains('is-active') }))"""
        )

    def month_buttons(self):
        return self.page.evaluate(
            """() => [...document.querySelectorAll('[data-testid="month-btn"]')].map(e => ({
              month: Number(e.dataset.month), checked: e.getAttribute('aria-checked') === 'true',
              tabindex: e.getAttribute('tabindex'), role: e.getAttribute('role'),
              text: e.innerText.replace(/\\s+/g, ' ').trim(),
              w: Math.round(e.getBoundingClientRect().width), h: Math.round(e.getBoundingClientRect().height) }))"""
        )

    def tabs(self):
        return self.page.evaluate(
            """() => [...document.querySelectorAll('[data-testid="view-tab"]')].map(e => ({
              view: e.dataset.view, selected: e.getAttribute('aria-selected') === 'true',
              tabindex: e.getAttribute('tabindex'), role: e.getAttribute('role'), active: e.classList.contains('is-active') }))"""
        )

    def profile(self):
        return self.page.evaluate(
            """() => { const d = document.querySelector('[data-testid="profile"]'); return {
              kind: d.dataset.kind, id: d.dataset.id, text: d.innerText,
              chip: document.querySelector('[data-testid="profile-chip"]').textContent,
              heading: document.querySelector('#profile-heading').textContent }; }"""
        )

    def month_list(self):
        return self.page.evaluate(
            """() => ({ title: document.querySelector('[data-testid="monthlist-title"]').textContent,
              chip: document.querySelector('[data-testid="monthlist-chip"]').textContent,
              rows: [...document.querySelectorAll('[data-testid="month-row"]')].map(e => ({
                beer: e.dataset.beer, brewery: e.dataset.brewery, text: e.innerText.replace(/\\s+/g, ' ').trim(),
                pressed: e.getAttribute('aria-pressed') === 'true', active: e.classList.contains('is-active') })) })"""
        )

    def tooltip(self):
        return self.page.evaluate(
            """() => { const t = document.querySelector('[data-testid="tooltip"]'); return {
              hidden: t.hidden, text: t.innerText.replace(/\\s+/g, ' ').trim(), left: t.style.left, top: t.style.top }; }"""
        )

    def table(self):
        return self.page.evaluate(
            """() => { const t = document.querySelector('[data-testid="data-table"]'); return {
              headers: [...t.querySelectorAll('thead th')].map(th => th.textContent.trim()),
              rows: [...t.querySelectorAll('tbody tr')].map(tr => [...tr.querySelectorAll('td')].map(td => td.textContent.trim())),
              rowCount: t.querySelectorAll('tbody tr').length,
              hidden: document.querySelector('[data-testid="data-table-wrap"]').hidden,
              expanded: document.querySelector('[data-testid="table-toggle"]').getAttribute('aria-expanded'),
              caption: t.querySelector('caption').textContent,
            }; }"""
        )

    def play_button(self):
        return self.page.evaluate(
            """() => { const b = document.querySelector('[data-testid="play-toggle"]'); return { text: b.textContent.trim(), pressed: b.getAttribute('aria-pressed') === 'true' }; }"""
        )

    def open_table(self):
        self.page.locator('[data-testid="table-toggle"]').click()
        return self


def _make_context(browser, **kwargs):
    opts = {"viewport": {"width": 1440, "height": 960}, "offline": True, "accept_downloads": True}
    opts.update(kwargs)
    return browser.new_context(**opts)


def _attach(page):
    errors = []
    page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    return errors


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        yield b
        b.close()


@pytest.fixture
def app(browser):
    ctx = _make_context(browser)
    page = ctx.new_page()
    errors = _attach(page)
    a = App(page, errors).goto()
    yield a
    assert not a.errors, f"页面出现错误：{a.errors}"
    ctx.close()


@pytest.fixture
def clock_app(browser):
    """虚拟时钟：用于动画中帧、打断、播放与精确时长断言。"""
    ctx = _make_context(browser)
    page = ctx.new_page()
    errors = _attach(page)
    page.clock.install()
    a = App(page, errors, clock=True).goto()
    page.wait_for_timeout(120)
    page.clock.pause_at(page.evaluate("new Date().toISOString()"))
    yield a
    assert not a.errors, f"页面出现错误：{a.errors}"
    ctx.close()


@pytest.fixture
def mobile_app(browser):
    ctx = _make_context(browser, viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
    page = ctx.new_page()
    errors = _attach(page)
    a = App(page, errors).goto()
    yield a
    assert not a.errors, f"页面出现错误：{a.errors}"
    ctx.close()


@pytest.fixture
def reduced_app(browser):
    ctx = _make_context(browser, reduced_motion="reduce")
    page = ctx.new_page()
    errors = _attach(page)
    page.clock.install()
    a = App(page, errors, clock=True).goto()
    page.wait_for_timeout(120)
    page.clock.pause_at(page.evaluate("new Date().toISOString()"))
    yield a
    assert not a.errors, f"页面出现错误：{a.errors}"
    ctx.close()
