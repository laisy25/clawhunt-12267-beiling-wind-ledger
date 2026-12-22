#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""北岭风书 · 2026 年度运行解剖 —— 输入数据确定性生成器。

用法（包根）：
    python input/generate.py          # 生成 input/data/* 与 reference/data.js
    python input/generate.py --check  # 只校验：磁盘文件与生成器常量表逐字节一致（不写盘）

约定：
  - 96 行「机位 × 月」原始记录写死在本文件的 RAW 常量表中；无随机、无时间依赖、无外部库。
  - 派生值（容量系数、等效满发小时、可利用率、尾流损失率、月度名次、年度合计）不落盘，
    由 reference/engine.js 实时计算，并由 tests/oracle.py 独立复算。
  - 原始字段（9 列）：unit_id, month, generation_mwh, wind_ms, wind_dir,
    availability_hours, wake_loss_mwh, maint_days, maint_start_day。
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "input" / "data"
REF = ROOT / "reference"

# ---------------------------------------------------------------------------
# 1) 机位元数据（原创虚构；坐标为山脊机位图的归一化轮毂位置 0–1）
# ---------------------------------------------------------------------------
TURBINES = [
    {"id": "T01", "name": "鹰嘴", "altitude_m": 1286, "commissioned": "2021-06", "hub_x": 0.075, "hub_y": 0.60, "capacity_mw": 4.0, "hub_height_m": 100, "rotor_diameter_m": 165, "note": ""},
    {"id": "T02", "name": "老松", "altitude_m": 1242, "commissioned": "2021-06", "hub_x": 0.195, "hub_y": 0.46, "capacity_mw": 4.0, "hub_height_m": 100, "rotor_diameter_m": 165, "note": ""},
    {"id": "T03", "name": "石门", "altitude_m": 1318, "commissioned": "2021-07", "hub_x": 0.315, "hub_y": 0.56, "capacity_mw": 4.0, "hub_height_m": 100, "rotor_diameter_m": 165, "note": ""},
    {"id": "T04", "name": "风口", "altitude_m": 1356, "commissioned": "2021-07", "hub_x": 0.435, "hub_y": 0.40, "capacity_mw": 4.0, "hub_height_m": 100, "rotor_diameter_m": 165, "note": ""},
    {"id": "T05", "name": "云台", "altitude_m": 1402, "commissioned": "2021-08", "hub_x": 0.555, "hub_y": 0.52, "capacity_mw": 4.0, "hub_height_m": 100, "rotor_diameter_m": 165, "note": ""},
    {"id": "T06", "name": "北坡", "altitude_m": 1268, "commissioned": "2021-08", "hub_x": 0.675, "hub_y": 0.36, "capacity_mw": 4.0, "hub_height_m": 100, "rotor_diameter_m": 165, "note": ""},
    {"id": "T07", "name": "望海", "altitude_m": 1330, "commissioned": "2022-03", "hub_x": 0.795, "hub_y": 0.48, "capacity_mw": 4.0, "hub_height_m": 100, "rotor_diameter_m": 165, "note": ""},
    {"id": "T08", "name": "灯盏", "altitude_m": 1214, "commissioned": "2025-12", "hub_x": 0.915, "hub_y": 0.62, "capacity_mw": 4.0, "hub_height_m": 100, "rotor_diameter_m": 165, "note": "2025-12 新投运 · 质保期免计划检修"},
]

# ---------------------------------------------------------------------------
# 2) 月份与方位常量
# ---------------------------------------------------------------------------
MONTH_DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]  # 2026 年（平年）
MONTH_HOURS = [d * 24 for d in MONTH_DAYS]                    # 744/672/...
DIRS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]

