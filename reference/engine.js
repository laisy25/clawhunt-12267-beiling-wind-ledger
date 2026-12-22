/* 北岭风书 · 2026 年度运行解剖 — 口径与布局引擎（纯函数，无 DOM / 无外部依赖）
 *
 * 口径（与 brief.md §4 一致；全部由原始 9 列实时计算，不落盘）：
 *   容量系数   = round_half_up(发电量 ÷ (4.0 MW × 当月小时) × 100, 1)
 *   等效满发小时 = round_half_up(发电量 ÷ 4.0, 1)
 *   可利用率   = round_half_up(可用小时 ÷ 当月小时 × 100, 1)
 *   尾流损失率 = round_half_up(尾流损失电量 ÷ (发电量 + 尾流损失电量) × 100, 1)
 *   月度名次   = 当月发电量降序；同值并列同名次、后续跳号；并列按机位号升序
 *   年度名次   = 年发电量降序；同值并列同名次、后续跳号；并列按机位号升序
 *   加权容量系数 = 年发电量 ÷ (8 × 4.0 MW × 8760 h) × 100
 *   加权可利用率 = Σ可用小时 ÷ (8 × 8760 h) × 100
 *   平均尾流损失率 = Σ尾流损失电量 ÷ (Σ发电量 + Σ尾流损失电量) × 100
 *
 * 布局：layout(model, state, W, H, opts) 返回 96 个「机位×月」标记的目标几何
 * （x/y/w/h/r/rot/opacity/fill）、月份色带、机位曲线与各视图静态层所需坐标。
 */
