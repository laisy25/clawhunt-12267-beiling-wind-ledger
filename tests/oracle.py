# -*- coding: utf-8 -*-
"""北岭风书 · 独立复算 oracle（只读 input/data/ 原始 9 列，不引用 reference/ 代码）。

复算内容：容量系数 / 等效满发小时 / 可利用率 / 尾流损失率（整数十分位半入）、
月度竞争名次（并列同名次、跳号）、年度合计与名次、场级 KPI、月度与年度极值、
五视图看点文案、CSV / 数据表逐格、五视图标记目标几何（与 brief §4.5 公式一致）。
"""
from __future__ import annotations

import csv
import json
import math
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "input" / "data"

CAP = 4.0
GEN_SCALE = 1700.0
WIND_MIN, WIND_MAX = 4.0, 10.0
CF_MIN, CF_MAX = 5.0, 56.0
COMPACT_BREAKPOINT = 700
EXPORT_W, EXPORT_H = 1200, 840
DURATION = 600
MONTH_DURATION = 420
UNIT_DURATION = 260
CLICK_DURATION = 280
PLAY_MS = {0.5: 3200, 1: 1600, 2: 800}
REDUCED_PLAY_MS = 1200

UNIT_COLORS = {
    "T01": "#F2A65A", "T02": "#6FD3C2", "T03": "#E6D26B", "T04": "#F27E6A",
    "T05": "#8FC7F5", "T06": "#C3A0F2", "T07": "#93D48C", "T08": "#F29BC4",
}
WAKE_COLORS = ["#24575C", "#2F7A77", "#55A08D", "#9FB26C", "#E6B052", "#D4553F"]
WAKE_BINS = [
    (0.0, 4.0, "<4.0"), (4.0, 6.0, "4.0–5.9"), (6.0, 8.0, "6.0–7.9"),
    (8.0, 10.0, "8.0–9.9"), (10.0, 12.0, "10.0–11.9"), (12.0, 1e9, "≥12.0"),
]
DIM = {"ridge": 0.42, "rose": 0.34, "curve": 0.34, "maint": 0.40, "wake": 0.42}
VIEWS = ["ridge", "rose", "curve", "maint", "wake"]
VIEW_LABELS = {"ridge": "机位", "rose": "风玫瑰", "curve": "功率曲线", "maint": "检修窗口", "wake": "尾流热力"}


def _load():
    with (DATA / "wind.csv").open(encoding="utf-8", newline="") as fh:
        raw = list(csv.DictReader(fh))
    turbines = json.loads((DATA / "turbines.json").read_text(encoding="utf-8"))
    meta = json.loads((DATA / "meta.json").read_text(encoding="utf-8"))
    return raw, turbines, meta


RAW, TURBINES, META = _load()
TURBINE_BY_ID = {t["id"]: t for t in TURBINES}
UNIT_ORDER = [t["id"] for t in TURBINES]
MONTHS = sorted(META["months"], key=lambda m: m["month"])
MONTH_BY_NUM = {m["month"]: m for m in MONTHS}
HOURS = {m["month"]: m["hours"] for m in MONTHS}
DAYS = {m["month"]: m["days"] for m in MONTHS}
DIRS = META["dirs"]
DIR_INDEX = {d: i for i, d in enumerate(DIRS)}


def round_div(num: int, den: int) -> int:
    """非负整数半入：num/den 四舍五入。"""
    return (2 * num + den) // (2 * den)


def pct1(num_tenths: int, den_tenths: int) -> float:
    """num/den*100 保留 1 位（半入）；输入为同单位整数（十分位）。"""
    return round_div(num_tenths * 1000, den_tenths) / 10.0


def fmt1(x) -> str:
    return f"{float(x):,.1f}"


def fmt_int(n) -> str:
    return f"{int(n):,}"


def fmt_pct(x) -> str:
    return f"{float(x):.1f}%"


def fmt_wind(x) -> str:
    return f"{float(x):.1f}"


