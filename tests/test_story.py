# -*- coding: utf-8 -*-
"""北岭风书 · 2026 年度运行解剖 — 题包与参考成品验收测试。

分两层：
  A. 题包与数据层（不启动浏览器）：四部分齐全、数据可复现、独立 oracle（半入/并列/名次/KPI/看点/CSV）、
     rubric 可判定性、来源/授权/去重/设计稿/证据清单/README。
  B. 参考成品层（离线 Playwright）：零网络启动、五视图几何与 oracle 对账、月份焦点、选中/档案/提示、
     连续变形与打断、播放/速度/循环、减少动态、键盘、深链、复制链接、SVG/CSV 导出、数据表、
     手机/桌面布局、无障碍、尺寸重排。

oracle.py 只读 input/data/ 原始 9 列独立复算，不引用 reference/ 代码。
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from PIL import Image

import oracle as O
from conftest import APP_URL, ROOT

VIEWS = ["ridge", "rose", "curve", "maint", "wake"]
VIEW_LABELS = {"ridge": "机位", "rose": "风玫瑰", "curve": "功率曲线", "maint": "检修窗口", "wake": "尾流热力"}
SVG_NS = "{http://www.w3.org/2000/svg}"


# ======================================================================
# 通用断言助手
# ======================================================================

def close(a, b, tol=0.02, msg=""):
    assert abs(a - b) <= tol, f"{msg or '数值不一致'}: {a} vs {b} (±{tol})"


def run_py(*args, timeout=180):
    return subprocess.run([sys.executable, *args], cwd=str(ROOT), capture_output=True, text=True,
                          encoding="utf-8", timeout=timeout)


def file_text(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def read_csv_rows(rel):
    with (ROOT / rel).open(encoding="utf-8", newline="") as fh:
        return list(csv.reader(fh))


def parse_svg(text):
    return ET.fromstring(text)


def svg_marks(root):
    out = []
    for el in root.iter():
        if el.tag == SVG_NS + "path" and el.get("data-testid") == "mark":
            out.append({
                "unit": el.get("data-unit"), "month": int(el.get("data-month")), "key": el.get("data-key"),
                "x": float(el.get("data-x")), "y": float(el.get("data-y")),
                "w": float(el.get("data-w")), "h": float(el.get("data-h")),
                "r": float(el.get("data-r")), "rot": float(el.get("data-rot") or "0"),
                "opacity": float(el.get("opacity", "1")), "fill": el.get("fill"),
                "stroke": el.get("stroke"), "strokeWidth": float(el.get("stroke-width") or "0"),
            })
    return out


def svg_lines(root):
    out = []
    for el in root.iter():
        if el.tag == SVG_NS + "path" and el.get("data-testid") == "unit-line":
            out.append({"unit": el.get("data-unit"), "points": int(el.get("data-points", "0")),
                        "opacity": float(el.get("opacity", "1")), "width": float(el.get("stroke-width", "0")),
                        "d": el.get("d", "")})
    return out


def svg_texts(root):
    return [el.text or "" for el in root.iter() if el.tag == SVG_NS + "text"]


def path_pts(d):
    nums = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", d)]
    return list(zip(nums[0::2], nums[1::2]))


def path_bbox(d):
    pts = path_pts(d)
    assert pts, f"空路径：{d[:40]}"
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def _assert_static(app, view):
    for v in VIEWS:
        op = app.static_opacity(v)
        if v == view:
            close(op, 1.0, 0.011, f"静态层 {v} 应为当前视图")
        else:
            close(op, 0.0, 0.011, f"静态层 {v} 应淡出")


def _assert_marks(app, view, month, unit="", compact=False, tol=0.02):
    st = app.state()
    W, H = st["svgW"], st["svgH"]
    exp = O.layout(view, month, unit, W, H, compact=compact)
    marks = app.marks()
    assert len(marks) == 96, f"标记数 {len(marks)} != 96"
    assert len({m["key"] for m in marks}) == 96, "标记 key 重复"
    for m in marks:
        e = exp["marks"][m["key"]]
        close(m["x"], e["x"], tol, f"{m['key']} x")
        close(m["y"], e["y"], tol, f"{m['key']} y")
        close(m["w"], e["w"], tol, f"{m['key']} w")
        close(m["h"], e["h"], tol, f"{m['key']} h")
        close(m["r"], e["r"], tol, f"{m['key']} r")
        close(m["rot"], e["rot"], 0.05, f"{m['key']} rot")
        close(m["cx"], m["x"] + m["w"] / 2, 0.02, f"{m['key']} cx")
        close(m["cy"], m["y"] + m["h"] / 2, 0.02, f"{m['key']} cy")
        close(m["opacity"], e["opacity"], 0.011, f"{m['key']} opacity")
        assert m["fill"].upper() == e["fill"].upper(), f"{m['key']} fill {m['fill']} != {e['fill']}"
        assert m["visible"] is True
        sel = (m["unit"] == unit)
        assert m["selected"] is sel, f"{m['key']} selected"
        if sel:
            assert m["stroke"] == "#ffffff" and m["strokeWidth"] > 0
            close(m["strokeWidth"], 2.0 if compact else 2.4, 0.011, f"{m['key']} stroke-width")
        else:
            assert m["stroke"] == "none" and m["strokeWidth"] == 0
        # 路径：M…Z；包围盒中心 = 标记中心
        assert m["d"].startswith("M") and m["d"].endswith("Z"), f"{m['key']} 路径格式"
        x0, y0, x1, y1 = path_bbox(m["d"])
        close((x0 + x1) / 2, m["cx"], 0.06, f"{m['key']} 路径中心 x")
        close((y0 + y1) / 2, m["cy"], 0.06, f"{m['key']} 路径中心 y")
        if abs(m["rot"]) < 0.01:
            close(x1 - x0, m["w"], 0.06, f"{m['key']} 路径宽")
            close(y1 - y0, m["h"], 0.06, f"{m['key']} 路径高")


def _assert_band(app, view, month, unit="", compact=False):
    st = app.state()
    exp = O.layout(view, month, unit, st["svgW"], st["svgH"], compact=compact)
    b = app.band()
    for k in ("x", "y", "w", "h"):
        close(b[k], exp["band"][k], 0.05, f"色带 {k}")
    close(b["opacity"], exp["band"]["opacity"], 0.011, "色带 opacity")


def _assert_lines(app, view, month, unit="", compact=False):
    st = app.state()
    exp = O.layout(view, month, unit, st["svgW"], st["svgH"], compact=compact)
    marks = {m["key"]: m for m in app.marks()}
    lines = app.lines()
    assert len(lines) == 8
    for l in lines:
        e_op = exp["line_opacity"][l["unit"]]
        e_w = exp["line_width"][l["unit"]]
        close(l["opacity"], e_op, 0.011, f"{l['unit']} 线透明度")
        close(l["width"], e_w, 0.011, f"{l['unit']} 线宽")
        assert l["points"] == 12, f"{l['unit']} 点数 {l['points']}"
        assert l["visible"] is (e_op > 0.5)
        if e_op > 0.001:
            keys = O.unit_line_keys(l["unit"])
            pts = path_pts(l["d"])
            assert len(pts) == 12, f"{l['unit']} 折线点 {len(pts)}"
            for (px, py), k in zip(pts, keys):
                mk = marks[k]
                close(px, mk["cx"], 0.06, f"{l['unit']} 折线点 {k} x")
                close(py, mk["cy"], 0.06, f"{l['unit']} 折线点 {k} y")


def _export_svg(app, tmp_path, name):
    with app.page.expect_download() as dl:
        app.page.locator('[data-testid="export-svg"]').click()
    d = dl.value
    path = tmp_path / name
    d.save_as(str(path))
    raw = path.read_text(encoding="utf-8")
    assert d.suggested_filename == name, f"SVG 文件名 {d.suggested_filename} != {name}"
    assert "http" not in raw.replace("http://www.w3.org/2000/svg", ""), "导出 SVG 含外部 URL"
    assert "<script" not in raw.lower() and "<image" not in raw.lower() and "foreignObject" not in raw
    root = ET.fromstring(raw)
    assert root.tag == SVG_NS + "svg"
    assert root.get("width") == "1200" and root.get("height") == "840"
    assert root.get("viewBox") == "0 0 1200 840"
    return root, raw


def _export_csv(app, tmp_path, name):
    with app.page.expect_download() as dl:
        app.page.locator('[data-testid="export-csv"]').click()
    d = dl.value
    path = tmp_path / name
    d.save_as(str(path))
    assert d.suggested_filename == name
    return path.read_bytes()


# ======================================================================
# A. 题包与数据层
# ======================================================================

def test_four_parts_present():
    """验收 1：四部分齐全，放一个目录/仓库。"""
    for rel in ["brief.md", "rubric.md", "README.md", "SOURCES.md", "LICENSE", "pytest.ini", ".gitignore", ".gitattributes"]:
        assert (ROOT / rel).is_file(), f"缺少 {rel}"
    # 1) 原始需求：三轮演进 + 验收契约
    brief = file_text("brief.md")
    for token in ["R1", "R2", "R3", "第一轮", "第二轮", "第三轮", "验收契约", "原始需求", "输入素材"]:
        assert token in brief, f"brief.md 缺少 {token}"
    for v in ["机位", "风玫瑰", "功率曲线", "检修窗口", "尾流热力"]:
        assert v in brief, f"brief.md 未覆盖视图 {v}"
    for token in ["600", "420", "减少动态", "取消", "并列", "容量系数", "可利用率", "尾流损失率", "跳号"]:
        assert token in brief, f"brief.md 未覆盖关键口径/动效 {token}"
    # 2) 输入素材
    for rel in ["input/README.md", "input/generate.py", "input/data/README.md", "input/data/wind.csv",
                "input/data/turbines.json", "input/data/meta.json", "input/design/design-notes.md",
                "input/design/tokens.json", "input/design/design-desktop.png", "input/design/design-mobile.png",
                "input/design/make_design.py"]:
        assert (ROOT / rel).is_file(), f"缺少输入素材 {rel}"
    # 3) 参考成品（离线、零构建）
    for rel in ["reference/index.html", "reference/styles.css", "reference/data.js", "reference/engine.js", "reference/app.js"]:
        assert (ROOT / rel).is_file(), f"缺少参考成品 {rel}"
    # 4) rubric 与验收原文
    rubric = file_text("rubric.md")
    for token in ["视觉", "功能", "定量", "来源", "是 / 否", "反例", "验收原文", "达标线"]:
        assert token in rubric, f"rubric.md 缺少 {token}"
    readme = file_text("README.md")
    for token in ["brief.md", "input/", "reference/", "rubric.md", "tests/", "evidence/"]:
        assert token in readme, f"README.md 未说明 {token}"
    assert (ROOT / "evidence").is_dir() and (ROOT / "tests").is_dir()


def test_data_reproducible_from_generator():
    """输入数据确定性：generate.py --check 一致；data.js 只含原始字段。"""
    r = run_py("input/generate.py", "--check")
    assert r.returncode == 0, f"generate.py --check 失败：{r.stdout}\n{r.stderr}"
    assert "OK" in r.stdout and "一致" in r.stdout
    rows = read_csv_rows("input/data/wind.csv")
    assert len(rows) == 97 and len(rows[0]) == 9
    assert rows[0] == ["unit_id", "month", "generation_mwh", "wind_ms", "wind_dir", "availability_hours",
                       "wake_loss_mwh", "maint_days", "maint_start_day"]
    body = rows[1:]
    assert len(body) == 96
    assert {r[0] for r in body} == {f"T0{i}" for i in range(1, 9)}
    assert sorted({int(r[1]) for r in body}) == list(range(1, 13))
    for u in [f"T0{i}" for i in range(1, 9)]:
        assert sorted(int(r[1]) for r in body if r[0] == u) == list(range(1, 13)), f"{u} 月份不齐"
    # 原始行与 oracle 一致
    for r in body:
        key = f"{r[0]}-{r[1]}"
        o = O.ROW_BY_KEY[key]
        close(float(r[2]), o["gen"], 0.001, f"{key} 发电量")
        close(float(r[3]), o["wind"], 0.001, f"{key} 风速")
        assert r[4] == o["dir"]
        close(float(r[5]), o["avail"], 0.001, f"{key} 可用小时")
        close(float(r[6]), o["wake"], 0.001, f"{key} 尾流损失")
        assert int(r[7]) == o["md"] and int(r[8]) == o["ms"]
    # 元数据
    turbines = json.loads(file_text("input/data/turbines.json"))
    assert len(turbines) == 8 and [t["id"] for t in turbines] == [f"T0{i}" for i in range(1, 9)]
    assert all(t["capacity_mw"] == 4.0 and t["altitude_m"] > 0 and t["commissioned"] for t in turbines)
    assert [t["name"] for t in turbines] == ["鹰嘴", "老松", "石门", "风口", "云台", "北坡", "望海", "灯盏"]
    meta = json.loads(file_text("input/data/meta.json"))
    assert meta["capacity_mw"] == 4.0 and meta["total_capacity_mw"] == 32.0 and meta["calendar_hours"] == 8760
    assert [m["month"] for m in meta["months"]] == list(range(1, 13))
    assert sum(m["hours"] for m in meta["months"]) == 8760
    assert [m["days"] for m in meta["months"]] == [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    assert len(meta["dirs"]) == 16 and meta["dirs"][0] == "N" and meta["dirs"][14] == "NW"
    assert "虚构" in meta["note"] and "不含任何真实" in meta["note"]
    # data.js 只含原始字段：派生值不得预存
    data_js = file_text("reference/data.js")
    assert "window.STORY_DATA" in data_js
    for bad in ["capacity_factor", "availability_pct", "wake_loss_rate", "monthly_rank", "annual_total",
                "equivalent_hours", "\"rank\"", "\"cf\"", "\"wk\"", "\"av\""]:
        assert bad not in data_js, f"data.js 预存了派生字段 {bad}"
    for good in ["generation_mwh", "wind_ms", "wind_dir", "availability_hours", "wake_loss_mwh",
                 "maint_days", "maint_start_day"]:
        assert good in data_js
    # 原始值量级自洽
    for r in O.ROWS:
        assert 100 < r["gen"] < 2000 and 4.0 <= r["wind"] <= 10.0
        assert 0 < r["avail"] <= O.HOURS[r["month"]] and 0 < r["wake"] < r["gen"]
        assert r["md"] in (0, 1, 2, 3)
        assert (r["md"] == 0) == (r["ms"] == 0)
        if r["md"] > 0:
            assert 1 <= r["ms"] <= 28 and r["ms"] + r["md"] - 1 <= O.DAYS[r["month"]]


def test_oracle_boundaries_and_rounding():
    """半入与边界：容量系数 / 可利用率 / 尾流损失率 / 等效小时；并列与跳号；检修边界。"""
    # 容量系数半入（整数十分位）
    assert O.pct1(13764, 29760) == 46.3      # T04-M1：46.25 → 46.3
    assert O.pct1(10788, 29760) == 36.3      # T06-M1：36.25 → 36.3
    assert O.pct1(9744, 26880) == 36.3       # T03-M2：36.25 → 36.3
    assert O.pct1(9576, 28800) == 33.3       # T06-M4：33.25 → 33.3
    assert O.pct1(9567, 28800) == 33.2       # T03-M4：33.21875 → 33.2
    assert O.pct1(4836, 29760) == 16.3       # T05-M7：16.25 → 16.3
    assert O.ROW_BY_KEY["T04-1"]["cf"] == 46.3 and O.ROW_BY_KEY["T06-1"]["cf"] == 36.3
    assert O.ROW_BY_KEY["T03-2"]["cf"] == 36.3 and O.ROW_BY_KEY["T06-4"]["cf"] == 33.3
    assert O.ROW_BY_KEY["T03-4"]["cf"] == 33.2 and O.ROW_BY_KEY["T05-7"]["cf"] == 16.3
    # 可利用率半入（含 100.0 的两种来源）
    assert O.pct1(7436, 7440) == 99.9        # T03-M1：99.946 → 99.9
    assert O.pct1(7437, 7440) == 100.0       # T05-M3 / T06-M5：99.960 → 100.0
    assert O.pct1(6717, 6720) == 100.0       # T02-M2：99.955 → 100.0
    assert O.pct1(7435, 7440) == 99.9        # T01-M8：99.933 → 99.9
    assert O.pct1(7158, 7200) == 99.4        # T08-M9：99.417 → 99.4
    assert O.ROW_BY_KEY["T03-1"]["av"] == 99.9 and O.ROW_BY_KEY["T05-3"]["av"] == 100.0
    assert O.ROW_BY_KEY["T06-5"]["av"] == 100.0 and O.ROW_BY_KEY["T02-2"]["av"] == 100.0
    assert O.ROW_BY_KEY["T01-8"]["av"] == 99.9 and O.ROW_BY_KEY["T07-12"]["av"] == 99.9
    assert O.ROW_BY_KEY["T08-9"]["av"] == 99.4
    assert O.ANNUAL["T08"]["av"] == 100.0, "T08 年度 99.952% 应半入 100.0"
    # 尾流损失率半入
    assert O.pct1(870, 12000) == 7.3         # T03-M1：87.0/1200.0 = 7.25 → 7.3
    assert O.pct1(2447, 16740) == 14.6       # T05-M11：14.617 → 14.6
    assert O.ROW_BY_KEY["T03-1"]["wk"] == 7.3 and O.ROW_BY_KEY["T05-11"]["wk"] == 14.6
    # 等效满发小时
    assert O.ROW_BY_KEY["T05-3"]["eq"] == 404.5    # 1617.9 / 4 = 404.475 → 404.5
    assert O.ROW_BY_KEY["T08-7"]["eq"] == 52.9     # 211.7 / 4 = 52.925 → 52.9
    assert O.ANNUAL["T05"]["eq"] == 3331.9
    # 极值
    assert min(r["cf"] for r in O.ROWS) == 7.1 and max(r["cf"] for r in O.ROWS) == 54.4
    assert min(r["wk"] for r in O.ROWS) == 3.3 and max(r["wk"] for r in O.ROWS) == 14.6
    assert min(r["wind"] for r in O.ROWS) == 5.1 and max(r["wind"] for r in O.ROWS) == 9.3
    assert max(O.ROWS, key=lambda r: r["wk"])["key"] == "T05-11"
    # 检修边界
    assert O.TOTALS["maint"] == 27 and O.TOTALS["windows"] == 17
    assert O.YEAR["max_window"] == 3 and [x["key"] for x in O.YEAR["longest"]] == ["T06-9", "T03-12"]
    assert O.YEAR["zero_maint"] == ["T08"]
    assert O.ANNUAL["T08"]["maint"] == 0 and O.ANNUAL["T01"]["windows"] == 4 and O.ANNUAL["T06"]["windows"] == 3
    assert O.YEAR["maint_peak_months"] == [9, 10] and O.YEAR["maint_peak_days"] == 6
    assert O.ROW_BY_KEY["T03-12"]["ms"] == 24 and O.ROW_BY_KEY["T06-9"]["ms"] == 8
    # T03-M12 检修窗口止于月末列内（起点 24 日 + 3 天 ×2.4 放大 = 30.2 天 ≤ 31 天）
    g = O.layout("maint", 12, "", 968, 440, compact=False)
    m = g["marks"]["T03-12"]
    col_x0 = g["axes"]["plot"]["x0"] + 11 * g["axes"]["colW"]
    col_x1 = col_x0 + g["axes"]["colW"]
    assert m["x"] + m["w"] <= col_x1 + 0.01, "T03-M12 检修条越出 12 月列"
    assert m["x"] >= col_x0


def test_oracle_annual_and_kpis():
    """年度合计、名次、KPI、机位档案与月/年极值。"""
    t = O.TOTALS
    assert t["gen"] == 81717.8 and t["cf"] == 29.2 and t["av"] == 99.5 and t["wk"] == 7.8
    assert t["eq"] == 2553.7 and t["outage"] == 326.4 and t["wake"] == 6871.6
    assert t["maint"] == 27 and t["windows"] == 17
    assert O.LEGEND_ORDER == ["T05", "T04", "T02", "T07", "T03", "T06", "T01", "T08"]
    assert [O.ANNUAL[u]["rank"] for u in O.LEGEND_ORDER] == [1, 2, 3, 4, 5, 6, 7, 8]
    assert [O.ANNUAL[u]["gen"] for u in O.LEGEND_ORDER] == [13327.4, 12299.4, 10965.7, 10491.4, 9582.0, 9237.8, 8573.0, 7241.1]
    assert O.ANNUAL["T05"]["cf"] == 38.0 and O.ANNUAL["T05"]["av"] == 99.6 and O.ANNUAL["T05"]["wk"] == 12.2
    assert O.ANNUAL["T05"]["best"]["month"] == 3 and O.ANNUAL["T05"]["best"]["gen"] == 1617.9
    assert O.ANNUAL["T05"]["worst"]["month"] == 7 and O.ANNUAL["T05"]["worst"]["gen"] == 483.6
    assert O.ANNUAL["T04"]["best"]["month"] == 3 and O.ANNUAL["T04"]["worst"]["month"] == 7
    assert O.ANNUAL["T01"]["best"]["month"] == 3 and O.ANNUAL["T01"]["worst"]["month"] == 7
    # 领先优势
    lead = (O.ANNUAL["T05"]["gen10"] - O.ANNUAL["T04"]["gen10"]) / 10
    assert lead == 1028.0
    # 年度极值
    assert O.YEAR["peak_month"]["month"] == 3 and O.MONTHLY[3]["total"] == 10208.0
    assert O.YEAR["low_month"]["month"] == 7 and O.MONTHLY[7]["total"] == 2768.7
    assert O.YEAR["wake_peak_month"]["month"] == 11 and O.MONTHLY[11]["wk"] == 9.2
    assert O.YEAR["wake_low_month"]["month"] == 3 and O.MONTHLY[3]["wk"] == 7.0
    # KPI 与页面 data-testid 一一对应
    k = O.kpis()
    assert k == {
        "kpi-total-gen": "81,717.8", "kpi-total-gen-sub": "MWh · 年等效小时 2,553.7 h",
        "kpi-cf": "29.2%", "kpi-cf-sub": "装机 32.0 MW · 8 × 4.0 MW",
        "kpi-avail": "99.5%", "kpi-avail-sub": "非计划停机 326.4 h",
        "kpi-wake": "7.8%", "kpi-wake-sub": "尾流损失 6,871.6 MWh",
        "kpi-champion": "T05 云台", "kpi-champion-sub": "13,327.4 MWh · 领先 1,028.0 MWh",
        "kpi-maint": "27 天", "kpi-maint-sub": "17 个窗口 · 最长 3 天",
    }
    assert O.month_readouts(3) == {"month-total": "10,208.0 MWh", "month-champ": "T05 云台 1,617.9 MWh",
                                   "month-wind": "8.8 m/s", "month-maint": "0 天 / 0 窗"}
    assert O.month_readouts(4)["month-champ"] == "T04 风口 1,340.0 MWh"
    assert O.month_readouts(10)["month-champ"] == "T04 风口 1,050.0 MWh"
    assert O.month_readouts(9)["month-maint"] == "6 天 / 3 窗"
    assert O.month_readouts(10)["month-maint"] == "6 天 / 4 窗"


def test_oracle_monthly_ties_and_champions():
    """月度并列（同名次、跳号）、冠军分布、风向众数与月级聚合。"""
    # 5 月：T02 / T07 并列第 3（各 700.0），下一名 T03 为第 5
    m5 = O.MONTHLY[5]
    assert [(x["unit"], x["rank"]) for x in m5["rank_order"]] == [
        ("T05", 1), ("T04", 2), ("T02", 3), ("T07", 3), ("T03", 5), ("T06", 6), ("T01", 7), ("T08", 8)]
    assert [t["rank"] for t in m5["ties"]] == [3] and [x["unit"] for x in m5["ties"][0]["units"]] == ["T02", "T07"]
    assert m5["ties"][0]["gen"] == 700.0
    # 8 月：T03 / T06 / T07 三台并列第 4（各 410.0），下一名 T01 为第 7
    m8 = O.MONTHLY[8]
    assert [(x["unit"], x["rank"]) for x in m8["rank_order"]] == [
        ("T05", 1), ("T04", 2), ("T02", 3), ("T03", 4), ("T06", 4), ("T07", 4), ("T01", 7), ("T08", 8)]
    assert [t["rank"] for t in m8["ties"]] == [4] and [x["unit"] for x in m8["ties"][0]["units"]] == ["T03", "T06", "T07"]
    assert m8["ties"][0]["gen"] == 410.0
    # 11 月：T02 / T04 并列第 2（各 1,250.0），下一名 T07 为第 4
    m11 = O.MONTHLY[11]
    assert [(x["unit"], x["rank"]) for x in m11["rank_order"]] == [
        ("T05", 1), ("T02", 2), ("T04", 2), ("T07", 4), ("T03", 5), ("T06", 6), ("T01", 7), ("T08", 8)]
    assert [t["rank"] for t in m11["ties"]] == [2] and [x["unit"] for x in m11["ties"][0]["units"]] == ["T02", "T04"]
    assert m11["ties"][0]["gen"] == 1250.0
    # 冠军分布：T05 10 个月；T04 在 4 月（1,340.0）与 10 月（1,050.0）登顶
    champs = {m: O.MONTHLY[m]["champ"]["unit"] for m in range(1, 13)}
    assert champs == {1: "T05", 2: "T05", 3: "T05", 4: "T04", 5: "T05", 6: "T05", 7: "T05", 8: "T05", 9: "T05", 10: "T04", 11: "T05", 12: "T05"}
    assert O.MONTHLY[4]["champ"]["gen"] == 1340.0 and O.MONTHLY[4]["runner"]["gen"] == 1324.1
    close(O.MONTHLY[4]["champ"]["gen"] - O.MONTHLY[4]["runner"]["gen"], 15.9, 1e-9, "4 月冠亚差")
    assert O.MONTHLY[10]["champ"]["gen"] == 1050.0 and O.MONTHLY[10]["runner"]["gen"] == 1036.7
    close(O.MONTHLY[10]["champ"]["gen"] - O.MONTHLY[10]["runner"]["gen"], 13.3, 1e-9, "10 月冠亚差")
    # 其他名次互换：7 月 T06 反超 T03；9 月 T07 反超 T02；10 月 T01 反超 T06
    r7 = {x["unit"]: x["rank"] for x in O.MONTHLY[7]["rank_order"]}
    assert r7["T06"] == 5 and r7["T03"] == 6
    r9 = {x["unit"]: x["rank"] for x in O.MONTHLY[9]["rank_order"]}
    assert r9["T07"] == 3 and r9["T02"] == 4
    r10 = {x["unit"]: x["rank"] for x in O.MONTHLY[10]["rank_order"]}
    assert r10["T01"] == 6 and r10["T06"] == 7
    # 非并列月份无并列组；T08 12 个月均垫底；T05 12 个月均前二
    assert all(not O.MONTHLY[m]["ties"] for m in [1, 2, 3, 4, 6, 7, 9, 10, 12])
    assert all(O.MONTHLY[m]["last"]["unit"] == "T08" for m in range(1, 13))
    assert all(O.MONTHLY[m]["champ"]["unit"] in ("T05", "T04") for m in range(1, 13))
    # 月级聚合
    assert O.MONTHLY[1]["av"] == 100.0 and O.MONTHLY[9]["av"] == 98.6
    assert O.MONTHLY[3]["dir_mode"] == "NNW" and O.MONTHLY[3]["dir_count"] == 3
    assert O.MONTHLY[1]["dir_mode"] == "NW" and O.MONTHLY[1]["dir_count"] == 5
    assert O.MONTHLY[11]["wake"] == 907.7 and O.MONTHLY[3]["wake"] == 773.5
    assert O.MONTHLY[11]["max_wake"]["unit"] == "T05" and O.MONTHLY[11]["max_wake"]["wk"] == 14.6
    assert O.MONTHLY[11]["min_wake"]["unit"] == "T01" and O.MONTHLY[11]["min_wake"]["wk"] == 4.3
    assert O.MONTHLY[3]["max_wind"]["unit"] == "T05" and O.MONTHLY[3]["max_wind"]["wind"] == 9.3
    assert O.MONTHLY[3]["min_wind"]["unit"] == "T08" and O.MONTHLY[3]["min_wind"]["wind"] == 8.2
    assert O.MONTHLY[8]["avg_wind"] == 6.1 and O.MONTHLY[3]["avg_wind"] == 8.8


def test_oracle_insights_all_views_and_months():
    """看点文案：5 视图 × 12 月共 60 条，数字/片名/并列/极值逐项可复算。"""
    all_text = {}
    for m in range(1, 13):
        for v in VIEWS:
            txt = O.insight(m, v)
            all_text[(v, m)] = txt
            assert txt.startswith(f"{m}月 · "), f"{v}·{m}月 文案开头异常：{txt[:20]}"
            assert "%%" not in txt and "None" not in txt and "nan" not in txt
    assert len(set(all_text.values())) == 60, "60 条看点应互不相同"
    # 逐字样例
    assert all_text[("ridge", 8)] == (
        "8月 · 场级发电 3,492.6 MWh（8 台月均 436.6 MWh）；T05 云台 618.6 MWh 居首，T08 灯盏 276.8 MWh 垫底；"
        "容量系数 9.3%–20.8%。并列：T03 石门、T06 北坡、T07 望海 同以 410.0 MWh 并列第 4。")
    assert all_text[("ridge", 4)] == (
        "4月 · 场级发电 8,324.0 MWh（8 台月均 1,040.5 MWh）；T04 风口 1,340.0 MWh 居首，T08 灯盏 761.5 MWh 垫底；"
        "容量系数 26.4%–46.5%。")
    assert all_text[("ridge", 11)] == (
        "11月 · 场级发电 8,920.6 MWh（8 台月均 1,115.1 MWh）；T05 云台 1,429.3 MWh 居首，T08 灯盏 830.7 MWh 垫底；"
        "容量系数 28.8%–49.6%。并列：T02 老松、T04 风口 同以 1,250.0 MWh 并列第 2。")
    assert all_text[("rose", 1)] == (
        "1月 · 主导风向 NW（8 台中 5 台）；场级平均风速 8.6 m/s（T05 云台 9.1 最高、T08 灯盏 8.0 最低）；当月发电 9,433.8 MWh。")
    assert all_text[("curve", 1)] == (
        "1月 · 场级容量系数 39.6%，T05 云台 51.0% 最高、T08 灯盏 28.8% 最低；平均风速 8.6 m/s；理论曲线在 8.6 m/s 处为 41.4%。")
    assert all_text[("maint", 1)] == (
        "1月 · 无计划检修，场级可利用率 100.0%；全年检修 27 天 / 17 个窗口，9 月与 10 月各 6 天最集中；"
        "最长窗口 3 天（T06 北坡 9 月、T03 石门 12 月）。")
    assert all_text[("maint", 6)] == (
        "6月 · 计划检修 5 天（T01 鹰嘴 2 天、T03 石门 1 天、T06 北坡 2 天），场级可利用率 99.3%；"
        "全年检修 27 天 / 17 个窗口，9 月与 10 月各 6 天最集中；最长窗口 3 天（T06 北坡 9 月、T03 石门 12 月）。")
    assert all_text[("wake", 11)] == (
        "11月 · 场级尾流损失率 9.2%（尾流损失 907.7 MWh）；T05 云台 14.6% 最高、T01 鹰嘴 4.3% 最低；全年 11 月最高 9.2%。")
    assert all_text[("wake", 1)] == (
        "1月 · 场级尾流损失率 7.7%（尾流损失 783.2 MWh）；T05 云台 12.1% 最高、T01 鹰嘴 3.5% 最低；全年 11 月最高 9.2%。")
    # 并列只在有并列的 3 个月出现
    for m in [5, 8, 11]:
        assert "并列：" in all_text[("ridge", m)], f"{m} 月 ridge 看点缺并列说明"
    for m in [1, 2, 3, 4, 6, 7, 9, 10, 12]:
        assert "并列" not in all_text[("ridge", m)], f"{m} 月无并列却写了并列"
    # 检修月与无检修月措辞
    for m in [1, 2, 3]:
        assert "无计划检修" in all_text[("maint", m)]
    for m in [4, 5, 6, 7, 8, 9, 10, 11, 12]:
        assert "计划检修" in all_text[("maint", m)] and "无计划检修" not in all_text[("maint", m)]
    # 曲线理论值在 12 个月均给出
    for m in range(1, 13):
        assert "理论曲线在" in all_text[("curve", m)]


def test_rubric_has_yes_no_items_in_three_families_and_test_mapping():
    """验收 3：rubric 对视觉、功能、定量各有可判定（是/否）条件，并映射到真实用例。"""
    rubric = file_text("rubric.md")
    test_src = file_text("tests/test_story.py")
    defined = set(re.findall(r"^def (test_[a-z0-9_]+)\(", test_src, re.M))
    assert len(defined) >= 40, f"测试数偏少：{len(defined)}"
    rows = []
    for line in rubric.splitlines():
        m = re.match(r"^\|\s*([VFQS]\d+)\s*\|", line)
        if m:
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            rows.append((m.group(1), cells))
    assert len(rows) >= 36, f"rubric 判定项应 ≥36，实际 {len(rows)}"
    fams = {r[0][0] for r in rows}
    assert fams == {"V", "F", "Q", "S"}, f"四个家族不齐：{fams}"
    for fam in "VFQS":
        assert sum(1 for r in rows if r[0][0] == fam) >= 5, f"{fam} 家族项过少"
    referenced = set()
    for code, cells in rows:
        assert len(cells) >= 5, f"{code} 行结构不完整：{cells}"
        cond, verdict, verify, counter = cells[1], cells[2], cells[3], cells[4]
        assert "是 / 否" in verdict or ("是" in verdict and "否" in verdict), f"{code} 缺是/否判定"
        assert len(cond) >= 12, f"{code} 判定条件过短"
        assert len(counter) >= 4, f"{code} 缺反例/边界"
        names = re.findall(r"test_[a-z0-9_]+", verify)
        referenced.update(names)
        assert names or "人工" in verify, f"{code} 未指向用例或人工复核"
    missing = referenced - defined
    assert not missing, f"rubric 引用了不存在的用例：{sorted(missing)}"
    assert len(referenced) >= 24, f"rubric 至少应引用 24 个不同用例，实际 {len(referenced)}"
    # 验收原文 5 条全部对照
    parts = re.split(r"^## .*验收原文对照", rubric, flags=re.M)
    ac_section = parts[-1] if len(parts) > 1 else ""
    ac_rows = [l for l in ac_section.splitlines() if re.match(r"^\|\s*[1-5]\s+\S", l)]
    assert len(ac_rows) >= 5, f"验收原文对照应有 5 行，实际 {len(ac_rows)}"
    assert "达标线" in rubric and "P0" in rubric
    assert "需求" in rubric and "映射" in rubric


def test_sources_license_and_compliance():
    """验收 4：素材来源与授权（覆盖训练并允许改写）；无真实数据/外链/第三方库。"""
    sources = file_text("SOURCES.md")
    for token in ["虚构", "原创", "MIT", "训练", "评测", "改写", "无真实", "授权", "去重", "差异"]:
        assert token in sources, f"SOURCES.md 缺少 {token}"
    lic = file_text("LICENSE")
    assert "MIT License" in lic and "Permission is hereby granted" in lic and "Copyright" in lic
    assert re.search(r"训练[、，,].*评测", sources), "SOURCES.md 未写明训练/评测授权"
    ref_files = ["reference/index.html", "reference/styles.css", "reference/engine.js", "reference/app.js", "reference/data.js"]
    for rel in ref_files:
        txt = file_text(rel).replace("http://www.w3.org/2000/svg", "")
        assert "http://" not in txt and "https://" not in txt, f"{rel} 含外部 URL"
        for bad in ["fetch(", "XMLHttpRequest", "WebSocket", "import(", "new Function", "eval(", "require("]:
            assert bad not in txt, f"{rel} 含动态/网络能力 {bad}"
    code = file_text("reference/app.js") + file_text("reference/engine.js")
    for lib in ["react", "vue", "jquery", "gsap", "echarts", "three", "d3", "chart.js", "lodash"]:
        assert not re.search(rf"(?<![a-z0-9_]){re.escape(lib)}(?![a-z0-9_])", code, re.I), f"疑似第三方库 {lib}"
    html = file_text("reference/index.html")
    csp = re.search(r'Content-Security-Policy"\s+content="([^"]+)"', html)
    assert csp, "缺少 CSP meta"
    policy = csp.group(1)
    assert "default-src 'none'" in policy and "script-src 'self'" in policy and "style-src 'self'" in policy
    assert "unsafe-inline" not in policy and "unsafe-eval" not in policy
    assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html), "index.html 含内联脚本"
    assert "style=" not in html, "index.html 含内联样式属性"
    # 全部内容为虚构：8 台虚构风机；无真实生产数据/凭证/隐私字段
    turbines = json.loads(file_text("input/data/turbines.json"))
    assert len(turbines) == 8
    for t in turbines:
        assert t["id"] and t["name"] and t["altitude_m"] > 0 and t["commissioned"] and t["note"] is not None
    raw = file_text("input/data/wind.csv")
    for bad in ["身份证", "手机号", "邮箱", "password", "token", "secret", "api_key"]:
        assert bad not in raw.lower()
    meta = json.loads(file_text("input/data/meta.json"))
    assert "虚构" in meta["note"] and "不含任何真实" in meta["note"]
    assert "岚岭" in meta["brand"] and "北岭" in meta["brand"]


def test_design_assets_and_tokens():
    """输入设计稿与视觉 token：可追溯、与参考成品一致、尺寸符合 1440×960 / 390×844。"""
    tokens = json.loads(file_text("input/design/tokens.json"))
    assert tokens["breakpoints"]["compact"] == 700
    assert tokens["motion"]["duration_ms"] == 600
    assert tokens["motion"]["month_duration_ms"] == 420
    assert tokens["motion"]["unit_select_ms"] == 260
    assert tokens["motion"]["mark_click_ms"] == 280
    assert tokens["motion"]["reduced_motion_ms"] == 0
    assert tokens["motion"]["play_interval_ms"] == {"0.5": 3200, "1": 1600, "2": 800}
    assert tokens["motion"]["reduced_play_interval_ms"] == 1200
    assert tokens["export"] == {"width": 1200, "height": 840}
    assert tokens["colors"]["bg"] == "#0a2427"
    assert tokens["colors"]["amber"] == "#f2a65a"
    assert tokens["layout"]["chartHeight"] == {"desktop": 440, "compact": 380}
    assert tokens["colors"]["units"] == O.UNIT_COLORS, "tokens 机位色与 oracle 不一致"
    assert tokens["colors"]["wakeScale"] == O.WAKE_COLORS, "tokens 尾流色阶与 oracle 不一致"
    assert tokens["colors"]["dim"] == O.DIM, "tokens 淡显系数与 oracle 不一致"
    engine = file_text("reference/engine.js")
    css = file_text("reference/styles.css")
    for uid, color in tokens["colors"]["units"].items():
        assert f"{uid}: '{color}'" in engine, f"engine UNIT_COLORS 与 tokens 不一致：{uid}"
        assert re.search(rf'\.swatch\[data-unit="{uid}"\]\s*\{{\s*background:\s*{re.escape(color)};', css), f"CSS swatch 与 tokens 不一致：{uid}"
    for color in tokens["colors"]["wakeScale"]:
        assert f"'{color}'" in engine, f"engine WAKE_COLORS 缺 {color}"
    # 设计稿尺寸
    for rel, size in [("input/design/design-desktop.png", (1440, 960)), ("input/design/design-mobile.png", (390, 844))]:
        with Image.open(ROOT / rel) as im:
            assert im.size == size, f"{rel} 尺寸 {im.size} != {size}"
            assert im.format == "PNG"
    notes = file_text("input/design/design-notes.md")
    for token in ["布局", "配色", "字体", "动效", "响应式", "600", "420", "无障碍", "尾流", "机位"]:
        assert token in notes, f"design-notes.md 缺少 {token}"
    md = file_text("input/design/make_design.py")
    assert "design-desktop.png" in md and "design-mobile.png" in md and "--check" in md
    # 设计稿与参考成品默认态逐字节一致（需要本机 Chromium）
    r = run_py("input/design/make_design.py", "--check", timeout=180)
    assert r.returncode == 0, f"make_design --check 失败：{r.stdout}\n{r.stderr}"
    assert "逐字节一致" in r.stdout


def test_identify_and_dedup():
    """验收 5：指纹可复算；与同批题包逐字节相同为 0；差异表可核对。"""
    r = run_py("identify.py")
    assert r.returncode == 0, r.stderr
    ident = json.loads(r.stdout)
    assert set(ident) == {"brief", "data", "key"} and all(len(v) == 64 for v in ident.values())
    saved = json.loads(file_text("evidence/identify.txt"))
    assert saved == ident, "evidence/identify.txt 与当前 identify.py 输出不一致"
    cc = file_text("evidence/cross-check.txt")
    assert "逐字节相同文件合计 0 个" in cc
    assert len(re.findall(r"^- \.\./clawhunt-\d+", cc, re.M)) >= 5, "cross-check 覆盖题包不足 5 个"
    assert "语义近似" in cc and "独立" in cc
    sources = file_text("SOURCES.md")
    for token in ["主题", "数据", "视图", "交互", "交付物", "12269", "12271", "12272", "12274", "12275", "12277", "12278"]:
        assert token in sources, f"SOURCES.md 去重对照缺少 {token}"
    # 指纹对同结构题包不误报
    for other in ["../clawhunt-12278", "../clawhunt-12277"]:
        if (ROOT / other).is_dir():
            rr = run_py("identify.py", other)
            assert rr.returncode == 0, f"与 {other} 指纹碰撞：{rr.stdout}"


def test_evidence_bundle():
    """证据链：实跑输出、截图、导出样例、oracle、摘要与 MANIFEST 可校验。"""
    ev = file_text("evidence/tests.txt")
    m = re.search(r"(\d+) passed", ev)
    assert m, "evidence/tests.txt 缺少 passed 汇总"
    assert int(m.group(1)) >= 40, f"通过用例数偏少：{m.group(1)}"
    assert "failed" not in ev.lower()
    for rel, min_size in [
        ("evidence/oracle.txt", 5000), ("evidence/summary.md", 500),
        ("evidence/desktop-ridge.png", 50000), ("evidence/desktop-rose.png", 50000),
        ("evidence/desktop-curve.png", 50000), ("evidence/desktop-maint.png", 50000),
        ("evidence/desktop-wake.png", 50000), ("evidence/desktop-ridge-m3-t04.png", 50000),
        ("evidence/mobile-ridge-full.png", 80000), ("evidence/mobile-wake-full.png", 80000),
        ("evidence/export-ridge-m3.svg", 3000), ("evidence/export-rose-m1.svg", 3000),
        ("evidence/export-curve-m1.svg", 3000), ("evidence/export-maint-m9.svg", 3000),
        ("evidence/export-wake-m11.svg", 3000), ("evidence/export-sample.csv", 3000),
        ("evidence/export-ridge-render.png", 20000), ("evidence/identify.txt", 100),
        ("evidence/cross-check.txt", 200),
    ]:
        p = ROOT / rel
        assert p.is_file(), f"缺少证据 {rel}"
        assert p.stat().st_size >= min_size, f"{rel} 过小（{p.stat().st_size}）"
    for rel, size in [("evidence/desktop-ridge.png", (1440, 960)), ("evidence/mobile-ridge-full.png", (780, None))]:
        with Image.open(ROOT / rel) as im:
            if size[1] is not None:
                assert im.size == size
            else:
                assert im.size[0] == size[0] and im.size[1] > 3000
    summary = file_text("evidence/summary.md")
    for token in ["passed", "81,717.8", "29.2", "7.8", "27 天", "T05 云台", "Windows", "Docker", "未跑"]:
        assert token in summary, f"summary.md 缺少 {token}"
    r = run_py("tests/manifest.py", "--check")
    assert r.returncode == 0, f"manifest --check 失败：{r.stdout}\n{r.stderr}"
    assert "一致" in r.stdout
    ot = file_text("evidence/oracle.txt")
    for token in ["81,717.8", "29.2%", "99.5%", "7.8%", "13,327.4", "1,028.0", "14.6%", "7.25", "33.25", "并列第 4", "T06 北坡 9 月"]:
        assert token in ot, f"oracle.txt 缺少 {token}"


def test_readme_acceptance_and_commands():
    """README：启动、最小验收、干净环境定义、复跑命令、工期、边界与限制如实声明。"""
    readme = file_text("README.md")
    for token in ["python -m pytest -q", "generate.py --check", "make_design.py --check", "manifest.py --check", "file://",
                  "离线", "干净环境", "Windows 11", "Playwright", "Chromium", "Docker", "CI",
                  "24h", "2 天", "Firefox", "真机"]:
        assert token in readme, f"README 缺少 {token}"
    for token in ["81,717.8", "29.2%", "99.5%", "7.8%", "T05 云台", "27 天", "96", "T08 灯盏", "11 月", "14.6%"]:
        assert token in readme, f"README 最小验收缺少读数 {token}"
    assert "未验证" in readme or "未跑" in readme or "未实跑" in readme


# ======================================================================
# B. 参考成品层（离线 Playwright）
# ======================================================================

def test_offline_boot_no_network(browser):
    """干净环境启动：file:// 零网络、仅 5 个本地文件、零控制台错误、96 标记与 5 静态层。"""
    ctx = browser.new_context(viewport={"width": 1440, "height": 960}, offline=True)
    page = ctx.new_page()
    errors, reqs = [], []
    page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.on("request", lambda r: reqs.append(r.url))
    page.goto(APP_URL)
    page.wait_for_selector('body[data-ready="true"]', state="attached", timeout=10000)
    page.wait_for_timeout(350)
    assert errors == [], f"页面报错：{errors}"
    assert len(reqs) == 5, f"应只加载 5 个本地文件：{reqs}"
    assert all(u.startswith("file://") for u in reqs), f"出现非本地请求：{reqs}"
    assert any(u.endswith("/index.html") for u in reqs) and any(u.endswith("/data.js") for u in reqs)
    assert page.evaluate("document.querySelectorAll('[data-testid=mark]').length") == 96
    assert page.evaluate("document.querySelectorAll('.static-layer').length") == 5
    assert page.evaluate("document.querySelectorAll('[data-testid=view-tab]').length") == 5
    assert page.evaluate("document.querySelectorAll('[data-testid=month-btn]').length") == 12
    csp = page.evaluate("document.querySelector('meta[http-equiv=\"Content-Security-Policy\"]').content")
    assert "default-src 'none'" in csp and "script-src 'self'" in csp and "style-src 'self'" in csp
    ctx.close()