# ---------------------------------------------------------------------------
# 3) 96 行原始记录（固定常量表；无随机、无时间依赖）
#    列：unit_id, month, generation_mwh, wind_ms, wind_dir,
#        availability_hours, wake_loss_mwh, maint_days, maint_start_day
#    已知边界（详见 brief.md §4.2–4.4 与 rubric.md）：
#      - 容量系数半入：T04-M1 1376.4→46.25→46.3；T06-M1 1078.8→36.25→36.3；
#        T03-M2 974.4→36.25→36.3；T06-M4 957.6→33.25→33.3；T05-M7 483.6→16.25→16.3；
#        T03-M4 956.7→33.219→33.2（边界下侧，与 T06-M4 差 0.9 MWh）。
#      - 可利用率半入：T03-M1 743.6→99.946→99.9；T05-M3 / T06-M5 743.7→99.960→100.0；
#        T02-M2 671.7→99.955→100.0；T01-M8 743.5→99.933→99.9；T07-M12 743.6→99.946→99.9。
#      - 尾流损失率半入：T03-M1 87.0/(1113.0+87.0)=7.25→7.3；T05-M11 244.7/(1429.3+244.7)=14.62→14.6。
#      - 月度并列：5 月 T02/T07 700.0 并列第 3；8 月 T03/T06/T07 410.0 并列第 4；
#        11 月 T02/T04 1250.0 并列第 2（均跳号）。
#      - 月度冠军：T05 云台 10 个月居首；T04 风口在 4 月（1340.0）与 10 月（1050.0）登顶。
#      - 检修：T08 全年 0 天；T06-M9 与 T03-M12 各 3 天并列最长；T03-M12 窗口止于月末。
# ---------------------------------------------------------------------------
RAW = [
    ("T01", 1, 980.7, 8.2, "NW", 744.0, 35.9, 0, 0),
    ("T01", 2, 877.0, 8.2, "NW", 670.2, 31.5, 0, 0),
    ("T01", 3, 1086.3, 8.5, "NNW", 738.0, 36.7, 0, 0),
    ("T01", 4, 872.2, 8.0, "N", 718.2, 30.1, 1, 9),
    ("T01", 5, 572.8, 6.8, "NE", 736.0, 20.2, 0, 0),
    ("T01", 6, 378.7, 6.0, "S", 716.4, 13.9, 2, 8),
    ("T01", 7, 259.2, 5.3, "SSE", 744.0, 9.9, 0, 0),
    ("T01", 8, 352.0, 5.8, "SE", 743.5, 13.2, 0, 0),
    ("T01", 9, 554.3, 6.8, "S", 720.0, 19.9, 1, 15),
    ("T01", 10, 710.0, 7.1, "WNW", 742.2, 26.0, 0, 0),
    ("T01", 11, 949.1, 8.2, "NW", 720.0, 42.5, 1, 22),
    ("T01", 12, 980.7, 8.2, "NW", 743.2, 38.1, 0, 0),
    ("T02", 1, 1278.7, 8.8, "NW", 744.0, 73.1, 0, 0),
    ("T02", 2, 1111.0, 8.7, "NNW", 671.7, 62.2, 0, 0),
    ("T02", 3, 1366.2, 9.0, "N", 744.0, 71.8, 0, 0),
    ("T02", 4, 1077.6, 8.4, "NNE", 720.0, 57.9, 0, 0),
    ("T02", 5, 700.0, 7.2, "NNE", 741.6, 38.4, 1, 20),
    ("T02", 6, 524.4, 6.5, "SSE", 712.0, 30.0, 0, 0),
    ("T02", 7, 379.3, 5.8, "S", 744.0, 22.6, 0, 0),
    ("T02", 8, 471.0, 6.2, "SSE", 744.0, 27.5, 0, 0),
    ("T02", 9, 708.4, 7.2, "SSW", 694.0, 39.7, 0, 0),
    ("T02", 10, 856.7, 7.6, "W", 744.0, 49.0, 2, 12),
    ("T02", 11, 1250.0, 8.7, "WNW", 714.0, 87.6, 0, 0),
    ("T02", 12, 1242.4, 8.7, "NNW", 744.0, 75.4, 0, 0),
    ("T03", 1, 1113.0, 8.5, "NNW", 743.6, 87.0, 0, 0),
    ("T03", 2, 974.4, 8.4, "NW", 672.0, 72.6, 0, 0),
    ("T03", 3, 1203.6, 8.7, "NNW", 711.6, 84.1, 0, 0),
    ("T03", 4, 956.7, 8.2, "N", 720.0, 68.3, 0, 0),
    ("T03", 5, 649.3, 7.0, "NE", 744.0, 47.4, 0, 0),
    ("T03", 6, 458.7, 6.3, "S", 716.8, 34.9, 1, 18),
    ("T03", 7, 306.5, 5.5, "SSE", 744.0, 24.3, 0, 0),
    ("T03", 8, 410.0, 6.0, "SE", 734.0, 31.8, 0, 0),
    ("T03", 9, 628.3, 7.0, "S", 720.0, 46.8, 0, 0),
    ("T03", 10, 736.8, 7.3, "WNW", 744.0, 56.1, 0, 0),
    ("T03", 11, 1054.8, 8.4, "NW", 720.0, 98.8, 0, 0),
    ("T03", 12, 1089.9, 8.4, "NW", 735.8, 88.1, 3, 24),
    ("T04", 1, 1376.4, 8.9, "NW", 744.0, 142.1, 0, 0),
    ("T04", 2, 1201.7, 8.8, "WNW", 672.0, 121.5, 0, 0),
    ("T04", 3, 1516.4, 9.2, "NW", 742.0, 143.4, 0, 0),
    ("T04", 4, 1340.0, 8.6, "NNW", 720.0, 129.6, 0, 0),
    ("T04", 5, 829.3, 7.4, "E", 732.0, 82.0, 0, 0),
    ("T04", 6, 601.8, 6.7, "SSW", 720.0, 62.1, 0, 0),
    ("T04", 7, 443.2, 6.0, "SE", 742.4, 47.7, 0, 0),
    ("T04", 8, 544.2, 6.4, "S", 744.0, 57.4, 0, 0),
    ("T04", 9, 802.5, 7.4, "SSE", 680.0, 81.1, 2, 10),
    ("T04", 10, 1050.0, 7.8, "NW", 744.0, 108.4, 2, 22),
    ("T04", 11, 1250.0, 8.8, "NNW", 715.6, 159.9, 0, 0),
    ("T04", 12, 1343.9, 8.8, "WNW", 744.0, 147.7, 0, 0),
    ("T05", 1, 1518.1, 9.1, "NW", 744.0, 208.3, 0, 0),
    ("T05", 2, 1320.7, 9.0, "NW", 662.0, 177.2, 0, 0),
    ("T05", 3, 1617.9, 9.3, "NNW", 743.7, 202.7, 0, 0),
    ("T05", 4, 1324.1, 8.8, "N", 720.0, 169.8, 0, 0),
    ("T05", 5, 925.8, 7.6, "NE", 744.0, 121.5, 0, 0),
    ("T05", 6, 679.8, 6.9, "S", 699.0, 93.3, 0, 0),
    ("T05", 7, 483.6, 6.1, "SSE", 741.2, 69.3, 2, 14),
    ("T05", 8, 618.6, 6.6, "SE", 744.0, 86.7, 0, 0),
    ("T05", 9, 895.9, 7.6, "S", 720.0, 120.2, 0, 0),
    ("T05", 10, 1036.7, 7.9, "WNW", 741.2, 142.2, 0, 0),
    ("T05", 11, 1429.3, 9.0, "NW", 720.0, 244.7, 1, 6),
    ("T05", 12, 1476.9, 9.0, "NW", 742.8, 216.0, 0, 0),
    ("T06", 1, 1078.8, 8.4, "NNW", 744.0, 106.0, 0, 0),
    ("T06", 2, 925.0, 8.3, "NNW", 672.0, 88.9, 0, 0),
    ("T06", 3, 1178.0, 8.7, "N", 744.0, 106.0, 0, 0),
    ("T06", 4, 957.6, 8.1, "NNE", 686.0, 88.1, 0, 0),
    ("T06", 5, 610.2, 6.9, "NNE", 743.7, 57.4, 0, 0),
    ("T06", 6, 427.9, 6.2, "SSE", 720.0, 42.0, 2, 4),
    ("T06", 7, 330.0, 5.5, "S", 744.0, 33.8, 0, 0),
    ("T06", 8, 410.0, 5.9, "SSE", 744.0, 41.1, 0, 0),
    ("T06", 9, 590.6, 6.9, "SSW", 712.4, 56.8, 3, 8),
    ("T06", 10, 694.3, 7.2, "W", 742.4, 68.2, 1, 20),
    ("T06", 11, 1001.0, 8.3, "WNW", 708.0, 121.7, 0, 0),
    ("T06", 12, 1034.4, 8.3, "NNW", 744.0, 108.1, 0, 0),
    ("T07", 1, 1229.7, 8.7, "NW", 744.0, 87.7, 0, 0),
    ("T07", 2, 1067.9, 8.6, "W", 641.2, 74.6, 0, 0),
    ("T07", 3, 1315.1, 8.9, "NW", 744.0, 86.1, 0, 0),
    ("T07", 4, 1034.3, 8.3, "NNW", 720.0, 69.2, 0, 0),
    ("T07", 5, 700.0, 7.1, "E", 744.0, 47.9, 0, 0),
    ("T07", 6, 496.0, 6.4, "SE", 713.2, 35.4, 0, 0),
    ("T07", 7, 355.2, 5.7, "SE", 744.0, 26.4, 0, 0),
    ("T07", 8, 410.0, 6.1, "E", 742.6, 29.8, 1, 18),
    ("T07", 9, 715.0, 7.1, "SW", 720.0, 49.9, 0, 0),
    ("T07", 10, 818.2, 7.5, "WSW", 736.0, 58.3, 1, 26),
    ("T07", 11, 1155.7, 8.6, "NW", 720.0, 101.4, 0, 0),
    ("T07", 12, 1194.3, 8.6, "N", 743.6, 90.4, 0, 0),
    ("T08", 1, 858.4, 8.0, "WNW", 744.0, 43.1, 0, 0),
    ("T08", 2, 742.6, 7.9, "NW", 672.0, 36.6, 0, 0),
    ("T08", 3, 924.5, 8.2, "WNW", 744.0, 42.7, 0, 0),
    ("T08", 4, 761.5, 7.8, "NW", 720.0, 35.9, 0, 0),
    ("T08", 5, 469.3, 6.5, "N", 744.0, 22.6, 0, 0),
    ("T08", 6, 318.0, 5.8, "S", 720.0, 16.0, 0, 0),
    ("T08", 7, 211.7, 5.1, "E", 744.0, 11.1, 0, 0),
    ("T08", 8, 276.8, 5.5, "SE", 744.0, 14.2, 0, 0),
    ("T08", 9, 454.2, 6.5, "SSE", 715.8, 22.4, 0, 0),
    ("T08", 10, 562.9, 6.9, "WNW", 744.0, 28.3, 0, 0),
    ("T08", 11, 830.7, 8.0, "NNW", 720.0, 51.1, 0, 0),
    ("T08", 12, 830.5, 7.9, "NW", 744.0, 44.3, 0, 0),
]

