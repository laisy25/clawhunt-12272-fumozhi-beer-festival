/* 浮沫志 · 2026 澄川精酿啤酒节 — 口径与布局引擎（纯函数，无 DOM / 无外部依赖）
 *
 * 口径（与 brief.md §4 一致）：
 *   月度票数   = 当月 8 款品鉴票之和
 *   月度均分   = round(当月 8 款盲评分之和 ÷ 8, 1)（算术平均，半入）
 *   年度加权均分 = round(Σ(盲评分 × 品鉴票) ÷ Σ品鉴票, 1)（半入）
 *   票王       = 当月 / 全年品鉴票最高者；并列全部列出
 *   当月名次   = 1 + 当月严格大于它的款数（竞争排名，并列同名次）
 *   配方       = 麦芽% / 酒花% / 辅料%，三者恒和 100（输入数据即满足）
 *   色度分区   = 浅金 SRM ≤ 8；琥珀 9–20；红棕 21–40；墨黑 ≥ 41
 *   半径规则   = 酒单墙 ∝ 盲评分；色阶带 / 配方三角 / 盲评场 ∝ 品鉴票；六轴场半径 0（六顶点 = 六轴取值）
 *
 * 布局：layout(model, state, W, H, opts) 返回 96 个「酒款」令牌的目标几何（六边形或六轴折线）、
 * 当月色带与静态层描述；statics(model, W, H, compact) 返回五种视图的静态层图元，
 * 供页面与 1200×840 自包含 SVG 导出共用。
 */