def test_default_state_and_kpis(app):
    """默认态：机位 · 1月；六 KPI、图例、机位档案、本月读数、看点、live、hash 与 oracle 一致。"""
    st = app.state()
    assert st["ready"] == "true" and st["view"] == "ridge" and st["month"] == 1 and st["unit"] == ""
    assert st["animating"] == "false" and st["playing"] == "false"
    assert st["title"] == "机位 · 1月" and st["eyebrow"] == "视图 1 / 5"
    assert st["subtitle"] == "山脊机位 · 12 叶风车"
    assert st["hint"] == "每台 12 片叶 = 12 个月，叶长 ∝ 容量系数；高亮为当前月，白边为选中机位"
    assert st["insight"] == O.insight(1, "ridge")
    assert st["live"] == "当前：机位 · 1月"
    assert O.insight(1, "ridge") in st["chartDesc"] and st["hint"] in st["chartDesc"]
    assert st["hash"] == "#view=ridge&month=1"
    assert st["readouts"] == O.month_readouts(1)
    assert st["unitDetailUnit"] == "T05" and st["unitChip"] == "年度冠军"
    for token in ["T05 云台", "海拔 1,402 m", "2021-08 投运", "13,327.4 MWh", "第 1 名", "3,331.9 h",
                  "38.0%", "99.6%", "12.2%", "3月 1,617.9 MWh", "7月 483.6 MWh", "3 天 / 2 窗（7月 2 天、11月 1 天）"]:
        assert token in st["unitDetail"], f"机位档案缺 {token}"
    assert app.kpis() == O.kpis()
    legend = app.legend()
    assert [x["unit"] for x in legend] == O.LEGEND_ORDER
    assert all(x["swatch"] == x["unit"] and x["pressed"] is False for x in legend)
    assert legend[0]["name"] == "T05 云台"
    tabs = app.tabs()
    assert [(t["view"], t["selected"], t["tabindex"]) for t in tabs] == [
        ("ridge", True, "0"), ("rose", False, "-1"), ("curve", False, "-1"), ("maint", False, "-1"), ("wake", False, "-1")]
    months = app.month_buttons()
    assert [(m["month"], m["checked"], m["tabindex"]) for m in months] == [
        (m, m == 1, "0" if m == 1 else "-1") for m in range(1, 13)]
    assert all(m["role"] == "radio" and m["text"] == f"{m['month']}月" for m in months)
    _assert_static(app, "ridge")


