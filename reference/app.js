/* 北岭风书 · 2026 年度运行解剖 — 交互、连续变形过渡、导出与无障碍
 *
 * 设计要点：
 *   - 96 个「机位 × 月」标记是唯一图元；五种视图只改变目标几何（径向叶 / 散点 / 散点+折线 / 甘特条 / 热力格）
 *     与填充（机位色 / 尾流色阶），切换时连续插值，不重建 DOM。
 *   - 切换视图或月份时从当前插值帧连续过渡到目标布局（视图 600ms、月份 420ms、选中 260ms、点击 280ms）；
 *     中途再次切换从当前帧重入；收束后无残留 rAF。
 *   - 机位曲线（功率曲线视图）的 d 每帧由当前标记中心重算；尾流视图的填充色随过渡插值。
 *   - prefers-reduced-motion: reduce 时切换瞬时完成（0ms），播放仍每 1200ms 推进一个月。
 */
(function () {
  'use strict';

  var E = window.StoryEngine;
  var SVGNS = 'http://www.w3.org/2000/svg';
  var $ = function (sel, root) { return (root || document).querySelector(sel); };
  var $$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };

  var C = {
    bg: '#0a2427',
    text: '#f4efe2',
    text2: '#e2e8de',
    muted: '#9db5af',
    faint: '#6f8a86',
    amber: '#f2a65a',
    amber2: '#ffc77a',
    grid: 'rgba(244,239,226,0.08)',
    grid2: 'rgba(244,239,226,0.13)',
    band: 'rgba(242,166,90,0.10)',
    bandStroke: 'rgba(242,166,90,0.26)',
    ridgeFar: '#103a3d',
    ridgeNear: '#17494c',
    ridgeLine: 'rgba(140,205,195,0.50)'
  };
  var FONT_BODY = "'Noto Sans SC','Microsoft YaHei','PingFang SC','Hiragino Sans GB','Segoe UI',sans-serif";
  var FONT_DISPLAY = "'Noto Serif SC','Songti SC','STSong','SimSun','Source Han Serif SC',serif";
  var FONT_NUM = "'Bahnschrift','DIN Alternate','Segoe UI',system-ui,sans-serif";

  var model = null;
  var state = { view: 'ridge', month: 1, unit: '' };
  var reduced = false;
  var playing = false;
  var speed = 1;
  var timer = null;
  var W = 960;
  var H = 440;
  var compact = false;
  var cur = null;
  var anim = null;
  var animating = false;
  var toastTimer = null;
  var markEls = {};
  var lineEls = {};
  var legendEls = {};
  var tabEls = {};
  var monthEls = {};
  var dom = {};

  function f(n) { return (Math.round(n * 100) / 100).toString(); }
  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
  function hexToRgb(hex) {
    var h = String(hex || '').replace('#', '');
    if (h.length === 3) h = h[0] + h[0] + h[1] + h[1] + h[2] + h[2];
    var n = parseInt(h, 16);
    if (!isFinite(n)) return { r: 200, g: 200, b: 200 };
    return { r: (n >> 16) & 255, g: (n >> 8) & 255, b: n & 255 };
  }
  function toRgb(fill) {
    if (fill && typeof fill === 'object') return { r: fill.r, g: fill.g, b: fill.b };
    return hexToRgb(fill);
  }
  function rgbToHex(c) {
    function h(v) { var s = Math.max(0, Math.min(255, Math.round(v))).toString(16); return s.length < 2 ? '0' + s : s; }
    return '#' + h(c.r) + h(c.g) + h(c.b);
  }

  /* ------------------------------ 初始化 ------------------------------ */

  function init() {
    model = E.buildModel(window.STORY_DATA);
    state = E.parseHash(location.hash, model);
    reduced = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
    cacheDom();
    buildMarks();
    buildLines();
    buildBand();
    buildLegend();
    buildTable();
    fillKpis();
    measureAndRebuild();
    bindEvents();
    applyStateChrome();
    updatePlayButton();
    updateLive();
    document.body.dataset.ready = 'true';
  }

  function cacheDom() {
    dom.wrap = $('[data-testid="chart-wrap"]');
    dom.svg = $('#chart');
    dom.staticHost = $('#static-layers');
    dom.bandLayer = $('#band-layer');
    dom.lineLayer = $('#line-layer');
    dom.markLayer = $('#mark-layer');
    dom.labelLayer = $('#label-layer');
    dom.tooltip = $('[data-testid="tooltip"]');
    dom.title = $('[data-testid="chart-title"]');
    dom.eyebrow = $('[data-testid="view-eyebrow"]');
    dom.subtitle = $('[data-testid="view-subtitle"]');
    dom.hint = $('[data-testid="view-hint"]');
    dom.insight = $('[data-testid="insight"]');
    dom.live = $('[data-testid="live-status"]');
    dom.legend = $('[data-testid="legend"]');
    dom.unitDetail = $('[data-testid="unit-detail"]');
    dom.unitChip = $('[data-testid="unit-chip"]');
    dom.play = $('[data-testid="play-toggle"]');
    dom.speed = $('[data-testid="speed-select"]');
    dom.linkStatus = $('[data-testid="link-status"]');
    dom.toast = $('[data-testid="toast"]');
    dom.tableToggle = $('[data-testid="table-toggle"]');
    dom.tableWrap = $('[data-testid="data-table-wrap"]');
    dom.tableBody = $('[data-testid="table-body"]');
    dom.chartDesc = $('#chart-desc');
    dom.monthTotal = $('[data-testid="month-total"]');
    dom.monthChamp = $('[data-testid="month-champ"]');
    dom.monthWind = $('[data-testid="month-wind"]');
    dom.monthMaint = $('[data-testid="month-maint"]');
    dom.staticLayers = {};
    $$('[data-testid="view-tab"]').forEach(function (el) { tabEls[el.dataset.view] = el; });
    $$('[data-testid="month-btn"]').forEach(function (el) { monthEls[Number(el.dataset.month)] = el; });
  }

  /* ------------------------------ 静态层 ------------------------------ */

  function smoothPath(pts) {
    if (!pts || pts.length < 2) return '';
    var d = 'M' + f(pts[0][0]) + ' ' + f(pts[0][1]);
    for (var i = 0; i < pts.length - 1; i += 1) {
      var p0 = pts[Math.max(0, i - 1)];
      var p1 = pts[i];
      var p2 = pts[i + 1];
      var p3 = pts[Math.min(pts.length - 1, i + 2)];
      var c1x = p1[0] + (p2[0] - p0[0]) / 6;
      var c1y = p1[1] + (p2[1] - p0[1]) / 6;
      var c2x = p2[0] - (p3[0] - p1[0]) / 6;
      var c2y = p2[1] - (p3[1] - p1[1]) / 6;
      d += ' C' + f(c1x) + ' ' + f(c1y) + ' ' + f(c2x) + ' ' + f(c2y) + ' ' + f(p2[0]) + ' ' + f(p2[1]);
    }
    return d;
  }

  function staticMarkup(view, axes, opts) {
    var compact = !!opts.compact;
    var exp = !!opts.exportMode;
    var fsT = exp ? 12.5 : (compact ? 9.8 : 10.8);
    var fs = exp ? 13 : (compact ? 10 : 11);
    var fsL = exp ? 13.5 : (compact ? 10.4 : 11.8);
    var p = axes.plot;
    var out = [];
    function line(x1, y1, x2, y2, stroke, w, dash) {
      out.push('<line x1="' + f(x1) + '" y1="' + f(y1) + '" x2="' + f(x2) + '" y2="' + f(y2) + '" stroke="' + (stroke || C.grid) + '" stroke-width="' + (w || 1) + '"' + (dash ? ' stroke-dasharray="' + dash + '"' : '') + '/>');
    }
    function text(x, y, s, o) {
      o = o || {};
      out.push('<text x="' + f(x) + '" y="' + f(y) + '" fill="' + (o.fill || C.muted) + '" font-size="' + (o.size || fsT) + '"' +
        (o.anchor ? ' text-anchor="' + o.anchor + '"' : '') + (o.weight ? ' font-weight="' + o.weight + '"' : '') +
        (o.halo ? ' paint-order="stroke" stroke="' + C.bg + '" stroke-width="3" stroke-linejoin="round"' : '') +
        (o.opacity ? ' opacity="' + o.opacity + '"' : '') + '>' + esc(s) + '</text>');
    }
    function circle(cx, cy, r, o) {
      o = o || {};
      out.push('<circle cx="' + f(cx) + '" cy="' + f(cy) + '" r="' + f(r) + '" fill="' + (o.fill || 'none') + '"' +
        (o.stroke ? ' stroke="' + o.stroke + '" stroke-width="' + (o.width || 1) + '"' : '') + '/>');
    }
    function area(pts) {
      return smoothPath(pts) + ' L' + f(p.x1) + ' ' + f(p.y1) + ' L' + f(p.x0) + ' ' + f(p.y1) + ' Z';
    }

    if (view === 'ridge') {
      out.push('<path d="' + area(axes.farRidge) + '" fill="' + C.ridgeFar + '"/>');
      out.push('<path d="' + area(axes.ridge) + '" fill="' + C.ridgeNear + '"/>');
      out.push('<path d="' + smoothPath(axes.ridge) + '" fill="none" stroke="' + C.ridgeLine + '" stroke-width="1.2"/>');
      axes.hubs.forEach(function (h) {
        line(h.x, h.y, h.x, h.baseY, 'rgba(226,232,222,0.55)', 1.4);
        circle(h.x, h.y, 3.2, { fill: '#f4efe2' });
        circle(h.x, h.y, 1.5, { fill: C.bg });
        text(h.x, h.baseY + (compact ? 17 : 19), h.id + ' ' + h.name, { anchor: 'middle', fill: C.text2, size: compact ? 10.2 : 11.6, weight: '600' });
      });
      text(p.x0, p.y1 + (compact ? 18 : 26), axes.note, { fill: C.faint, size: fsT });
    } else if (view === 'rose') {
      axes.rings.forEach(function (ring) {
        circle(axes.cx, axes.cy, ring.r, { stroke: C.grid, width: 1 });
        var ang = 202.5 * Math.PI / 180;
        text(axes.cx + ring.r * Math.sin(ang) + 4, axes.cy - ring.r * Math.cos(ang) + 4, ring.label, { fill: C.muted, size: fsT - 0.6, anchor: 'start', halo: true });
      });
      axes.spokes.forEach(function (sp) {
        var ang = sp.angle * Math.PI / 180;
        var even = sp.index % 2 === 0;
        line(axes.cx, axes.cy, axes.cx + axes.rMax * Math.sin(ang), axes.cy - axes.rMax * Math.cos(ang), even ? C.grid2 : C.grid, 1);
      });
      axes.labels.forEach(function (l) {
        text(l.x, l.y + 4, l.dir, { anchor: 'middle', fill: C.muted, size: fsT + 0.4, weight: '600' });
      });
      circle(axes.cx, axes.cy, 2.6, { fill: C.amber });
      text(p.x0, p.y1 + (compact ? 18 : 26), axes.note, { fill: C.faint, size: fsT });
    } else if (view === 'curve') {
      axes.xTicks.forEach(function (t) {
        line(t.x, p.y0, t.x, p.y1, C.grid, 1);
        text(t.x, p.y1 + (compact ? 14 : 17), t.label, { anchor: 'middle' });
      });
      axes.yTicks.forEach(function (t) {
        line(p.x0, t.y, p.x1, t.y, C.grid, 1);
        text(p.x0 - 8, t.y + 4, t.label, { anchor: 'end' });
      });
      out.push('<path d="' + smoothPath(axes.theory) + '" fill="none" stroke="rgba(242,166,90,0.88)" stroke-width="1.7" stroke-dasharray="6 5"/>');
      text(axes.theoryLabel.x, axes.theoryLabel.y, '理论曲线', { anchor: 'end', fill: C.amber, size: fsT });
      text(p.x0, p.y0 - (compact ? 8 : 11), '容量系数（%）', { fill: C.muted, size: fs });
      text((p.x0 + p.x1) / 2, p.y1 + (compact ? 30 : 34), '平均风速（m/s）', { anchor: 'middle', fill: C.muted, size: fs });
      text(p.x1, p.y0 - (compact ? 8 : 11), axes.note, { anchor: 'end', fill: C.faint, size: fsT });
    } else if (view === 'maint') {
      for (var k = 0; k <= 12; k += 1) {
        var gx = p.x0 + k * axes.colW;
        line(gx, p.y0, gx, p.y1, C.grid, 1);
      }
      for (var r = 0; r <= 8; r += 1) {
        var gy = p.y0 + r * axes.rowH;
        line(p.x0, gy, p.x1, gy, C.grid, 1);
      }
      axes.months.forEach(function (m) { text(m.x, p.y0 - 9, m.label, { anchor: 'middle', fill: C.muted, size: fsT }); });
      axes.rows.forEach(function (row) {
        text(p.x0 - 8, row.y + 4, row.unit + ' ' + row.name, { anchor: 'end', fill: C.text2, size: fsT + 0.6, weight: '600' });
      });
      text(p.x0, p.y1 + (compact ? 18 : 26), axes.note, { fill: C.faint, size: fsT });
    } else if (view === 'wake') {
      axes.months.forEach(function (m) { text(m.x, p.y0 - 9, m.label, { anchor: 'middle', fill: C.muted, size: fsT }); });
      axes.rows.forEach(function (row) {
        text(p.x0 - 8, row.y + 4, row.unit + ' ' + row.name, { anchor: 'end', fill: C.text2, size: fsT + 0.6, weight: '600' });
      });
      if (compact) {
        text(p.x0, p.y1 + 18, axes.note, { fill: C.muted, size: fsT });
        var offsC = [0, 84, 168];
        axes.legend.forEach(function (it, i) {
          var row = Math.floor(i / 3);
          var x = p.x0 + offsC[i % 3];
          var y = p.y1 + 32 + row * 13;
          out.push('<rect x="' + f(x) + '" y="' + f(y - 9) + '" width="10" height="10" rx="2.5" fill="' + it.color + '"/>');
          text(x + 14, y, it.label, { fill: C.text2, size: fsT - 0.4 });
        });
      } else {
        text(p.x0, p.y1 + 26, axes.note, { fill: C.muted, size: fsT });
        var offs = [0, 58, 116, 174, 232, 300];
        axes.legend.forEach(function (it, i) {
          var x = p.x0 + 100 + offs[i];
          out.push('<rect x="' + f(x) + '" y="' + f(p.y1 + 16) + '" width="11" height="11" rx="2.5" fill="' + it.color + '"/>');
          text(x + 16, p.y1 + 26, it.label, { fill: C.text2, size: fsT - 0.3 });
        });
      }
    }
    return out.join('');
  }

  function buildStaticLayers() {
    dom.staticHost.innerHTML = '';
    dom.staticLayers = {};
    E.VIEWS.forEach(function (v) {
      var lay = E.layout(model, { view: v, month: state.month, unit: state.unit }, W, H, { compact: compact });
      var g = document.createElementNS(SVGNS, 'g');
      g.setAttribute('class', 'static-layer');
      g.setAttribute('data-view', v);
      g.setAttribute('data-testid', 'static-' + v);
      g.innerHTML = staticMarkup(v, lay.axes, { compact: compact, exportMode: false });
      dom.staticHost.appendChild(g);
      dom.staticLayers[v] = g;
    });
  }

  /* ------------------------------ 图元 ------------------------------ */

  function buildMarks() {
    dom.markLayer.innerHTML = '';
    markEls = {};
    model.turbines.forEach(function (t) {
      model.months.forEach(function (mo) {
        var key = t.id + '-' + mo.month;
        var el = document.createElementNS(SVGNS, 'path');
        el.setAttribute('class', 'mark');
        el.setAttribute('data-testid', 'mark');
        el.setAttribute('data-unit', t.id);
        el.setAttribute('data-month', String(mo.month));
        el.setAttribute('data-key', key);
        el.setAttribute('data-rot', '0');
        el.setAttribute('fill', t.color);
        el.setAttribute('stroke', 'none');
        el.setAttribute('stroke-width', '0');
        el.setAttribute('aria-hidden', 'true');
        el.addEventListener('pointerenter', onMarkEnter);
        el.addEventListener('pointermove', onMarkMove);
        el.addEventListener('pointerleave', onMarkLeave);
        el.addEventListener('click', onMarkClick);
        dom.markLayer.appendChild(el);
        markEls[key] = el;
      });
    });
  }

  function buildLines() {
    dom.lineLayer.innerHTML = '';
    lineEls = {};
    model.turbines.forEach(function (t) {
      var el = document.createElementNS(SVGNS, 'path');
      el.setAttribute('class', 'unit-line');
      el.setAttribute('data-testid', 'unit-line');
      el.setAttribute('data-unit', t.id);
      el.setAttribute('fill', 'none');
      el.setAttribute('stroke', t.color);
      el.setAttribute('stroke-linecap', 'round');
      el.setAttribute('stroke-linejoin', 'round');
      el.setAttribute('aria-hidden', 'true');
      dom.lineLayer.appendChild(el);
      lineEls[t.id] = el;
    });
  }

  function buildBand() {
    dom.bandLayer.innerHTML = '';
    var rect = document.createElementNS(SVGNS, 'rect');
    rect.setAttribute('class', 'month-band');
    rect.setAttribute('data-testid', 'month-band');
    rect.setAttribute('rx', '10');
    rect.setAttribute('fill', C.band);
    rect.setAttribute('stroke', C.bandStroke);
    rect.setAttribute('stroke-width', '1');
    rect.setAttribute('aria-hidden', 'true');
    dom.bandLayer.appendChild(rect);
    dom.band = rect;
  }

  function buildLegend() {
    dom.legend.innerHTML = '';
    legendEls = {};
    model.legendOrder.forEach(function (uid) {
      var t = model.turbineById[uid];
      var a = model.annual[uid];
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'legend-item';
      btn.setAttribute('data-testid', 'legend-item');
      btn.setAttribute('data-unit', uid);
      btn.setAttribute('aria-pressed', 'false');
      btn.innerHTML = '<span class="swatch" data-unit="' + uid + '" aria-hidden="true"></span>' +
        '<span class="legend-name">' + esc(uid + ' ' + t.name) + '</span>' +
        '<span class="legend-rank">#' + a.rank + '</span>' +
        '<span class="legend-val">' + E.fmt1(a.gen) + '</span>';
      btn.title = uid + ' ' + t.name + ' · 年发电量 ' + E.fmt1(a.gen) + ' MWh · 年度第 ' + a.rank + ' 名';
      btn.addEventListener('click', function () { toggleUnit(uid); });
      dom.legend.appendChild(btn);
      legendEls[uid] = btn;
    });
  }

  function buildTable() {
    var rows = [];
    model.months.forEach(function (mo) {
      model.monthly[mo.month].rankOrder.forEach(function (row) {
        rows.push('<tr data-unit="' + row.unit + '" data-month="' + row.month + '" data-rank="' + row.rank + '" data-key="' + row.key + '">' +
          '<td class="td-unit">' + row.unit + '</td><td class="td-name">' + esc(row.unitInfo.name) + '</td>' +
          '<td>' + row.month + '月</td><td class="num">' + E.fmt1(row.gen) + '</td><td class="num">' + E.fmtWind(row.wind) + '</td>' +
          '<td>' + row.dir + '</td><td class="num">' + row.cf.toFixed(1) + '</td><td class="num">' + E.fmt1(row.eq) + '</td>' +
          '<td class="num">' + E.fmt1(row.avail) + '</td><td class="num">' + row.av.toFixed(1) + '</td>' +
          '<td class="num">' + E.fmt1(row.wake) + '</td><td class="num">' + row.wk.toFixed(1) + '</td>' +
          '<td class="num td-rank">' + row.rank + '</td><td class="num">' + row.md + '</td></tr>');
      });
    });
    dom.tableBody.innerHTML = rows.join('');
  }

  function fillKpis() {
    var t = model.totals;
    var yr = model.year;
    var champId = model.legendOrder[0];
    var runnerId = model.legendOrder[1];
    var champ = model.turbineById[champId];
    var lead = (model.annual[champId].gen10 - model.annual[runnerId].gen10) / 10;
    $('[data-testid="kpi-total-gen"]').textContent = E.fmt1(t.gen);
    $('[data-testid="kpi-total-gen-sub"]').textContent = 'MWh · 年等效小时 ' + E.fmt1(t.eq) + ' h';
    $('[data-testid="kpi-cf"]').textContent = E.fmtPct(t.cf);
    $('[data-testid="kpi-cf-sub"]').textContent = '装机 32.0 MW · 8 × 4.0 MW';
    $('[data-testid="kpi-avail"]').textContent = E.fmtPct(t.av);
    $('[data-testid="kpi-avail-sub"]').textContent = '非计划停机 ' + E.fmt1(t.outage) + ' h';
    $('[data-testid="kpi-wake"]').textContent = E.fmtPct(t.wk);
    $('[data-testid="kpi-wake-sub"]').textContent = '尾流损失 ' + E.fmt1(t.wake) + ' MWh';
    $('[data-testid="kpi-champion"]').textContent = champId + ' ' + champ.name;
    $('[data-testid="kpi-champion-sub"]').textContent = E.fmt1(model.annual[champId].gen) + ' MWh · 领先 ' + E.fmt1(lead) + ' MWh';
    $('[data-testid="kpi-maint"]').textContent = t.maint + ' 天';
    $('[data-testid="kpi-maint-sub"]').textContent = t.windows + ' 个窗口 · 最长 ' + yr.maxWindow + ' 天';
  }

  /* ------------------------------ 布局与动画 ------------------------------ */

  function measureAndRebuild() {
    if (anim && anim.raf) cancelAnimationFrame(anim.raf);
    anim = null;
    animating = false;
    document.body.dataset.animating = 'false';
    var w = Math.round(dom.wrap.clientWidth || 960);
    if (w < 280) w = 280;
    W = w;
    compact = W < E.COMPACT_BREAKPOINT;
    H = compact ? 380 : 440;
    dom.svg.setAttribute('width', W);
    dom.svg.setAttribute('height', H);
    dom.svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
    buildStaticLayers();
    var target = computeLayout();
    cur = cloneAnim(target);
    applyCur();
  }

  function computeLayout() {
    return E.layout(model, state, W, H, { compact: compact });
  }

  function cloneAnim(layout) {
    var out = { marks: {}, band: {}, lineOpacity: {}, lineWidth: {}, viewOpacity: {} };
    Object.keys(layout.marks).forEach(function (k) {
      var m = layout.marks[k];
      out.marks[k] = {
        x: m.x, y: m.y, w: m.w, h: m.h, r: m.r, rot: m.rot || 0,
        opacity: m.opacity, fill: toRgb(m.fill)
      };
    });
    out.band = { x: layout.band.x, y: layout.band.y, w: layout.band.w, h: layout.band.h, opacity: layout.band.opacity };
    model.turbineOrder.forEach(function (uid) {
      out.lineOpacity[uid] = layout.lineOpacity[uid];
      out.lineWidth[uid] = layout.lineWidth[uid];
    });
    E.VIEWS.forEach(function (v) { out.viewOpacity[v] = layout.viewOpacity[v]; });
    return out;
  }

  function lerp(a, b, t) { return a + (b - a) * t; }

  function lerpAnim(a, b, t) {
    var out = { marks: {}, band: {}, lineOpacity: {}, lineWidth: {}, viewOpacity: {} };
    Object.keys(b.marks).forEach(function (k) {
      var m0 = a.marks[k] || b.marks[k];
      var m1 = b.marks[k];
      out.marks[k] = {
        x: lerp(m0.x, m1.x, t), y: lerp(m0.y, m1.y, t), w: lerp(m0.w, m1.w, t),
        h: lerp(m0.h, m1.h, t), r: lerp(m0.r, m1.r, t), rot: lerp(m0.rot, m1.rot, t),
        opacity: lerp(m0.opacity, m1.opacity, t),
        fill: { r: lerp(m0.fill.r, m1.fill.r, t), g: lerp(m0.fill.g, m1.fill.g, t), b: lerp(m0.fill.b, m1.fill.b, t) }
      };
    });
    ['x', 'y', 'w', 'h', 'opacity'].forEach(function (k) {
      out.band[k] = lerp(a.band[k], b.band[k], t);
    });
    model.turbineOrder.forEach(function (uid) {
      out.lineOpacity[uid] = lerp(a.lineOpacity[uid], b.lineOpacity[uid], t);
      out.lineWidth[uid] = lerp(a.lineWidth[uid], b.lineWidth[uid], t);
    });
    E.VIEWS.forEach(function (v) { out.viewOpacity[v] = lerp(a.viewOpacity[v], b.viewOpacity[v], t); });
    return out;
  }

  function applyCur() {
    var c = cur;
    if (!c) return;
    E.VIEWS.forEach(function (v) {
      var g = dom.staticLayers[v];
      if (g) g.setAttribute('opacity', f(c.viewOpacity[v]));
    });
    Object.keys(markEls).forEach(function (key) {
      var el = markEls[key];
      var m = c.marks[key];
      if (!m) return;
      var unit = el.getAttribute('data-unit');
      var sel = state.unit === unit;
      el.setAttribute('d', E.markPath(m.x, m.y, m.w, m.h, m.r, m.rot));
      el.setAttribute('opacity', f(m.opacity));
      el.setAttribute('fill', rgbToHex(m.fill));
      el.setAttribute('data-x', f(m.x));
      el.setAttribute('data-y', f(m.y));
      el.setAttribute('data-w', f(m.w));
      el.setAttribute('data-h', f(m.h));
      el.setAttribute('data-r', f(m.r));
      el.setAttribute('data-rot', f(m.rot));
      el.setAttribute('data-cx', f(m.x + m.w / 2));
      el.setAttribute('data-cy', f(m.y + m.h / 2));
      el.setAttribute('data-opacity', f(m.opacity));
      el.setAttribute('data-visible', m.opacity > 0.01 ? 'true' : 'false');
      el.setAttribute('data-selected', sel ? 'true' : 'false');
      el.setAttribute('stroke', sel ? '#ffffff' : 'none');
      el.setAttribute('stroke-width', sel ? (compact ? '2' : '2.4') : '0');
    });
    model.turbineOrder.forEach(function (uid) {
      var el = lineEls[uid];
      if (!el) return;
      var keys = E.unitLineKeys(model, uid);
      var pts = keys.map(function (k) {
        var m = c.marks[k];
        return { x: m.x + m.w / 2, y: m.y + m.h / 2 };
      });
      el.setAttribute('d', pts.length ? 'M' + pts.map(function (pt) { return f(pt.x) + ' ' + f(pt.y); }).join(' L ') : '');
      el.setAttribute('opacity', f(c.lineOpacity[uid]));
      el.setAttribute('stroke-width', f(c.lineWidth[uid]));
      el.setAttribute('data-visible', c.lineOpacity[uid] > 0.5 ? 'true' : 'false');
      el.setAttribute('data-points', String(keys.length));
    });
    if (dom.band) {
      dom.band.setAttribute('x', f(c.band.x));
      dom.band.setAttribute('y', f(c.band.y));
      dom.band.setAttribute('width', f(c.band.w));
      dom.band.setAttribute('height', f(c.band.h));
      dom.band.setAttribute('opacity', f(c.band.opacity));
      dom.band.setAttribute('data-opacity', f(c.band.opacity));
      dom.band.setAttribute('data-visible', c.band.opacity > 0.5 ? 'true' : 'false');
    }
  }

  function startAnim(from, to, duration) {
    if (anim && anim.raf) cancelAnimationFrame(anim.raf);
    anim = null;
    if (duration <= 0) {
      cur = to;
      animating = false;
      document.body.dataset.animating = 'false';
      applyCur();
      updateLive();
      return;
    }
    animating = true;
    document.body.dataset.animating = 'true';
    var t0 = (window.performance && performance.now) ? performance.now() : Date.now();
    function frame(now) {
      var t = Math.min(1, Math.max(0, (now - t0) / duration));
      var e = 1 - Math.pow(1 - t, 3);
      cur = lerpAnim(from, to, e);
      applyCur();
      if (t < 1) {
        anim.raf = requestAnimationFrame(frame);
      } else {
        cur = to;
        anim = null;
        animating = false;
        document.body.dataset.animating = 'false';
        applyCur();
        updateLive();
      }
    }
    anim = { raf: requestAnimationFrame(frame) };
  }

  function setState(patch, opts) {
    opts = opts || {};
    var prev = state;
    var next = Object.assign({}, state, patch);
    if (next.view === prev.view && next.month === prev.month && next.unit === prev.unit) return;
    state = next;
    applyStateChrome();
    if (playing && !opts.fromPlay && (next.month !== prev.month || next.view !== prev.view)) rescheduleTick();
    var target = computeLayout();
    var targetAnim = cloneAnim(target);
    var fromAnim = cloneAnim(cur);
    var dur = reduced ? 0 : (opts.duration != null ? opts.duration
      : (next.view !== prev.view ? E.DURATION : (next.month !== prev.month ? E.MONTH_DURATION : E.UNIT_DURATION)));
    startAnim(fromAnim, targetAnim, dur);
  }

  /* ------------------------------ 文案与状态 ------------------------------ */

  function applyStateChrome() {
    document.body.dataset.view = state.view;
    document.body.dataset.month = String(state.month);
    document.body.dataset.unit = state.unit || '';
    E.VIEWS.forEach(function (v) {
      var el = tabEls[v];
      if (!el) return;
      var on = v === state.view;
      el.setAttribute('aria-selected', on ? 'true' : 'false');
      el.setAttribute('tabindex', on ? '0' : '-1');
      el.classList.toggle('is-active', on);
    });
    model.months.forEach(function (mo) {
      var el = monthEls[mo.month];
      if (!el) return;
      var on = mo.month === state.month;
      el.setAttribute('aria-checked', on ? 'true' : 'false');
      el.setAttribute('tabindex', on ? '0' : '-1');
      el.classList.toggle('is-active', on);
    });
    updateLegend();
    updateReadouts();
    updateHash();
  }

  function updateLegend() {
    model.legendOrder.forEach(function (uid) {
      var el = legendEls[uid];
      if (!el) return;
      var on = state.unit === uid;
      el.setAttribute('aria-pressed', on ? 'true' : 'false');
      el.classList.toggle('is-active', on);
    });
  }

  function updateReadouts() {
    var mo = model.monthly[state.month];
    var idx = E.VIEWS.indexOf(state.view);
    dom.eyebrow.textContent = '视图 ' + (idx + 1) + ' / 5';
    dom.title.textContent = E.VIEW_LABELS[state.view] + ' · ' + state.month + '月';
    dom.subtitle.textContent = E.VIEW_SUBTITLES[state.view];
    dom.hint.textContent = E.VIEW_HINTS[state.view];
    var text = E.insight(model, state);
    dom.insight.textContent = text;
    if (dom.chartDesc) dom.chartDesc.textContent = '当前：' + E.VIEW_LABELS[state.view] + '，' + state.month + '月。' + text + ' ' + E.VIEW_HINTS[state.view];
    dom.monthTotal.textContent = E.fmt1(mo.total) + ' MWh';
    dom.monthChamp.textContent = mo.champ.unit + ' ' + mo.champ.unitInfo.name + ' ' + E.fmt1(mo.champ.gen) + ' MWh';
    dom.monthWind.textContent = E.fmtWind(mo.avgWind) + ' m/s';
    dom.monthMaint.textContent = mo.maintDays + ' 天 / ' + mo.maintWindows + ' 窗';
    updateUnitDetail();
    updateLive();
  }

  function updateUnitDetail() {
    var uid = state.unit || model.legendOrder[0];
    var s = E.unitSummary(model, uid);
    if (!s) return;
    var a = s.annual;
    var t = s.unit;
    dom.unitDetail.dataset.unit = uid;
    dom.unitChip.textContent = state.unit ? '已选中' : '年度冠军';
    var maintText;
    if (s.zeroMaint) {
      maintText = '0 天 · 质保期免计划检修';
    } else {
      maintText = a.maint + ' 天 / ' + a.windows + ' 窗（' + s.windows.map(function (w) { return w.month + '月 ' + w.days + ' 天'; }).join('、') + '）';
    }
    dom.unitDetail.innerHTML =
      '<div class="unit-head"><span class="swatch" data-unit="' + t.id + '" aria-hidden="true"></span>' +
      '<b>' + esc(t.id + ' ' + t.name) + '</b>' +
      '<span class="unit-meta">海拔 ' + E.fmtInt(t.altitude_m) + ' m · ' + esc(t.commissioned) + ' 投运</span></div>' +
      (t.note ? '<p class="unit-note">' + esc(t.note) + '</p>' : '') +
      '<dl class="unit-stats">' +
      '<div><dt>年发电量</dt><dd>' + E.fmt1(a.gen) + ' MWh</dd></div>' +
      '<div><dt>年度名次</dt><dd>第 ' + a.rank + ' 名</dd></div>' +
      '<div><dt>年等效小时</dt><dd>' + E.fmt1(a.eq) + ' h</dd></div>' +
      '<div><dt>平均容量系数</dt><dd>' + E.fmtPct(a.cf) + '</dd></div>' +
      '<div><dt>平均可利用率</dt><dd>' + E.fmtPct(a.av) + '</dd></div>' +
      '<div><dt>平均尾流损失率</dt><dd>' + E.fmtPct(a.wk) + '</dd></div>' +
      '<div><dt>最高月</dt><dd>' + a.best.month + '月 ' + E.fmt1(a.best.gen) + ' MWh</dd></div>' +
      '<div><dt>最低月</dt><dd>' + a.worst.month + '月 ' + E.fmt1(a.worst.gen) + ' MWh</dd></div>' +
      '<div class="wide"><dt>计划检修</dt><dd>' + esc(maintText) + '</dd></div>' +
      '</dl>';
  }

  function updateLive() {
    if (!dom.live) return;
    var text = '当前：' + E.VIEW_LABELS[state.view] + ' · ' + state.month + '月' +
      (state.unit ? ' · 已选中 ' + state.unit + ' ' + model.turbineById[state.unit].name : '');
    dom.live.textContent = text;
  }

  function updateHash() {
    var h = E.buildHash(state);
    if (location.hash !== h) {
      try { history.replaceState(null, '', h); } catch (e) { location.hash = h; }
    }
  }

  function setStatus(msg) {
    if (dom.linkStatus) dom.linkStatus.textContent = msg;
  }

  function showToast(msg) {
    if (!dom.toast) return;
    dom.toast.textContent = msg;
    dom.toast.hidden = false;
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { dom.toast.hidden = true; toastTimer = null; }, 2000);
  }

  /* ------------------------------ 交互 ------------------------------ */

  function toggleUnit(uid) {
    setState({ unit: state.unit === uid ? '' : uid }, { duration: reduced ? 0 : E.UNIT_DURATION });
  }

  function setMonth(month) {
    var n = model.months.length;
    var m = ((month - 1 + n) % n) + 1;
    if (m === state.month) return;
    setState({ month: m }, { duration: reduced ? 0 : E.MONTH_DURATION });
  }

  function setView(view) {
    if (view === state.view) return;
    setState({ view: view }, { duration: reduced ? 0 : E.DURATION });
  }

  function updatePlayButton() {
    if (!dom.play) return;
    dom.play.textContent = playing ? '⏸ 暂停' : '▶ 播放';
    dom.play.setAttribute('aria-pressed', playing ? 'true' : 'false');
    dom.play.classList.toggle('is-playing', playing);
    document.body.dataset.playing = playing ? 'true' : 'false';
  }

  function clearTick() {
    if (timer) { clearTimeout(timer); timer = null; }
  }

  function scheduleTick() {
    clearTick();
    if (!playing) return;
    var interval = reduced ? 1200 : Math.round(1600 / speed);
    timer = setTimeout(function () {
      timer = null;
      if (!playing) return;
      var nextMonth = (state.month % model.months.length) + 1;
      setState({ month: nextMonth }, { duration: reduced ? 0 : E.MONTH_DURATION, fromPlay: true });
      scheduleTick();
    }, interval);
  }

  function rescheduleTick() {
    if (playing) scheduleTick();
  }

  function togglePlay() {
    playing = !playing;
    updatePlayButton();
    if (playing) scheduleTick(); else clearTick();
  }

  function onMarkEnter(ev) { showTooltip(ev.currentTarget.dataset.key, ev); }
  function onMarkMove(ev) { positionTooltip(ev); }
  function onMarkLeave() { hideTooltip(); }
  function onMarkClick(ev) {
    ev.stopPropagation();
    var key = ev.currentTarget.dataset.key;
    var row = model.rowByKey[key];
    if (!row) return;
    hideTooltip();
    if (state.unit === row.unit && state.month === row.month) {
      setState({ unit: '' }, { duration: reduced ? 0 : 240 });
    } else {
      setState({ unit: row.unit, month: row.month }, { duration: reduced ? 0 : E.CLICK_DURATION });
    }
  }

  function tooltipHtml(key) {
    var row = model.rowByKey[key];
    if (!row) return '';
    return '<b>' + row.unit + ' ' + esc(row.unitInfo.name) + '</b> · ' + row.month + '月<br>' +
      '发电量 <b>' + E.fmt1(row.gen) + ' MWh</b> · 容量系数 ' + E.fmtPct(row.cf) + ' · 月度名次 #' + row.rank + '<br>' +
      '风速 ' + E.fmtWind(row.wind) + ' m/s · 主导风向 ' + row.dir + ' · 可利用率 ' + E.fmtPct(row.av) + '<br>' +
      '尾流损失率 ' + E.fmtPct(row.wk) + ' · 检修 ' + row.md + ' 天' + (row.md > 0 ? '（' + row.ms + ' 日起）' : '');
  }

  function showTooltip(key, ev) {
    if (!dom.tooltip) return;
    var html = tooltipHtml(key);
    if (!html) return;
    dom.tooltip.innerHTML = html;
    dom.tooltip.hidden = false;
    positionTooltip(ev);
  }

  function positionTooltip(ev) {
    if (!dom.tooltip || dom.tooltip.hidden) return;
    var rect = dom.wrap.getBoundingClientRect();
    var tw = dom.tooltip.offsetWidth || 220;
    var th = dom.tooltip.offsetHeight || 70;
    var x = ev.clientX - rect.left + 14;
    var y = ev.clientY - rect.top + 14;
    x = Math.max(6, Math.min(x, rect.width - tw - 6));
    y = Math.max(6, Math.min(y, rect.height - th - 6));
    dom.tooltip.style.left = x + 'px';
    dom.tooltip.style.top = y + 'px';
  }

  function hideTooltip() {
    if (dom.tooltip) dom.tooltip.hidden = true;
  }

  function copyLink() {
    var url = location.href;
    function ok() { setStatus('链接已复制：' + url); showToast('链接已复制'); }
    function fail() { setStatus('复制失败，请手动复制地址栏链接'); showToast('复制失败，请手动复制地址栏链接'); }
    function fallback() {
      try {
        var ta = document.createElement('textarea');
        ta.value = url;
        ta.setAttribute('readonly', '');
        ta.style.position = 'fixed';
        ta.style.left = '-9999px';
        ta.style.top = '0';
        document.body.appendChild(ta);
        ta.select();
        var okc = false;
        try { okc = document.execCommand('copy'); } catch (e) { okc = false; }
        document.body.removeChild(ta);
        if (okc) ok(); else fail();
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
    setTimeout(function () { URL.revokeObjectURL(url); }, 2000);
  }

  function csvCell(v) {
    return '"' + String(v).replace(/"/g, '""') + '"';
  }

  function buildCsv() {
    var cols = ['机位', '名称', '月份', '发电量(MWh)', '平均风速(m/s)', '主导风向', '容量系数(%)', '等效满发小时(h)',
      '可用小时(h)', '可利用率(%)', '尾流损失电量(MWh)', '尾流损失率(%)', '月度名次', '检修天数'];
    var lines = [cols.map(csvCell).join(',')];
    model.months.forEach(function (mo) {
      model.monthly[mo.month].rankOrder.forEach(function (row) {
        var cells = [
          row.unit, row.unitInfo.name, row.month + '月', row.gen.toFixed(1), row.wind.toFixed(1), row.dir,
          row.cf.toFixed(1), row.eq.toFixed(1), row.avail.toFixed(1), row.av.toFixed(1),
          row.wake.toFixed(1), row.wk.toFixed(1), String(row.rank), String(row.md)
        ];
        lines.push(cells.map(csvCell).join(','));
      });
    });
    return '\uFEFF' + lines.join('\r\n') + '\r\n';
  }

  function buildExportSvg() {
    var EW = E.EXPORT_W;
    var EH = E.EXPORT_H;
    var lay = E.layout(model, state, EW, EH, { compact: false, padTop: 112, padBottom: 72 });
    var label = E.VIEW_LABELS[state.view];
    var out = [];
    out.push('<?xml version="1.0" encoding="UTF-8"?>');
    out.push('<svg xmlns="http://www.w3.org/2000/svg" width="' + EW + '" height="' + EH + '" viewBox="0 0 ' + EW + ' ' + EH + '" role="img" aria-labelledby="exp-title exp-desc">');
    out.push('<title id="exp-title">' + esc(E.STORY_TITLE + ' · ' + label + ' · ' + state.month + '月') + '</title>');
    out.push('<desc id="exp-desc">' + esc('岚岭能源北岭风电场（虚构）2026 运行样本：8 台风机 × 12 个月。' + E.VIEW_SUBTITLES[state.view] + '。' + E.insight(model, state)) + '</desc>');
    out.push('<rect width="' + EW + '" height="' + EH + '" fill="' + C.bg + '"/>');
    out.push('<g font-family="' + FONT_BODY + '" fill="' + C.text + '">');
    out.push('<text x="44" y="48" fill="' + C.amber + '" font-size="13" letter-spacing="2">' + esc(E.STORY_BRAND + ' · 运行值班室') + '</text>');
    out.push('<text x="44" y="92" fill="' + C.text + '" font-size="34" font-family="' + FONT_DISPLAY + '" font-weight="700">' + esc(E.STORY_TITLE) + '</text>');
    out.push('<text x="44" y="120" fill="' + C.muted + '" font-size="13">' + esc(label + ' · ' + state.month + '月｜' + E.VIEW_SUBTITLES[state.view] + '｜' + E.VIEW_HINTS[state.view]) + '</text>');
    out.push('<text x="1156" y="48" fill="' + C.muted + '" font-size="12" text-anchor="end">8 台 × 12 月 · 单位：MWh</text>');
    out.push('<line x1="44" y1="136" x2="1156" y2="136" stroke="rgba(242,166,90,0.35)"/>');
    if (lay.band.opacity > 0.001) {
      out.push('<rect x="' + f(lay.band.x) + '" y="' + f(lay.band.y) + '" width="' + f(lay.band.w) + '" height="' + f(lay.band.h) + '" rx="10" fill="' + C.band + '" stroke="' + C.bandStroke + '" stroke-width="1" opacity="' + f(lay.band.opacity) + '"/>');
    }
    out.push(staticMarkup(state.view, lay.axes, { compact: false, exportMode: true }));
    model.turbineOrder.forEach(function (uid) {
      if (lay.lineOpacity[uid] <= 0.001) return;
      var keys = E.unitLineKeys(model, uid);
      var pts = keys.map(function (k) { var m = lay.marks[k]; return { x: m.x + m.w / 2, y: m.y + m.h / 2 }; });
      out.push('<path d="' + (pts.length ? 'M' + pts.map(function (pt) { return f(pt.x) + ' ' + f(pt.y); }).join(' L ') : '') +
        '" fill="none" stroke="' + model.turbineById[uid].color + '" stroke-width="' + f(lay.lineWidth[uid]) +
        '" stroke-linecap="round" stroke-linejoin="round" opacity="' + f(lay.lineOpacity[uid]) +
        '" data-testid="unit-line" data-unit="' + uid + '" data-points="' + keys.length + '"/>');
    });
    Object.keys(lay.marks).forEach(function (key) {
      var m = lay.marks[key];
      if (m.opacity <= 0.001) return;
      var row = model.rowByKey[key];
      var sel = state.unit === row.unit;
      out.push('<path d="' + E.markPath(m.x, m.y, m.w, m.h, m.r, m.rot) + '" fill="' + m.fill + '" opacity="' + f(m.opacity) + '"' +
        (sel ? ' stroke="#ffffff" stroke-width="2.4"' : '') +
        ' data-testid="mark" data-unit="' + row.unit + '" data-month="' + row.month + '" data-key="' + key + '"' +
        ' data-x="' + f(m.x) + '" data-y="' + f(m.y) + '" data-w="' + f(m.w) + '" data-h="' + f(m.h) + '" data-r="' + f(m.r) +
        '" data-rot="' + f(m.rot) + '"/>');
    });
    out.push('<g font-size="12">');
    model.legendOrder.forEach(function (uid, i) {
      var t = model.turbineById[uid];
      var x = 44 + i * 140;
      out.push('<rect x="' + x + '" y="779" width="10" height="10" rx="2.5" fill="' + t.color + '"/><text x="' + (x + 15) + '" y="788" fill="' + C.text + '">' + esc(uid + ' ' + t.name) + '</text>');
    });
    out.push('</g>');
    out.push('<text x="44" y="824" fill="' + C.muted + '" font-size="10.5">' + esc(E.SOURCE_LINE) + '</text>');
    out.push('<text x="1156" y="824" fill="' + C.muted + '" font-size="10.5" text-anchor="end">MIT · 岚岭能源（虚构）</text>');
    out.push('</g>');
    out.push('</svg>');
    return out.join('\n');
  }

  function exportSvg() {
    var name = 'beiling-wind-2026-' + state.view + '-m' + state.month + '.svg';
    download(name, buildExportSvg(), 'image/svg+xml;charset=utf-8');
    setStatus('已导出当前视图：' + name);
    showToast('已导出 ' + name);
  }

  function exportCsv() {
    var name = 'beiling-wind-2026-unit-months.csv';
    download(name, buildCsv(), 'text/csv;charset=utf-8');
    setStatus('已导出数据表：' + name);
    showToast('已导出 ' + name);
  }

  /* ------------------------------ 事件 ------------------------------ */

  function bindEvents() {
    Object.keys(tabEls).forEach(function (v) {
      tabEls[v].addEventListener('click', function () { setView(v); });
    });
    var tabsEl = $('[data-testid="view-tabs"]');
    tabsEl.addEventListener('keydown', function (ev) {
      var t = ev.target.closest ? ev.target.closest('[role="tab"]') : null;
      if (!t) return;
      var idx = E.VIEWS.indexOf(t.dataset.view);
      var next = null;
      if (ev.key === 'ArrowRight' || ev.key === 'ArrowDown') next = (idx + 1) % E.VIEWS.length;
      else if (ev.key === 'ArrowLeft' || ev.key === 'ArrowUp') next = (idx - 1 + E.VIEWS.length) % E.VIEWS.length;
      else if (ev.key === 'Home') next = 0;
      else if (ev.key === 'End') next = E.VIEWS.length - 1;
      if (next == null) return;
      ev.preventDefault();
      var v = E.VIEWS[next];
      setView(v);
      if (tabEls[v]) tabEls[v].focus();
    });

    model.months.forEach(function (mo) {
      monthEls[mo.month].addEventListener('click', function () { setMonth(mo.month); });
    });
    var monthGroup = $('[data-testid="month-group"]');
    monthGroup.addEventListener('keydown', function (ev) {
      var t = ev.target.closest ? ev.target.closest('[role="radio"]') : null;
      if (!t) return;
      var curMonth = Number(t.dataset.month);
      var n = model.months.length;
      var next = null;
      if (ev.key === 'ArrowRight' || ev.key === 'ArrowDown') next = (curMonth % n) + 1;
      else if (ev.key === 'ArrowLeft' || ev.key === 'ArrowUp') next = ((curMonth - 2 + n) % n) + 1;
      else if (ev.key === 'Home') next = 1;
      else if (ev.key === 'End') next = n;
      if (next == null) return;
      ev.preventDefault();
      setMonth(next);
      if (monthEls[next]) monthEls[next].focus();
    });

    dom.play.addEventListener('click', togglePlay);
    dom.speed.addEventListener('change', function () {
      speed = Number(dom.speed.value) || 1;
      if (playing) scheduleTick();
    });

    dom.tableToggle.addEventListener('click', function () {
      var open = dom.tableWrap.hidden;
      dom.tableWrap.hidden = !open;
      dom.tableToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      dom.tableToggle.textContent = open ? '收起数据表' : '展开数据表';
    });

    $('[data-testid="export-svg"]').addEventListener('click', exportSvg);
    $('[data-testid="export-csv"]').addEventListener('click', exportCsv);
    $('[data-testid="copy-link"]').addEventListener('click', copyLink);

    dom.svg.addEventListener('keydown', onChartKey);
    document.addEventListener('keydown', onGlobalKey);

    window.addEventListener('hashchange', function () {
      var parsed = E.parseHash(location.hash, model);
      if (parsed.view !== state.view || parsed.month !== state.month || parsed.unit !== state.unit) {
        setState(parsed, { fromHash: true });
      } else {
        updateHash();
      }
    });

    var resizeRaf = null;
    function onResize() {
      if (resizeRaf) cancelAnimationFrame(resizeRaf);
      resizeRaf = requestAnimationFrame(function () {
        resizeRaf = null;
        var w = Math.round(dom.wrap.clientWidth || 960);
        if (w < 280) w = 280;
        var c = w < E.COMPACT_BREAKPOINT;
        if (w === W && c === compact) return;
        measureAndRebuild();
      });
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

  function onChartKey(ev) {
    if (ev.defaultPrevented || ev.metaKey || ev.ctrlKey || ev.altKey) return;
    var k = ev.key;
    if (k === 'Escape') {
      ev.preventDefault();
      ev.stopPropagation();
      hideTooltip();
      if (state.unit) setState({ unit: '' }, { duration: reduced ? 0 : 240 });
      return;
    }
    if (k === ' ' || k === 'Spacebar') {
      ev.preventDefault();
      ev.stopPropagation();
      togglePlay();
      return;
    }
    if (k === 'ArrowLeft') { ev.preventDefault(); ev.stopPropagation(); setMonth(state.month - 1); return; }
    if (k === 'ArrowRight') { ev.preventDefault(); ev.stopPropagation(); setMonth(state.month + 1); return; }
    if (k === 'p' || k === 'P') { ev.preventDefault(); ev.stopPropagation(); togglePlay(); return; }
    if (k >= '1' && k <= '5') { ev.preventDefault(); ev.stopPropagation(); setView(E.VIEWS[Number(k) - 1]); return; }
  }

  function onGlobalKey(ev) {
    if (ev.defaultPrevented || ev.metaKey || ev.ctrlKey || ev.altKey) return;
    var t = ev.target;
    if (ev.key === 'Escape') {
      hideTooltip();
      if (state.unit) setState({ unit: '' }, { duration: reduced ? 0 : 240 });
      return;
    }
    if (t && t.closest && t.closest('button, a, input, select, textarea, [role="tab"], [role="radio"], [contenteditable="true"], #chart')) return;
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

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