CSV_COLS = [
    "unit_id", "month", "generation_mwh", "wind_ms", "wind_dir",
    "availability_hours", "wake_loss_mwh", "maint_days", "maint_start_day",
]


def build_meta():
    return {
        "story": "北岭风书",
        "subtitle": "2026 年度运行解剖",
        "brand": "岚岭能源 · 北岭风电场",
        "client": "岚岭新能源有限公司（虚构）",
        "note": "虚构运行样本：8 台虚构风机 × 12 个月，全部数据为原创合成，不含任何真实电场、生产或个人信息。",
        "year": 2026,
        "capacity_mw": 4.0,
        "turbine_count": 8,
        "total_capacity_mw": 32.0,
        "calendar_hours": 8760,
        "unit_order": [t["id"] for t in TURBINES],
        "months": [{"month": i + 1, "label": "%d月" % (i + 1), "days": MONTH_DAYS[i], "hours": MONTH_HOURS[i]} for i in range(12)],
        "dirs": DIRS,
        "units": [{"id": t["id"], "name": t["name"], "altitude_m": t["altitude_m"], "commissioned": t["commissioned"]} for t in TURBINES],
    }


def build_rows():
    out = []
    for (uid, m, gen, wind, wdir, avail, wake, md, ms) in RAW:
        out.append({
            "unit_id": uid,
            "month": m,
            "generation_mwh": gen,
            "wind_ms": wind,
            "wind_dir": wdir,
            "availability_hours": avail,
            "wake_loss_mwh": wake,
            "maint_days": md,
            "maint_start_day": ms,
        })
    return out