def test_ridge_geometry_and_highlights(app):
    """机位视图：96 个径向叶片（叶长 ∝ 容量系数、角度 = 月份、当前月加粗）、山脊与标签。"""
    st = app.state()
    W, H = st["svgW"], st["svgH"]
    assert H == 440 and W == st["wrapW"]
    _assert_marks(app, "ridge", 1, "", compact=False)
    _assert_band(app, "ridge", 1, "", compact=False)
    assert app.band()["opacity"] == 0
    marks = {m["key"]: m for m in app.marks()}
    # 当前月（1 月）8 片叶加粗到 6.8；其余 5.2；角度 = -90 + (月-1)×30
    for m in range(1, 13):
        for u in O.UNIT_ORDER:
            mk = marks[f"{u}-{m}"]
            close(mk["h"], 6.8 if m == 1 else 5.2, 0.011, f"{u}-{m} 叶厚")
            close(mk["rot"], -90 + (m - 1) * 30, 0.05, f"{u}-{m} 角度")
            close(mk["opacity"], 1.0 if m == 1 else 0.42, 0.011, f"{u}-{m} 透明度")
    # 叶长 ∝ 容量系数：T05-M3（CF 54.4）最长、T08-M7（CF 7.1）最短
    assert marks["T05-3"]["w"] == max(mk["w"] for mk in marks.values())
    assert marks["T08-7"]["w"] == min(mk["w"] for mk in marks.values())
    close(marks["T05-3"]["w"], 9 + 32 * 54.4 / 45, 0.02, "T05-M3 叶长")
    close(marks["T08-7"]["w"], 9 + 32 * 7.1 / 45, 0.02, "T08-M7 叶长")
    texts = app.static_texts("ridge")
    for u in O.UNIT_ORDER:
        assert f"{u} {O.TURBINE_BY_ID[u]['name']}" in texts, f"机位图缺标签 {u}"
    assert "叶长 ∝ 容量系数 · 每台 12 片叶 = 12 个月" in texts


