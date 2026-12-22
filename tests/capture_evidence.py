#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""北岭风书 · 证据采集：五视图截图、手机整页、SVG/CSV 导出、渲染图、指纹。

用法（包根）：
    python tests/capture_evidence.py

依赖 Playwright + Chromium（headless、offline）；不访问网络。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
EVID = ROOT / "evidence"
URL = (ROOT / "reference" / "index.html").as_uri()
sys.path.insert(0, str(ROOT))
import identify  # noqa: E402


def wait_ready(page):
    page.wait_for_selector('body[data-ready="true"]', state="attached", timeout=10000)
    page.wait_for_timeout(350)


def settle(page):
    page.wait_for_selector('body[data-animating="false"]', state="attached", timeout=8000)
    page.wait_for_timeout(320)


def main() -> int:
    EVID.mkdir(parents=True, exist_ok=True)
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        # ---- 桌面 1440×960：五视图 + 选中态 ----
        ctx = browser.new_context(viewport={"width": 1440, "height": 960}, offline=True, accept_downloads=True)
        page = ctx.new_page()
        page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        page.goto(URL)
        wait_ready(page)
        page.screenshot(path=str(EVID / "desktop-ridge.png"))
        for view, month, fname in [
            ("rose", 1, "desktop-rose.png"),
            ("curve", 1, "desktop-curve.png"),
            ("maint", 9, "desktop-maint.png"),
            ("wake", 11, "desktop-wake.png"),
        ]:
            page.locator(f'[data-testid="view-tab"][data-view="{view}"]').click()
            settle(page)
            if month != 1:
                page.locator(f'[data-testid="month-btn"][data-month="{month}"]').click()
                settle(page)
            page.screenshot(path=str(EVID / fname))
        # 选中态：机位 · 3 月 · T04 风口
        page.locator('[data-testid="view-tab"][data-view="ridge"]').click()
        settle(page)
        page.locator('[data-testid="month-btn"][data-month="3"]').click()
        settle(page)
        page.locator('[data-testid="legend-item"][data-unit="T04"]').click()
        settle(page)
        page.screenshot(path=str(EVID / "desktop-ridge-m3-t04.png"))

        # ---- 导出：五视图 SVG + CSV ----
        exports = [("ridge", 3, "T04"), ("rose", 1, ""), ("curve", 1, ""), ("maint", 9, ""), ("wake", 11, "")]
        for view, month, unit in exports:
            page.locator(f'[data-testid="view-tab"][data-view="{view}"]').click()
            settle(page)
            page.locator(f'[data-testid="month-btn"][data-month="{month}"]').click()
            settle(page)
            if unit:
                page.locator(f'[data-testid="legend-item"][data-unit="{unit}"]').click()
                settle(page)
            elif page.evaluate("document.body.dataset.unit"):
                page.locator('[data-testid="legend-item"].is-active').click()
                settle(page)
            name = f"export-{view}-m{month}.svg"
            with page.expect_download() as dl:
                page.locator('[data-testid="export-svg"]').click()
            dl.value.save_as(str(EVID / name))
            print(f"[ok] {name}（{dl.value.suggested_filename}）")
        with page.expect_download() as dl:
            page.locator('[data-testid="export-csv"]').click()
        dl.value.save_as(str(EVID / "export-sample.csv"))
        print(f"[ok] export-sample.csv（{dl.value.suggested_filename}）")
        ctx.close()

        # ---- 导出 SVG 独立渲染 ----
        ctx2 = browser.new_context(viewport={"width": 1200, "height": 840}, offline=True)
        p2 = ctx2.new_page()
        p2.on("pageerror", lambda e: errors.append(f"render pageerror: {e}"))
        p2.goto((EVID / "export-ridge-m3.svg").as_uri())
        p2.wait_for_timeout(400)
        p2.screenshot(path=str(EVID / "export-ridge-render.png"))
        print("[ok] export-ridge-render.png")
        ctx2.close()

        # ---- 手机 390×844（DPR2）：机位整页 + 尾流整页 ----
        mctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                                   device_scale_factor=2, offline=True)
        mp = mctx.new_page()
        mp.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
        mp.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        mp.goto(URL)
        wait_ready(mp)
        mp.wait_for_timeout(300)
        mp.screenshot(path=str(EVID / "mobile-ridge-full.png"), full_page=True)
        mp.locator('[data-testid="view-tab"][data-view="wake"]').click()
        settle(mp)
        mp.locator('[data-testid="month-btn"][data-month="11"]').click()
        settle(mp)
        mp.screenshot(path=str(EVID / "mobile-wake-full.png"), full_page=True)
        print("[ok] mobile-ridge-full.png / mobile-wake-full.png")
        mctx.close()
        browser.close()

    # ---- 指纹 ----
    fp = identify.identify(ROOT)
    (EVID / "identify.txt").write_bytes((json.dumps(fp, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    print("[ok] identify.txt")
    if errors:
        print("[fail] 页面错误：" + "；".join(errors))
        return 1
    print("[ok] 证据采集完成，无页面错误")
    return 0


if __name__ == "__main__":
    sys.exit(main())