def build_csv():
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(CSV_COLS)
    for r in build_rows():
        w.writerow([
            r["unit_id"], r["month"], "%.1f" % r["generation_mwh"], "%.1f" % r["wind_ms"], r["wind_dir"],
            "%.1f" % r["availability_hours"], "%.1f" % r["wake_loss_mwh"], r["maint_days"], r["maint_start_day"],
        ])
    return buf.getvalue()


def build_data_js():
    payload = {"meta": build_meta(), "turbines": TURBINES, "rows": build_rows()}
    return "window.STORY_DATA = " + json.dumps(payload, ensure_ascii=False, indent=2) + ";\n"


def targets():
    return {
        DATA / "wind.csv": build_csv(),
        DATA / "turbines.json": json.dumps(TURBINES, ensure_ascii=False, indent=2) + "\n",
        DATA / "meta.json": json.dumps(build_meta(), ensure_ascii=False, indent=2) + "\n",
        REF / "data.js": build_data_js(),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    files = targets()
    if args.check:
        bad = []
        for path, content in files.items():
            if not path.is_file():
                bad.append("缺 %s" % path.relative_to(ROOT))
                continue
            if path.read_text(encoding="utf-8") != content:
                bad.append("%s 与生成器不一致" % path.relative_to(ROOT))
        if bad:
            print("[fail] " + "；".join(bad))
            return 1
        print("OK: input/data/* 与 reference/data.js 均与生成器一致（%d 个文件）" % len(files))
        return 0
    for path, content in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
        print("[ok] %s（%d bytes）" % (path.relative_to(ROOT), len(content.encode("utf-8"))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