def test_rose_geometry_and_static(app):
    """风玫瑰：角度 = 16 方位、半径 = 平均风速、点径 ∝ 月发电量；当前月点放大；16 辐条与 4 环。"""
    app.click_view("rose")
    _assert_marks(app, "rose", 1, "", compact=False)
    _assert_band(app, "rose", 1, "", compact=False)
    assert app.band()["opacity"] == 0
    marks = {m["key"]: m for m in app.marks()}
    # 当前月（1 月）8 点 +1.4；T05-M3 非当前月 → 基准点径；T05-M1 为当前月 → 基准 +1.4
    base = lambda key: 2.4 + 4.4 * math.sqrt(O.ROW_BY_KEY[key]["gen"] / O.GEN_SCALE)
    close(marks["T05-3"]["r"], base("T05-3"), 0.02, "T05-M3 非当前月点径")
    close(marks["T05-1"]["r"], base("T05-1") + 1.4, 0.02, "T05-M1 当前月点径")
    close(marks["T08-7"]["r"], base("T08-7"), 0.02, "T08-M7 点径")
    assert marks["T08-7"]["r"] == min(mk["r"] for mk in marks.values()), "T08-M7（发电最小）应为最小点"
    non_sel = [mk for k, mk in marks.items() if mk["month"] != 1]
    assert max(non_sel, key=lambda mk: mk["r"])["key"] == "T05-3", "非当前月中 T05-M3 点最大"
    for u in O.UNIT_ORDER:
        close(marks[f"{u}-1"]["r"], base(f"{u}-1") + 1.4, 0.02, f"{u}-1 当前月点径")
        close(marks[f"{u}-2"]["r"], base(f"{u}-2"), 0.02, f"{u}-2 非当前月点径")
    # 角度与半径：NW（索引 14，315°）上的点应在左上象限
    mk = marks["T05-1"]  # 1 月 T05 主导风向 NW、风速 9.1
    assert mk["cx"] < 968 / 2 and mk["cy"] < 440 / 2, "NW 方位点应位于左上象限"
    texts = app.static_texts("rose")
    for d in ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]:
        assert d in texts, f"风玫瑰缺方位 {d}"
    for ring in ["4 m/s", "6 m/s", "8 m/s", "10 m/s"]:
        assert ring in texts, f"风玫瑰缺风速环 {ring}"
    assert "半径 = 平均风速（m/s）· 点径 ∝ 月发电量 · 角度 = 主导风向" in texts


