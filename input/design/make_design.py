#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从参考成品默认视图重建设计稿（视觉目标参考图）。

用法（包根）：
    python input/design/make_design.py          # 重建 design-desktop.png / design-mobile.png
    python input/design/make_design.py --check  # 与现有设计稿逐字节比对（不写盘）

依赖：Playwright + Chromium（headless）；离线打开 reference/index.html。
设计稿 = 默认状态（机位 · 1月）的视口截图：1440×960 与 390×844（DPR=1）。
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
REF = (ROOT / "reference" / "index.html").as_uri()
OUT = ROOT / "input" / "design"
TARGETS = [
    ("design-desktop.png", {"viewport": {"width": 1440, "height": 960}}),
    ("design-mobile.png", {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True}),
]


def capture(pw, out_dir: Path):
    browser = pw.chromium.launch(headless=True)
    for name, opts in TARGETS:
        ctx = browser.new_context(offline=True, **opts)
        page = ctx.new_page()
        page.goto(REF)
        page.wait_for_selector('body[data-ready="true"]', state="attached", timeout=10000)
        page.wait_for_timeout(400)
        page.screenshot(path=str(out_dir / name), full_page=False)
        ctx.close()
    browser.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if args.check:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            with sync_playwright() as pw:
                capture(pw, tmp)
            bad = []
            for name, _ in TARGETS:
                old = OUT / name
                if not old.is_file():
                    bad.append(f"缺 {name}")
                    continue
                if old.read_bytes() != (tmp / name).read_bytes():
                    bad.append(f"{name} 与参考成品当前默认视图不一致")
            if bad:
                print("[fail] " + "；".join(bad))
                return 1
            print("[ok] 设计稿与参考成品默认视图逐字节一致（2 个文件）")
            return 0
    with sync_playwright() as pw:
        capture(pw, OUT)
    for name, _ in TARGETS:
        print(f"[ok] 已重建 input/design/{name}（{(OUT / name).stat().st_size} bytes）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