(function (global) {
  'use strict';

  var VIEWS = ['ridge', 'rose', 'curve', 'maint', 'wake'];
  var VIEW_LABELS = { ridge: '机位', rose: '风玫瑰', curve: '功率曲线', maint: '检修窗口', wake: '尾流热力' };
  var VIEW_SUBTITLES = {
    ridge: '山脊机位 · 12 叶风车',
    rose: '主导风向 × 平均风速',
    curve: '风速 × 容量系数',
    maint: '全年计划检修甘特',
    wake: '尾流损失率 8×12 格'
  };
  var VIEW_HINTS = {
    ridge: '每台 12 片叶 = 12 个月，叶长 ∝ 容量系数；高亮为当前月，白边为选中机位',
    rose: '角度 = 主导风向（16 方位），半径 = 平均风速，点径 ∝ 月发电量；高亮为当前月',
    curve: 'x = 平均风速，y = 容量系数，点径 ∝ 月发电量；虚线为理论曲线，细线为各机位实测曲线',
    maint: '横轴 = 12 个月，条起点 = 检修开始日，条长 = 检修天数 × 2.4（放大）；小点 = 当月无检修',
    wake: '格色 = 尾流损失率 6 档；高亮列为当前月，白边为选中机位；低损失在左、高损失在右'
  };
  var UNIT_COLORS = {
    T01: '#F2A65A', T02: '#6FD3C2', T03: '#E6D26B', T04: '#F27E6A',
    T05: '#8FC7F5', T06: '#C3A0F2', T07: '#93D48C', T08: '#F29BC4'
  };
  var WAKE_COLORS = ['#24575C', '#2F7A77', '#55A08D', '#9FB26C', '#E6B052', '#D4553F'];
  var WAKE_BINS = [
    { lo: 0, hi: 4.0, label: '<4.0' },
    { lo: 4.0, hi: 6.0, label: '4.0–5.9' },
    { lo: 6.0, hi: 8.0, label: '6.0–7.9' },
    { lo: 8.0, hi: 10.0, label: '8.0–9.9' },
    { lo: 10.0, hi: 12.0, label: '10.0–11.9' },
    { lo: 12.0, hi: 1e9, label: '≥12.0' }
  ];
  var DIM = { ridge: 0.42, rose: 0.34, curve: 0.34, maint: 0.40, wake: 0.42 };
  var DURATION = 600;
  var MONTH_DURATION = 420;
  var UNIT_DURATION = 260;
  var CLICK_DURATION = 280;
  var COMPACT_BREAKPOINT = 700;
  var EXPORT_W = 1200;
  var EXPORT_H = 840;
  var GEN_SCALE = 1700;      // 点径 ∝ sqrt(月发电量 / 1700)
  var CAPACITY_MW = 4.0;
  var WIND_MIN = 4.0;
  var WIND_MAX = 10.0;
  var CF_MIN = 5.0;
  var CF_MAX = 56.0;
  var STORY_TITLE = '北岭风书 · 2026 年度运行解剖';
  var STORY_BRAND = '岚岭能源 · 北岭风电场';
  var SOURCE_LINE = '数据：岚岭能源北岭风电场 2026 虚构运行样本 · 8 台 × 12 月 · 全部内容为虚构合成，仅用于出题与评测';

  /* ------------------------------ 数值与格式 ------------------------------ */

  /* 非负整数半入：num/den 四舍五入（整数运算，避免浮点误差）。 */
  function roundDiv(num, den) {
    return Math.floor((2 * num + den) / (2 * den));
  }
  /* num/den*100 保留 1 位（半入）；num、den 为同单位整数（十分位）。返回 1 位小数数值。 */
  function pct1(num, den) {
    return roundDiv(num * 1000, den) / 10;
  }
  function fmt1(x) {
    return Number(x).toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  }
  function fmtInt(n) {
    return Number(n).toLocaleString('en-US');
  }
  function fmtPct(x) {
    return Number(x).toFixed(1) + '%';
  }
  function fmtWind(x) {
    return Number(x).toFixed(1);
  }
  function clamp(v, lo, hi) {
    return Math.max(lo, Math.min(hi, v));
  }
  /* 理论容量系数曲线（与 brief §4.5 一致）：0.53 × clamp((v-2.5)/7, 0, 1)^1.8 × 100 */
  function refCF(v) {
    var t = clamp((v - 2.5) / 7.0, 0, 1);
    return 0.53 * Math.pow(t, 1.8) * 100;
  }
  function refCF1(v) {
    return Math.round((refCF(v) + 1e-9) * 10) / 10;
  }

  /* ------------------------------ 模型构建 ------------------------------ */

  function buildModel(data) {
    var meta = data.meta || {};
    var months = (meta.months || []).slice().sort(function (a, b) { return a.month - b.month; });
    var monthByNum = {};
    months.forEach(function (m) { monthByNum[m.month] = m; });
    var dirs = meta.dirs || ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW'];
    var dirIndex = {};
    dirs.forEach(function (d, i) { dirIndex[d] = i; });

    var turbines = (data.turbines || []).map(function (t) {
      return Object.assign({}, t, { color: UNIT_COLORS[t.id] || '#cccccc' });
    });
    var turbineById = {};
    var turbineOrder = [];
    turbines.forEach(function (t) { turbineById[t.id] = t; turbineOrder.push(t.id); });

    var raw = (data.rows || []).slice();
    var rowByKey = {};
    var rowsByMonth = {};
    var rowsByUnit = {};
    months.forEach(function (m) { rowsByMonth[m.month] = []; });
    turbineOrder.forEach(function (id) { rowsByUnit[id] = []; });
    var rows = raw.map(function (r) {
      var mo = monthByNum[r.month];
      var row = {
        unit: r.unit_id,
        unitInfo: turbineById[r.unit_id],
        month: r.month,
        monthInfo: mo,
        key: r.unit_id + '-' + r.month,
        gen: Number(r.generation_mwh),
        wind: Number(r.wind_ms),
        dir: r.wind_dir,
        dirIndex: dirIndex[r.wind_dir] || 0,
        avail: Number(r.availability_hours),
        wake: Number(r.wake_loss_mwh),
        md: Number(r.maint_days),
        ms: Number(r.maint_start_day)
      };
      var g10 = Math.round(row.gen * 10);
      var a10 = Math.round(row.avail * 10);
      var w10 = Math.round(row.wake * 10);
      row.g10 = g10;
      row.w10 = w10;
      row.a10 = a10;
      row.cf = pct1(g10, CAPACITY_MW * mo.hours * 10);
      row.eq = roundDiv(g10, 4) / 10;
      row.av = pct1(a10, mo.hours * 10);
      row.wk = pct1(w10, g10 + w10);
      row.wakeBin = wakeBin(row.wk);
      row.color = turbineById[row.unit].color;
      rowByKey[row.key] = row;
      rowsByMonth[row.month].push(row);
      rowsByUnit[row.unit].push(row);
      return row;
    });

    /* 月度名次（竞争排名；并列按机位号升序稳定） */
    var monthly = {};
    months.forEach(function (mo) {
      var list = rowsByMonth[mo.month];
      var order = list.slice().sort(function (a, b) { return b.g10 - a.g10 || a.unit.localeCompare(b.unit); });
      var prevG = null;
      var prevRank = 0;
      order.forEach(function (row, i) {
        if (prevG !== null && row.g10 === prevG) {
          row.rank = prevRank;
        } else {
          row.rank = i + 1;
          prevG = row.g10;
          prevRank = i + 1;
        }
      });
      // 并列组
      var ties = [];
      var seen = {};
      order.forEach(function (row) {
        if (seen[row.g10]) return;
        var same = order.filter(function (x) { return x.g10 === row.g10; });
        if (same.length > 1) {
          seen[row.g10] = true;
          ties.push({ rank: row.rank, gen: row.gen, units: same });
        }
      });
      var tot10 = list.reduce(function (s, r) { return s + r.g10; }, 0);
      var wake10 = list.reduce(function (s, r) { return s + r.w10; }, 0);
      var avail10 = list.reduce(function (s, r) { return s + r.a10; }, 0);
      var wind10 = list.reduce(function (s, r) { return s + Math.round(r.wind * 10); }, 0);
      var dirCounts = {};
      list.forEach(function (r) { dirCounts[r.dir] = (dirCounts[r.dir] || 0) + 1; });
      var dirMode = dirs[0];
      var dirCount = -1;
      dirs.forEach(function (d) {
        if ((dirCounts[d] || 0) > dirCount) { dirMode = d; dirCount = dirCounts[d] || 0; }
      });
      var byMax = function (fn) {
        return list.slice().sort(function (a, b) { return fn(b) - fn(a) || a.unit.localeCompare(b.unit); })[0];
      };
      var byMin = function (fn) {
        return list.slice().sort(function (a, b) { return fn(a) - fn(b) || a.unit.localeCompare(b.unit); })[0];
      };
      var maintUnits = order.filter(function (r) { return r.md > 0; })
        .sort(function (a, b) { return a.unit.localeCompare(b.unit); })
        .map(function (r) { return { unit: r.unit, name: r.unitInfo.name, days: r.md }; });
      monthly[mo.month] = {
        month: mo.month,
        total: tot10 / 10,
        avg: roundDiv(tot10, 8) / 10,
        cf: pct1(tot10, 8 * CAPACITY_MW * mo.hours * 10),
        av: pct1(avail10, 8 * mo.hours * 10),
        wk: pct1(wake10, tot10 + wake10),
        wake: wake10 / 10,
        avgWind: roundDiv(wind10, 8) / 10,
        dirMode: dirMode,
        dirCount: dirCount,
        champ: order[0],
        runner: order[1],
        last: order[order.length - 1],
        cfMax: byMax(function (r) { return r.cf; }),
        cfMin: byMin(function (r) { return r.cf; }),
        maxWake: byMax(function (r) { return r.wk; }),
        minWake: byMin(function (r) { return r.wk; }),
        maxWind: byMax(function (r) { return r.wind; }),
        minWind: byMin(function (r) { return r.wind; }),
        maintDays: list.reduce(function (s, r) { return s + r.md; }, 0),
        maintWindows: list.filter(function (r) { return r.md > 0; }).length,
        maintUnits: maintUnits,
        ties: ties,
        rankOrder: order
      };
    });

    /* 年度合计与名次 */
    var annual = {};
    turbineOrder.forEach(function (uid) {
      var list = rowsByUnit[uid];
      var g10 = list.reduce(function (s, r) { return s + r.g10; }, 0);
      var w10 = list.reduce(function (s, r) { return s + r.w10; }, 0);
      var a10 = list.reduce(function (s, r) { return s + r.a10; }, 0);
      var best = list.slice().sort(function (a, b) { return b.g10 - a.g10 || a.month - b.month; })[0];
      var worst = list.slice().sort(function (a, b) { return a.g10 - b.g10 || a.month - b.month; })[0];
      annual[uid] = {
        gen: g10 / 10,
        gen10: g10,
        wake: w10 / 10,
        wake10: w10,
        avail10: a10,
        cf: pct1(g10, CAPACITY_MW * 8760 * 10),
        eq: roundDiv(g10, 4) / 10,
        av: pct1(a10, 8760 * 10),
        wk: pct1(w10, g10 + w10),
        maint: list.reduce(function (s, r) { return s + r.md; }, 0),
        windows: list.filter(function (r) { return r.md > 0; }).length,
        best: best,
        worst: worst,
        rows: list
      };
    });
    var annOrder = turbineOrder.slice().sort(function (a, b) { return annual[b].gen10 - annual[a].gen10 || a.localeCompare(b); });
    var prevGen = null;
    var prevRank = 0;
    annOrder.forEach(function (uid, i) {
      if (prevGen !== null && annual[uid].gen10 === prevGen) {
        annual[uid].rank = prevRank;
      } else {
        annual[uid].rank = i + 1;
        prevGen = annual[uid].gen10;
        prevRank = i + 1;
      }
    });

    var gTot10 = turbineOrder.reduce(function (s, uid) { return s + annual[uid].gen10; }, 0);
    var wTot10 = turbineOrder.reduce(function (s, uid) { return s + annual[uid].wake10; }, 0);
    var aTot10 = turbineOrder.reduce(function (s, uid) { return s + annual[uid].avail10; }, 0);
    var totalHours = 8 * 8760;
    var totals = {
      gen: gTot10 / 10,
      gen10: gTot10,
      wake: wTot10 / 10,
      wake10: wTot10,
      cf: pct1(gTot10, 8 * CAPACITY_MW * 8760 * 10),
      eq: roundDiv(gTot10, 32) / 10,
      av: pct1(aTot10, totalHours * 10),
      outage: (totalHours * 10 - aTot10) / 10,
      wk: pct1(wTot10, gTot10 + wTot10),
      maint: turbineOrder.reduce(function (s, uid) { return s + annual[uid].maint; }, 0),
      windows: turbineOrder.reduce(function (s, uid) { return s + annual[uid].windows; }, 0)
    };

    /* 年度极值与检修汇总 */
    var peakMonth = months.slice().sort(function (a, b) { return monthly[b.month].total - monthly[a.month].total || a.month - b.month; })[0];
    var lowMonth = months.slice().sort(function (a, b) { return monthly[a.month].total - monthly[b.month].total || a.month - b.month; })[0];
    var wakePeakMonth = months.slice().sort(function (a, b) { return monthly[b.month].wk - monthly[a.month].wk || a.month - b.month; })[0];
    var wakeLowMonth = months.slice().sort(function (a, b) { return monthly[a.month].wk - monthly[b.month].wk || a.month - b.month; })[0];
    var maxMaintDays = Math.max.apply(null, months.map(function (m) { return monthly[m.month].maintDays; }));
    var maintPeakMonths = months.filter(function (m) { return monthly[m.month].maintDays === maxMaintDays; }).map(function (m) { return m.month; });
    var maxWindow = Math.max.apply(null, rows.map(function (r) { return r.md; }));
    var longestMaint = rows.filter(function (r) { return r.md === maxWindow && r.md > 0; })
      .sort(function (a, b) { return a.month - b.month || a.unit.localeCompare(b.unit); })
      .map(function (r) { return { unit: r.unit, name: r.unitInfo.name, month: r.month, days: r.md, start: r.ms }; });
    var zeroMaint = turbineOrder.filter(function (uid) { return annual[uid].maint === 0; });
    var year = {
      peakMonth: peakMonth,
      lowMonth: lowMonth,
      wakePeakMonth: wakePeakMonth,
      wakeLowMonth: wakeLowMonth,
      maintPeakDays: maxMaintDays,
      maintPeakMonths: maintPeakMonths,
      maxWindow: maxWindow,
      longestMaint: longestMaint,
      zeroMaint: zeroMaint
    };

    return {
      meta: meta,
      turbines: turbines,
      turbineById: turbineById,
      turbineOrder: turbineOrder,
      months: months,
      monthByNum: monthByNum,
      dirs: dirs,
      rows: rows,
      rowByKey: rowByKey,
      rowsByMonth: rowsByMonth,
      rowsByUnit: rowsByUnit,
      legendOrder: annOrder,
      annual: annual,
      annualRank: (function () { var o = {}; turbineOrder.forEach(function (u) { o[u] = annual[u].rank; }); return o; })(),
      monthly: monthly,
      totals: totals,
      year: year,
      peakRow: rows.slice().sort(function (a, b) { return b.g10 - a.g10 || a.month - b.month || a.unit.localeCompare(b.unit); })[0],
      maxGen: Math.max.apply(null, rows.map(function (r) { return r.gen; }))
    };
  }

  function wakeBin(rate) {
    for (var i = 0; i < WAKE_BINS.length; i += 1) {
      if (rate >= WAKE_BINS[i].lo && rate < WAKE_BINS[i].hi) return i;
    }
    return WAKE_BINS.length - 1;
  }

  /* 单机位档案（选中时展示；未选中时展示年度冠军） */
  function unitSummary(model, unitId) {
    var t = model.turbineById[unitId];
    var a = model.annual[unitId];
    if (!t || !a) return null;
    var windows = a.rows.filter(function (r) { return r.md > 0; })
      .sort(function (x, y) { return x.month - y.month; })
      .map(function (r) { return { month: r.month, days: r.md, start: r.ms }; });
    return {
      unit: t,
      annual: a,
      rank: a.rank,
      best: a.best,
      worst: a.worst,
      windows: windows,
      zeroMaint: a.maint === 0
    };
  }

  /* 视图切换时的「看点」文案：全部数字来自 model，可被 tests/oracle.py 独立复算。 */
  function insight(model, state) {
    var m = state.month;
    var mo = model.monthly[m];
    var yr = model.year;
    var tieNote = '';
    if (mo.ties.length) {
      tieNote = '并列：' + mo.ties.map(function (t) {
        return t.units.map(function (r) { return r.unit + ' ' + r.unitInfo.name; }).join('、') +
          ' 同以 ' + fmt1(t.gen) + ' MWh 并列第 ' + t.rank;
      }).join('；') + '。';
    }
    if (state.view === 'ridge') {
      return m + '月 · 场级发电 ' + fmt1(mo.total) + ' MWh（8 台月均 ' + fmt1(mo.avg) + ' MWh）；' +
        mo.champ.unit + ' ' + mo.champ.unitInfo.name + ' ' + fmt1(mo.champ.gen) + ' MWh 居首，' +
        mo.last.unit + ' ' + mo.last.unitInfo.name + ' ' + fmt1(mo.last.gen) + ' MWh 垫底；' +
        '容量系数 ' + fmtPct(mo.cfMin.cf) + '–' + fmtPct(mo.cfMax.cf) + '。' + tieNote;
    }
    if (state.view === 'rose') {
      return m + '月 · 主导风向 ' + mo.dirMode + '（8 台中 ' + mo.dirCount + ' 台）；' +
        '场级平均风速 ' + fmtWind(mo.avgWind) + ' m/s（' + mo.maxWind.unit + ' ' + mo.maxWind.unitInfo.name + ' ' + fmtWind(mo.maxWind.wind) +
        ' 最高、' + mo.minWind.unit + ' ' + mo.minWind.unitInfo.name + ' ' + fmtWind(mo.minWind.wind) + ' 最低）；' +
        '当月发电 ' + fmt1(mo.total) + ' MWh。';
    }
    if (state.view === 'curve') {
      return m + '月 · 场级容量系数 ' + fmtPct(mo.cf) + '，' + mo.cfMax.unit + ' ' + mo.cfMax.unitInfo.name + ' ' + fmtPct(mo.cfMax.cf) +
        ' 最高、' + mo.cfMin.unit + ' ' + mo.cfMin.unitInfo.name + ' ' + fmtPct(mo.cfMin.cf) + ' 最低；' +
        '平均风速 ' + fmtWind(mo.avgWind) + ' m/s；理论曲线在 ' + fmtWind(mo.avgWind) + ' m/s 处为 ' + fmtPct(refCF1(mo.avgWind)) + '。';
    }
    if (state.view === 'maint') {
      var phrase;
      if (mo.maintDays === 0) {
        phrase = '无计划检修';
      } else {
        phrase = '计划检修 ' + mo.maintDays + ' 天（' + mo.maintUnits.map(function (u) {
          return u.unit + ' ' + u.name + ' ' + u.days + ' 天';
        }).join('、') + '）';
      }
      var peakText;
      if (yr.maintPeakMonths.length === 1) {
        peakText = yr.maintPeakMonths[0] + ' 月 ' + yr.maintPeakDays + ' 天最集中';
      } else {
        peakText = yr.maintPeakMonths.join(' 月与 ') + ' 月各 ' + yr.maintPeakDays + ' 天最集中';
      }
      var longestText = yr.longestMaint.map(function (x) {
        return x.unit + ' ' + x.name + ' ' + x.month + ' 月';
      }).join('、');
      return m + '月 · ' + phrase + '，场级可利用率 ' + fmtPct(mo.av) + '；' +
        '全年检修 ' + model.totals.maint + ' 天 / ' + model.totals.windows + ' 个窗口，' + peakText + '；' +
        '最长窗口 ' + yr.maxWindow + ' 天（' + longestText + '）。';
    }
    if (state.view === 'wake') {
      return m + '月 · 场级尾流损失率 ' + fmtPct(mo.wk) + '（尾流损失 ' + fmt1(mo.wake) + ' MWh）；' +
        mo.maxWake.unit + ' ' + mo.maxWake.unitInfo.name + ' ' + fmtPct(mo.maxWake.wk) + ' 最高、' +
        mo.minWake.unit + ' ' + mo.minWake.unitInfo.name + ' ' + fmtPct(mo.minWake.wk) + ' 最低；' +
        '全年 ' + yr.wakePeakMonth.month + ' 月最高 ' + fmtPct(model.monthly[yr.wakePeakMonth.month].wk) + '。';
    }
    return '';
  }

  /* ------------------------------ 深链 ------------------------------ */

  function buildHash(state) {
    return '#view=' + state.view + '&month=' + state.month + (state.unit ? '&unit=' + state.unit : '');
  }

  function parseHash(hash, model) {
    var out = { view: 'ridge', month: 1, unit: '' };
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
    var m = Number(params.month);
    if (Number.isInteger(m) && m >= 1 && m <= 12) out.month = m;
    if (params.unit && model && model.turbineById[params.unit]) out.unit = params.unit;
    return out;
  }

  /* ------------------------------ 标记路径 ------------------------------ */

  function f(n) {
    return (Math.round(n * 100) / 100).toString();
  }

  /* 统一圆角矩形路径（圆 / 胶囊 = w=h 或 h 很小的特例）；rot 为绕中心顺时针旋转角度（度）。
   * 只使用 M/L/C/Z 绝对坐标，便于测试解析包围盒；不旋转时与轴对齐圆角矩形逐点一致。 */
  function markPath(x, y, w, h, r, rot) {
    if (!(w > 0) || !(h > 0)) return 'M0 0';
    var rr = Math.max(0, Math.min(r || 0, w / 2, h / 2));
    var cx = x + w / 2;
    var cy = y + h / 2;
    var rad = (rot || 0) * Math.PI / 180;
    var cos = Math.cos(rad);
    var sin = Math.sin(rad);
    function P(px, py) {
      var dx = px - cx;
      var dy = py - cy;
      return f(cx + dx * cos - dy * sin) + ' ' + f(cy + dx * sin + dy * cos);
    }
    var out = [];
    if (rr <= 0.01) {
      out.push('M' + P(x, y));
      out.push('L' + P(x + w, y));
      out.push('L' + P(x + w, y + h));
      out.push('L' + P(x, y + h));
      out.push('Z');
      return out.join('');
    }
    var k = 0.5522847498307936 * rr;
    out.push('M' + P(x + rr, y));
    out.push('L' + P(x + w - rr, y));
    out.push('C' + P(x + w - rr + k, y) + ' ' + P(x + w, y + rr - k) + ' ' + P(x + w, y + rr));
    out.push('L' + P(x + w, y + h - rr));
    out.push('C' + P(x + w, y + h - rr + k) + ' ' + P(x + w - rr + k, y + h) + ' ' + P(x + w - rr, y + h));
    out.push('L' + P(x + rr, y + h));
    out.push('C' + P(x + rr - k, y + h) + ' ' + P(x, y + h - rr + k) + ' ' + P(x, y + h - rr));
    out.push('L' + P(x, y + rr));
    out.push('C' + P(x, y + rr - k) + ' ' + P(x + rr - k, y) + ' ' + P(x + rr, y));
    out.push('Z');
    return out.join('');
  }

  /* ------------------------------ 布局 ------------------------------ */

  function defaultGeom() {
    return {
      marks: {},
      band: { x: 0, y: 0, w: 0, h: 0, opacity: 0 },
      lineOpacity: {},
      lineWidth: {},
      viewOpacity: {},
      axes: null
    };
  }

  function margins(compact) {
    return compact ? { l: 60, r: 16, t: 36, b: 56 } : { l: 70, r: 36, t: 44, b: 50 };
  }

  /* 目标布局。opts: {compact, padTop, padBottom} */
  function layout(model, state, W, H, opts) {
    opts = opts || {};
    var compact = !!opts.compact;
    var padTop = opts.padTop || 0;
    var padBottom = opts.padBottom || 0;
    var view = state.view;
    var month = state.month;
    var selUnit = state.unit || '';
    var g = defaultGeom();
    var marks = g.marks;
    var mg = margins(compact);
    var plot = {
      x0: mg.l,
      x1: W - mg.r,
      y0: padTop + mg.t,
      y1: H - padBottom - mg.b
    };
    var pw = plot.x1 - plot.x0;
    var ph = plot.y1 - plot.y0;

    model.turbines.forEach(function (t) {
      model.months.forEach(function (mo) {
        marks[t.id + '-' + mo.month] = { x: 0, y: 0, w: 0, h: 0, r: 0, rot: 0, opacity: 0, fill: t.color };
      });
    });

    var band = { x: 0, y: 0, w: 0, h: 0, opacity: 0 };

    /* ---------- 机位（山脊 12 叶风车） ---------- */
    var s = compact ? 0.84 : 1;
    var R0 = 16 * s;
    var LEN_BASE = 9 * s;
    var LEN_K = 32 * s / 45;
    var H_NORM = 5.2 * s;
    var H_SEL = 6.8 * s;
    var TOWER = 0.15;
    var hubByUnit = {};
    var ridgePts = [[plot.x0, plot.y0 + 0.86 * ph]];
    model.turbines.forEach(function (t) {
      var hx = plot.x0 + t.hub_x * pw;
      var hy = plot.y0 + t.hub_y * ph;
      var baseY = hy + TOWER * ph;
      hubByUnit[t.id] = { id: t.id, name: t.name, x: hx, y: hy, baseY: baseY, altitude: t.altitude_m };
      ridgePts.push([hx, baseY]);
    });
    ridgePts.push([plot.x1, plot.y0 + 0.90 * ph]);
    var farRidge = ridgePts.map(function (p) { return [p[0], p[1] - 0.085 * ph]; });
    model.rows.forEach(function (row) {
      var hub = hubByUnit[row.unit];
      var theta = -90 + (row.month - 1) * 30;
      var rad = theta * Math.PI / 180;
      var len = LEN_BASE + LEN_K * row.cf;
      var h = row.month === month ? H_SEL : H_NORM;
      var d = R0 + len / 2;
      var cx = hub.x + d * Math.cos(rad);
      var cy = hub.y + d * Math.sin(rad);
      marks[row.key] = {
        x: cx - len / 2, y: cy - h / 2, w: len, h: h, r: h / 2, rot: theta,
        opacity: (row.month === month || row.unit === selUnit) ? 1 : DIM.ridge,
        fill: row.color
      };
    });
    g.axes = {
      view: 'ridge',
      plot: plot,
      hubs: model.turbines.map(function (t) { return hubByUnit[t.id]; }),
      ridge: ridgePts,
      farRidge: farRidge,
      note: '叶长 ∝ 容量系数 · 每台 12 片叶 = 12 个月'
    };

    /* ---------- 风玫瑰 ---------- */
    if (view === 'rose') {
      var rcx = (plot.x0 + plot.x1) / 2;
      var rcy = (plot.y0 + plot.y1) / 2;
      var rMax = Math.min(pw, ph) * 0.44;
      var rMin = rMax * 0.30;
      var radOf = function (v) { return rMin + (v - WIND_MIN) / (WIND_MAX - WIND_MIN) * (rMax - rMin); };
      model.rows.forEach(function (row) {
        var r = radOf(row.wind);
        var ang = row.dirIndex * 22.5 * Math.PI / 180;
        var cx = rcx + r * Math.sin(ang);
        var cy = rcy - r * Math.cos(ang);
        var dr = 2.4 + 4.4 * Math.sqrt(row.gen / GEN_SCALE) + (row.month === month ? 1.4 : 0);
        marks[row.key] = {
          x: cx - dr, y: cy - dr, w: 2 * dr, h: 2 * dr, r: dr, rot: 0,
          opacity: (row.month === month || row.unit === selUnit) ? 1 : DIM.rose,
          fill: row.color
        };
      });
      g.axes = {
        view: 'rose',
        plot: plot,
        cx: rcx, cy: rcy, rMax: rMax, rMin: rMin,
        rings: [4, 6, 8, 10].map(function (v) { return { v: v, r: radOf(v), label: v + ' m/s' }; }),
        spokes: model.dirs.map(function (d, i) { return { dir: d, index: i, angle: i * 22.5 }; }),
        labels: [0, 2, 4, 6, 8, 10, 12, 14].map(function (i) {
          var ang = i * 22.5 * Math.PI / 180;
          var rr = rMax + 13;
          return { dir: model.dirs[i], x: rcx + rr * Math.sin(ang), y: rcy - rr * Math.cos(ang) };
        }),
        note: '半径 = 平均风速（m/s）· 点径 ∝ 月发电量 · 角度 = 主导风向'
      };
    }

    /* ---------- 功率曲线 ---------- */
    if (view === 'curve') {
      var xW = function (v) { return plot.x0 + (v - WIND_MIN) / (WIND_MAX - WIND_MIN) * pw; };
      var yC = function (v) { return plot.y1 - (v - CF_MIN) / (CF_MAX - CF_MIN) * ph; };
      model.rows.forEach(function (row) {
        var cx = xW(row.wind);
        var cy = yC(row.cf);
        var dr = 2.4 + 4.4 * Math.sqrt(row.gen / GEN_SCALE) + (row.month === month ? 1.4 : 0);
        marks[row.key] = {
          x: cx - dr, y: cy - dr, w: 2 * dr, h: 2 * dr, r: dr, rot: 0,
          opacity: (row.month === month || row.unit === selUnit) ? 1 : DIM.curve,
          fill: row.color
        };
      });
      var theory = [];
      for (var v = 4.4; v <= 10.0001; v += 0.2) {
        theory.push([xW(v), yC(Math.min(CF_MAX, Math.max(CF_MIN, refCF(v))))]);
      }
      g.axes = {
        view: 'curve',
        plot: plot,
        xTicks: [4, 5, 6, 7, 8, 9, 10].map(function (v) { return { v: v, x: xW(v), label: String(v) }; }),
        yTicks: [10, 20, 30, 40, 50].map(function (v) { return { v: v, y: yC(v), label: String(v) }; }),
        theory: theory,
        theoryLabel: { x: xW(9.85), y: yC(53) - 8 },
        note: '虚线 = 理论容量系数曲线 · 细线 = 各机位实测曲线（12 点按风速排序）'
      };
    }

    /* ---------- 检修窗口 ---------- */
    if (view === 'maint') {
      var colW = pw / 12;
      var rowH = ph / 8;
      var barH = compact ? 10.5 : 12;
      var dotSize = compact ? 4.0 : 4.4;
      var dotOff = compact ? 7 : 9;
      model.rows.forEach(function (row) {
        var mi = model.turbineOrder.indexOf(row.unit);
        var monthX = plot.x0 + (row.month - 1) * colW;
        var cy = plot.y0 + (mi + 0.5) * rowH;
        if (row.md > 0) {
          var w = Math.max(2.4, row.md * 2.4 * colW / row.monthInfo.days);
          var off = (row.ms - 1) / row.monthInfo.days * colW;
          var x = monthX + Math.min(off, Math.max(0, colW - w - 1));
          marks[row.key] = {
            x: x, y: cy - barH / 2, w: w, h: barH, r: 3.0, rot: 0,
            opacity: (row.month === month || row.unit === selUnit) ? 1 : DIM.maint,
            fill: row.color
          };
        } else {
          marks[row.key] = {
            x: monthX + dotOff - dotSize / 2, y: cy - dotSize / 2, w: dotSize, h: dotSize, r: dotSize / 2, rot: 0,
            opacity: (row.month === month || row.unit === selUnit) ? 1 : DIM.maint,
            fill: row.color
          };
        }
      });
      band = { x: plot.x0 + (month - 1) * colW, y: plot.y0, w: colW, h: ph, opacity: 1 };
      g.axes = {
        view: 'maint',
        plot: plot,
        colW: colW,
        rowH: rowH,
        months: model.months.map(function (mo) { return { month: mo.month, label: mo.label, x: plot.x0 + (mo.month - 1) * colW + colW / 2 }; }),
        rows: model.turbineOrder.map(function (uid, i) {
          var t = model.turbineById[uid];
          return { unit: uid, name: t.name, y: plot.y0 + (i + 0.5) * rowH };
        }),
        note: '条长 ∝ 检修天数（×2.4 放大）· 小点 = 当月无检修'
      };
    }

    /* ---------- 尾流热力 ---------- */
    if (view === 'wake') {
      var wcolW = pw / 12;
      var wrowH = ph / 8;
      var cellW = wcolW - (compact ? 4 : 12);
      var cellH = wrowH - (compact ? 6 : 10);
      model.rows.forEach(function (row) {
        var mi = model.turbineOrder.indexOf(row.unit);
        var cx = plot.x0 + (row.month - 0.5) * wcolW;
        var cy = plot.y0 + (mi + 0.5) * wrowH;
        marks[row.key] = {
          x: cx - cellW / 2, y: cy - cellH / 2, w: cellW, h: cellH, r: compact ? 3 : 5, rot: 0,
          opacity: (row.month === month || row.unit === selUnit) ? 1 : DIM.wake,
          fill: WAKE_COLORS[row.wakeBin]
        };
      });
      band = { x: plot.x0 + (month - 1) * wcolW, y: plot.y0, w: wcolW, h: ph, opacity: 1 };
      g.axes = {
        view: 'wake',
        plot: plot,
        colW: wcolW,
        rowH: wrowH,
        cellW: cellW,
        cellH: cellH,
        months: model.months.map(function (mo) { return { month: mo.month, label: mo.label, x: plot.x0 + (mo.month - 1) * wcolW + wcolW / 2 }; }),
        rows: model.turbineOrder.map(function (uid, i) {
          var t = model.turbineById[uid];
          return { unit: uid, name: t.name, y: plot.y0 + (i + 0.5) * wrowH };
        }),
        legend: WAKE_BINS.map(function (b, i) { return { color: WAKE_COLORS[i], label: b.label }; }),
        note: '尾流损失率（%）'
      };
    }

    /* 机位曲线（仅功率曲线视图显示；点集按风速升序） */
    model.turbineOrder.forEach(function (uid) {
      var on = view === 'curve';
      if (!on) {
        g.lineOpacity[uid] = 0;
        g.lineWidth[uid] = 1.3;
      } else if (selUnit) {
        g.lineOpacity[uid] = uid === selUnit ? 1 : 0.28;
        g.lineWidth[uid] = uid === selUnit ? 2.8 : 1.3;
      } else {
        g.lineOpacity[uid] = 0.55;
        g.lineWidth[uid] = 1.3;
      }
    });

    VIEWS.forEach(function (v) { g.viewOpacity[v] = v === view ? 1 : 0; });

    g.W = W;
    g.H = H;
    g.compact = compact;
    g.padTop = padTop;
    g.padBottom = padBottom;
    g.view = view;
    g.month = month;
    g.unit = selUnit;
    g.band = band;
    g.plot = plot;
    g.margins = mg;
    return g;
  }

  /* 功率曲线视图的机位折线点集：按平均风速升序、同风速按月升序。 */
  function unitLineKeys(model, unitId) {
    return model.rowsByUnit[unitId].slice()
      .sort(function (a, b) { return a.wind - b.wind || a.month - b.month; })
      .map(function (r) { return r.key; });
  }

  var api = {
    VIEWS: VIEWS,
    VIEW_LABELS: VIEW_LABELS,
    VIEW_SUBTITLES: VIEW_SUBTITLES,
    VIEW_HINTS: VIEW_HINTS,
    UNIT_COLORS: UNIT_COLORS,
    WAKE_COLORS: WAKE_COLORS,
    WAKE_BINS: WAKE_BINS,
    DIM: DIM,
    DURATION: DURATION,
    MONTH_DURATION: MONTH_DURATION,
    UNIT_DURATION: UNIT_DURATION,
    CLICK_DURATION: CLICK_DURATION,
    COMPACT_BREAKPOINT: COMPACT_BREAKPOINT,
    EXPORT_W: EXPORT_W,
    EXPORT_H: EXPORT_H,
    GEN_SCALE: GEN_SCALE,
    CAPACITY_MW: CAPACITY_MW,
    WIND_MIN: WIND_MIN,
    WIND_MAX: WIND_MAX,
    CF_MIN: CF_MIN,
    CF_MAX: CF_MAX,
    STORY_TITLE: STORY_TITLE,
    STORY_BRAND: STORY_BRAND,
    SOURCE_LINE: SOURCE_LINE,
    buildModel: buildModel,
    unitSummary: unitSummary,
    insight: insight,
    buildHash: buildHash,
    parseHash: parseHash,
    layout: layout,
    unitLineKeys: unitLineKeys,
    markPath: markPath,
    wakeBin: wakeBin,
    roundDiv: roundDiv,
    pct1: pct1,
    refCF: refCF,
    refCF1: refCF1,
    fmt1: fmt1,
    fmtInt: fmtInt,
    fmtPct: fmtPct,
    fmtWind: fmtWind
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  global.StoryEngine = api;
})(typeof window !== 'undefined' ? window : globalThis);