def test_curve_geometry_theory_and_unit_lines(app):
    """功率曲线：x = 风速、y = 容量系数；理论虚线 + 8 条机位实测折线（12 点按风速排序）。"""
    app.click_view("curve")
    _assert_marks(app, "curve", 1, "", compact=False)
    _assert_band(app, "curve", 1, "", compact=False)
    _assert_lines(app, "curve", 1, "", compact=False)
    marks = {m["key"]: m for m in app.marks()}
    # 位置：T05-M3（9.3 m/s / 54.4%）在右上；T08-M7（5.1 m/s / 7.1%）在左下
    assert marks["T05-3"]["cx"] > marks["T08-7"]["cx"] and marks["T05-3"]["cy"] < marks["T08-7"]["cy"]
    texts = app.static_texts("curve")
    for t in ["理论曲线", "容量系数（%）", "平均风速（m/s）", "4", "5", "6", "7", "8", "9", "10", "10", "20", "30", "40", "50"]:
        assert t in texts, f"功率曲线静态层缺 {t}"
    assert "虚线 = 理论容量系数曲线 · 细线 = 各机位实测曲线（12 点按风速排序）" in texts
    # 理论曲线：虚线 path，29 点，起点/终点与 oracle 一致
    theory = app.page.evaluate(
        """() => { const p = document.querySelector('[data-testid="static-curve"] path[stroke-dasharray]'); return p ? {d: p.getAttribute('d'), dash: p.getAttribute('stroke-dasharray')} : null; }"""
    )
    assert theory and theory["dash"], "缺理论曲线虚线"
    pts = path_pts(theory["d"])
    exp = O.layout("curve", 1, "", 968, 440)["axes"]["theory"]
    assert len(exp) == 29 and len(pts) == 1 + 3 * (len(exp) - 1), f"理论曲线应为 29 点平滑曲线，实际控制点 {len(pts)}"
    close(pts[0][0], exp[0][0], 0.5, "理论曲线起点 x")
    close(pts[0][1], exp[0][1], 0.5, "理论曲线起点 y")
    close(pts[-1][0], exp[-1][0], 0.5, "理论曲线终点 x")
    close(pts[-1][1], exp[-1][1], 0.5, "理论曲线终点 y")
    # 每条机位曲线 12 点，按风速升序
    for u in O.UNIT_ORDER:
        l = app.line(u)
        keys = O.unit_line_keys(u)
        winds = [O.ROW_BY_KEY[k]["wind"] for k in keys]
        assert winds == sorted(winds), f"{u} 机位曲线未按风速升序"


def test_maint_geometry_bars_dots_and_band(app):
    """检修窗口：8×12 甘特；17 个窗口条 + 79 个无检修小点；T08 全年 0 天；T03-M12 止于月末；色带。"""
    app.click_view("maint")
    _assert_marks(app, "maint", 1, "", compact=False)
    _assert_band(app, "maint", 1, "", compact=False)
    marks = {m["key"]: m for m in app.marks()}
    bars = [m for m in marks.values() if m["w"] > 4.5]
    dots = [m for m in marks.values() if m["w"] <= 4.5]
    assert len(bars) == 17, f"检修窗口条数 {len(bars)}"
    assert len(dots) == 79, f"无检修小点数 {len(dots)}"
    # 零检修：T08 全部 12 个点；T01 有 8 个点（4 个窗口）
    assert sum(1 for k, m in marks.items() if k.startswith("T08-") and m["w"] <= 4.5) == 12
    assert sum(1 for k, m in marks.items() if k.startswith("T01-") and m["w"] > 4.5) == 4
    # 最长窗口 3 天：T06-M9 与 T03-M12 等宽（同月天数不同，按列宽比例）
    colW = O.layout("maint", 1, "", 968, 440)["axes"]["colW"]
    close(marks["T06-9"]["w"], 3 * 2.4 * colW / 30, 0.03, "T06-M9 条宽")
    close(marks["T03-12"]["w"], 3 * 2.4 * colW / 31, 0.03, "T03-M12 条宽")
    close(marks["T06-9"]["w"], marks["T03-12"]["w"] * 31 / 30, 0.05, "3 天窗口宽度比")
    # 起点 = 开始日：T01-M4 1 天 start 9 → x = 列起点 + 8/30×colW
    x0 = O.layout("maint", 1, "", 968, 440)["axes"]["plot"]["x0"]
    close(marks["T01-4"]["x"], x0 + 3 * colW + 8 / 30 * colW, 0.05, "T01-M4 起点")
    close(marks["T01-4"]["h"], 12.0, 0.01, "检修条高")
    close(marks["T08-1"]["h"], 4.4, 0.01, "无检修点尺寸")
    # 当前月 1 月：8 个标记不透明度 1（含 T01-M1 等无检修点），其余 0.40
    for k, m in marks.items():
        close(m["opacity"], 1.0 if m["month"] == 1 else 0.40, 0.011, f"{k} 透明度")
    texts = app.static_texts("maint")
    for m in range(1, 13):
        assert f"{m}月" in texts
    for u in O.UNIT_ORDER:
        assert f"{u} {O.TURBINE_BY_ID[u]['name']}" in texts
    assert "条长 ∝ 检修天数（×2.4 放大）· 小点 = 当月无检修" in texts


def test_wake_geometry_color_scale_and_legend(app):
    """尾流热力：8×12 格；填充 = 尾流损失率 6 档色阶；T05-M11 最高档、T01-M3 最低档；色带与图例。"""
    app.click_view("wake")
    _assert_marks(app, "wake", 1, "", compact=False)
    _assert_band(app, "wake", 1, "", compact=False)
    marks = {m["key"]: m for m in app.marks()}
    assert {m["fill"].upper() for m in marks.values()} == {c.upper() for c in O.WAKE_COLORS}
    assert marks["T05-11"]["fill"].upper() == O.WAKE_COLORS[5].upper(), "T05-M11（14.6%）应落在 ≥12.0 档"
    assert marks["T05-1"]["fill"].upper() == O.WAKE_COLORS[5].upper(), "T05-M1（12.1%）应落在 ≥12.0 档"
    assert marks["T05-3"]["fill"].upper() == O.WAKE_COLORS[4].upper(), "T05-M3（11.1%）应落在 10.0–11.9 档"
    assert marks["T01-3"]["fill"].upper() == O.WAKE_COLORS[0].upper(), "T01-M3（3.3%）应落在 <4.0 档"
    assert marks["T08-9"]["fill"].upper() == O.WAKE_COLORS[1].upper(), "T08-M9（4.7%）应落在 4.0–5.9 档"
    # 逐格色档 = oracle
    for r in O.ROWS:
        assert marks[r["key"]]["fill"].upper() == O.WAKE_COLORS[r["wake_bin"]].upper(), f"{r['key']} 色档"
    # 各档格数
    counts = {}
    for r in O.ROWS:
        counts[r["wake_bin"]] = counts.get(r["wake_bin"], 0) + 1
    assert counts == {0: 11, 1: 24, 2: 23, 3: 24, 4: 7, 5: 7}, f"色档分布异常：{counts}"
    # 当前月 1 月不透明度 1，其余 0.42
    for k, m in marks.items():
        close(m["opacity"], 1.0 if m["month"] == 1 else 0.42, 0.011, f"{k} 透明度")
    texts = app.static_texts("wake")
    for t in ["尾流损失率（%）", "<4.0", "4.0–5.9", "6.0–7.9", "8.0–9.9", "10.0–11.9", "≥12.0"]:
        assert t in texts, f"尾流图例缺 {t}"
    for u in O.UNIT_ORDER:
        assert f"{u} {O.TURBINE_BY_ID[u]['name']}" in texts


def test_month_switch_focus_readouts_and_insight(app):
    """月份切换：当前月焦点（透明度/叶厚）、色带、读数、看点、标题、hash、live 连续更新。"""
    app.click_month(3)
    st = app.state()
    assert st["month"] == 3 and st["title"] == "机位 · 3月" and st["hash"] == "#view=ridge&month=3"
    assert st["readouts"] == O.month_readouts(3)
    assert st["insight"] == O.insight(3, "ridge")
    assert st["live"] == "当前：机位 · 3月"
    marks = {m["key"]: m for m in app.marks()}
    for m in range(1, 13):
        for u in O.UNIT_ORDER:
            mk = marks[f"{u}-{m}"]
            close(mk["h"], 6.8 if m == 3 else 5.2, 0.011, f"{u}-{m} 叶厚")
            close(mk["opacity"], 1.0 if m == 3 else 0.42, 0.011, f"{u}-{m} 透明度")
    # 4 月：T04 登顶；8 月：三台并列；11 月：两台并列
    app.click_month(4)
    assert app.state()["readouts"]["month-champ"] == "T04 风口 1,340.0 MWh"
    assert app.state()["insight"] == O.insight(4, "ridge")
    app.click_month(8)
    st = app.state()
    assert "并列：T03 石门、T06 北坡、T07 望海 同以 410.0 MWh 并列第 4。" in st["insight"]
    app.click_month(11)
    st = app.state()
    assert "并列：T02 老松、T04 风口 同以 1,250.0 MWh 并列第 2。" in st["insight"]
    assert st["readouts"]["month-maint"] == "2 天 / 2 窗"
    # 切到检修窗口：色带随月份移动
    app.click_view("maint")
    band11 = app.band()
    exp11 = O.layout("maint", 11, "", app.state()["svgW"], 440)["band"]
    close(band11["x"], exp11["x"], 0.05, "11 月色带 x")
    close(band11["w"], exp11["w"], 0.05, "11 月色带宽")
    app.click_month(9)
    band9 = app.band()
    exp9 = O.layout("maint", 9, "", app.state()["svgW"], 440)["band"]
    close(band9["x"], exp9["x"], 0.05, "9 月色带 x")
    assert app.state()["readouts"]["month-maint"] == "6 天 / 3 窗"
    assert app.state()["insight"] == O.insight(9, "maint")


def test_insights_all_views_all_months(clock_app):
    """5 视图 × 12 月共 60 组：标题、看点、读数、live 与 oracle 逐字一致。"""
    app = clock_app
    for v in VIEWS:
        app.click_view(v, wait=False)
        app.run(700)
        for m in range(1, 13):
            app.click_month(m, wait=False)
            app.run(500)
            st = app.state()
            assert st["view"] == v and st["month"] == m
            assert st["title"] == f"{VIEW_LABELS[v]} · {m}月", f"{v}·{m}月 标题"
            assert st["insight"] == O.insight(m, v), f"{v}·{m}月 看点不一致"
            assert st["readouts"] == O.month_readouts(m), f"{v}·{m}月 读数不一致"
            assert st["live"].startswith(f"当前：{VIEW_LABELS[v]} · {m}月"), f"{v}·{m}月 live"
            assert st["animating"] == "false"


def test_legend_select_and_archive(app):
    """图例选中机位：白边 2.4、该机位 12 个月满显、档案切换；再点取消回到年度冠军。"""
    app.click_legend("T04")
    st = app.state()
    assert st["unit"] == "T04" and st["hash"] == "#view=ridge&month=1&unit=T04"
    assert st["unitDetailUnit"] == "T04" and st["unitChip"] == "已选中"
    for token in ["T04 风口", "海拔 1,356 m", "2021-07 投运", "12,299.4 MWh", "第 2 名", "3,074.9 h",
                  "35.1%", "99.3%", "9.4%", "3月 1,516.4 MWh", "7月 443.2 MWh", "4 天 / 2 窗（9月 2 天、10月 2 天）"]:
        assert token in st["unitDetail"], f"T04 档案缺 {token}"
    marks = {m["key"]: m for m in app.marks()}
    for m in range(1, 13):
        mk = marks[f"T04-{m}"]
        assert mk["selected"] is True and mk["stroke"] == "#ffffff"
        close(mk["strokeWidth"], 2.4, 0.011, "选中线宽")
        close(mk["opacity"], 1.0, 0.011, f"T04-{m} 应满显")
    for u in O.UNIT_ORDER:
        if u == "T04":
            continue
        for m in range(1, 13):
            mk = marks[f"{u}-{m}"]
            assert mk["selected"] is False and mk["stroke"] == "none"
            close(mk["opacity"], 1.0 if m == 1 else 0.42, 0.011, f"{u}-{m} 透明度")
    legend = {x["unit"]: x for x in app.legend()}
    assert legend["T04"]["pressed"] is True and legend["T04"]["active"] is True
    assert sum(1 for x in legend.values() if x["pressed"]) == 1
    assert "已选中 T04 风口" in app.state()["live"]
    # 再点取消
    app.click_legend("T04")
    st = app.state()
    assert st["unit"] == "" and st["hash"] == "#view=ridge&month=1"
    assert st["unitDetailUnit"] == "T05" and st["unitChip"] == "年度冠军"
    assert sum(1 for m in app.marks() if m["selected"]) == 0


def test_mark_click_selects_unit_and_month(app):
    """点击标记：选中机位 + 定位到该标记所在月；再点同一标记取消机位（月份保留）；Esc 取消。"""
    app.page.locator('[data-testid="mark"][data-key="T04-4"]').click()
    app.wait_idle()
    st = app.state()
    assert (st["unit"], st["month"]) == ("T04", 4)
    assert st["hash"] == "#view=ridge&month=4&unit=T04"
    assert st["title"] == "机位 · 4月"
    assert st["insight"] == O.insight(4, "ridge")
    assert "已选中 T04 风口" in st["live"]
    assert st["unitDetailUnit"] == "T04"
    assert sum(1 for m in app.marks() if m["selected"]) == 12
    # 再点同一标记（月份已为 4）：取消机位，月份保留
    app.page.locator('[data-testid="mark"][data-key="T04-4"]').click()
    app.wait_idle()
    st = app.state()
    assert st["unit"] == "" and st["month"] == 4 and st["hash"] == "#view=ridge&month=4"
    assert st["unitChip"] == "年度冠军"
    # 选中后按 Esc 取消
    app.click_legend("T07")
    assert app.state()["unit"] == "T07"
    app.page.locator("#chart").focus()
    app.page.keyboard.press("Escape")
    app.wait_idle()
    assert app.state()["unit"] == "" and app.state()["month"] == 4


