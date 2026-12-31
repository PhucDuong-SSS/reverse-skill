"""Optional offline UI smoke tests; skipped without local Playwright + Chromium."""
import importlib.util
import os
from pathlib import Path
import shutil
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(importlib.util.find_spec("playwright") and shutil.which("chromium"),
                     "Local Playwright/Chromium is optional")
class BrowserTests(unittest.TestCase):
    def test_offline_tabs_global_search_csv_and_mobile_layout(self):
        from playwright.sync_api import sync_playwright, Error
        spec = importlib.util.spec_from_file_location("report_browser_generate", ROOT / "scripts/generate.py")
        gen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gen)
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
            report = gen.write_report(Path(tmp), gen.html_text(gen.prepare(gen.read_json(ROOT / "examples/report.json"), demo=True)))
            try:
                browser = pw.chromium.launch(executable_path=shutil.which("chromium"), headless=True, args=["--no-sandbox"])
            except Error as exc:
                if "not found" in str(exc) or "Executable doesn't exist" in str(exc):
                    self.skipTest("Chromium launcher exists but browser binary is missing")
                raise
            context = browser.new_context(viewport={"width": 1350, "height": 950}, accept_downloads=True, offline=True)
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.goto(report.as_uri())
            page.get_by_role("heading", name="Mục tiêu sản phẩm").wait_for()
            shots = os.environ.get("LUTECH_TEST_SCREENSHOTS")
            if shots:
                Path(shots).mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(Path(shots)/"overview.png"), full_page=True)
            for key, heading in [
                ("competitors","Phân tích đối thủ"),("features","Danh sách tính năng"),("flows","User flow & Navigation"),
                ("screens","PRD theo màn hình"),("analytics","Firebase Analytics"),("estimates","Backlog & Estimate"),("resources","Tài nguyên & Link")
            ]:
                page.locator(f"[data-tab='{key}']").click()
                page.get_by_role("heading", name=heading, exact=True).wait_for()
                if key=="flows":
                    self.assertTrue(page.locator(".flow-scroll svg").count())
                if key in ("analytics","estimates"):
                    with page.expect_download() as info:
                        page.locator("[data-export]").click()
                    download = info.value
                    self.assertEqual(download.suggested_filename, key+".csv")
                    self.assertGreater(Path(download.path()).stat().st_size,100)
                if shots and key in ("features","flows","screens","analytics"):
                    page.screenshot(path=str(Path(shots)/(key+".png")), full_page=True)
            page.locator("#search").fill("canvas_first_stroke")
            page.get_by_role("heading", name="Kết quả tìm kiếm").wait_for()
            page.locator(".result").first.click()
            self.assertEqual(page.locator("[data-tab='analytics']").get_attribute("aria-selected"),"true")
            page.locator("#filter").select_option("observed")
            page.locator(".empty").wait_for()
            page.locator("#filter").select_option("")
            page.set_viewport_size({"width":390,"height":844})
            page.locator("[data-tab='overview']").click()
            self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"),390)
            if shots: page.screenshot(path=str(Path(shots)/"mobile.png"),full_page=True)
            self.assertEqual(errors,[])
            context.close()
            browser.close()
