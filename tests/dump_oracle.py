#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""导出独立复算的关键数字（rubric 对照用）。

用法（包根）：
    python tests/dump_oracle.py                    # 打印并写入 evidence/oracle.txt
    python tests/dump_oracle.py --out <路径>
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import oracle as O  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def build_text() -> str:
    t = O.TOTALS
    k = O.kpis()
    lines = []
    lines.append("# 独立复算（oracle）· 北岭风书 · 2026 年度运行解剖")
    lines.append("# 只读 input/data/ 原始 9 列；不引用 reference/ 代码。")
    lines.append("")
    lines.append("## 场级总览")
    lines.append(f"年发电量 {O.fmt1(t['gen'])} MWh；年等效小时 {O.fmt1(t['eq'])} h；加权容量系数 {O.fmt_pct(t['cf'])}")
    lines.append(f"加权可利用率 {O.fmt_pct(t['av'])}（非计划停机 {O.fmt1(t['outage'])} h）；平均尾流损失率 {O.fmt_pct(t['wk'])}（尾流损失 {O.fmt1(t['wake'])} MWh）")
    lines.append(f"计划检修 {t['maint']} 天 / {t['windows']} 个窗口；最长窗口 {O.YEAR['max_window']} 天；零检修机位：{'、'.join(O.YEAR['zero_maint'])}")
    lines.append(f"最高月：{O.YEAR['peak_month']['month']} 月（{O.fmt1(O.MONTHLY[O.YEAR['peak_month']['month']]['total'])} MWh）；最低月：{O.YEAR['low_month']['month']} 月（{O.fmt1(O.MONTHLY[O.YEAR['low_month']['month']]['total'])} MWh）")
    lines.append(f"尾流最高月：{O.YEAR['wake_peak_month']['month']} 月（{O.fmt_pct(O.MONTHLY[O.YEAR['wake_peak_month']['month']]['wk'])}）；最低月：{O.YEAR['wake_low_month']['month']} 月（{O.fmt_pct(O.MONTHLY[O.YEAR['wake_low_month']['month']]['wk'])}）")
    lines.append("")
    lines.append("## 年度名次（年发电量降序；并列同名次、跳号）")
    for u in O.LEGEND_ORDER:
        a = O.ANNUAL[u]
        lines.append(
            f"  #{a['rank']} {u} {O.TURBINE_BY_ID[u]['name']}：{O.fmt1(a['gen'])} MWh | CF {O.fmt_pct(a['cf'])} | "
            f"可利用率 {O.fmt_pct(a['av'])} | 尾流 {O.fmt_pct(a['wk'])} | 等效 {O.fmt1(a['eq'])} h | "
            f"最高 {a['best']['month']} 月 {O.fmt1(a['best']['gen'])} | 最低 {a['worst']['month']} 月 {O.fmt1(a['worst']['gen'])} | "
            f"检修 {a['maint']} 天 / {a['windows']} 窗"
        )
    lines.append("")
    lines.append("## 月度（发电量降序；并列标 *）")
    for m in range(1, 13):
        mo = O.MONTHLY[m]
        parts = []
        for r in mo["rank_order"]:
            mark = "*" if sum(1 for x in mo["rank_order"] if x["g10"] == r["g10"]) > 1 else ""
            parts.append(f"{r['unit']}:{O.fmt1(r['gen'])}#{r['rank']}{mark}(CF {O.fmt_pct(r['cf'])}/AV {O.fmt_pct(r['av'])}/WK {O.fmt_pct(r['wk'])})")
        lines.append(f"### {m} 月：场级 {O.fmt1(mo['total'])} MWh｜CF {O.fmt_pct(mo['cf'])}｜AV {O.fmt_pct(mo['av'])}｜WK {O.fmt_pct(mo['wk'])}｜平均风速 {O.fmt_wind(mo['avg_wind'])} m/s｜主导风向 {mo['dir_mode']}（{mo['dir_count']} 台）｜检修 {mo['maint_days']} 天/{mo['maint_windows']} 窗")
        lines.append("  " + " ".join(parts))
    lines.append("")
    lines.append("## 边界样例")
    for u, m, field, exp in [
        ("T04", 1, "cf", "46.3%"), ("T06", 1, "cf", "36.3%"), ("T03", 2, "cf", "36.3%"),
        ("T03", 4, "cf", "33.2%"), ("T06", 4, "cf", "33.3%"), ("T05", 7, "cf", "16.3%"),
        ("T03", 1, "av", "99.9%"), ("T05", 3, "av", "100.0%"), ("T06", 5, "av", "100.0%"),
        ("T02", 2, "av", "100.0%"), ("T01", 8, "av", "99.9%"), ("T07", 12, "av", "99.9%"),
        ("T03", 1, "wk", "7.3%"), ("T05", 11, "wk", "14.6%"), ("T08", 9, "av", "99.4%"),
    ]:
        r = O.ROW_BY_KEY[f"{u}-{m}"]
        val = {"cf": O.fmt_pct(r["cf"]), "av": O.fmt_pct(r["av"]), "wk": O.fmt_pct(r["wk"])}[field]
        assert val == exp, f"边界 {u}-{m} {field}={val} 期望 {exp}"
        raw = {
            "cf": r["gen"] / (O.CAP * O.HOURS[m]) * 100,
            "av": r["avail"] / O.HOURS[m] * 100,
            "wk": r["wake"] / (r["gen"] + r["wake"]) * 100,
        }[field]
        lines.append(f"- {u}-{m} {field}：raw {raw:.4f} → {val}（发电 {O.fmt1(r['gen'])} / 可用 {O.fmt1(r['avail'])} / 尾流 {O.fmt1(r['wake'])}）")
    lines.append(f"- T08 年度可利用率 {O.fmt_pct(O.ANNUAL['T08']['av'])}（年可用 {O.fmt1(O.ANNUAL['T08']['avail10'] / 10)} / 8760 h）")
    lines.append("- 月度并列：5 月 T02/T07 700.0 并列第 3；8 月 T03/T06/T07 410.0 并列第 4；11 月 T02/T04 1250.0 并列第 2")
    lines.append("- 月度冠军：T05 云台 10 个月居首；T04 风口 4 月（1,340.0）与 10 月（1,050.0）登顶")
    lines.append("- 检修：T08 灯盏全年 0 天；T06 北坡 9 月与 T03 石门 12 月各 3 天并列最长；T03-M12 窗口止于月末")
    lines.append("")
    lines.append("## KPI（与页面 data-testid 对应）")
    for key, val in k.items():
        lines.append(f"- {key}: {val}")
    lines.append("")
    lines.append("## 看点（5 视图 × 12 月，与页面 insight 逐字一致）")
    for m in range(1, 13):
        for v in O.VIEWS:
            lines.append(f"- [{v}·{m}月] {O.insight(m, v)}")
    lines.append("")
    lines.append("## 导出/数据表抽查")
    rows = O.csv_rows()
    lines.append(f"- CSV：{len(rows)} 行 × {len(O.CSV_COLS)} 列；表头 = {', '.join(O.CSV_COLS)}")
    lines.append(f"- CSV 首行：{rows[0]}")
    lines.append(f"- CSV 末行：{rows[-1]}")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "evidence" / "oracle.txt"))
    args = ap.parse_args()
    text = build_text()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes((text + "\n").encode("utf-8"))
    print(text)
    print(f"\n[ok] 已写入 {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
