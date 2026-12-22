/* 浮沫志 · 2026 澄川精酿啤酒节 — 页面交互、连续变形、导出（无外部依赖）
 *
 * 约定：
 *   - 96 枚令牌 = 96 个 <path data-testid="mark">；六轴场视图里同一批 <path> 展开为六顶点折线，其余视图为六边形。
 *   - 同一时间只跑一条 rAF 补间；打断时从当前插值帧继续；收束后无残留 rAF。
 *   - 所有视觉属性用 SVG 呈现属性与 CSS 类；不写内联 style 属性，满足严格 CSP。
 */
(function () {
  'use strict';

  var E = window.StoryEngine;
  var DATA = window.STORY_DATA;
  var C = E.COLORS;
  var FONT_BODY = "'Noto Sans SC','Microsoft YaHei','PingFang SC','Hiragino Sans GB','Segoe UI',sans-serif";
  var FONT_DISPLAY = FONT_BODY;

  var model = null;
  var state = { view: 'menu', month: 1, brewery: '', beer: '' };
  var geo = { W: 0, H: 0, compact: false };
  var reduced = false;
  var playing = false;
  var speed = 1;
  var timer = null;
  var anim = null;
  var animating = false;
  var built = false;
  var targetLay = null;
  var cur = null;
  var viewOp = { menu: 1, spectrum: 0, recipe: 0, axes: 0, blind: 0 };
  var markEls = {};
  var hitEls = {};
  var dom = {};
  var tabEls = {};
  var monthEls = {};
  var legendEls = {};

  var MONTH_EN = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'];

  function $(sel, root) { return (root || document).querySelector(sel); }
  function $$(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function f(n) { return (Math.round(n * 100) / 100).toString(); }
  function esc(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }
  function clamp(x, lo, hi) { return Math.max(lo, Math.min(hi, x)); }
  function easeOutCubic(t) { return 1 - Math.pow(1 - t, 3); }
  function lerp(a, b, t) { return a + (b - a) * t; }
  function copyFrame(fr) {
    var out = { marks: {}, band: {}, viewOp: {} };
    Object.keys(fr.marks).forEach(function (k) {
      var m = fr.marks[k];
      out.marks[k] = {
        cx: m.cx, cy: m.cy, r: m.r, opacity: m.opacity, fillOpacity: m.fillOpacity, strokeWidth: m.strokeWidth,
        verts: m.verts.map(function (v) { return [v[0], v[1]]; })
      };
    });
    out.band = { x: fr.band.x, y: fr.band.y, w: fr.band.w, h: fr.band.h, rx: fr.band.rx, opacity: fr.band.opacity };
    Object.keys(fr.viewOp).forEach(function (v) { out.viewOp[v] = fr.viewOp[v]; });
    return out;
  }
  function snapshot(lay, op) {
    var out = { marks: {}, band: {}, viewOp: {} };
    Object.keys(lay.marks).forEach(function (k) {
      var m = lay.marks[k];
      out.marks[k] = {
        cx: m.cx, cy: m.cy, r: m.r, opacity: m.opacity,
        fillOpacity: m.fillOpacity, strokeWidth: m.strokeWidth,
        verts: m.verts.map(function (v) { return [v[0], v[1]]; })
      };
    });
    out.band = { x: lay.band.x, y: lay.band.y, w: lay.band.w, h: lay.band.h, rx: lay.band.rx, opacity: lay.band.opacity };
    E.VIEWS.forEach(function (v) { out.viewOp[v] = v === state.view ? 1 : 0; });
    if (op) Object.keys(op).forEach(function (v) { out.viewOp[v] = op[v]; });
    return out;
  }
  function lerpFrame(a, b, t) {
    var out = { marks: {}, band: {}, viewOp: {} };
    Object.keys(b.marks).forEach(function (k) {
      var x = a.marks[k] || b.marks[k];
      var y = b.marks[k];
      out.marks[k] = {
        cx: lerp(x.cx, y.cx, t), cy: lerp(x.cy, y.cy, t), r: lerp(x.r, y.r, t),
        opacity: lerp(x.opacity, y.opacity, t), fillOpacity: lerp(x.fillOpacity, y.fillOpacity, t),
        strokeWidth: lerp(x.strokeWidth, y.strokeWidth, t),
        verts: y.verts.map(function (v, i) {
          var p = x.verts[i] || v;
          return [lerp(p[0], v[0], t), lerp(p[1], v[1], t)];
        })
      };
    });
    out.band = {
      x: lerp(a.band.x, b.band.x, t), y: lerp(a.band.y, b.band.y, t),
      w: lerp(a.band.w, b.band.w, t), h: lerp(a.band.h, b.band.h, t),
      rx: lerp(a.band.rx, b.band.rx, t), opacity: lerp(a.band.opacity, b.band.opacity, t)
    };
    E.VIEWS.forEach(function (v) { out.viewOp[v] = lerp(a.viewOp[v] || 0, b.viewOp[v] || 0, t); });
    return out;
  }

  /* ------------------------------ 初始化 ------------------------------ */

  function init() {
    model = E.buildModel(DATA);
    state = E.parseHash(location.hash, model);
    reduced = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
    cacheDom();
    fillKpis();
    buildMonthButtons();
    buildLegend();
    buildTable();
    bindEvents();
    geo = measure();
    relayout();
    syncChrome();
    updatePlayButton();
    document.body.dataset.ready = 'true';
  }

  function cacheDom() {
    dom.wrap = $('[data-testid="chart-wrap"]');
    dom.svg = $('#chart');
    dom.staticHost = $('#static-layers');
    dom.bandLayer = $('#band-layer');
    dom.markLayer = $('#mark-layer');
    dom.hitLayer = $('#hit-layer');
    dom.tooltip = $('[data-testid="tooltip"]');
    dom.title = $('[data-testid="chart-title"]');
    dom.eyebrow = $('[data-testid="view-eyebrow"]');
    dom.subtitle = $('[data-testid="view-subtitle"]');
    dom.hint = $('[data-testid="view-hint"]');
    dom.insight = $('[data-testid="insight"]');
    dom.live = $('[data-testid="live-status"]');
    dom.legend = $('[data-testid="legend"]');
    dom.monthGroup = $('[data-testid="month-group"]');
    dom.monthList = $('[data-testid="month-list"]');
    dom.monthListTitle = $('[data-testid="monthlist-title"]');
    dom.monthListChip = $('[data-testid="monthlist-chip"]');
    dom.profile = $('[data-testid="profile"]');
    dom.profileChip = $('[data-testid="profile-chip"]');
    dom.profileHeading = $('#profile-heading');
    dom.play = $('[data-testid="play-toggle"]');
    dom.speed = $('[data-testid="speed-select"]');
    dom.linkStatus = $('[data-testid="link-status"]');
    dom.toast = $('[data-testid="toast"]');
    dom.tableToggle = $('[data-testid="table-toggle"]');
    dom.tableWrap = $('[data-testid="data-table-wrap"]');
    dom.tableBody = $('[data-testid="table-body"]');
    dom.staticLayers = {};
    $$('[data-testid="view-tab"]').forEach(function (el) { tabEls[el.dataset.view] = el; });
    $$('[data-testid="month-btn"]').forEach(function (el) { monthEls[Number(el.dataset.month)] = el; });
  }

  /* ------------------------------ 静态层与图元 ------------------------------ */

  function primMarkup(list) {
    var out = [];
    list.lines.forEach(function (l) {
      out.push('<line x1="' + f(l.x1) + '" y1="' + f(l.y1) + '" x2="' + f(l.x2) + '" y2="' + f(l.y2) +
        '" stroke="' + l.stroke + '" stroke-width="' + l.sw + '"' +
        (l.dash ? ' stroke-dasharray="' + l.dash + '"' : '') +
        ' opacity="' + f(l.op) + '"/>');
    });
    list.rects.forEach(function (r) {
      out.push('<rect x="' + f(r.x) + '" y="' + f(r.y) + '" width="' + f(r.w) + '" height="' + f(r.h) +
        '" rx="' + f(r.rx) + '" fill="' + r.fill + '" opacity="' + f(r.op) + '"' +
        (r.stroke ? ' stroke="' + r.stroke + '" stroke-width="' + r.sw + '"' : '') + '/>');
    });
    list.texts.forEach(function (t) {
      out.push('<text x="' + f(t.x) + '" y="' + f(t.y) + '" font-size="' + t.size + '" fill="' + t.fill +
        '" text-anchor="' + t.anchor + '" font-weight="' + t.weight + '" opacity="' + f(t.op) + '">' + esc(t.text) + '</text>');
    });
    return out.join('');
  }

  function buildStatics() {
    var all = E.statics(model, geo.W, geo.H, geo.compact);
    var html = E.VIEWS.map(function (v) {
      return '<g data-testid="static-' + v + '" class="static-layer" opacity="' + (viewOp[v] || 0) + '">' + primMarkup(all[v]) + '</g>';
    }).join('');
    dom.staticHost.innerHTML = html;
    E.VIEWS.forEach(function (v) { dom.staticLayers[v] = $('[data-testid="static-' + v + '"]'); });
  }

  /* ------------------------------ 令牌与命中层 ------------------------------ */

  function buildMarks() {
    dom.markLayer.innerHTML = '';
    dom.hitLayer.innerHTML = '';
    markEls = {};
    hitEls = {};
    model.rows.forEach(function (row) {
      var el = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      el.setAttribute('data-testid', 'mark');
      el.setAttribute('data-key', row.beer_id);
      el.setAttribute('data-beer', row.beer_id);
      el.setAttribute('data-brewery', row.brewery_id);
      el.setAttribute('data-month', String(row.month));
      el.setAttribute('data-visible', 'true');
      el.setAttribute('stroke-linejoin', 'round');
      el.setAttribute('fill-rule', 'nonzero');
      el.addEventListener('pointerenter', onMarkEnter);
      el.addEventListener('pointermove', onMarkMove);
      el.addEventListener('pointerleave', onMarkLeave);
      el.addEventListener('click', onMarkClick);
      dom.markLayer.appendChild(el);
      markEls[row.beer_id] = el;

      var hit = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      hit.setAttribute('data-testid', 'mark-hit');
      hit.setAttribute('data-key', row.beer_id);
      hit.setAttribute('fill', 'none');
      hit.setAttribute('stroke', 'transparent');
      hit.setAttribute('stroke-width', '14');
      hit.setAttribute('stroke-linecap', 'round');
      hit.setAttribute('stroke-linejoin', 'round');
      hit.setAttribute('pointer-events', 'stroke');
      hit.style.display = 'none';
      hit.addEventListener('pointerenter', onMarkEnter);
      hit.addEventListener('pointermove', onMarkMove);
      hit.addEventListener('pointerleave', onMarkLeave);
      hit.addEventListener('click', onMarkClick);
      dom.hitLayer.appendChild(hit);
      hitEls[row.beer_id] = hit;
    });
  }

  function vertsAttr(verts) {
    return verts.map(function (v) { return f(v[0]) + ',' + f(v[1]); }).join(';');
  }

  /* ------------------------------ 帧应用 ------------------------------ */

  function applyFrame(fr) {
    var target = targetLay;
    if (!target || !fr) return;
    model.rows.forEach(function (row) {
      var key = row.beer_id;
      var mk = target.marks[key];
      var frM = fr.marks[key];
      var el = markEls[key];
      if (!el || !mk || !frM) return;
      el.setAttribute('d', E.polyD(frM.verts, mk.kind === 'hex'));
      el.setAttribute('fill', mk.fill);
      el.setAttribute('fill-opacity', f(frM.fillOpacity));
      el.setAttribute('stroke', mk.stroke);
      el.setAttribute('stroke-width', f(frM.strokeWidth));
      el.setAttribute('opacity', f(frM.opacity));
      el.dataset.key = key;
      el.dataset.beer = key;
      el.dataset.brewery = row.brewery_id;
      el.dataset.month = String(row.month);
      el.dataset.kind = mk.kind;
      el.dataset.cx = f(frM.cx);
      el.dataset.cy = f(frM.cy);
      el.dataset.r = f(frM.r);
      el.dataset.opacity = f(frM.opacity);
      el.dataset.selected = mk.selected ? 'true' : 'false';
      el.dataset.poly = mk.kind === 'poly' ? '1' : '0';
      el.dataset.verts = vertsAttr(frM.verts);
      var hit = hitEls[key];
      if (hit) {
        if (mk.kind === 'poly') {
          hit.setAttribute('d', E.polyD(mk.verts, false));
          hit.style.display = '';
          hit.dataset.key = key;
        } else {
          hit.setAttribute('d', '');
          hit.style.display = 'none';
        }
      }
    });
    E.VIEWS.forEach(function (v) {
      var g = dom.staticLayers[v];
      if (g) g.setAttribute('opacity', f(fr.viewOp[v] || 0));
    });
    var band = $('#month-band');
    if (band) {
      band.setAttribute('x', f(fr.band.x));
      band.setAttribute('y', f(fr.band.y));
      band.setAttribute('width', f(Math.max(0, fr.band.w)));
      band.setAttribute('height', f(Math.max(0, fr.band.h)));
      band.setAttribute('rx', f(fr.band.rx));
      band.setAttribute('opacity', f(fr.band.opacity));
    }
  }

  function buildBand() {
    dom.bandLayer.innerHTML = '';
    var rect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
    rect.setAttribute('id', 'month-band');
    rect.setAttribute('data-testid', 'month-band');
    rect.setAttribute('fill', C.amberSoft);
    rect.setAttribute('stroke', C.amber);
    rect.setAttribute('stroke-opacity', '0.55');
    rect.setAttribute('stroke-width', '1');
    rect.setAttribute('opacity', '0');
    rect.setAttribute('x', '0');
    rect.setAttribute('y', '0');
    rect.setAttribute('width', '0');
    rect.setAttribute('height', '0');
    dom.bandLayer.appendChild(rect);
  }

  /* ------------------------------ 测量与重排 ------------------------------ */

  function measure() {
    var w = Math.round(dom.wrap.clientWidth || 900);
    if (w < 280) w = 280;
    var compact = w < E.COMPACT_BREAKPOINT;
    return { W: w, H: compact ? 430 : 460, compact: compact };
  }

  function relayout() {
    var g = measure();
    var changed = !built || g.W !== geo.W || g.H !== geo.H || g.compact !== geo.compact;
    geo = g;
    dom.svg.setAttribute('width', geo.W);
    dom.svg.setAttribute('height', geo.H);
    dom.svg.setAttribute('viewBox', '0 0 ' + geo.W + ' ' + geo.H);
    if (changed) {
      buildBand();
      buildStatics();
      buildMarks();
      built = true;
    }
    if (anim && anim.raf) cancelAnimationFrame(anim.raf);
    anim = null;
    animating = false;
    document.body.dataset.animating = 'false';
    targetLay = E.layout(model, state, geo.W, geo.H, { compact: geo.compact });
    E.VIEWS.forEach(function (v) { viewOp[v] = v === state.view ? 1 : 0; });
    cur = snapshot(targetLay, viewOp);
    applyFrame(cur);
    document.body.dataset.animT = '1';
    applyFocusOrder();
    updateLive();
  }

  function applyFocusOrder() {
    if (!targetLay) return;
    model.rows.forEach(function (row) {
      var mk = targetLay.marks[row.beer_id];
      if (mk && mk.selected && markEls[row.beer_id]) dom.markLayer.appendChild(markEls[row.beer_id]);
    });
  }

  /* ------------------------------ 动画 ------------------------------ */

  function startAnim(from, to, duration, target) {
    targetLay = target;
    if (anim && anim.raf) cancelAnimationFrame(anim.raf);
    anim = null;
    if (duration <= 0) {
      cur = copyFrame(to);
      viewOp = Object.assign({}, to.viewOp);
      animating = false;
      document.body.dataset.animating = 'false';
      document.body.dataset.animT = '1';
      applyFrame(cur);
      return;
    }
    animating = true;
    document.body.dataset.animating = 'true';
    document.body.dataset.animT = '0';
    var t0 = (window.performance && performance.now) ? performance.now() : Date.now();
    function frame(now) {
      var t = Math.min(1, Math.max(0, (now - t0) / duration));
      var e = easeOutCubic(t);
      cur = lerpFrame(from, to, e);
      viewOp = Object.assign({}, cur.viewOp);
      document.body.dataset.animT = e.toFixed(3);
      applyFrame(cur);
      if (t < 1) {
        anim.raf = requestAnimationFrame(frame);
      } else {
        cur = copyFrame(to);
        viewOp = Object.assign({}, to.viewOp);
        anim = null;
        animating = false;
        document.body.dataset.animating = 'false';
        document.body.dataset.animT = '1';
        applyFrame(cur);
        updateLive();
      }
    }
    anim = { raf: requestAnimationFrame(frame) };
  }

  /* ------------------------------ 状态切换 ------------------------------ */

  function setState(patch, opts) {
    opts = opts || {};
    var prev = state;
    var next = Object.assign({}, state, patch);
    if (next.view === prev.view && next.month === prev.month && next.brewery === prev.brewery && next.beer === prev.beer) return;
    state = next;
    var viewChanged = next.view !== prev.view;
    var monthChanged = next.month !== prev.month;
    var selChanged = next.beer !== prev.beer || next.brewery !== prev.brewery;
    syncChrome();
    if (playing && !opts.fromPlay && (monthChanged || viewChanged || selChanged)) rescheduleTick();
    var target = E.layout(model, state, geo.W, geo.H, { compact: geo.compact });
    targetLay = target;
    applyFocusOrder();
    var dur;
    if (reduced) dur = 0;
    else if (opts.duration != null) dur = opts.duration;
    else if (viewChanged) dur = E.DURATION.view;
    else if (monthChanged) dur = E.DURATION.month;
    else dur = E.DURATION.select;
    var from = copyFrame(cur);
    var to = snapshot(target);
    startAnim(from, to, dur, target);
  }

  function setView(view) {
    if (E.VIEWS.indexOf(view) < 0 || state.view === view) return;
    hideTooltip();
    setState({ view: view });
  }
  function setMonth(month, opts) {
    var m = ((month - 1) % 12 + 12) % 12 + 1;
    if (m === state.month) return;
    hideTooltip();
    setState({ month: m }, opts);
  }
  function toggleBrewery(bid) {
    hideTooltip();
    if (state.brewery === bid) setState({ brewery: '', beer: '' });
    else setState({ brewery: bid, beer: '' });
  }
  function toggleBeer(key) {
    var row = model.rowByKey[key];
    if (!row) return;
    hideTooltip();
    if (state.beer === key) {
      setState({ beer: '', brewery: '' });
    } else {
      setState({ beer: key, brewery: row.brewery_id, month: row.month });
    }
  }
  function clearSelection() {
    if (!state.beer && !state.brewery) return;
    setState({ beer: '', brewery: '' });
  }

  /* ------------------------------ 界面同步 ------------------------------ */

  function fillKpis() {
    var k = E.kpis(model);
    $('[data-testid="kpi-total"]').textContent = E.fmtInt(k.totalVotes);
    $('[data-testid="kpi-total-sub"]').textContent = k.breweryCount + ' 家酒厂 · ' + k.beerCount + ' 款月度限定';
    $('[data-testid="kpi-weighted"]').textContent = E.fmt1(k.weightedScore);
    $('[data-testid="kpi-top"]').textContent = E.fmt1(k.topScore.value);
    $('[data-testid="kpi-top-sub"]').textContent = k.topScore.names;
    $('[data-testid="kpi-voteking"]').textContent = E.fmtInt(k.voteKing.value);
    $('[data-testid="kpi-voteking-sub"]').textContent = k.voteKing.names;
    $('[data-testid="kpi-bitter"]').textContent = String(k.bitter.value);
    $('[data-testid="kpi-bitter-sub"]').textContent = k.bitter.names + (k.bitter.names.indexOf('、') >= 0 ? ' 并列' : '');
    $('[data-testid="kpi-strong"]').textContent = E.fmt1(k.strongest.value);
    $('[data-testid="kpi-strong-sub"]').textContent = k.strongest.names;
  }

  function buildMonthButtons() {
    var html = E.MONTH_LABELS.map(function (label, i) {
      return '<button type="button" role="radio" aria-checked="' + (i === 0 ? 'true' : 'false') + '" data-testid="month-btn" data-month="' + (i + 1) +
        '" tabindex="' + (i === 0 ? '0' : '-1') + '"><b>' + label + '</b><span>' + MONTH_EN[i] + '</span></button>';
    }).join('');
    dom.monthGroup.innerHTML = html;
    $$('[data-testid="month-btn"]', dom.monthGroup).forEach(function (el) {
      monthEls[Number(el.dataset.month)] = el;
      el.addEventListener('click', function () { setMonth(Number(el.dataset.month)); });
    });
    dom.monthGroup.addEventListener('keydown', onMonthKey);
  }

  function buildLegend() {
    dom.legend.innerHTML = model.breweries.map(function (b) {
      return '<button type="button" class="legend-item" data-testid="legend-item" data-brewery="' + b.id +
        '" aria-pressed="false"><span class="swatch sw-' + b.id + '"></span><span class="legend-name">' + esc(b.name) + '</span></button>';
    }).join('');
    $$('[data-testid="legend-item"]', dom.legend).forEach(function (el) {
      legendEls[el.dataset.brewery] = el;
      el.addEventListener('click', function () { toggleBrewery(el.dataset.brewery); });
    });
  }

  function buildTable() {
    var rows = E.tableRows(model);
    dom.tableBody.innerHTML = rows.map(function (cells) {
      return '<tr>' + cells.map(function (c) { return '<td>' + esc(c) + '</td>'; }).join('') + '</tr>';
    }).join('');
  }

  function renderMonthList() {
    var m = model.monthly[state.month];
    dom.monthListTitle.textContent = '本月酒单 · ' + m.label;
    dom.monthListChip.textContent = '合计 ' + E.fmtInt(m.votesTotal) + ' 票';
    var items = E.monthlyList(model, state.month);
    dom.monthList.innerHTML = items.map(function (it) {
      var r = it.row;
      var active = state.beer === r.beer_id;
      return '<button type="button" class="month-row' + (active ? ' is-active' : '') + '" data-testid="month-row" data-beer="' + r.beer_id +
        '" data-brewery="' + r.brewery_id + '" aria-pressed="' + (active ? 'true' : 'false') + '">' +
        '<span class="mr-rank">' + it.rank + '</span>' +
        '<span class="mr-main"><b>' + esc(r.name) + '</b><em>' + esc(r.brewery) + ' · ' + esc(r.style) + '</em></span>' +
        '<span class="mr-nums"><b>' + E.fmtInt(r.votes) + '</b><i>' + E.fmt1(r.score) + '</i></span>' +
        '</button>';
    }).join('');
    $$('[data-testid="month-row"]', dom.monthList).forEach(function (el) {
      el.addEventListener('click', function () { toggleBeer(el.dataset.beer); });
    });
  }

  function pfItem(label, value) {
    return '<div><dt>' + esc(label) + '</dt><dd>' + esc(value) + '</dd></div>';
  }

  function renderProfile() {
    var html, kind, id, chip;
    if (state.beer) {
      var s = E.beerSummary(model, state.beer);
      var b = model.breweryById[s.breweryId];
      kind = 'beer';
      id = s.id;
      chip = '已选酒款';
      html = '<p class="pf-title"><span class="pf-dot sw-' + s.breweryId + '"></span>' + esc(s.brewery + '·' + s.name) + '</p>' +
        '<p class="pf-sub">' + esc(s.style) + ' · ' + esc(s.monthLabel) + ' · ' + esc(b.en) + '</p>' +
        '<dl class="pf-grid">' +
        pfItem('酒精度', E.fmt1(s.abv) + '%vol') + pfItem('苦度', s.ibu + ' IBU') +
        pfItem('色度', 'SRM ' + s.srm) + pfItem('原麦汁', E.fmt1(s.og) + '°P') +
        pfItem('盲评分', E.fmt1(s.score)) + pfItem('价格', '¥' + s.price + ' / 330ml') +
        pfItem('品鉴票', E.fmtInt(s.votes)) + pfItem('当月名次', '票数第 ' + s.votesRank + ' · 盲评第 ' + s.scoreRank) +
        '</dl>' +
        '<p class="pf-recipe"><b>配方</b> 麦芽 ' + s.malt + '% · 酒花 ' + s.hop + '% · 辅料 ' + s.adj + '%（' + esc(s.recipeLead) + '占比最高 ' + s.recipeLeadPct + '%）</p>';
    } else {
      var bid = state.brewery || model.breweryVoteLeader.id;
      var bs = E.brewerySummary(model, bid);
      kind = 'brewery';
      id = bid;
      chip = state.brewery ? '已选酒厂' : '年度票王酒厂';
      var styles = bs.styles.map(function (x) { return x.style + ' ' + x.count; }).join(' · ');
      html = '<p class="pf-title"><span class="pf-dot sw-' + bs.id + '"></span>' + esc(bs.name) + ' <span class="pf-en">' + esc(bs.en) + '</span></p>' +
        '<p class="pf-sub">主理人 ' + esc(bs.keeper) + ' · ' + bs.founded + ' 年建厂 · 「' + esc(bs.tagline) + '」</p>' +
        '<dl class="pf-grid">' +
        pfItem('年度票数', E.fmtInt(bs.votes) + '（第 ' + bs.votesRank + '）') + pfItem('盲评均分', E.fmt1(bs.meanScore)) +
        pfItem('最高分', E.fmt1(bs.bestScore) + ' · ' + bs.bestBeers.map(function (r) { return r.name; }).join('、')) +
        pfItem('票王', bs.voteKings.map(function (r) { return r.name; }).join('、') + '（' + E.fmtInt(bs.voteKingVotes) + ' 票）') +
        pfItem('风格构成', styles) +
        pfItem('配方均值', '麦 ' + E.fmt1(bs.recipeMean.malt) + '% · 花 ' + E.fmt1(bs.recipeMean.hop) + '% · 辅 ' + E.fmt1(bs.recipeMean.adj) + '%') +
        '</dl>';
    }
    dom.profile.dataset.kind = kind;
    dom.profile.dataset.id = id;
    dom.profile.innerHTML = html;
    dom.profileChip.textContent = chip;
    dom.profileHeading.textContent = kind === 'beer' ? '酒款档案' : '酒厂档案';
  }

  function syncChrome() {
    document.body.dataset.view = state.view;
    document.body.dataset.month = String(state.month);
    document.body.dataset.brewery = state.brewery;
    document.body.dataset.beer = state.beer;
    E.VIEWS.forEach(function (v) {
      var el = tabEls[v];
      if (!el) return;
      var on = v === state.view;
      el.setAttribute('aria-selected', on ? 'true' : 'false');
      el.setAttribute('tabindex', on ? '0' : '-1');
      el.classList.toggle('is-active', on);
    });
    for (var m = 1; m <= 12; m += 1) {
      var el = monthEls[m];
      if (!el) continue;
      var on = m === state.month;
      el.setAttribute('aria-checked', on ? 'true' : 'false');
      el.setAttribute('tabindex', on ? '0' : '-1');
      el.classList.toggle('is-active', on);
    }
    Object.keys(legendEls).forEach(function (bid) {
      var el = legendEls[bid];
      var on = state.brewery === bid;
      el.setAttribute('aria-pressed', on ? 'true' : 'false');
      el.classList.toggle('is-active', on);
    });
    var mInfo = model.monthByNum[state.month];
    dom.title.textContent = E.VIEW_LABELS[state.view] + ' · ' + mInfo.label;
    dom.eyebrow.textContent = '视图 ' + E.VIEW_NUMS[state.view] + ' / 5';
    dom.subtitle.textContent = E.VIEW_SUBTITLES[state.view];
    dom.hint.textContent = E.VIEW_HINTS[state.view];
    dom.insight.textContent = E.monthInsight(model, state.month, state.view);
    renderMonthList();
    renderProfile();
    updateLive();
    updateHash();
  }

  function updateLive() {
    if (!dom.live || !model) return;
    var focus;
    if (state.beer) {
      var r = model.rowByKey[state.beer];
      focus = '已选酒款 ' + r.brewery + '·' + r.name;
    } else if (state.brewery) {
      focus = '已选酒厂 ' + model.breweryById[state.brewery].name;
    } else {
      focus = '未选酒厂 / 酒款';
    }
    dom.live.textContent = '当前：' + E.VIEW_LABELS[state.view] + ' · ' + model.monthByNum[state.month].label + '；' + focus + '。';
  }

  function updateHash() {
    var h = E.buildHash(state);
    if (location.hash !== h) {
      try { history.replaceState(null, '', h); } catch (e) { /* file:// 某些环境不允许 */ }
    }
  }

  /* ------------------------------ 播放 ------------------------------ */

  function updatePlayButton() {
    if (!dom.play) return;
    dom.play.textContent = playing ? '⏸ 暂停' : '▶ 播放一年';
    dom.play.setAttribute('aria-pressed', playing ? 'true' : 'false');
    dom.play.classList.toggle('is-playing', playing);
    document.body.dataset.playing = playing ? 'true' : 'false';
  }

  function clearTick() {
    if (timer) { clearTimeout(timer); timer = null; }
  }

  function playInterval() {
    if (reduced) return E.REDUCED_PLAY_MS;
    return E.PLAY_MS[String(speed)] || E.PLAY_MS['1'];
  }

  function scheduleTick() {
    clearTick();
    if (!playing) return;
    timer = setTimeout(function () {
      timer = null;
      if (!playing) return;
      var next = (state.month % 12) + 1;
      setState({ month: next }, { duration: reduced ? 0 : E.DURATION.month, fromPlay: true });
      scheduleTick();
    }, playInterval());
  }

  function rescheduleTick() {
    if (playing) scheduleTick();
  }

  function togglePlay() {
    playing = !playing;
    updatePlayButton();
    if (playing) scheduleTick(); else clearTick();
  }

  /* ------------------------------ 提示与选中 ------------------------------ */

  function tooltipHtml(key) {
    var r = model.rowByKey[key];
    if (!r) return '';
    return '<div class="tt-head"><span class="tt-dot sw-' + r.brewery_id + '"></span><b>' + esc(r.brewery + '·' + r.name) +
      '</b><span class="tt-style">' + esc(r.style) + '</span></div>' +
      '<div class="tt-sub">' + esc(r.monthLabel) + ' · ' + esc(r.breweryInfo.en) + '</div>' +
      '<div class="tt-grid">' +
      '<span>酒精度 <b>' + E.fmt1(r.abv) + '%</b></span><span>苦度 <b>' + r.ibu + ' IBU</b></span>' +
      '<span>色度 <b>SRM ' + r.srm + '</b></span><span>原麦汁 <b>' + E.fmt1(r.og) + '°P</b></span>' +
      '<span>盲评分 <b>' + E.fmt1(r.score) + '</b></span><span>价格 <b>¥' + r.price + '</b></span>' +
      '<span>品鉴票 <b>' + E.fmtInt(r.votes) + '</b></span><span>配方 <b>' + r.malt_pct + '/' + r.hop_pct + '/' + r.adjunct_pct + '</b></span>' +
      '</div>';
  }

  function showTooltip(key, ev) {
    var r = model.rowByKey[key];
    if (!r) return;
    dom.tooltip.innerHTML = tooltipHtml(key);
    dom.tooltip.hidden = false;
    positionTooltip(ev);
  }
  function positionTooltip(ev) {
    if (!ev || dom.tooltip.hidden) return;
    var wrap = dom.wrap.getBoundingClientRect();
    var tw = dom.tooltip.offsetWidth || 240;
    var th = dom.tooltip.offsetHeight || 120;
    var x = ev.clientX - wrap.left + 14;
    var y = ev.clientY - wrap.top + 14;
    if (x + tw > wrap.width - 4) x = ev.clientX - wrap.left - tw - 12;
    if (y + th > wrap.height - 4) y = ev.clientY - wrap.top - th - 12;
    dom.tooltip.style.left = Math.max(4, x) + 'px';
    dom.tooltip.style.top = Math.max(4, y) + 'px';
  }
  function hideTooltip() { dom.tooltip.hidden = true; }

  function onMarkEnter(ev) { showTooltip(ev.currentTarget.dataset.key, ev); }
  function onMarkMove(ev) { positionTooltip(ev); }
  function onMarkLeave() { hideTooltip(); }
  function onMarkClick(ev) {
    ev.stopPropagation();
    var key = ev.currentTarget.dataset.key;
    if (key) toggleBeer(key);
  }

  /* ------------------------------ 复制 / 导出 ------------------------------ */

  function setStatus(msg) { dom.linkStatus.textContent = msg; }

  function showToast(msg) {
    dom.toast.textContent = msg;
    dom.toast.hidden = false;
    clearTimeout(dom.toast._t);
    dom.toast._t = setTimeout(function () { dom.toast.hidden = true; }, 2200);
  }

  function copyLink() {
    var url = location.href;
    function ok() { setStatus('链接已复制：' + url); showToast('链接已复制'); }
    function fail() { setStatus('复制失败，请手动复制地址栏链接：' + url); showToast('复制失败，请手动复制地址栏链接'); }
    function fallback() {
      try {
        var ta = document.createElement('textarea');
        ta.value = url;
        ta.setAttribute('readonly', 'readonly');
        ta.style.position = 'fixed';
        ta.style.left = '-9999px';
        ta.style.top = '0';
        document.body.appendChild(ta);
        ta.select();
        var okExec = false;
        try { okExec = document.execCommand('copy'); } catch (e) { okExec = false; }
        document.body.removeChild(ta);
        if (okExec) ok(); else fail();
      } catch (e) { fail(); }
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(url).then(ok, fallback);
    } else {
      fallback();
    }
  }

  function download(filename, text, mime) {
    var blob = new Blob([text], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.style.display = 'none';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 2500);
  }

  function focusLabel() {
    if (state.beer) {
      var r = model.rowByKey[state.beer];
      return '已选 ' + r.brewery + '·' + r.name;
    }
    if (state.brewery) return '已选酒厂 ' + model.breweryById[state.brewery].name;
    return '8 家酒厂 × 12 个月 = 96 款月度限定';
  }

  function buildExportSvg() {
    var W = E.EXPORT_W, H = E.EXPORT_H, CH = E.EXPORT_CHART_H, OFF = E.EXPORT_OFFSET_Y;
    var lay = E.layout(model, state, W, CH, { compact: false });
    var st = E.statics(model, W, CH, false)[state.view];
    var monthLabel = E.MONTH_LABELS[state.month - 1];
    var viewLabel = E.VIEW_LABELS[state.view] + ' · ' + monthLabel;
    var out = [];
    out.push('<?xml version="1.0" encoding="UTF-8"?>');
    out.push('<svg xmlns="http://www.w3.org/2000/svg" width="' + W + '" height="' + H + '" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-labelledby="exp-title exp-desc">');
    out.push('<title id="exp-title">' + esc(E.STORY_TITLE + ' · ' + viewLabel) + '</title>');
    out.push('<desc id="exp-desc">' + esc('2026 澄川精酿啤酒节：8 家虚构酒厂 × 12 个月 = 96 款月度限定。' +
      E.VIEW_SUBTITLES[state.view] + '。' + E.monthInsight(model, state.month, state.view)) + '</desc>');
    out.push('<rect x="0" y="0" width="' + W + '" height="' + H + '" fill="' + C.chartBg + '"/>');
    out.push('<rect x="0" y="0" width="' + W + '" height="8" fill="' + C.amber + '"/>');
    out.push('<g font-family="' + FONT_BODY + '">');
    out.push('<text x="64" y="84" font-size="46" font-weight="900" fill="' + C.ink + '" font-family="' + FONT_DISPLAY + '">浮沫志.</text>');
    out.push('<text x="66" y="116" font-size="15" fill="' + C.muted + '">2026 澄川精酿啤酒节 · 年度酒单风味图鉴</text>');
    out.push('<text x="1136" y="76" font-size="22" font-weight="700" fill="' + C.ink + '" text-anchor="end">' + esc(viewLabel) + '</text>');
    out.push('<text x="1136" y="104" font-size="12" fill="' + C.muted + '" text-anchor="end">' + esc(focusLabel()) + '</text>');
    out.push('<line x1="64" y1="132" x2="1136" y2="132" stroke="' + C.rule + '" stroke-width="1"/>');
    out.push('<g transform="translate(0,' + OFF + ')">');
    if (lay.band.opacity > 0.001) {
      out.push('<rect data-testid="month-band" x="' + f(lay.band.x) + '" y="' + f(lay.band.y) + '" width="' + f(lay.band.w) + '" height="' + f(lay.band.h) +
        '" rx="' + f(lay.band.rx) + '" fill="' + C.amberSoft + '" stroke="' + C.amber + '" stroke-opacity="0.55" stroke-width="1" opacity="' + f(lay.band.opacity) + '"/>');
    }
    out.push(primMarkup(st));
    model.rows.forEach(function (row) {
      var mk = lay.marks[row.beer_id];
      out.push('<path data-testid="mark" data-key="' + row.beer_id + '" data-beer="' + row.beer_id + '" data-brewery="' + row.brewery_id +
        '" data-month="' + row.month + '" data-kind="' + mk.kind + '" data-cx="' + f(mk.cx) + '" data-cy="' + f(mk.cy) +
        '" data-r="' + f(mk.r) + '" data-opacity="' + f(mk.opacity) + '" data-selected="' + (mk.selected ? 'true' : 'false') +
        '" data-verts="' + vertsAttr(mk.verts) + '" d="' + E.polyD(mk.verts, mk.kind === 'hex') +
        '" fill="' + mk.fill + '" fill-opacity="' + f(mk.fillOpacity) + '" stroke="' + mk.stroke +
        '" stroke-width="' + f(mk.strokeWidth) + '" stroke-linejoin="round" opacity="' + f(mk.opacity) + '"/>');
    });
    out.push('</g>');
    var lx = 64;
    model.breweries.forEach(function (b) {
      out.push('<rect x="' + lx + '" y="787" width="14" height="4" rx="2" fill="' + b.color + '"/>');
      out.push('<text x="' + (lx + 20) + '" y="793" font-size="12" fill="' + C.inkSoft + '">' + esc(b.name) + '</text>');
      lx += 128;
    });
    out.push('<line x1="64" y1="808" x2="1136" y2="808" stroke="' + C.rule + '" stroke-width="1"/>');
    out.push('<text x="64" y="829" font-size="11" fill="' + C.muted + '">' + esc('数据为虚构合成 · 浮沫志 FLOAT & FOAM / 2026 澄川精酿啤酒节 · ClawHunt #12272 · MIT License') + '</text>');
    out.push('<text x="1136" y="829" font-size="11" fill="' + C.muted + '" text-anchor="end">' + esc('8 家酒厂 × 12 个月 = 96 款月度限定 · 品鉴票 124,200') + '</text>');
    out.push('</g></svg>');
    return out.join('\n');
  }

  function exportSvg() {
    var name = 'fumo-2026-' + state.view + '-m' + state.month + '.svg';
    download(name, buildExportSvg(), 'image/svg+xml;charset=utf-8');
    showToast('已导出 ' + name);
  }

  function exportCsv() {
    var name = 'fumo-2026-beers.csv';
    download(name, E.csvText(model), 'text/csv;charset=utf-8');
    showToast('已导出 ' + name);
  }

  /* ------------------------------ 事件绑定 ------------------------------ */

  function onMonthKey(ev) {
    var curM = state.month;
    var next = null;
    if (ev.key === 'ArrowRight' || ev.key === 'ArrowDown') next = (curM % 12) + 1;
    else if (ev.key === 'ArrowLeft' || ev.key === 'ArrowUp') next = ((curM - 2 + 12) % 12) + 1;
    else if (ev.key === 'Home') next = 1;
    else if (ev.key === 'End') next = 12;
    if (next == null) return;
    ev.preventDefault();
    setMonth(next);
    if (monthEls[next]) monthEls[next].focus();
  }

  function onTabKey(ev) {
    var idx = E.VIEWS.indexOf(state.view);
    var next = null;
    if (ev.key === 'ArrowRight') next = (idx + 1) % E.VIEWS.length;
    else if (ev.key === 'ArrowLeft') next = (idx - 1 + E.VIEWS.length) % E.VIEWS.length;
    else if (ev.key === 'Home') next = 0;
    else if (ev.key === 'End') next = E.VIEWS.length - 1;
    if (next == null) return;
    ev.preventDefault();
    var v = E.VIEWS[next];
    setView(v);
    if (tabEls[v]) tabEls[v].focus();
  }

  function onGlobalKey(ev) {
    if (ev.defaultPrevented || ev.metaKey || ev.ctrlKey || ev.altKey) return;
    var t = ev.target;
    if (ev.key === 'Escape') {
      hideTooltip();
      clearSelection();
      return;
    }
    if (t && t.closest && t.closest('button, a, input, select, textarea, [role="tab"], [role="radio"], [contenteditable="true"]')) return;
    var k = ev.key;
    if (k === ' ' || k === 'Spacebar') {
      ev.preventDefault();
      togglePlay();
      return;
    }
    if (k === 'ArrowLeft') { ev.preventDefault(); setMonth(state.month - 1); return; }
    if (k === 'ArrowRight') { ev.preventDefault(); setMonth(state.month + 1); return; }
    if (k === 'p' || k === 'P') { ev.preventDefault(); togglePlay(); return; }
    if (k >= '1' && k <= '5') {
      ev.preventDefault();
      setView(E.VIEWS[Number(k) - 1]);
    }
  }

  function bindEvents() {
    E.VIEWS.forEach(function (v) {
      var el = tabEls[v];
      if (el) el.addEventListener('click', function () { setView(v); });
    });
    $('[data-testid="view-tabs"]').addEventListener('keydown', onTabKey);
    dom.play.addEventListener('click', togglePlay);
    dom.speed.addEventListener('change', function () {
      speed = Number(dom.speed.value) || 1;
      if (playing) rescheduleTick();
    });
    dom.tableToggle.addEventListener('click', function () {
      var hidden = !dom.tableWrap.hidden;
      dom.tableWrap.hidden = hidden;
      dom.tableToggle.setAttribute('aria-expanded', hidden ? 'false' : 'true');
      dom.tableToggle.textContent = hidden ? '展开数据表' : '收起数据表';
    });
    $('[data-testid="export-svg"]').addEventListener('click', exportSvg);
    $('[data-testid="export-csv"]').addEventListener('click', exportCsv);
    $('[data-testid="copy-link"]').addEventListener('click', copyLink);
    document.addEventListener('keydown', onGlobalKey);

    window.addEventListener('hashchange', function () {
      var parsed = E.parseHash(location.hash, model);
      if (parsed.view !== state.view || parsed.month !== state.month || parsed.brewery !== state.brewery || parsed.beer !== state.beer) {
        setState(parsed, { fromHash: true });
      } else {
        updateHash();
      }
    });

    function onResize() {
      var w = Math.round(dom.wrap.clientWidth || 900);
      if (w < 280) w = 280;
      var c = w < E.COMPACT_BREAKPOINT;
      if (w === geo.W && c === geo.compact) return;
      relayout();
    }
    if (window.ResizeObserver) {
      var ro = new ResizeObserver(onResize);
      ro.observe(dom.wrap);
    }
    window.addEventListener('resize', onResize);

    if (window.matchMedia) {
      var mq = window.matchMedia('(prefers-reduced-motion: reduce)');
      var onChange = function (ev) { reduced = ev.matches; };
      if (mq.addEventListener) mq.addEventListener('change', onChange);
      else if (mq.addListener) mq.addListener(onChange);
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