def round_half_up1(x: float) -> float:
    return float(Decimal(str(x)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def ref_cf(v: float) -> float:
    t = max(0.0, min(1.0, (v - 2.5) / 7.0))
    return 0.53 * (t ** 1.8) * 100.0


def ref_cf1(v: float) -> float:
    return round_half_up1(ref_cf(v))


def wake_bin(rate: float) -> int:
    for i, (lo, hi, _) in enumerate(WAKE_BINS):
        if lo <= rate < hi:
            return i
    return len(WAKE_BINS) - 1


def _derive():
    rows = []
    for r in RAW:
        m = int(r["month"])
        g10 = round(float(r["generation_mwh"]) * 10)
        a10 = round(float(r["availability_hours"]) * 10)
        w10 = round(float(r["wake_loss_mwh"]) * 10)
        row = {
            "key": f"{r['unit_id']}-{m}",
            "unit": r["unit_id"], "month": m,
            "gen": float(r["generation_mwh"]), "wind": float(r["wind_ms"]), "dir": r["wind_dir"],
            "avail": float(r["availability_hours"]), "wake": float(r["wake_loss_mwh"]),
            "md": int(r["maint_days"]), "ms": int(r["maint_start_day"]),
            "g10": g10, "a10": a10, "w10": w10,
            "cf": pct1(g10, int(CAP * HOURS[m] * 10)),
            "eq": round_div(g10, 4) / 10.0,
            "av": pct1(a10, HOURS[m] * 10),
            "wk": pct1(w10, g10 + w10),
            "color": UNIT_COLORS[r["unit_id"]],
        }
        row["wake_bin"] = wake_bin(row["wk"])
        rows.append(row)
    by_key = {r["key"]: r for r in rows}
    by_month = {m: [r for r in rows if r["month"] == m] for m in range(1, 13)}
    by_unit = {u: [r for r in rows if r["unit"] == u] for u in UNIT_ORDER}

    # 月度名次：竞争排名（并列同名次、跳号；并列按机位号升序）
    monthly = {}
    for m in range(1, 13):
        lst = by_month[m]
        order = sorted(lst, key=lambda r: (-r["g10"], r["unit"]))
        prev_g, prev_rank = None, 0
        for i, row in enumerate(order):
            if prev_g is not None and row["g10"] == prev_g:
                row["rank"] = prev_rank
            else:
                row["rank"] = i + 1
                prev_g = row["g10"]
                prev_rank = i + 1
        ties = []
        seen = set()
        for row in order:
            if row["g10"] in seen:
                continue
            same = [x for x in order if x["g10"] == row["g10"]]
            if len(same) > 1:
                seen.add(row["g10"])
                ties.append({"rank": row["rank"], "gen": row["gen"], "units": same})
        tot10 = sum(r["g10"] for r in lst)
        w10 = sum(r["w10"] for r in lst)
        a10 = sum(r["a10"] for r in lst)
        wind10 = sum(round(r["wind"] * 10) for r in lst)
        dir_counts = {}
        for r in lst:
            dir_counts[r["dir"]] = dir_counts.get(r["dir"], 0) + 1
        dir_mode, dir_count = DIRS[0], -1
        for d in DIRS:
            if dir_counts.get(d, 0) > dir_count:
                dir_mode, dir_count = d, dir_counts.get(d, 0)
        by_max = lambda fn: sorted(lst, key=lambda r: (-fn(r), r["unit"]))[0]
        by_min = lambda fn: sorted(lst, key=lambda r: (fn(r), r["unit"]))[0]
        maint_units = sorted([r for r in order if r["md"] > 0], key=lambda r: r["unit"])
        monthly[m] = {
            "month": m, "total": tot10 / 10.0, "avg": round_div(tot10, 8) / 10.0,
            "cf": pct1(tot10, int(8 * CAP * HOURS[m] * 10)),
            "av": pct1(a10, 8 * HOURS[m] * 10),
            "wk": pct1(w10, tot10 + w10), "wake": w10 / 10.0,
            "avg_wind": round_div(wind10, 8) / 10.0,
            "dir_mode": dir_mode, "dir_count": dir_count,
            "champ": order[0], "runner": order[1], "last": order[-1],
            "cf_max": by_max(lambda r: r["cf"]), "cf_min": by_min(lambda r: r["cf"]),
            "max_wake": by_max(lambda r: r["wk"]), "min_wake": by_min(lambda r: r["wk"]),
            "max_wind": by_max(lambda r: r["wind"]), "min_wind": by_min(lambda r: r["wind"]),
            "maint_days": sum(r["md"] for r in lst),
            "maint_windows": sum(1 for r in lst if r["md"] > 0),
            "maint_units": maint_units,
            "ties": ties, "rank_order": order,
        }

    # 年度
    annual = {}
    for u in UNIT_ORDER:
        lst = by_unit[u]
        g10 = sum(r["g10"] for r in lst)
        w10 = sum(r["w10"] for r in lst)
        a10 = sum(r["a10"] for r in lst)
        best = sorted(lst, key=lambda r: (-r["g10"], r["month"]))[0]
        worst = sorted(lst, key=lambda r: (r["g10"], r["month"]))[0]
        annual[u] = {
            "gen": g10 / 10.0, "gen10": g10, "wake": w10 / 10.0, "wake10": w10, "avail10": a10,
            "cf": pct1(g10, int(CAP * 8760 * 10)), "eq": round_div(g10, 4) / 10.0,
            "av": pct1(a10, 8760 * 10), "wk": pct1(w10, g10 + w10),
            "maint": sum(r["md"] for r in lst), "windows": sum(1 for r in lst if r["md"] > 0),
            "best": best, "worst": worst,
        }
    ann_order = sorted(UNIT_ORDER, key=lambda u: (-annual[u]["gen10"], u))
    prev_g, prev_rank = None, 0
    for i, u in enumerate(ann_order):
        if prev_g is not None and annual[u]["gen10"] == prev_g:
            annual[u]["rank"] = prev_rank
        else:
            annual[u]["rank"] = i + 1
            prev_g = annual[u]["gen10"]
            prev_rank = i + 1
    g_tot = sum(annual[u]["gen10"] for u in UNIT_ORDER)
    w_tot = sum(annual[u]["wake10"] for u in UNIT_ORDER)
    a_tot = sum(annual[u]["avail10"] for u in UNIT_ORDER)
    total_hours = 8 * 8760
    totals = {
        "gen": g_tot / 10.0, "gen10": g_tot, "wake": w_tot / 10.0, "wake10": w_tot,
        "cf": pct1(g_tot, int(8 * CAP * 8760 * 10)),
        "eq": round_div(g_tot, 32) / 10.0,
        "av": pct1(a_tot, total_hours * 10),
        "outage": (total_hours * 10 - a_tot) / 10.0,
        "wk": pct1(w_tot, g_tot + w_tot),
        "maint": sum(annual[u]["maint"] for u in UNIT_ORDER),
        "windows": sum(annual[u]["windows"] for u in UNIT_ORDER),
    }
    peak_month = sorted(MONTHS, key=lambda m: (-monthly[m["month"]]["total"], m["month"]))[0]
    low_month = sorted(MONTHS, key=lambda m: (monthly[m["month"]]["total"], m["month"]))[0]
    wake_peak = sorted(MONTHS, key=lambda m: (-monthly[m["month"]]["wk"], m["month"]))[0]
    wake_low = sorted(MONTHS, key=lambda m: (monthly[m["month"]]["wk"], m["month"]))[0]
    max_maint = max(monthly[m["month"]]["maint_days"] for m in MONTHS)
    maint_peak_months = [m["month"] for m in MONTHS if monthly[m["month"]]["maint_days"] == max_maint]
    max_window = max(r["md"] for r in rows)
    longest = sorted([r for r in rows if r["md"] == max_window and r["md"] > 0], key=lambda r: (r["month"], r["unit"]))
    zero_maint = [u for u in UNIT_ORDER if annual[u]["maint"] == 0]
    year = {
        "peak_month": peak_month, "low_month": low_month,
        "wake_peak_month": wake_peak, "wake_low_month": wake_low,
        "maint_peak_days": max_maint, "maint_peak_months": maint_peak_months,
        "max_window": max_window, "longest": longest, "zero_maint": zero_maint,
    }
    return rows, by_key, by_month, by_unit, monthly, annual, ann_order, totals, year


ROWS, ROW_BY_KEY, ROWS_BY_MONTH, ROWS_BY_UNIT, MONTHLY, ANNUAL, LEGEND_ORDER, TOTALS, YEAR = _derive()


def insight(month: int, view: str) -> str:
    """与 engine.insight 同口径的期望文案（独立用 Python 复算，不读 reference/）。"""
    mo = MONTHLY[month]
    yr = YEAR
    tie_note = ""
    if mo["ties"]:
        parts = []
        for t in mo["ties"]:
            names = "、".join(f"{r['unit']} {TURBINE_BY_ID[r['unit']]['name']}" for r in t["units"])
            parts.append(f"{names} 同以 {fmt1(t['gen'])} MWh 并列第 {t['rank']}")
        tie_note = "并列：" + "；".join(parts) + "。"
    if view == "ridge":
        return (f"{month}月 · 场级发电 {fmt1(mo['total'])} MWh（8 台月均 {fmt1(mo['avg'])} MWh）；"
                f"{mo['champ']['unit']} {TURBINE_BY_ID[mo['champ']['unit']]['name']} {fmt1(mo['champ']['gen'])} MWh 居首，"
                f"{mo['last']['unit']} {TURBINE_BY_ID[mo['last']['unit']]['name']} {fmt1(mo['last']['gen'])} MWh 垫底；"
                f"容量系数 {fmt_pct(mo['cf_min']['cf'])}–{fmt_pct(mo['cf_max']['cf'])}。{tie_note}")
    if view == "rose":
        return (f"{month}月 · 主导风向 {mo['dir_mode']}（8 台中 {mo['dir_count']} 台）；"
                f"场级平均风速 {fmt_wind(mo['avg_wind'])} m/s（{mo['max_wind']['unit']} {TURBINE_BY_ID[mo['max_wind']['unit']]['name']} {fmt_wind(mo['max_wind']['wind'])} 最高、"
                f"{mo['min_wind']['unit']} {TURBINE_BY_ID[mo['min_wind']['unit']]['name']} {fmt_wind(mo['min_wind']['wind'])} 最低）；"
                f"当月发电 {fmt1(mo['total'])} MWh。")
    if view == "curve":
        return (f"{month}月 · 场级容量系数 {fmt_pct(mo['cf'])}，{mo['cf_max']['unit']} {TURBINE_BY_ID[mo['cf_max']['unit']]['name']} {fmt_pct(mo['cf_max']['cf'])} 最高、"
                f"{mo['cf_min']['unit']} {TURBINE_BY_ID[mo['cf_min']['unit']]['name']} {fmt_pct(mo['cf_min']['cf'])} 最低；"
                f"平均风速 {fmt_wind(mo['avg_wind'])} m/s；理论曲线在 {fmt_wind(mo['avg_wind'])} m/s 处为 {fmt_pct(ref_cf1(mo['avg_wind']))}。")
    if view == "maint":
        if mo["maint_days"] == 0:
            phrase = "无计划检修"
        else:
            units = "、".join(f"{u['unit']} {TURBINE_BY_ID[u['unit']]['name']} {u['md']} 天" for u in mo["maint_units"])
            phrase = f"计划检修 {mo['maint_days']} 天（{units}）"
        if len(yr["maint_peak_months"]) == 1:
            peak_text = f"{yr['maint_peak_months'][0]} 月 {yr['maint_peak_days']} 天最集中"
        else:
            peak_text = " 月与 ".join(str(x) for x in yr["maint_peak_months"]) + f" 月各 {yr['maint_peak_days']} 天最集中"
        longest_text = "、".join(f"{x['unit']} {TURBINE_BY_ID[x['unit']]['name']} {x['month']} 月" for x in yr["longest"])
        return (f"{month}月 · {phrase}，场级可利用率 {fmt_pct(mo['av'])}；"
                f"全年检修 {TOTALS['maint']} 天 / {TOTALS['windows']} 个窗口，{peak_text}；"
                f"最长窗口 {yr['max_window']} 天（{longest_text}）。")
    if view == "wake":
        return (f"{month}月 · 场级尾流损失率 {fmt_pct(mo['wk'])}（尾流损失 {fmt1(mo['wake'])} MWh）；"
                f"{mo['max_wake']['unit']} {TURBINE_BY_ID[mo['max_wake']['unit']]['name']} {fmt_pct(mo['max_wake']['wk'])} 最高、"
                f"{mo['min_wake']['unit']} {TURBINE_BY_ID[mo['min_wake']['unit']]['name']} {fmt_pct(mo['min_wake']['wk'])} 最低；"
                f"全年 {yr['wake_peak_month']['month']} 月最高 {fmt_pct(MONTHLY[yr['wake_peak_month']['month']]['wk'])}。")
    raise ValueError(view)


CSV_COLS = ["机位", "名称", "月份", "发电量(MWh)", "平均风速(m/s)", "主导风向", "容量系数(%)", "等效满发小时(h)",
            "可用小时(h)", "可利用率(%)", "尾流损失电量(MWh)", "尾流损失率(%)", "月度名次", "检修天数"]


def csv_cells(row) -> list[str]:
    return [
        row["unit"], TURBINE_BY_ID[row["unit"]]["name"], f"{row['month']}月", f"{row['gen']:.1f}", f"{row['wind']:.1f}",
        row["dir"], f"{row['cf']:.1f}", f"{row['eq']:.1f}", f"{row['avail']:.1f}", f"{row['av']:.1f}",
        f"{row['wake']:.1f}", f"{row['wk']:.1f}", str(row["rank"]), str(row["md"]),
    ]


def ordered_rows():
    out = []
    for m in range(1, 13):
        out.extend(MONTHLY[m]["rank_order"])
    return out


def csv_rows() -> list[list[str]]:
    return [csv_cells(r) for r in ordered_rows()]


def table_rows() -> list[list[str]]:
    """数据表显示口径：千分位用于发电量/等效小时/可用小时/尾流电量（CSV 不带千分位）。"""
    out = []
    for r in ordered_rows():
        out.append([
            r["unit"], TURBINE_BY_ID[r["unit"]]["name"], f"{r['month']}月", fmt1(r["gen"]), fmt_wind(r["wind"]),
            r["dir"], f"{r['cf']:.1f}", fmt1(r["eq"]), fmt1(r["avail"]), f"{r['av']:.1f}",
            fmt1(r["wake"]), f"{r['wk']:.1f}", str(r["rank"]), str(r["md"]),
        ])
    return out


def kpis() -> dict:
    champ = LEGEND_ORDER[0]
    runner = LEGEND_ORDER[1]
    lead = (ANNUAL[champ]["gen10"] - ANNUAL[runner]["gen10"]) / 10.0
    return {
        "kpi-total-gen": fmt1(TOTALS["gen"]),
        "kpi-total-gen-sub": f"MWh · 年等效小时 {fmt1(TOTALS['eq'])} h",
        "kpi-cf": fmt_pct(TOTALS["cf"]),
        "kpi-cf-sub": "装机 32.0 MW · 8 × 4.0 MW",
        "kpi-avail": fmt_pct(TOTALS["av"]),
        "kpi-avail-sub": f"非计划停机 {fmt1(TOTALS['outage'])} h",
        "kpi-wake": fmt_pct(TOTALS["wk"]),
        "kpi-wake-sub": f"尾流损失 {fmt1(TOTALS['wake'])} MWh",
        "kpi-champion": f"{champ} {TURBINE_BY_ID[champ]['name']}",
        "kpi-champion-sub": f"{fmt1(ANNUAL[champ]['gen'])} MWh · 领先 {fmt1(lead)} MWh",
        "kpi-maint": f"{TOTALS['maint']} 天",
        "kpi-maint-sub": f"{TOTALS['windows']} 个窗口 · 最长 {YEAR['max_window']} 天",
    }


def month_readouts(month: int) -> dict:
    mo = MONTHLY[month]
    return {
        "month-total": f"{fmt1(mo['total'])} MWh",
        "month-champ": f"{mo['champ']['unit']} {TURBINE_BY_ID[mo['champ']['unit']]['name']} {fmt1(mo['champ']['gen'])} MWh",
        "month-wind": f"{fmt_wind(mo['avg_wind'])} m/s",
        "month-maint": f"{mo['maint_days']} 天 / {mo['maint_windows']} 窗",
    }


# ---------------------------------------------------------------------------
# 五视图目标几何（与 brief §4.5 / engine.layout 同公式；独立 Python 实现）
# ---------------------------------------------------------------------------

def margins(compact: bool):
    return (60, 16, 36, 56) if compact else (70, 36, 44, 50)


def plot_rect(W, H, compact=False, pad_top=0, pad_bottom=0):
    l, r, t, b = margins(compact)
    return {"x0": l, "x1": W - r, "y0": pad_top + t, "y1": H - pad_bottom - b}


def layout(view: str, month: int = 1, unit: str = "", W: int = 964, H: int = 440,
           compact: bool = False, pad_top: int = 0, pad_bottom: int = 0):
    """返回 {marks, band, line_opacity, line_width, axes}；marks[key] 含 x/y/w/h/r/rot/opacity/fill。"""
    plot = plot_rect(W, H, compact, pad_top, pad_bottom)
    pw = plot["x1"] - plot["x0"]
    ph = plot["y1"] - plot["y0"]
    marks = {}
    for t in TURBINES:
        for m in range(1, 13):
            marks[f"{t['id']}-{m}"] = {"x": 0.0, "y": 0.0, "w": 0.0, "h": 0.0, "r": 0.0, "rot": 0.0,
                                       "opacity": 0.0, "fill": UNIT_COLORS[t["id"]]}
    band = {"x": 0.0, "y": 0.0, "w": 0.0, "h": 0.0, "opacity": 0.0}
    axes = {"view": view, "plot": plot}

    if view == "ridge":
        s = 0.84 if compact else 1.0
        R0, LEN_BASE, LEN_K, H_NORM, H_SEL, TOWER = 16 * s, 9 * s, 32 * s / 45.0, 5.2 * s, 6.8 * s, 0.15
        hubs = {}
        for t in TURBINES:
            hx = plot["x0"] + t["hub_x"] * pw
            hy = plot["y0"] + t["hub_y"] * ph
            hubs[t["id"]] = {"id": t["id"], "name": t["name"], "x": hx, "y": hy, "baseY": hy + TOWER * ph}
        for r in ROWS:
            hub = hubs[r["unit"]]
            theta = -90 + (r["month"] - 1) * 30
            rad = math.radians(theta)
            length = LEN_BASE + LEN_K * r["cf"]
            h = H_SEL if r["month"] == month else H_NORM
            d = R0 + length / 2.0
            cx = hub["x"] + d * math.cos(rad)
            cy = hub["y"] + d * math.sin(rad)
            marks[r["key"]] = {
                "x": cx - length / 2.0, "y": cy - h / 2.0, "w": length, "h": h, "r": h / 2.0, "rot": float(theta),
                "opacity": 1.0 if (r["month"] == month or r["unit"] == unit) else DIM["ridge"],
                "fill": UNIT_COLORS[r["unit"]],
            }
        axes.update({"hubs": hubs, "ridge": [(plot["x0"], plot["y0"] + 0.86 * ph)] +
                     [(hubs[t["id"]]["x"], hubs[t["id"]]["baseY"]) for t in TURBINES] + [(plot["x1"], plot["y0"] + 0.90 * ph)]})
    elif view == "rose":
        cx = (plot["x0"] + plot["x1"]) / 2.0
        cy = (plot["y0"] + plot["y1"]) / 2.0
        r_max = min(pw, ph) * 0.44
        r_min = r_max * 0.30

        def rad_of(v):
            return r_min + (v - WIND_MIN) / (WIND_MAX - WIND_MIN) * (r_max - r_min)

        for r in ROWS:
            rr = rad_of(r["wind"])
            ang = math.radians(DIR_INDEX[r["dir"]] * 22.5)
            x = cx + rr * math.sin(ang)
            y = cy - rr * math.cos(ang)
            dr = 2.4 + 4.4 * math.sqrt(r["gen"] / GEN_SCALE) + (1.4 if r["month"] == month else 0.0)
            marks[r["key"]] = {"x": x - dr, "y": y - dr, "w": 2 * dr, "h": 2 * dr, "r": dr, "rot": 0.0,
                               "opacity": 1.0 if (r["month"] == month or r["unit"] == unit) else DIM["rose"],
                               "fill": UNIT_COLORS[r["unit"]]}
        axes.update({"cx": cx, "cy": cy, "rMax": r_max, "rMin": r_min})
    elif view == "curve":
        def xw(v):
            return plot["x0"] + (v - WIND_MIN) / (WIND_MAX - WIND_MIN) * pw

        def yc(v):
            return plot["y1"] - (v - CF_MIN) / (CF_MAX - CF_MIN) * ph

        for r in ROWS:
            x = xw(r["wind"])
            y = yc(r["cf"])
            dr = 2.4 + 4.4 * math.sqrt(r["gen"] / GEN_SCALE) + (1.4 if r["month"] == month else 0.0)
            marks[r["key"]] = {"x": x - dr, "y": y - dr, "w": 2 * dr, "h": 2 * dr, "r": dr, "rot": 0.0,
                               "opacity": 1.0 if (r["month"] == month or r["unit"] == unit) else DIM["curve"],
                               "fill": UNIT_COLORS[r["unit"]]}
        axes.update({"xw": xw, "yc": yc,
                     "theory": [(xw(v), yc(min(CF_MAX, max(CF_MIN, ref_cf(v))))) for v in
                                [4.4 + 0.2 * i for i in range(29)]]})
    elif view == "maint":
        col_w = pw / 12.0
        row_h = ph / 8.0
        bar_h = 10.5 if compact else 12.0
        dot = 4.0 if compact else 4.4
        dot_off = 7.0 if compact else 9.0
        for r in ROWS:
            mi = UNIT_ORDER.index(r["unit"])
            month_x = plot["x0"] + (r["month"] - 1) * col_w
            cy = plot["y0"] + (mi + 0.5) * row_h
            op = 1.0 if (r["month"] == month or r["unit"] == unit) else DIM["maint"]
            if r["md"] > 0:
                w = max(2.4, r["md"] * 2.4 * col_w / DAYS[r["month"]])
                off = (r["ms"] - 1) / DAYS[r["month"]] * col_w
                x = month_x + min(off, max(0.0, col_w - w - 1.0))
                marks[r["key"]] = {"x": x, "y": cy - bar_h / 2.0, "w": w, "h": bar_h, "r": 3.0, "rot": 0.0,
                                   "opacity": op, "fill": UNIT_COLORS[r["unit"]]}
            else:
                marks[r["key"]] = {"x": month_x + dot_off - dot / 2.0, "y": cy - dot / 2.0, "w": dot, "h": dot,
                                   "r": dot / 2.0, "rot": 0.0, "opacity": op, "fill": UNIT_COLORS[r["unit"]]}
        band = {"x": plot["x0"] + (month - 1) * col_w, "y": plot["y0"], "w": col_w, "h": ph, "opacity": 1.0}
        axes.update({"colW": col_w, "rowH": row_h})
    elif view == "wake":
        col_w = pw / 12.0
        row_h = ph / 8.0
        cell_w = col_w - (4.0 if compact else 12.0)
        cell_h = row_h - (6.0 if compact else 10.0)
        for r in ROWS:
            mi = UNIT_ORDER.index(r["unit"])
            cx = plot["x0"] + (r["month"] - 0.5) * col_w
            cy = plot["y0"] + (mi + 0.5) * row_h
            marks[r["key"]] = {"x": cx - cell_w / 2.0, "y": cy - cell_h / 2.0, "w": cell_w, "h": cell_h,
                               "r": 3.0 if compact else 5.0, "rot": 0.0,
                               "opacity": 1.0 if (r["month"] == month or r["unit"] == unit) else DIM["wake"],
                               "fill": WAKE_COLORS[r["wake_bin"]]}
        band = {"x": plot["x0"] + (month - 1) * col_w, "y": plot["y0"], "w": col_w, "h": ph, "opacity": 1.0}
        axes.update({"colW": col_w, "rowH": row_h, "cellW": cell_w, "cellH": cell_h})

    line_opacity, line_width = {}, {}
    for u in UNIT_ORDER:
        if view != "curve":
            line_opacity[u], line_width[u] = 0.0, 1.3
        elif unit:
            line_opacity[u], line_width[u] = (1.0 if u == unit else 0.28), (2.8 if u == unit else 1.3)
        else:
            line_opacity[u], line_width[u] = 0.55, 1.3
    return {"marks": marks, "band": band, "line_opacity": line_opacity, "line_width": line_width, "axes": axes}


def unit_line_keys(unit: str):
    """功率曲线视图机位折线点集：按平均风速升序、同风速按月升序。"""
    return [r["key"] for r in sorted(ROWS_BY_UNIT[unit], key=lambda r: (r["wind"], r["month"]))]


def export_layout(view: str, month: int, unit: str = ""):
    return layout(view, month, unit, EXPORT_W, EXPORT_H, compact=False, pad_top=112, pad_bottom=72)