def test_selection_highlight_all_views(clock_app):
    """选中机位在五视图一致：12 个标记白边；功率曲线视图线宽 2.8/其余 1.3、透明度 1/0.28；其余视图无线。"""
    app = clock_app
    for v in VIEWS:
        app.click_view(v, wait=False)
        app.run(700)
        app.click_legend("T05", wait=False)
        app.run(400)
        marks = {m["key"]: m for m in app.marks()}
        sel = [m for m in marks.values() if m["selected"]]
        assert len(sel) == 12 and all(m["unit"] == "T05" for m in sel), f"{v} 选中标记数 {len(sel)}"
        assert all(m["stroke"] == "#ffffff" and abs(m["strokeWidth"] - 2.4) < 0.011 for m in sel)
        assert all(m["opacity"] == 1 for m in sel), f"{v} 选中机位应满显"
        others = [m for m in marks.values() if m["unit"] != "T05"]
        assert all(m["stroke"] == "none" for m in others)
        _assert_lines(app, v, 1, "T05", compact=False)
        if v == "curve":
            l = app.line("T05")
            assert l["width"] == 2.8 and l["opacity"] == 1.0 and l["visible"] is True
            l2 = app.line("T04")
            assert l2["width"] == 1.3 and l2["opacity"] == 0.28
        else:
            assert all(l["opacity"] == 0 for l in app.lines())
        # 取消选中
        app.click_legend("T05", wait=False)
        app.run(400)
        assert app.state()["unit"] == ""


def test_tooltip_content_and_hide(app):
    """悬停标记：tooltip 含机位/月份/发电量/容量系数/名次/风速/风向/可利用率/尾流/检修；移出隐藏。"""
    mk = app.page.locator('[data-testid="mark"][data-key="T05-1"]')
    mk.hover()
    app.page.wait_for_timeout(120)
    t = app.tooltip()
    assert t["hidden"] is False
    for token in ["T05 云台", "1月", "1,518.1 MWh", "容量系数 51.0%", "月度名次 #1", "风速 9.1 m/s",
                  "主导风向 NW", "可利用率 100.0%", "尾流损失率 12.1%", "检修 0 天"]:
        assert token in t["text"], f"tooltip 缺 {token}：{t['text']}"
    assert t["left"].endswith("px") and t["top"].endswith("px")
    app.page.mouse.move(4, 4)
    app.page.wait_for_timeout(120)
    assert app.tooltip()["hidden"] is True
    # 尾流视图 · 11 月 · T05-M11：最高尾流 14.6%，检修 1 天（6 日起）
    app.click_view("wake")
    app.click_month(11)
    app.page.locator('[data-testid="mark"][data-key="T05-11"]').hover()
    app.page.wait_for_timeout(120)
    t = app.tooltip()
    assert t["hidden"] is False
    for token in ["T05 云台", "11月", "1,429.3 MWh", "容量系数 49.6%", "月度名次 #1", "14.6%", "检修 1 天（6 日起）"]:
        assert token in t["text"], f"尾流 tooltip 缺 {token}：{t['text']}"
    app.page.mouse.move(4, 4)
    app.page.wait_for_timeout(120)
    assert app.tooltip()["hidden"] is True


def test_keyboard_tabs_and_months(app):
    """视图 tablist 与月份 radiogroup：方向键回绕、Home/End、roving tabindex、焦点随选中移动。"""
    app.page.locator('[data-testid="view-tab"][data-view="ridge"]').focus()
    app.page.keyboard.press("ArrowRight")
    app.wait_idle()
    assert app.state()["view"] == "rose"
    assert app.page.evaluate("document.activeElement.dataset.view") == "rose"
    assert [t["tabindex"] for t in app.tabs()] == ["-1", "0", "-1", "-1", "-1"]
    app.page.keyboard.press("End")
    app.wait_idle()
    assert app.state()["view"] == "wake"
    assert app.page.evaluate("document.activeElement.dataset.view") == "wake"
    app.page.keyboard.press("Home")
    app.wait_idle()
    assert app.state()["view"] == "ridge"
    app.page.keyboard.press("ArrowLeft")
    app.wait_idle()
    assert app.state()["view"] == "wake", "首项左移应回绕到末项"
    # 月份 radiogroup
    app.page.locator('[data-testid="month-btn"][data-month="1"]').focus()
    app.page.keyboard.press("ArrowRight")
    app.wait_idle()
    assert app.state()["month"] == 2
    assert app.page.evaluate("document.activeElement.dataset.month") == "2"
    assert [m["tabindex"] for m in app.month_buttons()] == ["-1", "0"] + ["-1"] * 10
    app.page.keyboard.press("End")
    app.wait_idle()
    assert app.state()["month"] == 12
    app.page.keyboard.press("ArrowRight")
    app.wait_idle()
    assert app.state()["month"] == 1, "12 月右移应回绕到 1 月"
    app.page.keyboard.press("ArrowLeft")
    app.wait_idle()
    assert app.state()["month"] == 12
    app.page.keyboard.press("Home")
    app.wait_idle()
    assert app.state()["month"] == 1


def test_keyboard_chart_and_global(app):
    """图表区可聚焦：1–5 切视图、←/→ 切月、Space/P 播放暂停、Esc 取消；全局键盘同口径。"""
    app.page.locator("#chart").focus()
    app.page.keyboard.press("3")
    app.wait_idle()
    assert app.state()["view"] == "curve"
    app.page.keyboard.press("ArrowRight")
    app.wait_idle()
    assert app.state()["month"] == 2
    app.page.keyboard.press("ArrowLeft")
    app.wait_idle()
    assert app.state()["month"] == 1
    app.page.keyboard.press("p")
    assert app.state()["playing"] == "true"
    app.page.keyboard.press("p")
    assert app.state()["playing"] == "false"
    app.page.keyboard.press(" ")
    assert app.state()["playing"] == "true"
    app.page.keyboard.press(" ")
    assert app.state()["playing"] == "false"
    app.page.keyboard.press("5")
    app.wait_idle()
    assert app.state()["view"] == "wake"
    # 全局键盘（焦点不在交互控件上）
    app.page.evaluate("document.activeElement && document.activeElement.blur()")
    app.page.keyboard.press("2")
    app.wait_idle()
    assert app.state()["view"] == "rose"
    app.page.keyboard.press("ArrowRight")
    app.wait_idle()
    assert app.state()["month"] == 2
    app.page.keyboard.press("Space")
    assert app.state()["playing"] == "true"
    app.page.keyboard.press("Space")
    assert app.state()["playing"] == "false"
    # 焦点在按钮上时方向键不抢事件（由 tablist / radiogroup 自己处理）
    app.page.locator('[data-testid="play-toggle"]').focus()
    before = app.state()
    app.page.keyboard.press("ArrowRight")
    app.page.wait_for_timeout(120)
    assert app.state()["month"] == before["month"]


def test_play_pause_speed_and_loop(clock_app):
    """播放：1×/2×/0.5× 间隔、暂停、12→1 循环、手动改月重置计时、按钮与 body 状态。"""
    app = clock_app
    play = app.page.locator('[data-testid="play-toggle"]')
    speed = app.page.locator('[data-testid="speed-select"]')
    assert app.state()["month"] == 1 and app.state()["playing"] == "false"
    assert app.play_button()["text"] == "▶ 播放" and app.play_button()["pressed"] is False
    # 1×：每 1600ms 推进一个月
    play.click()
    assert app.state()["playing"] == "true"
    assert app.play_button()["text"] == "⏸ 暂停" and app.play_button()["pressed"] is True
    app.run(1600)
    assert app.state()["month"] == 2 and app.state()["animating"] == "true", "1× 应在 1600ms 推进到 2 月"
    app.run(500)
    assert app.state()["animating"] == "false" and app.state()["month"] == 2
    app.run(1600)
    assert app.state()["month"] == 3
    play.click()
    assert app.state()["playing"] == "false" and app.play_button()["text"] == "▶ 播放"
    app.run(4000)
    assert app.state()["month"] == 3, "暂停后不应继续推进"
    # 2×：每 800ms 一个月
    speed.select_option("2")
    play.click()
    app.run(1600)
    app.run(500)
    assert app.state()["month"] == 5, f"2× 1.6s 应推进两个月到 5 月，实际 {app.state()['month']}"
    play.click()
    # 0.5×：每 3200ms 一个月
    speed.select_option("0.5")
    play.click()
    app.run(1600)
    assert app.state()["month"] == 5, "0.5× 在 1.6s 时不应推进"
    app.run(1600)
    app.run(500)
    assert app.state()["month"] == 6, "0.5× 应在 3.2s 推进到 6 月"
    play.click()
    # 12 → 1 循环
    speed.select_option("2")
    app.click_month(12, wait=False)
    app.run(700)
    assert app.state()["month"] == 12
    play.click()
    app.run(800)
    app.run(500)
    assert app.state()["month"] == 1, "播放到 12 月后应回到 1 月"
    play.click()
    # 播放中手动改月：重置计时
    speed.select_option("1")
    app.click_month(1, wait=False)
    app.run(500)
    play.click()
    app.run(800)
    app.click_month(5, wait=False)
    app.run(500)
    app.run(400)
    assert app.state()["month"] == 5, "手动改月后 0.9s 内不应被旧计时推进"
    app.run(700)
    app.run(500)
    assert app.state()["month"] == 6, "重置后的 1.6s 应推进到 6 月"
    play.click()
    assert app.state()["playing"] == "false" and app.state()["animating"] == "false"
    assert app.state()["hash"] == "#view=ridge&month=6"


def test_transition_continuity_and_timing(clock_app):
    """视图切换连续过渡：600ms、easeOutCubic、中帧严格位于起终点之间、填充色插值、时长边界。"""
    app = clock_app
    start = app.mark("T05-1")
    app.click_view("rose", wait=False)
    assert app.state()["animating"] == "true" and app.state()["view"] == "rose"
    app.run(150)
    mid1 = app.mark("T05-1")
    assert app.state()["animating"] == "true"
    app.run(300)
    mid2 = app.mark("T05-1")
    assert app.state()["animating"] == "true"
    app.run(500)
    end = app.mark("T05-1")
    assert app.state()["animating"] == "false" and app.state()["view"] == "rose"
    d0 = math.hypot(start["cx"] - end["cx"], start["cy"] - end["cy"])
    assert d0 > 20, "起终点距离过小"
    p1 = math.hypot(mid1["cx"] - start["cx"], mid1["cy"] - start["cy"]) / d0
    p2 = math.hypot(mid2["cx"] - start["cx"], mid2["cy"] - start["cy"]) / d0
    assert 0.50 < p1 < 0.66, f"150ms 进度 {p1:.3f} 应接近 easeOutCubic 0.578"
    assert 0.94 < p2 < 1.0, f"450ms 进度 {p2:.3f} 应接近 easeOutCubic 0.984"
    assert p1 < p2
    assert start["cx"] - 0.5 > mid1["cx"] > end["cx"] + 0.5 or abs(start["cx"] - mid1["cx"]) > 1
    # 时长：520ms 仍在动，620ms 已收束
    app.click_view("wake", wait=False)
    app.run(520)
    assert app.state()["animating"] == "true", "520ms 时应仍在过渡"
    app.run(100)
    assert app.state()["animating"] == "false" and app.state()["view"] == "wake"
    # 填充色插值：T05-M11 从机位色（rose）过渡到尾流色阶最高档
    app.click_view("rose", wait=False)
    app.run(700)
    c0 = app.mark("T05-11")["fill"].upper()
    assert c0 == O.UNIT_COLORS["T05"].upper()
    app.click_view("wake", wait=False)
    app.run(300)
    midc = app.mark("T05-11")["fill"].upper()
    assert midc not in (c0, O.WAKE_COLORS[5].upper()), f"300ms 填充应处于插值中：{midc}"
    app.run(400)
    assert app.mark("T05-11")["fill"].upper() == O.WAKE_COLORS[5].upper()
    # 月份切换 420ms：400ms 仍在动，450ms 收束
    app.click_month(3, wait=False)
    app.run(380)
    assert app.state()["animating"] == "true", "月份切换 380ms 应仍在过渡"
    app.run(100)
    assert app.state()["animating"] == "false" and app.state()["month"] == 3


def test_transition_interruption_and_rapid_switch(clock_app):
    """打断与快速切换：从当前插值帧重入、不跳回起点、最终态 = 最后目标、收束后无残留 rAF。"""
    app = clock_app
    app.click_view("rose", wait=False)
    app.run(200)
    mid = app.mark("T05-1")
    app.click_view("wake", wait=False)
    now = app.mark("T05-1")
    close(now["cx"], mid["cx"], 0.06, "打断瞬间应保持当前帧 x")
    close(now["cy"], mid["cy"], 0.06, "打断瞬间应保持当前帧 y")
    app.run(16)
    after = app.mark("T05-1")
    assert math.hypot(after["cx"] - mid["cx"], after["cy"] - mid["cy"]) > 0.05, "应朝新目标继续前进"
    app.run(200)
    app.click_view("curve", wait=False)
    app.run(120)
    app.click_view("ridge", wait=False)
    app.run(50)
    assert app.state()["animating"] == "true"
    app.run(800)
    st = app.state()
    assert st["animating"] == "false" and st["view"] == "ridge" and st["month"] == 1
    _assert_marks(app, "ridge", 1, "", compact=False)
    _assert_static(app, "ridge")
    assert len(app.marks()) == 96
    # 收束后无残留 rAF：再等 1s 几何不变
    snap1 = [(m["key"], m["x"], m["y"], m["w"], m["h"], m["r"], m["opacity"], m["fill"]) for m in app.marks()]
    app.run(1000)
    snap2 = [(m["key"], m["x"], m["y"], m["w"], m["h"], m["r"], m["opacity"], m["fill"]) for m in app.marks()]
    assert snap1 == snap2, "空闲后仍有残留动画"
    # 快速切月：最终 = 最后一次
    app.click_month(5, wait=False)
    app.run(80)
    app.click_month(3, wait=False)
    app.run(80)
    app.click_month(9, wait=False)
    app.run(800)
    assert app.state()["month"] == 9 and app.state()["animating"] == "false"
    _assert_marks(app, "ridge", 9, "", compact=False)


