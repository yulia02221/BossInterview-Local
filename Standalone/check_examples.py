"""Exercise the public evaluation files with the packaged Windows app and a fresh profile."""
from pathlib import Path
import sys
import tempfile
from playwright.sync_api import sync_playwright, expect
import check

examples = Path(__file__).resolve().parents[1] / "examples"
if len(sys.argv) > 1:
    check.root = Path(sys.argv[1]).resolve()
sys.argv.append("--exe")
with tempfile.TemporaryDirectory(dir=check.art, ignore_cleanup_errors=True) as tmp, sync_playwright() as p:
    check.profile = Path(tmp)
    browser = p.chromium.launch(channel="chrome", headless=True)
    try:
        with check.backend() as url:
            host = url.split("/open/")[0]
            page = browser.new_page(viewport={"width": 1510, "height": 920})
            page.set_default_timeout(12000)
            def capture(name):
                page.wait_for_timeout(900)
                page.screenshot(path=check.art / (name + ".png"))

            page.goto(url)
            page.get_by_title("AI 接口", exact=True).wait_for()
            capture("assistant")
            page.get_by_title("AI 接口", exact=True).click()
            expect(page.locator("#save")).to_be_enabled()
            capture("model")
            page.locator(".desk-close").click()

            page.goto(host + "/config?tab=ai")
            page.get_by_role("button", name="简历管理", exact=True).first.click()
            page.locator("#cvfile").set_input_files(examples / "resume.md")
            page.locator("#upload").click()
            expect(page.locator(".desk-feedback")).to_contain_text("已保存")
            page.locator(".desk-close").click()
            page.goto(host + "/jobs")
            for added, skipped in [(3, 0), (0, 3)]:
                page.get_by_role("button", name="导入岗位", exact=True).first.click()
                page.locator("#file").set_input_files(examples / "jobs.csv")
                expect(page.locator(".desk-feedback")).to_contain_text(
                    f"新增 {added} 个岗位，跳过重复 {skipped} 个")
                if added:
                    page.wait_for_url("**/jobs?imported=*")
                else:
                    page.locator(".desk-close").click()
            expect(page.get_by_text("纸舟校园（虚构）", exact=True).first).to_be_visible()
            capture("jobs")
            page.get_by_text("纸舟校园（虚构）", exact=True).first.click()
            page.get_by_role("button", name="定制简历", exact=True).first.click()
            expect(page.locator("#keep")).to_be_enabled()
            draft = "# 林一禾 · 交互设计师\n\n## 校园自习室预约改版\n\n- 访谈 12 名同学，梳理座位释放和取消流程。\n- 用 Figma 将预约流程从 5 步简化到 3 步。\n- 在 8 人校内测试中，独立完成预约的人数从 5 人增至 7 人。"
            page.locator("#draft").fill(draft)
            page.locator("#keep").click()
            expect(page.locator(".desk-feedback")).to_contain_text("已保存草稿")
            capture("draft")
            for ext in ["md", "pdf"]:
                with page.expect_download() as info:
                    page.locator("#" + ext).click()
                contents = info.value.path().read_bytes()
                if ext == "md":
                    assert contents.decode("utf-8-sig").splitlines() == draft.splitlines()
                else:
                    assert contents.startswith(b"%PDF")
        with check.backend() as url:
            page.goto(url)
            rows = page.request.get(url.split("/open/")[0] + "/api/local/export").json()
            assert len(rows) == 3 and all(not row.get("url") for row in rows)
        print("PASS resume, three jobs, duplicate detection, manual draft, MD/PDF, restart")
    finally:
        browser.close()