(function (global) {
  'use strict';

  var VIEWS = ['menu', 'spectrum', 'recipe', 'axes', 'blind'];
  var VIEW_LABELS = { menu: '酒单墙', spectrum: '色阶带', recipe: '配方三角', axes: '六轴场', blind: '盲评场' };
  var VIEW_NUMS = { menu: 1, spectrum: 2, recipe: 3, axes: 4, blind: 5 };
  var VIEW_SUBTITLES = {
    menu: '8 家酒厂 × 12 个月 · 96 枚六边形杯垫',
    spectrum: '96 款按色度 SRM 升序排成的色带',
    recipe: '麦芽 / 酒花 / 辅料 三元配方',
    axes: '六项指标的平行坐标',
    blind: '六种风格 · 按盲评分聚散'
  };
  var VIEW_HINTS = {
    menu: '行 = 酒厂，列 = 月份；六边形半径 ∝ 盲评分，填充色 = 酒色 SRM；点月份看整列高亮',
    spectrum: '按色度 SRM 升序（同色度按品鉴票降序），每行 24 款；填充色 = 酒色，软底 = 同色度色块；半径 ∝ 品鉴票；当月 8 款高亮',
    recipe: '等边三角形三顶点 = 麦芽 / 酒花 / 辅料 100%；三组等值网格读三元配方；允许局部重叠，选中即置顶',
    axes: '6 根轴 = 酒精度 / 苦度 / 色度 / 原麦汁 / 盲评分 / 品鉴票；每款酒 = 1 条六顶点折线；当月 8 条高亮',
    blind: '6 行 = 6 种风格；x = 盲评分（76–100），虚线 = 年度加权均分 89.9；半径 ∝ 品鉴票；同分自动错层'
  };

  var STYLE_ORDER = ['IPA', '世涛', '小麦', '拉格', '酸啤', '赛松'];
  var MONTH_LABELS = ['一月', '二月', '三月', '四月', '五月', '六月', '七月', '八月', '九月', '十月', '十一月', '十二月'];
  var MONTH_SHORT = ['1月', '2月', '3月', '4月', '5月', '6月', '7月', '8月', '9月', '10月', '11月', '12月'];

  var BREWERY_COLORS = {
    b1: '#C97C1E', b2: '#C0503A', b3: '#6A9440', b4: '#A98A55',
    b5: '#2F8A8F', b6: '#8A63A8', b7: '#5674B8', b8: '#C86A82'
  };
  var COLORS = {
    bg: '#F2EAD8', paper: '#FFFBF1', paperSoft: '#FBF4E4', chartBg: '#FDF8EC',
    ink: '#241C15', inkSoft: '#4A3D31', muted: '#7A6A58', faint: '#A3957F',
    rule: '#DED2BC', ruleDark: '#C4B596', amber: '#D08A1E', amberDeep: '#9E6410',
    amberSoft: '#F7E4BC', foam: '#FFF8E7', green: '#5C7F3B', rust: '#A63A2A', white: '#FFFFFF'
  };
  var SRM_BUCKETS = [
    { max: 4, fill: '#F2D98C' }, { max: 7, fill: '#EDC465' }, { max: 10, fill: '#E2A63A' },
    { max: 14, fill: '#CC8424' }, { max: 19, fill: '#B36A22' }, { max: 25, fill: '#96501F' },
    { max: 33, fill: '#7A3B1D' }, { max: 42, fill: '#5B2A1A' }, { max: 54, fill: '#3D1D14' },
    { max: 999, fill: '#26130F' }
  ];
  var SRM_ZONES = [
    { key: 'light', label: '浅金', min: 0, max: 8 },
    { key: 'amber', label: '琥珀', min: 9, max: 20 },
    { key: 'brown', label: '红棕', min: 21, max: 40 },
    { key: 'black', label: '墨黑', min: 41, max: 999 }
  ];
  var DIMS = [
    { key: 'abv', label: '酒精度 ABV', short: 'ABV', min: 3, max: 12, ticks: [4, 6, 8, 10, 12], kind: 'num' },
    { key: 'ibu', label: '苦度 IBU', short: 'IBU', min: 0, max: 100, ticks: [0, 25, 50, 75, 100], kind: 'int' },
    { key: 'srm', label: '色度 SRM', short: 'SRM', min: 0, max: 70, ticks: [0, 20, 40, 60], kind: 'int' },
    { key: 'og', label: '原麦汁 OG', short: 'OG', min: 8, max: 26, ticks: [8, 12, 16, 20, 24], kind: 'num' },
    { key: 'score', label: '盲评分', short: 'SCORE', min: 76, max: 100, ticks: [80, 85, 90, 95, 100], kind: 'num1' },
    { key: 'votes', label: '品鉴票', short: 'VOTES', min: 0, max: 2600, ticks: [0, 500, 1000, 1500, 2000, 2500], kind: 'int' }
  ];

  var DURATION = { view: 600, month: 420, select: 260 };
  var PLAY_MS = { '0.5': 3000, '1': 1500, '2': 750 };
  var REDUCED_PLAY_MS = 1200;
  var COMPACT_BREAKPOINT = 700;
  var EXPORT_W = 1200;
  var EXPORT_H = 840;
  var EXPORT_CHART_H = 620;
  var EXPORT_OFFSET_Y = 150;
  var VOTES_MAX = 2600;
  var REF_VOTES = 1500;
  var REF_SCORE = 89.9;
  var SCORE_MIN = 78.4;
  var SCORE_MAX = 96.8;
  var VOTES_MIN = 320;
  var VOTES_MAX_DATA = 2460;
  var SRM_MIN = 3;
  var SRM_MAX = 66;
  var BLIND_MIN = 76;
  var BLIND_MAX = 100;
  var STORY_TITLE = '浮沫志 · 2026 澄川精酿啤酒节';
  var STORY_BRAND = '浮沫 FLOAT & FOAM';

  // ---------------------------------------------------------------------
  // 基础工具
  // ---------------------------------------------------------------------
  function halfUp(x) { return Math.floor(x + 0.5 + 1e-9); }
  function round1(x) { return halfUp(x * 10 + 1e-9) / 10; }
  function fmtInt(n) { return Number(n).toLocaleString('en-US'); }
  function fmt1(x) { return Number(x).toFixed(1); }
  function clamp01(x) { return Math.max(0, Math.min(1, x)); }
  function norm(v, lo, hi) { return clamp01((v - lo) / (hi - lo)); }
  function f(n) { return (Math.round(n * 100) / 100).toString(); }

  function srmColor(srm) {
    for (var i = 0; i < SRM_BUCKETS.length; i += 1) {
      if (srm <= SRM_BUCKETS[i].max) return SRM_BUCKETS[i].fill;
    }
    return SRM_BUCKETS[SRM_BUCKETS.length - 1].fill;
  }
  function srmZone(srm) {
    for (var i = 0; i < SRM_ZONES.length; i += 1) {
      if (srm >= SRM_ZONES[i].min && srm <= SRM_ZONES[i].max) return SRM_ZONES[i].key;
    }
    return 'black';
  }
  function nameOf(row) { return row.brewery + '·' + row.name; }
  function joinNames(rows) { return rows.map(nameOf).join('、'); }
  function pickRows(rows, key, dir) {
    var best = null;
    rows.forEach(function (r) {
      if (best === null || (dir === 'max' ? r[key] > best : r[key] < best)) best = r[key];
    });
    return {
      value: best,
      rows: rows.filter(function (r) { return r[key] === best; }).sort(function (a, b) { return a.beer_id.localeCompare(b.beer_id); })
    };
  }
  function extText(ext, valStr) {
    return joinNames(ext.rows) + '（' + (ext.rows.length > 1 ? '各 ' : '') + valStr + '）';
  }
  function countGreater(rows, key, value) {
    return rows.filter(function (r) { return r[key] > value; }).length;
  }

  // ---------------------------------------------------------------------
  // 模型
  // ---------------------------------------------------------------------
  function buildModel(data) {
    var breweries = (data.breweries || []).map(function (b) {
      return Object.assign({}, b, { color: BREWERY_COLORS[b.id] || '#999999' });
    });
    var breweryById = {};
    var breweryIdx = {};
    breweries.forEach(function (b, i) { breweryById[b.id] = b; breweryIdx[b.id] = i; });
    var months = (data.meta && data.meta.months) || [];
    var monthByNum = {};
    months.forEach(function (m) { monthByNum[m.month] = m; });
    var rows = (data.rows || []).map(function (r) {
      var b = breweryById[r.brewery_id];
      return Object.assign({}, r, {
        key: r.beer_id,
        breweryInfo: b,
        monthInfo: monthByNum[r.month],
        monthLabel: (monthByNum[r.month] || {}).label || (r.month + '月'),
        color: (b || {}).color || '#999999',
        srmColor: srmColor(r.srm),
        zone: srmZone(r.srm)
      });
    });
    var rowByKey = {};
    rows.forEach(function (r) { rowByKey[r.beer_id] = r; });
    var byMonth = {};
    var byBrewery = {};
    for (var m = 1; m <= 12; m += 1) byMonth[m] = [];
    breweries.forEach(function (b) { byBrewery[b.id] = []; });
    rows.forEach(function (r) {
      byMonth[r.month].push(r);
      byBrewery[r.brewery_id].push(r);
    });

    var totalVotes = rows.reduce(function (s, r) { return s + r.votes; }, 0);
    var weightedRaw = rows.reduce(function (s, r) { return s + r.score * r.votes; }, 0);
    var weightedScore = round1(weightedRaw / totalVotes);

    // 月度读数
    var monthly = {};
    for (var mm = 1; mm <= 12; mm += 1) {
      var list = byMonth[mm];
      var votesTotal = list.reduce(function (s, r) { return s + r.votes; }, 0);
      var avg = round1(list.reduce(function (s, r) { return s + r.score; }, 0) / list.length);
      var voteExt = pickRows(list, 'votes', 'max');
      var scoreExt = pickRows(list, 'score', 'max');
      var lowExt = pickRows(list, 'score', 'min');
      var bitterExt = pickRows(list, 'ibu', 'max');
      var strongExt = pickRows(list, 'abv', 'max');
      var darkExt = pickRows(list, 'srm', 'max');
      var lightExt = pickRows(list, 'srm', 'min');
      var hopExt = pickRows(list, 'hop_pct', 'max');
      var adjExt = pickRows(list, 'adjunct_pct', 'max');
      var maltExt = pickRows(list, 'malt_pct', 'max');
      var votesSorted = list.slice().sort(function (a, b) { return b.votes - a.votes || a.beer_id.localeCompare(b.beer_id); });
      var distinct = [];
      votesSorted.forEach(function (r) { if (distinct.indexOf(r.votes) < 0) distinct.push(r.votes); });
      var secondVotes = distinct.length > 1 ? distinct[1] : null;
      var secondRows = secondVotes === null ? [] : list.filter(function (r) { return r.votes === secondVotes; }).sort(function (a, b) { return a.beer_id.localeCompare(b.beer_id); });
      var zones = { light: 0, amber: 0, brown: 0, black: 0 };
      list.forEach(function (r) { zones[r.zone] += 1; });
      monthly[mm] = {
        month: mm,
        label: MONTH_LABELS[mm - 1],
        short: MONTH_SHORT[mm - 1],
        rows: list,
        votesTotal: votesTotal,
        avgScore: avg,
        voteExt: voteExt,
        scoreExt: scoreExt,
        lowExt: lowExt,
        bitterExt: bitterExt,
        strongExt: strongExt,
        darkExt: darkExt,
        lightExt: lightExt,
        hopExt: hopExt,
        adjExt: adjExt,
        maltExt: maltExt,
        secondRows: secondRows,
        secondVotes: secondVotes,
        aboveRef: list.filter(function (r) { return r.votes > REF_VOTES; }).length,
        above90: list.filter(function (r) { return r.score > 90; }).length,
        below85: list.filter(function (r) { return r.score < 85; }).length,
        zones: zones,
        recipeMean: {
          malt: round1(list.reduce(function (s, r) { return s + r.malt_pct; }, 0) / list.length),
          hop: round1(list.reduce(function (s, r) { return s + r.hop_pct; }, 0) / list.length),
          adj: round1(list.reduce(function (s, r) { return s + r.adjunct_pct; }, 0) / list.length)
        }
      };
    }

    // 酒厂档案
    var brewerySummaries = breweries.map(function (b) {
      var list = byBrewery[b.id];
      var votes = list.reduce(function (s, r) { return s + r.votes; }, 0);
      var mean = round1(list.reduce(function (s, r) { return s + r.score; }, 0) / list.length);
      var best = pickRows(list, 'score', 'max');
      var king = pickRows(list, 'votes', 'max');
      var styles = STYLE_ORDER.map(function (st) {
        return { style: st, count: list.filter(function (r) { return r.style === st; }).length };
      }).filter(function (x) { return x.count > 0; });
      return {
        id: b.id, name: b.name, en: b.en, short: b.short, color: b.color, keeper: b.keeper,
        founded: b.founded, tagline: b.tagline,
        beerCount: list.length,
        votes: votes,
        votesRank: 1 + breweries.filter(function (o) { return byBrewery[o.id].reduce(function (s, r) { return s + r.votes; }, 0) > votes; }).length,
        meanScore: mean,
        bestBeers: best.rows,
        bestScore: best.value,
        voteKings: king.rows,
        voteKingVotes: king.value,
        styles: styles,
        recipeMean: {
          malt: round1(list.reduce(function (s, r) { return s + r.malt_pct; }, 0) / list.length),
          hop: round1(list.reduce(function (s, r) { return s + r.hop_pct; }, 0) / list.length),
          adj: round1(list.reduce(function (s, r) { return s + r.adjunct_pct; }, 0) / list.length)
        }
      };
    });
    var brewerySummaryById = {};
    brewerySummaries.forEach(function (s) { brewerySummaryById[s.id] = s; });

    // 风格读数（盲评场）
    var styleStats = STYLE_ORDER.map(function (st) {
      var list = rows.filter(function (r) { return r.style === st; });
      return {
        style: st,
        count: list.length,
        meanScore: round1(list.reduce(function (s, r) { return s + r.score; }, 0) / list.length),
        votes: list.reduce(function (s, r) { return s + r.votes; }, 0)
      };
    });

    // 年度极值
    var totalExt = {
      voteKing: pickRows(rows, 'votes', 'max'),
      topScore: pickRows(rows, 'score', 'max'),
      lowScore: pickRows(rows, 'score', 'min'),
      bitter: pickRows(rows, 'ibu', 'max'),
      strongest: pickRows(rows, 'abv', 'max'),
      lightest: pickRows(rows, 'abv', 'min'),
      darkest: pickRows(rows, 'srm', 'max'),
      lightestSrm: pickRows(rows, 'srm', 'min'),
      strongestOg: pickRows(rows, 'og', 'max'),
      priceMax: pickRows(rows, 'price', 'max'),
      priceMin: pickRows(rows, 'price', 'min')
    };
    var breweryVoteLeader = breweries.slice().sort(function (a, b) {
      return byBrewery[b.id].reduce(function (s, r) { return s + r.votes; }, 0) -
        byBrewery[a.id].reduce(function (s, r) { return s + r.votes; }, 0) || a.id.localeCompare(b.id);
    })[0];

    return {
      meta: data.meta || {},
      breweries: breweries,
      breweryById: breweryById,
      breweryIdx: breweryIdx,
      brewerySummaries: brewerySummaries,
      brewerySummaryById: brewerySummaryById,
      breweryVoteLeader: breweryVoteLeader,
      styleStats: styleStats,
      months: months,
      monthByNum: monthByNum,
      rows: rows,
      rowByKey: rowByKey,
      byMonth: byMonth,
      byBrewery: byBrewery,
      monthly: monthly,
      totals: {
        votes: totalVotes,
        weightedScore: weightedScore,
        beerCount: rows.length,
        breweryCount: breweries.length
      },
      ext: totalExt
    };
  }

  function kpis(model) {
    var e = model.ext;
    return {
      beerCount: model.totals.beerCount,
      breweryCount: model.totals.breweryCount,
      totalVotes: model.totals.votes,
      weightedScore: model.totals.weightedScore,
      topScore: { value: e.topScore.value, names: joinNames(e.topScore.rows) },
      voteKing: { value: e.voteKing.value, names: joinNames(e.voteKing.rows) },
      bitter: { value: e.bitter.value, names: joinNames(e.bitter.rows) },
      strongest: { value: e.strongest.value, names: joinNames(e.strongest.rows) },
      darkest: { value: e.darkest.value, names: joinNames(e.darkest.rows) }
    };
  }

  // 当月酒单（按品鉴票降序；并列按编号升序；竞争名次）
  function monthlyList(model, month) {
    var list = model.byMonth[month].slice().sort(function (a, b) {
      return b.votes - a.votes || a.beer_id.localeCompare(b.beer_id);
    });
    return list.map(function (r) {
      return { row: r, rank: 1 + countGreater(list, 'votes', r.votes) };
    });
  }

  function beerSummary(model, beerId) {
    var row = model.rowByKey[beerId];
    if (!row) return null;
    var monthRows = model.byMonth[row.month];
    var pair = [['麦芽', row.malt_pct], ['酒花', row.hop_pct], ['辅料', row.adjunct_pct]];
    var lead = pair[0];
    pair.forEach(function (p) { if (p[1] > lead[1]) lead = p; });
    return {
      id: row.beer_id, name: row.name, breweryId: row.brewery_id, brewery: row.brewery,
      style: row.style, month: row.month, monthLabel: row.monthLabel,
      abv: row.abv, ibu: row.ibu, srm: row.srm, og: row.og, score: row.score,
      price: row.price, votes: row.votes,
      malt: row.malt_pct, hop: row.hop_pct, adj: row.adjunct_pct,
      votesRank: 1 + countGreater(monthRows, 'votes', row.votes),
      scoreRank: 1 + countGreater(monthRows, 'score', row.score),
      recipeLead: lead[0], recipeLeadPct: lead[1]
    };
  }

  function brewerySummary(model, breweryId) {
    return model.brewerySummaryById[breweryId] || null;
  }

  // 60 条看点（5 视图 × 12 月）：全部数字来自 model，可被 oracle 逐字复算。
  function monthInsight(model, month, view) {
    var m = model.monthly[month];
    var M = m.label;
    if (view === 'menu') {
      return M + '酒单：8 款新酒，合计 ' + fmtInt(m.votesTotal) + ' 票，均分 ' + fmt1(m.avgScore) +
        '；票王 ' + extText(m.voteExt, fmtInt(m.voteExt.value) + ' 票') +
        '；评分最高 ' + extText(m.scoreExt, fmt1(m.scoreExt.value) + ' 分') +
        '；最苦 ' + extText(m.bitterExt, m.bitterExt.value + ' IBU') + '。';
    }
    if (view === 'spectrum') {
      var z = m.zones;
      return M + '色度：8 款覆盖 SRM ' + m.lightExt.value + '–' + m.darkExt.value +
        '；浅金 ' + z.light + ' / 琥珀 ' + z.amber + ' / 红棕 ' + z.brown + ' / 墨黑 ' + z.black +
        '；最浅 ' + extText(m.lightExt, 'SRM ' + m.lightExt.value) +
        '，最深 ' + extText(m.darkExt, 'SRM ' + m.darkExt.value) + '。';
    }
    if (view === 'recipe') {
      var rm = m.recipeMean;
      return M + '配方：8 款麦芽均值 ' + fmt1(rm.malt) + '%、酒花均值 ' + fmt1(rm.hop) + '%、辅料均值 ' + fmt1(rm.adj) +
        '；最偏酒花 ' + extText(m.hopExt, m.hopExt.value + '%') +
        '，最偏辅料 ' + extText(m.adjExt, m.adjExt.value + '%') +
        '，最偏麦芽 ' + extText(m.maltExt, m.maltExt.value + '%') + '。';
    }
    if (view === 'axes') {
      return M + '六轴：8 款中苦度最高 ' + extText(m.bitterExt, m.bitterExt.value + ' IBU') +
        '、酒精度最高 ' + extText(m.strongExt, fmt1(m.strongExt.value) + '%') +
        '、盲评分最高 ' + extText(m.scoreExt, fmt1(m.scoreExt.value) + ' 分') +
        '；色度跨度 SRM ' + m.lightExt.value + '–' + m.darkExt.value + '。';
    }
    if (view === 'blind') {
      return M + '盲评场：8 款均分 ' + fmt1(m.avgScore) +
        '；最高 ' + extText(m.scoreExt, fmt1(m.scoreExt.value) + ' 分') +
        '，最低 ' + extText(m.lowExt, fmt1(m.lowExt.value) + ' 分') +
        '；' + m.above90 + ' 款高于 90 分，' + m.below85 + ' 款低于 85 分。';
    }
    return '';
  }

  function buildHash(state) {
    return '#view=' + state.view + '&month=' + state.month +
      (state.brewery ? '&brewery=' + state.brewery : '') +
      (state.beer ? '&beer=' + state.beer : '');
  }

  function parseHash(hash, model) {
    var out = { view: 'menu', month: 1, brewery: '', beer: '' };
    var h = String(hash || '').replace(/^#/, '');
    if (!h) return out;
    var params = {};
    h.split('&').forEach(function (p) {
      var i = p.indexOf('=');
      if (i > 0) {
        try {
          params[decodeURIComponent(p.slice(0, i))] = decodeURIComponent(p.slice(i + 1));
        } catch (e) { /* 忽略非法编码 */ }
      }
    });
    if (VIEWS.indexOf(params.view) >= 0) out.view = params.view;
    var mo = Number(params.month);
    if (Number.isInteger(mo) && mo >= 1 && mo <= 12) out.month = mo;
    var beer = params.beer && model && model.rowByKey[params.beer] ? params.beer : '';
    if (beer) {
      out.beer = beer;
      out.brewery = model.rowByKey[beer].brewery_id;
    } else if (params.brewery && model && model.breweryById[params.brewery]) {
      out.brewery = params.brewery;
    }
    return out;
  }

  // ---------------------------------------------------------------------
  // CSV / 数据表
  // ---------------------------------------------------------------------
  var CSV_COLUMNS = ['beer_id', 'brewery_id', 'brewery', 'month', 'name', 'style', 'abv', 'ibu', 'srm',
    'og', 'score', 'price', 'votes', 'malt_pct', 'hop_pct', 'adjunct_pct'];

  function csvCell(v) { return '"' + String(v).replace(/"/g, '""') + '"'; }

  function csvText(model) {
    var lines = [CSV_COLUMNS.map(csvCell).join(',')];
    model.rows.forEach(function (r) {
      var vals = [r.beer_id, r.brewery_id, r.brewery, r.month, r.name, r.style, fmt1(r.abv), r.ibu, r.srm,
        fmt1(r.og), fmt1(r.score), r.price, r.votes, r.malt_pct, r.hop_pct, r.adjunct_pct];
      lines.push(vals.map(csvCell).join(','));
    });
    return '\uFEFF' + lines.join('\r\n') + '\r\n';
  }

  var TABLE_HEADERS = ['编号', '酒款', '酒厂', '月份', '风格', '酒精度%', '苦度 IBU', '色度 SRM', '原麦汁 °P',
    '盲评分', '价格(元)', '品鉴票', '配方(麦/花/辅)'];

  function tableRows(model) {
    return model.rows.map(function (r) {
      return [r.beer_id, r.name, r.brewery, r.monthLabel, r.style, fmt1(r.abv), String(r.ibu), String(r.srm),
        fmt1(r.og), fmt1(r.score), String(r.price), fmtInt(r.votes),
        r.malt_pct + '/' + r.hop_pct + '/' + r.adjunct_pct];
    });
  }

  // ---------------------------------------------------------------------
  // 几何辅助
  // ---------------------------------------------------------------------
  function hexVerts(cx, cy, r) {
    var out = [];
    for (var i = 0; i < 6; i += 1) {
      var a = -Math.PI / 2 + i * Math.PI / 3;
      out.push([cx + r * Math.cos(a), cy + r * Math.sin(a)]);
    }
    return out;
  }
  function polyD(verts, closed) {
    var d = 'M' + f(verts[0][0]) + ' ' + f(verts[0][1]);
    for (var i = 1; i < verts.length; i += 1) d += 'L' + f(verts[i][0]) + ' ' + f(verts[i][1]);
    return d + (closed ? 'Z' : '');
  }
  // 一维贪心错层：items 已带 x / r；按 x 升序（同 x 按 id）依次放入第一个不碰撞的层
  function packLane(items, centerY, offsets, gap) {
    var rows = offsets.map(function () { return []; });
    items.sort(function (a, b) { return a.x - b.x || a.id.localeCompare(b.id); });
    items.forEach(function (it) {
      var chosen = -1;
      for (var k = 0; k < offsets.length; k += 1) {
        var ok = rows[k].every(function (p) { return Math.abs(p.x - it.x) >= p.r + it.r + gap; });
        if (ok) { chosen = k; break; }
      }
      if (chosen < 0) {
        var best = 0;
        var bestCount = Infinity;
        for (var j = 0; j < offsets.length; j += 1) {
          var c = rows[j].filter(function (p) { return Math.abs(p.x - it.x) < p.r + it.r + gap; }).length;
          if (c < bestCount) { bestCount = c; best = j; }
        }
        chosen = best;
      }
      it.y = centerY + offsets[chosen];
      rows[chosen].push({ x: it.x, r: it.r });
    });
  }

  // ---------------------------------------------------------------------
  // 五种视图的几何参数
  // ---------------------------------------------------------------------
  function menuGeom(W, H, compact) {
    var left = compact ? 52 : 104;
    var right = W - (compact ? 6 : 16);
    var top = compact ? 40 : 62;
    var bottom = H - (compact ? 22 : 30);
    var colW = (right - left) / 12;
    var rowH = (bottom - top) / 8;
    return {
      left: left, right: right, top: top, bottom: bottom, colW: colW, rowH: rowH,
      colX: function (m) { return left + (m - 0.5) * colW; },
      rowY: function (i) { return top + (i + 0.5) * rowH; },
      rMin: compact ? 4.2 : 5.4, rMax: compact ? 6.9 : 10.0
    };
  }

  function spectrumGeom(W, H, compact) {
    var left = compact ? 54 : 106;
    var right = W - (compact ? 8 : 20);
    var top = compact ? 58 : 78;
    var bottom = H - (compact ? 40 : 58);
    var rowH = (bottom - top) / 4;
    var perRow = 24;
    return {
      left: left, right: right, top: top, bottom: bottom, rowH: rowH, perRow: perRow,
      pitch: (right - left) / perRow,
      rowY: function (i) { return top + (i + 0.5) * rowH; },
      colX: function (c) { return left + (c + 0.5) * (right - left) / perRow; },
      rMin: compact ? 4.0 : 6.2, rMax: compact ? 5.2 : 8.8
    };
  }

  function recipeGeom(W, H, compact) {
    return {
      A: compact ? [46, 368] : [W * 0.19, 372],
      B: compact ? [W - 46, 368] : [W * 0.81, 372],
      C: compact ? [W / 2, 68] : [W / 2, 56],
      rMin: compact ? 2.6 : 3.8, rMax: compact ? 3.4 : 5.4
    };
  }

  function axesGeom(W, H, compact) {
    var x0 = compact ? 58 : 108;
    var x1 = W - (compact ? 18 : 34);
    var top = compact ? 76 : 96;
    var bottom = H - (compact ? 38 : 46);
    return {
      x0: x0, x1: x1, top: top, bottom: bottom,
      axisX: function (i) { return x0 + i * (x1 - x0) / (DIMS.length - 1); },
      yFor: function (dim, v) { return bottom - norm(v, dim.min, dim.max) * (bottom - top); }
    };
  }

  function blindGeom(W, H, compact) {
    var left = compact ? 56 : 104;
    var right = W - (compact ? 8 : 26);
    var top = compact ? 46 : 66;
    var bottom = H - (compact ? 32 : 46);
    var rowH = (bottom - top) / 6;
    return {
      left: left, right: right, top: top, bottom: bottom, rowH: rowH,
      rowY: function (i) { return top + (i + 0.5) * rowH; },
      xScore: function (v) { return left + norm(v, BLIND_MIN, BLIND_MAX) * (right - left); },
      refX: function () { return left + norm(REF_SCORE, BLIND_MIN, BLIND_MAX) * (right - left); },
      rMin: compact ? 3.2 : 4.2, rMax: compact ? 4.0 : 5.0,
      offsets: compact ? [0, -9, 9, -18, 18] : [0, -11, 11, -22, 22],
      gap: compact ? 0.8 : 1.8
    };
  }

  function radiusFor(view, row, geom) {
    if (view === 'menu') return geom.rMin + (geom.rMax - geom.rMin) * norm(row.score, SCORE_MIN, SCORE_MAX);
    if (view === 'spectrum' || view === 'recipe' || view === 'blind') return geom.rMin + (geom.rMax - geom.rMin) * norm(row.votes, VOTES_MIN, VOTES_MAX_DATA);
    return 0;
  }

  // 色阶带排序：SRM 升序 → 同色度按品鉴票降序 → 编号升序
  function ribbonOrder(model) {
    return model.rows.slice().sort(function (a, b) {
      return a.srm - b.srm || b.votes - a.votes || a.beer_id.localeCompare(b.beer_id);
    });
  }

  // 令牌透明度：选中（酒款或酒厂）优先；否则按视图突出当月 / 全部
  function markOpacity(model, state, row, view) {
    if (state.beer) return row.beer_id === state.beer ? 1 : 0.15;
    if (state.brewery) return row.brewery_id === state.brewery ? 1 : 0.18;
    if (view === 'menu') return 1;
    if (view === 'spectrum' || view === 'recipe') return row.month === state.month ? 1 : 0.34;
    if (view === 'blind') return row.month === state.month ? 1 : 0.3;
    if (view === 'axes') return row.month === state.month ? 0.95 : 0.16;
    return 1;
  }

  function isSelected(state, row) {
    if (state.beer) return row.beer_id === state.beer;
    if (state.brewery) return row.brewery_id === state.brewery;
    return false;
  }

  // ---------------------------------------------------------------------
  // 目标布局
  // ---------------------------------------------------------------------
  function defaultBand() { return { x: 0, y: 0, w: 0, h: 0, rx: 0, opacity: 0 }; }

  function layout(model, state, W, H, opts) {
    opts = opts || {};
    var compact = opts.compact !== undefined ? !!opts.compact : W < COMPACT_BREAKPOINT;
    var view = state.view;
    var month = state.month;
    var marks = {};
    var band = defaultBand();

    if (view === 'menu') {
      var g1 = menuGeom(W, H, compact);
      band = {
        x: g1.colX(month) - g1.colW / 2 + (compact ? 1 : 6),
        y: g1.top - (compact ? 6 : 8),
        w: g1.colW - (compact ? 2 : 12),
        h: g1.bottom - g1.top + (compact ? 10 : 12),
        rx: compact ? 8 : 14, opacity: 1
      };
      model.rows.forEach(function (row) {
        var cx = g1.colX(row.month);
        var cy = g1.rowY(model.breweryIdx[row.brewery_id]);
        var r = radiusFor('menu', row, g1);
        marks[row.beer_id] = finishMark(row, 'hex', cx, cy, r, hexVerts(cx, cy, r), state, view, model);
      });
    } else if (view === 'spectrum') {
      var g2 = spectrumGeom(W, H, compact);
      ribbonOrder(model).forEach(function (row, k) {
        var r = radiusFor('spectrum', row, g2);
        var cx = g2.colX(k % g2.perRow);
        var cy = g2.rowY(Math.floor(k / g2.perRow));
        marks[row.beer_id] = finishMark(row, 'hex', cx, cy, r, hexVerts(cx, cy, r), state, view, model);
      });
    } else if (view === 'recipe') {
      var g3 = recipeGeom(W, H, compact);
      var A = g3.A, B = g3.B, C = g3.C;
      model.rows.forEach(function (row) {
        var cx = (row.malt_pct * A[0] + row.hop_pct * B[0] + row.adjunct_pct * C[0]) / 100;
        var cy = (row.malt_pct * A[1] + row.hop_pct * B[1] + row.adjunct_pct * C[1]) / 100;
        var r = radiusFor('recipe', row, g3);
        marks[row.beer_id] = finishMark(row, 'hex', cx, cy, r, hexVerts(cx, cy, r), state, view, model);
      });
    } else if (view === 'axes') {
      var g4 = axesGeom(W, H, compact);
      model.rows.forEach(function (row) {
        var verts = DIMS.map(function (dim, i) {
          return [g4.axisX(i), g4.yFor(dim, row[dim.key])];
        });
        var cx = verts.reduce(function (s, v) { return s + v[0]; }, 0) / verts.length;
        var cy = verts.reduce(function (s, v) { return s + v[1]; }, 0) / verts.length;
        marks[row.beer_id] = finishMark(row, 'poly', cx, cy, 0, verts, state, view, model);
      });
    } else if (view === 'blind') {
      var g5 = blindGeom(W, H, compact);
      STYLE_ORDER.forEach(function (st, si) {
        var items = model.rows.filter(function (row) { return row.style === st; }).map(function (row) {
          var r = radiusFor('blind', row, g5);
          return { id: row.beer_id, row: row, x: g5.xScore(row.score), r: r };
        });
        packLane(items, g5.rowY(si), g5.offsets, g5.gap);
        items.forEach(function (it) {
          var verts = hexVerts(it.x, it.y, it.r);
          marks[it.id] = finishMark(it.row, 'hex', it.x, it.y, it.r, verts, state, view, model);
        });
      });
    }

    return { W: W, H: H, compact: compact, view: view, month: month, marks: marks, band: band };
  }

  function finishMark(row, kind, cx, cy, r, verts, state, view, model) {
    var selected = isSelected(state, row);
    var strokeWidth;
    if (view === 'axes') {
      if (state.beer) strokeWidth = selected ? 3.2 : 1.5;
      else if (state.brewery) strokeWidth = selected ? 2.6 : 1.5;
      else strokeWidth = row.month === state.month ? 2.2 : 1.4;
    } else {
      strokeWidth = selected ? 2.8 : 1.4;
    }
    return {
      kind: kind,
      cx: cx, cy: cy, r: r,
      verts: verts,
      opacity: markOpacity(model, state, row, view),
      fillOpacity: kind === 'poly' ? 0 : 1,
      selected: selected,
      fill: row.srmColor,
      stroke: row.color,
      strokeWidth: strokeWidth,
      brewery: row.brewery_id,
      month: row.month
    };
  }

  // ---------------------------------------------------------------------
  // 静态层图元（页面与导出共用）
  // ---------------------------------------------------------------------
  function L(x1, y1, x2, y2, stroke, sw, dash, op) {
    return { x1: x1, y1: y1, x2: x2, y2: y2, stroke: stroke || COLORS.rule, sw: sw || 1, dash: dash || '', op: op === undefined ? 1 : op };
  }
  function R(x, y, w, h, fill, rx, op, stroke, sw) {
    return { x: x, y: y, w: w, h: h, fill: fill, rx: rx || 0, op: op === undefined ? 1 : op, stroke: stroke || '', sw: sw || 0 };
  }
  function T(x, y, text, size, fill, anchor, weight, op) {
    return { x: x, y: y, text: text, size: size || 11, fill: fill || COLORS.inkSoft, anchor: anchor || 'start', weight: weight || 400, op: op === undefined ? 1 : op };
  }

  function statics(model, W, H, compact, opts) {
    opts = opts || {};
    var out = {};

    // ---- menu ----
    (function () {
      var g = menuGeom(W, H, compact);
      var lines = [], rects = [], texts = [];
      for (var i = 1; i < 8; i += 1) {
        var y = g.top + i * g.rowH;
        lines.push(L(g.left - (compact ? 4 : 8), y, g.right, y, COLORS.rule, 1, '2 5', 0.75));
      }
      model.breweries.forEach(function (b, bi) {
        texts.push(T(g.left - (compact ? 8 : 10), g.rowY(bi) + (compact ? 3 : 4), b.name,
          compact ? 8.8 : 12.5, COLORS.inkSoft, 'end', 700));
      });
      for (var m = 1; m <= 12; m += 1) {
        texts.push(T(g.colX(m), g.top - (compact ? 10 : 14), MONTH_SHORT[m - 1],
          compact ? 8 : 11, COLORS.muted, 'middle', 600));
      }
      texts.push(T(g.left, compact ? 15 : 20, compact ? '行 = 酒厂 · 列 = 月份' : '行 = 酒厂 · 列 = 月份（1–12 月）· 六边形半径 ∝ 盲评分',
        compact ? 7.4 : 10, COLORS.faint, 'start', 500));
      out.menu = { lines: lines, rects: rects, texts: texts };
    })();

    // ---- spectrum（色阶带：96 款按 SRM 升序的色带，4 行 × 24 款） ----
    (function () {
      var g = spectrumGeom(W, H, compact);
      var ordered = ribbonOrder(model);
      var lines = [], rects = [], texts = [];
      var per = g.perRow;
      for (var row = 0; row < 4; row += 1) {
        var rowY = g.rowY(row);
        var slice = ordered.slice(row * per, row * per + per);
        var lo = Math.min.apply(null, slice.map(function (r) { return r.srm; }));
        var hi = Math.max.apply(null, slice.map(function (r) { return r.srm; }));
        if (compact) {
          texts.push(T(g.left - 7, rowY + 3, lo + '–' + hi, 7.6, COLORS.inkSoft, 'end', 700));
        } else {
          texts.push(T(g.left - 10, rowY - 2, 'SRM ' + lo + '–' + hi, 11.5, COLORS.inkSoft, 'end', 700));
          texts.push(T(g.left - 10, rowY + 12, '第 ' + (row * per + 1) + '–' + (row * per + per) + ' 名', 9.2, COLORS.muted, 'end', 500));
        }
        slice.forEach(function (r, c) {
          if (compact) {
            rects.push(R(g.colX(c) - g.pitch / 2 + 0.8, rowY - 10, g.pitch - 1.6, 20, r.srmColor, 6, 0.32));
          } else {
            rects.push(R(g.colX(c) - g.pitch / 2 + 4, rowY - 11, g.pitch - 8, 22, r.srmColor, 8, 0.3));
          }
        });
      }
      // 色区分界：琥珀（SRM ≥ 9）/ 红棕（≥ 21）/ 墨黑（≥ 41）
      [{ at: 9, label: 'SRM 9 琥珀' }, { at: 21, label: 'SRM 21 红棕' }, { at: 41, label: 'SRM 41 墨黑' }].forEach(function (b) {
        var idx = -1;
        for (var k = 0; k < ordered.length; k += 1) {
          if (ordered[k].srm >= b.at) { idx = k; break; }
        }
        if (idx < 0) return;
        var row = Math.floor(idx / per);
        var col = idx % per;
        var rowY = g.rowY(row);
        var x = g.left + col * g.pitch;
        if (compact) {
          lines.push(L(x, rowY - 11, x, rowY + 11, COLORS.inkSoft, 1, '3 3', 0.7));
          texts.push(T(x + 2, rowY - 14, String(b.at), 6.6, COLORS.inkSoft, 'start', 700));
        } else {
          lines.push(L(x, rowY - 18, x, rowY + 18, COLORS.inkSoft, 1, '4 4', 0.65));
          texts.push(T(x + 4, rowY - 22, b.label, 9.5, COLORS.inkSoft, 'start', 600));
        }
      });
      if (compact) {
        texts.push(T(g.left, 15, '按 SRM 升序 · 每行 24 款 · 软底 = 酒色', 7.2, COLORS.faint, 'start', 500));
      } else {
        texts.push(T(g.left, 20, '96 款按色度 SRM 升序（同色度按品鉴票降序）· 每行 24 款 · 软底 = 同色度色块 · 半径 ∝ 品鉴票',
          10, COLORS.faint, 'start', 500));
      }
      out.spectrum = { lines: lines, rects: rects, texts: texts };
    })();

    // ---- recipe ----
    (function () {
      var g = recipeGeom(W, H, compact);
      var A = g.A, B = g.B, C = g.C;
      function tern(malt, hop, adj) {
        return [(malt * A[0] + hop * B[0] + adj * C[0]) / 100, (malt * A[1] + hop * B[1] + adj * C[1]) / 100];
      }
      var lines = [], rects = [], texts = [];
      lines.push(L(A[0], A[1], B[0], B[1], COLORS.inkSoft, 1.6));
      lines.push(L(B[0], B[1], C[0], C[1], COLORS.inkSoft, 1.6));
      lines.push(L(C[0], C[1], A[0], A[1], COLORS.inkSoft, 1.6));
      [20, 40, 60, 80].forEach(function (t) {
        var p1 = tern(100 - t, t, 0), p2 = tern(0, t, 100 - t);
        lines.push(L(p1[0], p1[1], p2[0], p2[1], COLORS.ruleDark, 1, '3 5', 0.6));
        var q1 = tern(t, 100 - t, 0), q2 = tern(t, 0, 100 - t);
        lines.push(L(q1[0], q1[1], q2[0], q2[1], COLORS.ruleDark, 1, '3 5', 0.6));
        var r1 = tern(100 - t, 0, t), r2 = tern(0, 100 - t, t);
        lines.push(L(r1[0], r1[1], r2[0], r2[1], COLORS.ruleDark, 1, '3 5', 0.6));
      });
      // 底边（酒花）刻度
      [20, 40, 60, 80].forEach(function (t) {
        var p = tern(100 - t, t, 0);
        texts.push(T(p[0], A[1] + (compact ? 12 : 15), String(t), compact ? 7.2 : 10, COLORS.muted, 'middle', 500));
      });
      // 左腰（麦芽）：malt 80/60/40/20 → 从 A 向 C
      [80, 60, 40, 20].forEach(function (m) {
        var p = tern(m, 0, 100 - m);
        texts.push(T(p[0] - (compact ? 6 : 9), p[1] + 3, String(m), compact ? 7.2 : 10, COLORS.muted, 'end', 500));
      });
      // 右腰（辅料）：adj 20/40/60/80 → 从 B 向 C
      [20, 40, 60, 80].forEach(function (a) {
        var p = tern(0, 100 - a, a);
        texts.push(T(p[0] + (compact ? 6 : 9), p[1] + 3, String(a), compact ? 7.2 : 10, COLORS.muted, 'start', 500));
      });
      if (compact) {
        texts.push(T(A[0], A[1] + 26, '麦芽', 8.5, COLORS.ink, 'middle', 700));
        texts.push(T(B[0], B[1] + 26, '酒花', 8.5, COLORS.ink, 'middle', 700));
        texts.push(T(C[0], C[1] - 10, '辅料', 8.5, COLORS.ink, 'middle', 700));
      } else {
        texts.push(T(A[0] - 4, A[1] + 28, '麦芽 100%', 11, COLORS.ink, 'end', 700));
        texts.push(T(B[0] + 4, B[1] + 28, '酒花 100%', 11, COLORS.ink, 'start', 700));
        texts.push(T(C[0], C[1] - 12, '辅料 100%', 11, COLORS.ink, 'middle', 700));
        texts.push(T(W / 2, A[1] + 30, '酒花 HOP % →', 10.5, COLORS.muted, 'middle', 600));
        var lm = tern(50, 0, 50), rm = tern(0, 50, 50);
        texts.push(T(lm[0] - 52, lm[1] + 4, '麦芽 MALT %', 10, COLORS.muted, 'end', 600));
        texts.push(T(rm[0] + 48, rm[1] + 4, '辅料 ADJ %', 10, COLORS.muted, 'start', 600));
        texts.push(T(W - 22, 22, '半径 ∝ 品鉴票 · 配方三项恒和 100%', 10, COLORS.faint, 'end', 500));
      }
      out.recipe = { lines: lines, rects: rects, texts: texts };
    })();

    // ---- axes ----
    (function () {
      var g = axesGeom(W, H, compact);
      var lines = [], rects = [], texts = [];
      DIMS.forEach(function (dim, i) {
        var x = g.axisX(i);
        lines.push(L(x, g.top, x, g.bottom, COLORS.inkSoft, 1.2));
        texts.push(T(x, g.top - (compact ? 22 : 28), compact ? dim.label.split(' ')[0] : dim.label,
          compact ? 8 : 11.5, COLORS.ink, 'middle', 700));
        dim.ticks.forEach(function (v) {
          var y = g.yFor(dim, v);
          lines.push(L(x - 3, y, x + 3, y, COLORS.inkSoft, 1));
          var label;
          if (dim.kind === 'int') label = fmtInt(v);
          else if (dim.kind === 'num1') label = fmt1(v);
          else label = String(v);
          texts.push(T(x - (compact ? 4 : 7), y + 3.2, label, compact ? 6.8 : 9.5, COLORS.muted, 'end', 500));
        });
      });
      if (!compact) {
        texts.push(T(g.x0, 22, '六轴：酒精度 % · 苦度 IBU · 色度 SRM · 原麦汁 °P · 盲评分 · 品鉴票（每款酒 = 1 条六顶点折线）',
          10, COLORS.faint, 'start', 500));
      }
      out.axes = { lines: lines, rects: rects, texts: texts };
    })();

    // ---- blind ----
    (function () {
      var g = blindGeom(W, H, compact);
      var lines = [], rects = [], texts = [];
      for (var i = 1; i < 6; i += 1) {
        var y = g.top + i * g.rowH;
        lines.push(L(g.left - (compact ? 4 : 8), y, g.right, y, COLORS.rule, 1, '2 5', 0.7));
      }
      [80, 85, 90, 95].forEach(function (v) {
        var x = g.xScore(v);
        lines.push(L(x, g.top - 2, x, g.bottom + 2, COLORS.ruleDark, 1, '3 5', 0.6));
        texts.push(T(x, g.bottom + (compact ? 12 : 16), String(v), compact ? 7.2 : 10, COLORS.muted, 'middle', 500));
      });
      var refX = g.refX();
      lines.push(L(refX, g.top - 2, refX, g.bottom + 2, COLORS.amberDeep, 1.5, '6 5', 0.9));
      texts.push(T(refX + (compact ? 4 : 7), g.top - (compact ? 7 : 9), '年度加权均分 ' + fmt1(REF_SCORE),
        compact ? 7.2 : 10, COLORS.amberDeep, 'start', 700));
      model.styleStats.forEach(function (st, si) {
        var cy = g.rowY(si);
        texts.push(T(g.left - (compact ? 8 : 10), cy - (compact ? 1 : 2), compact ? st.style + ' ' + st.count : st.style + ' × ' + st.count + ' 款',
          compact ? 8 : 12, COLORS.inkSoft, 'end', 700));
        texts.push(T(g.left - (compact ? 8 : 10), cy + (compact ? 9 : 12), '均分 ' + fmt1(st.meanScore),
          compact ? 7 : 9.6, COLORS.muted, 'end', 500));
      });
      if (compact) {
        texts.push(T(g.left, 15, 'x = 盲评分（76–100）· 半径 ∝ 品鉴票', 7.2, COLORS.faint, 'start', 500));
      } else {
        texts.push(T(g.left, 20, '行 = 风格 · x = 盲评分（76–100）· 半径 ∝ 品鉴票 · 虚线 = 年度加权均分 89.9',
          10, COLORS.faint, 'start', 500));
        texts.push(T((g.left + g.right) / 2, g.bottom + 34, '盲评分 SCORE →', 10.5, COLORS.muted, 'middle', 600));
      }
      out.blind = { lines: lines, rects: rects, texts: texts };
    })();

    return out;
  }

  // ---------------------------------------------------------------------
  // 视觉/动效常量（供 app 与导出）
  // ---------------------------------------------------------------------
  var api = {
    VIEWS: VIEWS, VIEW_LABELS: VIEW_LABELS, VIEW_NUMS: VIEW_NUMS, VIEW_SUBTITLES: VIEW_SUBTITLES, VIEW_HINTS: VIEW_HINTS,
    STYLE_ORDER: STYLE_ORDER, MONTH_LABELS: MONTH_LABELS, MONTH_SHORT: MONTH_SHORT,
    BREWERY_COLORS: BREWERY_COLORS, COLORS: COLORS, SRM_BUCKETS: SRM_BUCKETS, SRM_ZONES: SRM_ZONES, DIMS: DIMS,
    DURATION: DURATION, PLAY_MS: PLAY_MS, REDUCED_PLAY_MS: REDUCED_PLAY_MS,
    COMPACT_BREAKPOINT: COMPACT_BREAKPOINT, EXPORT_W: EXPORT_W, EXPORT_H: EXPORT_H,
    EXPORT_CHART_H: EXPORT_CHART_H, EXPORT_OFFSET_Y: EXPORT_OFFSET_Y,
    VOTES_MAX: VOTES_MAX, REF_VOTES: REF_VOTES, REF_SCORE: REF_SCORE,
    SCORE_MIN: SCORE_MIN, SCORE_MAX: SCORE_MAX, VOTES_MIN: VOTES_MIN, VOTES_MAX_DATA: VOTES_MAX_DATA,
    SRM_MIN: SRM_MIN, SRM_MAX: SRM_MAX, BLIND_MIN: BLIND_MIN, BLIND_MAX: BLIND_MAX,
    STORY_TITLE: STORY_TITLE, STORY_BRAND: STORY_BRAND,
    buildModel: buildModel, kpis: kpis, monthlyList: monthlyList, monthInsight: monthInsight,
    beerSummary: beerSummary, brewerySummary: brewerySummary,
    buildHash: buildHash, parseHash: parseHash,
    csvText: csvText, csvCell: csvCell, csvColumns: CSV_COLUMNS, tableRows: tableRows, tableHeaders: TABLE_HEADERS,
    layout: layout, statics: statics, hexVerts: hexVerts, polyD: polyD,
    markOpacity: markOpacity, isSelected: isSelected, radiusFor: radiusFor,
    round1: round1, halfUp: halfUp, fmtInt: fmtInt, fmt1: fmt1, f: f,
    srmColor: srmColor, srmZone: srmZone, nameOf: nameOf, joinNames: joinNames, extText: extText
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  global.StoryEngine = api;
})(typeof window !== 'undefined' ? window : globalThis);