def test_transition_all_pairs(clock_app):
    """五视图两两切换（20 组）：收束后 96 标记几何/填充/透明度、静态层、色带、机位曲线全部对 oracle。"""
    app = clock_app
    pairs = [(a, b) for a in VIEWS for b in VIEWS if a != b]
    assert len(pairs) == 20
    for a, b in pairs:
        app.click_view(a, wait=False)
        app.run(700)
        app.click_view(b, wait=False)
        app.run(700)
        st = app.state()
        assert st["animating"] == "false" and st["view"] == b, f"{a}→{b} 未收束"
        _assert_static(app, b)
        _assert_marks(app, b, 1, "", compact=False)
        _assert_band(app, b, 1, "", compact=False)
        _assert_lines(app, b, 1, "", compact=False)
        assert len(app.marks()) == 96


def test_reduced_motion_instant(reduced_app):
    """减少动态：视图/月份切换瞬时（0ms、无 animating）、播放每 1200ms 推进且无过渡。"""
    app = reduced_app
    app.click_view("rose", wait=False)
    st = app.state()
    assert st["animating"] == "false" and st["view"] == "rose"
    _assert_marks(app, "rose", 1, "", compact=False)
    app.click_month(3, wait=False)
    st = app.state()
    assert st["animating"] == "false" and st["month"] == 3
    _assert_marks(app, "rose", 3, "", compact=False)
    app.click_view("wake", wait=False)
    assert app.state()["animating"] == "false"
    _assert_marks(app, "wake", 3, "", compact=False)
    # 播放：每 1200ms 一个月、无过渡
    app.page.locator('[data-testid="play-toggle"]').click()
    assert app.state()["playing"] == "true"
    app.run(1200)
    assert app.state()["month"] == 4 and app.state()["animating"] == "false"
    app.run(1200)
    assert app.state()["month"] == 5 and app.state()["animating"] == "false"
    app.page.locator('[data-testid="play-toggle"]').click()
    assert app.state()["playing"] == "false"
    app.run(3000)
    assert app.state()["month"] == 5


def test_hash_deeplink_fallback_and_history(app):
    """深链：加载恢复、操作写规范 hash 不堆历史、hashchange 生效、非法值逐项回退并写回规范 hash。"""
    # 全新加载（先离开文档，避免同文档 hash 跳转只触发 hashchange 而非初始解析）
    app.page.goto("about:blank")
    app.goto("#view=wake&month=11&unit=T05")
    app.wait_idle()
    st = app.state()
    assert (st["view"], st["month"], st["unit"]) == ("wake", 11, "T05")
    assert st["title"] == "尾流热力 · 11月"
    assert st["insight"] == O.insight(11, "wake")
    assert st["hash"] == "#view=wake&month=11&unit=T05"
    assert sum(1 for m in app.marks() if m["selected"]) == 12
    assert st["unitDetailUnit"] == "T05"
    hist = st["historyLen"]
    app.click_month(3)
    st = app.state()
    assert st["hash"] == "#view=wake&month=3&unit=T05" and st["historyLen"] == hist, "replaceState 不应堆历史"
    app.click_legend("T05")
    st = app.state()
    assert st["hash"] == "#view=wake&month=3" and st["historyLen"] == hist
    # hashchange 生效
    app.page.evaluate("location.hash = '#view=curve&month=6&unit=T03'")
    app.page.wait_for_function("document.body.dataset.view === 'curve' && document.body.dataset.month === '6' && document.body.dataset.unit === 'T03'")
    app.wait_idle()
    st = app.state()
    assert st["insight"] == O.insight(6, "curve")
    assert st["hash"] == "#view=curve&month=6&unit=T03"
    _assert_marks(app, "curve", 6, "T03", compact=False)
    # 非法 hash：逐项回退（view→ridge、month→1、unit→无）并写回规范 hash
    app.page.evaluate("location.hash = '#view=nope&month=99&unit=T99'")
    app.page.wait_for_function("location.hash === '#view=ridge&month=1'")
    app.wait_idle()
    st = app.state()
    assert (st["view"], st["month"], st["unit"]) == ("ridge", 1, "")
    assert st["insight"] == O.insight(1, "ridge")
    # 部分非法：view 保留、month 回退
    app.page.evaluate("location.hash = '#view=rose&month=0'")
    app.page.wait_for_function("location.hash === '#view=rose&month=1'")
    app.wait_idle()
    assert (app.state()["view"], app.state()["month"]) == ("rose", 1)


def test_copy_link_success_and_fallback(app):
    """复制链接：写入当前完整 URL（含 hash）并提示；剪贴板不可用时降级并明确提示手动复制。"""
    app.click_view("curve")
    app.click_month(5)
    url = app.page.evaluate("location.href")
    assert url.endswith("#view=curve&month=5")
    app.page.evaluate(
        """() => { window.__copied = []; Object.defineProperty(navigator, 'clipboard', {
             value: { writeText: async (t) => { window.__copied.push(t); } }, configurable: true }); }"""
    )
    app.page.locator('[data-testid="copy-link"]').click()
    app.page.wait_for_timeout(200)
    assert app.page.evaluate("window.__copied") == [url], "应复制含 hash 的完整 URL"
    status = app.page.locator('[data-testid="link-status"]').inner_text()
    assert "链接已复制" in status and url in status
    toast = app.page.locator('[data-testid="toast"]')
    assert not toast.is_hidden() and "已复制" in toast.inner_text()
    # 失败路径：clipboard 拒绝 + execCommand 返回 false → 明确提示手动复制
    app.page.evaluate(
        """() => { Object.defineProperty(navigator, 'clipboard', {
             value: { writeText: () => Promise.reject(new Error('denied')) }, configurable: true });
           document.execCommand = () => false; }"""
    )
    app.page.locator('[data-testid="copy-link"]').click()
    app.page.wait_for_timeout(250)
    status = app.page.locator('[data-testid="link-status"]').inner_text()
    assert "复制失败" in status and "手动复制" in status, f"失败提示不明确：{status}"


def test_export_svg_all_views_and_render(app, tmp_path):
    """导出 SVG：五视图 1200×840 自包含海报（96 标记几何对 oracle、选中白边、尾流色阶、曲线/色带/图例/来源），可独立渲染。"""
    app.click_legend("T04")  # 选中 T04，五视图导出都带白边
    expect_texts = {
        "ridge": ["T01 鹰嘴", "T08 灯盏", "叶长 ∝ 容量系数 · 每台 12 片叶 = 12 个月"],
        "rose": ["N", "NE", "E", "SE", "S", "SW", "W", "NW", "4 m/s", "6 m/s", "8 m/s", "10 m/s"],
        "curve": ["理论曲线", "容量系数（%）", "平均风速（m/s）", "4", "5", "6", "7", "8", "9", "10"],
        "maint": ["1月", "6月", "9月", "12月", "T01 鹰嘴", "条长 ∝ 检修天数（×2.4 放大）· 小点 = 当月无检修"],
        "wake": ["尾流损失率（%）", "<4.0", "4.0–5.9", "6.0–7.9", "8.0–9.9", "10.0–11.9", "≥12.0", "T05 云台"],
    }
    for view in VIEWS:
        app.click_view(view)
        app.click_month(3)
        name = f"beiling-wind-2026-{view}-m3.svg"
        root, raw = _export_svg(app, tmp_path, name)
        marks = svg_marks(root)
        assert len(marks) == 96, f"{view} 导出标记数 {len(marks)}"
        exp = O.export_layout(view, 3, "T04")
        for m in marks:
            e = exp["marks"][m["key"]]
            for k in ("x", "y", "w", "h", "r", "rot"):
                close(m[k], e[k], 0.02, f"导出 {view} {m['key']} {k}")
            close(m["opacity"], e["opacity"], 0.011, f"导出 {view} {m['key']} opacity")
            assert m["fill"].upper() == e["fill"].upper(), f"导出 {view} {m['key']} fill"
            if m["unit"] == "T04":
                assert m["stroke"] == "#ffffff" and abs(m["strokeWidth"] - 2.4) < 0.011
            else:
                assert m["stroke"] is None or m["stroke"] == "none"
        texts = svg_texts(root)
        for t in expect_texts[view]:
            assert t in texts, f"{view} 导出缺文本 {t}"
        assert "北岭风书 · 2026 年度运行解剖" in texts
        assert "岚岭能源 · 北岭风电场 · 运行值班室" in texts
        assert any("虚构" in t for t in texts) and any("MIT" in t for t in texts)
        assert any(f"{VIEW_LABELS[view]} · 3月" in t for t in texts)
        for uid in O.UNIT_ORDER:
            assert f"{uid} {O.TURBINE_BY_ID[uid]['name']}" in texts, f"{view} 导出缺图例 {uid}"
        assert root.find(".//" + SVG_NS + "title") is not None
        assert root.find(".//" + SVG_NS + "desc") is not None
        lines = svg_lines(root)
        if view == "curve":
            assert len(lines) == 8 and all(l["points"] == 12 for l in lines)
            by_u = {l["unit"]: l for l in lines}
            assert by_u["T04"]["width"] == 2.8 and by_u["T05"]["width"] == 1.3
            assert by_u["T04"]["opacity"] == 1.0 and by_u["T05"]["opacity"] == 0.28
        else:
            assert lines == [], f"{view} 不应导出机位曲线"
        if view in ("maint", "wake"):
            band = [el for el in root.iter() if el.tag == SVG_NS + "rect" and el.get("stroke") == "rgba(242,166,90,0.26)"]
            assert band, f"{view} 导出缺月份色带"
        else:
            band = [el for el in root.iter() if el.tag == SVG_NS + "rect" and el.get("stroke") == "rgba(242,166,90,0.26)"]
            assert not band, f"{view} 不应导出月份色带"
    # 独立打开渲染：导出 SVG 可在浏览器单独打开
    ctx = app.page.context.browser.new_context(viewport={"width": 1200, "height": 840}, offline=True)
    p2 = ctx.new_page()
    errs = []
    p2.on("pageerror", lambda e: errs.append(str(e)))
    p2.goto((tmp_path / "beiling-wind-2026-ridge-m3.svg").as_uri())
    p2.wait_for_timeout(300)
    assert errs == [], f"导出 SVG 打开报错：{errs}"
    bbox = p2.evaluate("(() => { const b = document.querySelector('svg').getBBox(); return {w: b.width, h: b.height}; })()")
    assert bbox["w"] > 1100 and bbox["h"] > 700, f"导出 SVG 渲染尺寸异常：{bbox}"
    assert p2.evaluate("document.querySelectorAll('path[data-testid=mark]').length") == 96
    ctx.close()


def test_export_csv_exact_and_state_independent(app, tmp_path):
    """导出 CSV：96 行 × 14 列、BOM + CRLF + 全字段引号，与 oracle 逐字节一致，且与视图/月份/选中态无关。"""
    expected = "\uFEFF" + "\r\n".join(
        ",".join('"' + c.replace('"', '""') + '"' for c in row) for row in [O.CSV_COLS] + O.csv_rows()
    ) + "\r\n"
    raw = _export_csv(app, tmp_path, "beiling-wind-2026-unit-months.csv")
    assert raw.startswith(b"\xef\xbb\xbf"), "CSV 应以 UTF-8 BOM 开头"
    assert raw.decode("utf-8") == expected, "CSV 与 oracle 期望不一致"
    lines = raw.decode("utf-8").split("\r\n")
    assert lines[-1] == "" and len(lines) == 98, f"CSV 行数异常：{len(lines)}"
    assert len(O.csv_rows()) == 96 and len(O.CSV_COLS) == 14
    # 状态无关：切视图 / 月份 / 选中后导出仍一致
    app.click_view("wake")
    app.click_month(11)
    app.click_legend("T05")
    raw2 = _export_csv(app, tmp_path, "beiling-wind-2026-unit-months.csv")
    assert raw2 == raw, "CSV 不应随视图/月份/选中态变化"


def test_data_table_exact_and_toggle(app):
    """数据表：默认折叠；展开后 14 列 × 96 行与 oracle 逐格一致；行序 = 月份 → 名次；语义完整。"""
    assert app.table()["hidden"] is True and app.table()["expanded"] == "false"
    app.page.locator('[data-testid="table-toggle"]').click()
    app.page.wait_for_timeout(120)
    tbl = app.table()
    assert tbl["hidden"] is False and tbl["expanded"] == "true"
    assert tbl["headers"] == O.CSV_COLS
    assert tbl["rowCount"] == 96
    assert tbl["rows"] == O.table_rows(), "数据表逐格与 oracle 不一致"
    assert tbl["rows"][0][0] == "T05" and tbl["rows"][0][2] == "1月" and tbl["rows"][0][12] == "1"
    assert tbl["rows"][-1][0] == "T08" and tbl["rows"][-1][2] == "12月" and tbl["rows"][-1][12] == "8"
    # 8 月三台并列第 4：T03 / T06 / T07 三行名次均为 4
    aug = [r for r in tbl["rows"] if r[2] == "8月"]
    assert [r[0] for r in aug] == ["T05", "T04", "T02", "T03", "T06", "T07", "T01", "T08"]
    assert [r[12] for r in aug] == ["1", "2", "3", "4", "4", "4", "7", "8"]
    # 11 月并列第 2：T02 / T04
    nov = [r for r in tbl["rows"] if r[2] == "11月"]
    assert [r[0] for r in nov] == ["T05", "T02", "T04", "T07", "T03", "T06", "T01", "T08"]
    assert [r[12] for r in nov] == ["1", "2", "2", "4", "5", "6", "7", "8"]
    # 边界行：T03-1 可利用率 99.9 / 尾流 7.3；T06-4 容量系数 33.3；T08-9 可利用率 99.4；T08 检修 0
    row = lambda u, m: next(r for r in tbl["rows"] if r[0] == u and r[2] == f"{m}月")
    assert row("T03", 1)[9] == "99.9" and row("T03", 1)[11] == "7.3"
    assert row("T06", 4)[6] == "33.3" and row("T03", 4)[6] == "33.2"
    assert row("T08", 9)[9] == "99.4" and row("T08", 1)[13] == "0"
    assert row("T05", 11)[11] == "14.6" and row("T05", 11)[12] == "1"
    # 折叠
    app.page.locator('[data-testid="table-toggle"]').click()
    app.page.wait_for_timeout(100)
    assert app.table()["hidden"] is True and app.table()["expanded"] == "false"


def test_mobile_layout_and_touch(mobile_app):
    """手机 390×844：无整页横滚、紧凑图表 380、触控切视图/月份/图例、数据表局部横滚、标记不出界。"""
    app = mobile_app
    st = app.state()
    assert st["innerW"] == 390 and st["scrollW"] == 390, "手机端不得整页横向溢出"
    assert st["svgW"] == st["wrapW"] and 300 <= st["wrapW"] <= 360, f"手机图表宽 {st['wrapW']}"
    assert st["svgH"] == 380, "紧凑布局高度应为 380"
    assert st["title"] == "机位 · 1月"
    _assert_marks(app, "ridge", 1, "", compact=True)
    rects = app.page.evaluate(
        """() => ({
          tabs: [...document.querySelectorAll('[data-testid=view-tab]')].map(e => { const b = e.getBoundingClientRect(); return {w: b.width, h: b.height, right: b.right}; }),
          months: [...document.querySelectorAll('[data-testid=month-btn]')].map(e => { const b = e.getBoundingClientRect(); return {w: b.width, h: b.height, right: b.right}; }),
          kpis: [...document.querySelectorAll('.kpi')].map(e => { const b = e.getBoundingClientRect(); return {left: Math.round(b.left), top: Math.round(b.top), w: b.width}; }),
          wrap: (() => { const b = document.querySelector('[data-testid=chart-wrap]').getBoundingClientRect(); return {x: b.x, right: b.right, w: b.width}; })(),
          tickFs: (() => { const t = document.querySelector('[data-testid=static-ridge] text'); return t ? parseFloat(getComputedStyle(t).fontSize) : 0; })(),
        })"""
    )
    assert len(rects["tabs"]) == 5 and all(t["right"] <= 390.5 and t["h"] >= 32 for t in rects["tabs"])
    assert len(rects["months"]) == 12 and all(m["right"] <= 390.5 and m["w"] >= 40 and m["h"] >= 42 for m in rects["months"])
    assert rects["wrap"]["x"] >= 0 and rects["wrap"]["right"] <= 390.5
    assert rects["tickFs"] >= 9.5, f"手机刻度字号过小：{rects['tickFs']}"
    # KPI 两列
    assert len(rects["kpis"]) == 6 and len({k["left"] for k in rects["kpis"]}) == 2
    assert all(k["w"] >= 150 for k in rects["kpis"])
    # 标记不出界
    for m in app.marks():
        assert m["x"] >= -0.6 and m["x"] + m["w"] <= st["svgW"] + 0.6, f"标记横向出界 {m['key']}"
        assert m["y"] >= -0.6 and m["y"] + m["h"] <= st["svgH"] + 0.6, f"标记纵向出界 {m['key']}"
    # 触控：切月、切视图、选图例
    app.click_month(3)
    assert app.state()["month"] == 3 and app.state()["title"] == "机位 · 3月"
    _assert_marks(app, "ridge", 3, "", compact=True)
    app.click_legend("T04")
    assert app.state()["unit"] == "T04" and app.state()["unitDetailUnit"] == "T04"
    app.click_view("wake")
    st = app.state()
    assert st["view"] == "wake" and st["svgW"] == st["wrapW"] and st["svgH"] == 380
    _assert_marks(app, "wake", 3, "T04", compact=True)
    # 数据表：局部横滚、页面不溢出
    app.page.locator('[data-testid="table-toggle"]').click()
    app.page.wait_for_timeout(150)
    tbl = app.page.evaluate(
        """() => { const w = document.querySelector('[data-testid=data-table-wrap]'); return {
          tw: w.scrollWidth, cw: w.clientWidth, sw: document.documentElement.scrollWidth, iw: window.innerWidth,
          rows: document.querySelectorAll('[data-testid=data-table] tbody tr').length }; }"""
    )
    assert tbl["rows"] == 96
    assert tbl["tw"] > tbl["cw"] + 100, "手机端数据表应在卡片内局部横滚"
    assert tbl["sw"] == tbl["iw"] == 390, "展开数据表后仍不得整页横滚"


def test_desktop_viewport_layout(app):
    """桌面 1440×960：首屏含完整图表、看点、图例与控件；六 KPI 一行；双栏不重叠；无横向溢出。"""
    st = app.state()
    assert st["innerW"] == 1440 and st["scrollW"] == 1440
    assert 900 <= st["wrapW"] <= 1000 and st["svgW"] == st["wrapW"] and st["svgH"] == 440
    assert st["chartTop"] >= 400 and st["chartBottom"] <= 960, f"首屏应完整包含图表（{st['chartTop']}–{st['chartBottom']}）"
    m = app.page.evaluate(
        """() => {
          const r = (s) => { const b = document.querySelector(s).getBoundingClientRect(); return {x: b.x, y: b.y, w: b.width, h: b.height, right: b.right, bottom: b.bottom}; };
          const kpis = [...document.querySelectorAll('.kpi')].map(e => { const b = e.getBoundingClientRect(); return {top: b.top, w: b.width}; });
          const kv = [...document.querySelectorAll('.kpi-value')].map(e => ({sw: e.scrollWidth, cw: e.clientWidth}));
          const tabs = [...document.querySelectorAll('[data-testid=view-tab]')].map(e => { const b = e.getBoundingClientRect(); return {w: b.width, h: b.height}; });
          const months = [...document.querySelectorAll('[data-testid=month-btn]')].map(e => { const b = e.getBoundingClientRect(); return {w: b.width, h: b.height}; });
          return {legend: r('[data-testid=legend]'), chart: r('.chart-card'), side: r('.side'), kpis, kv, tabs, months,
                  title: r('[data-testid=chart-title]'), insight: r('[data-testid=insight]'), play: r('[data-testid=play-toggle]')};
        }"""
    )
    assert len(m["kpis"]) == 6 and len({round(k["top"], 1) for k in m["kpis"]}) == 1, "六张 KPI 应同一行"
    assert all(k["w"] >= 180 for k in m["kpis"])
    assert all(k["sw"] <= k["cw"] + 1 for k in m["kv"]), "KPI 数字被截断"
    assert m["chart"]["right"] <= m["side"]["x"] + 0.5, "图表与侧栏重叠"
    assert m["legend"]["bottom"] <= 960.5, f"首屏应包含图例（bottom={m['legend']['bottom']:.1f}）"
    assert m["insight"]["bottom"] <= 960.5, f"首屏应包含本期看点（bottom={m['insight']['bottom']:.1f}）"
    assert m["title"]["bottom"] <= 960 and m["play"]["bottom"] <= 960
    assert all(t["h"] >= 32 for t in m["tabs"]) and all(mo["w"] >= 40 and mo["h"] >= 42 for mo in m["months"])
    for v in VIEWS:
        app.click_view(v)
        assert app.state()["view"] == v


def test_accessibility_contract(app):
    """无障碍：跳过链接、tablist/radiogroup 语义与 roving tabindex、aria-live、焦点可见、表格语义。"""
    a = app.page.evaluate(
        """() => {
          const q = (s) => document.querySelector(s);
          const skip = q('a.skip-link');
          return {
            skipHref: skip.getAttribute('href'), skipText: skip.textContent.trim(), mainId: q('main').id,
            svgRole: q('#chart').getAttribute('role'), svgLabelled: q('#chart').getAttribute('aria-labelledby'),
            svgTab: q('#chart').getAttribute('tabindex'), desc: q('#chart-desc').textContent,
            tabsRole: q('[data-testid=view-tabs]').getAttribute('role'), tabControls: q('[data-testid=view-tab]').getAttribute('aria-controls'),
            monthRole: q('[data-testid=month-group]').getAttribute('role'), monthLabel: q('[data-testid=month-group]').getAttribute('aria-label'),
            legendRole: q('[data-testid=legend]').getAttribute('role'),
            liveRole: q('[data-testid=live-status]').getAttribute('role'), liveAria: q('[data-testid=live-status]').getAttribute('aria-live'),
            statusRole: q('[data-testid=link-status]').getAttribute('role'), statusAria: q('[data-testid=link-status]').getAttribute('aria-live'),
            toggleExpanded: q('[data-testid=table-toggle]').getAttribute('aria-expanded'), toggleControls: q('[data-testid=table-toggle]').getAttribute('aria-controls'),
            caption: q('[data-testid=data-table] caption') ? q('[data-testid=data-table] caption').textContent : '',
            thScope: [...document.querySelectorAll('[data-testid=data-table] thead th')].every(th => th.getAttribute('scope') === 'col'),
            playPressed: q('[data-testid=play-toggle]').getAttribute('aria-pressed'),
            legendPressed: [...document.querySelectorAll('[data-testid=legend-item]')].every(e => e.hasAttribute('aria-pressed')),
          };
        }"""
    )
    assert a["skipHref"] == "#main" and a["skipText"] and a["mainId"] == "main"
    assert a["svgRole"] == "img" and "chart-heading" in a["svgLabelled"] and "chart-desc" in a["svgLabelled"]
    assert a["svgTab"] == "0" and len(a["desc"]) > 20
    assert a["tabsRole"] == "tablist" and a["tabControls"] == "chart"
    assert a["monthRole"] == "radiogroup" and a["monthLabel"] == "选择月份"
    assert a["legendRole"] == "group"
    assert a["liveRole"] == "status" and a["liveAria"] == "polite"
    assert a["statusRole"] == "status" and a["statusAria"] == "polite"
    assert a["toggleExpanded"] == "false" and a["toggleControls"] == "data-table-wrap"
    assert "96" in a["caption"] and a["thScope"] is True
    assert a["playPressed"] == "false" and a["legendPressed"] is True
    css = file_text("reference/styles.css")
    assert ":focus-visible" in css and "prefers-reduced-motion" in css
    # 键盘 Tab 顺序：跳过链接 → 播放 → 速度 → 当前视图 tab；焦点可见（outline 实线 2px）
    app.page.keyboard.press("Tab")
    assert "skip-link" in app.page.evaluate("document.activeElement.className")
    app.page.keyboard.press("Tab")
    assert app.page.evaluate("document.activeElement.dataset.testid") == "play-toggle"
    app.page.keyboard.press("Tab")
    assert app.page.evaluate("document.activeElement.dataset.testid") == "speed-select"
    app.page.keyboard.press("Tab")
    assert app.page.evaluate("document.activeElement.dataset.view") == "ridge"
    outline = app.page.evaluate("(() => { const s = getComputedStyle(document.activeElement); return s.outlineStyle + '|' + s.outlineWidth; })()")
    assert outline.startswith("solid|2"), f"焦点可见样式缺失：{outline}"
    # 键盘切视图后 live 区更新
    app.page.keyboard.press("ArrowRight")
    app.wait_idle()
    assert "风玫瑰" in app.state()["live"] and "1月" in app.state()["live"]
    app.click_month(5)
    assert app.state()["live"].startswith("当前：风玫瑰 · 5月")


def test_resize_relayout(app):
    """尺寸变化：1440→900→390→1440 保持状态、瞬时重排、无重复标记、无整页溢出。"""
    app.click_view("curve")
    app.click_month(6)
    app.click_legend("T04")
    st = app.state()
    assert (st["view"], st["month"], st["unit"]) == ("curve", 6, "T04")
    assert st["hash"] == "#view=curve&month=6&unit=T04"
    _assert_marks(app, "curve", 6, "T04", compact=False)
    # 900：单栏但仍是桌面布局（容器宽 ≥ 700）
    app.page.set_viewport_size({"width": 900, "height": 800})
    app.page.wait_for_timeout(500)
    st = app.state()
    assert st["scrollW"] == 900 and st["svgW"] == st["wrapW"] and st["svgH"] == 440
    assert (st["view"], st["month"], st["unit"]) == ("curve", 6, "T04"), "resize 不应丢状态"
    assert st["animating"] == "false"
    _assert_marks(app, "curve", 6, "T04", compact=False)
    # 390：紧凑布局
    app.page.set_viewport_size({"width": 390, "height": 844})
    app.page.wait_for_timeout(500)
    st = app.state()
    assert st["scrollW"] == 390 and st["svgW"] == st["wrapW"] and st["svgH"] == 380
    assert (st["view"], st["month"], st["unit"]) == ("curve", 6, "T04")
    _assert_marks(app, "curve", 6, "T04", compact=True)
    assert len(app.marks()) == 96
    # 回到 1440
    app.page.set_viewport_size({"width": 1440, "height": 960})
    app.page.wait_for_timeout(500)
    st = app.state()
    assert st["scrollW"] == 1440 and st["svgH"] == 440
    assert (st["view"], st["month"], st["unit"]) == ("curve", 6, "T04")
    _assert_marks(app, "curve", 6, "T04", compact=False)
    assert len(app.marks()) == 96 and app.state()["hash"] == "#view=curve&month=6&unit=T04"
