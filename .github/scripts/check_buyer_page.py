import json
import os
import platform
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright


URL = "http://127.0.0.1:7981"


def open_case(page):
    page.goto(URL)
    page.locator("#review-case-list label", has_text="250107").click()
    expect(page.locator("#review-case-title")).to_contain_text("250107")
    expect(page.locator(".decision-row")).to_have_count(1)
    expect(page.locator("#review-next-point")).to_be_visible()
    expect(page.locator("#review-documents .doc-view")).to_have_count(2)
    page.wait_for_function("""() => Array.from(document.querySelectorAll('#review-documents .doc-view'))
        .every(frame => frame.querySelector('.gallery-item img')?.naturalWidth > 0)""")


def check_late_startup(browser):
    with urlopen(f"{URL}/config", timeout=5) as response:
        dependencies = json.load(response)["dependencies"]
    opened = next(item["id"] for item in dependencies if item["api_name"] == "opened")
    followed = next(item["id"] for item in dependencies if item["trigger_after"] == opened)
    pending = []

    def delay_opened(route):
        if route.request.post_data_json["fn_index"] == opened:
            pending.append(route)
        else:
            route.continue_()

    page = browser.new_page(viewport={"width": 1366, "height": 768})
    page.route("**/gradio_api/queue/join**", delay_opened)
    open_case(page)
    assert len(pending) == 1, "Expected the initial case update to remain pending"
    first = page.locator("#review-case-list label", has_text="250107").locator("input")
    expect(first).to_be_checked()

    def follows_case(response):
        request = response.request
        return request.method == "POST" and "/gradio_api/" in response.url and (
            request.post_data_json or {}
        ).get("fn_index") == followed

    with page.expect_response(follows_case) as settled:
        pending[0].continue_()
    selected = settled.value.json()["data"][0]["value"]
    assert selected == first.input_value(), "Late initial load cleared the selected case"
    page.get_by_role("button", name="Toon op documenten voor punt 1").click()
    expect(page.locator(".ia-evidence-order .ia-active-mark")).to_be_in_viewport()
    expect(page.locator(".ia-evidence-supplier .ia-active-mark")).to_be_in_viewport()
    print("The initial load kept the case selected while it was pending")
    page.close()


def check_desktop(browser):
    page = browser.new_page(viewport={"width": 1366, "height": 768})
    open_case(page)
    close = page.get_by_role("button", name="Zaak afsluiten", exact=True)
    for width, height in ((1366, 768), (1280, 720)):
        page.set_viewport_size({"width": width, "height": height})
        page.locator(".ia-show-evidence").click()
        expect(page.locator(".ia-evidence-order .ia-active-mark")).to_be_in_viewport()
        expect(page.locator(".ia-evidence-supplier .ia-active-mark")).to_be_in_viewport()
        expect(close).to_be_in_viewport()
        assert page.evaluate("() => [document.documentElement.scrollWidth, document.documentElement.scrollHeight]") == [width, height]
        print(f"Evidence and close control visible at {width} x {height}")

    page.locator("#review-next-point").press("Enter")
    expect(page.locator(".ia-point-head")).to_be_focused()
    page.close()


def check_narrow(browser):
    page = browser.new_page(viewport={"width": 683, "height": 384})
    open_case(page)
    evidence = page.locator(".ia-show-evidence")
    evidence.evaluate("(el) => el.scrollIntoView({block: 'center', inline: 'nearest'})")
    expect(evidence).to_be_in_viewport()
    evidence.click()
    expect(page.locator(".ia-evidence-order .ia-active-mark")).to_be_in_viewport()
    expect(page.locator("#review-return-point")).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator(".ia-point-head")).to_be_focused()

    page.set_viewport_size({"width": 390, "height": 780})
    page.get_by_role("tab", name="Bestanden", exact=True).click()
    choose = page.locator("#files-upload")
    submit = page.locator("#files-give")
    expect(submit).to_be_disabled()
    assert submit.bounding_box()["y"] >= choose.bounding_box()["y"] + choose.bounding_box()["height"]
    choose.locator("input[type=file]").set_input_files("aid/madeup/out/MU07_conf.pdf")
    expect(submit).to_be_enabled()
    submit.click()
    expect(page.locator("#files-note")).to_contain_text("staat in de wachtrij")
    print("Narrow evidence jump, keyboard return and file upload passed")
    page.close()


def main():
    env = {key: value for key, value in os.environ.items() if not key.lower().endswith("_proxy")}
    env.update(GRADIO_SERVER_PORT="7981", GRADIO_ANALYTICS_ENABLED="False")
    with tempfile.TemporaryDirectory(prefix="buyer-edge-") as work:
        demo = Path(work) / "demo"
        subprocess.run([sys.executable, "-B", "-m", "aid.demo", "--out", str(demo), "--demonstration"],
                       env=env, check=True, stdout=subprocess.DEVNULL)
        with (Path(work) / "server.log").open("w+", encoding="utf-8") as log:
            server = subprocess.Popen([sys.executable, "-u", "-B", "-m", "aid.review",
                                       "--settings", str(demo / "settings.json")], env=env, stdout=log, stderr=log)
            try:
                for _ in range(120):
                    try:
                        with urlopen(URL, timeout=1):
                            break
                    except OSError:
                        if server.poll() is not None:
                            raise
                        time.sleep(0.5)
                else:
                    raise TimeoutError("The demo did not start")
                with sync_playwright() as playwright:
                    expect.set_options(timeout=30000)
                    local_chromium = os.environ.get("AID_QA_CHROMIUM")
                    options = {"executable_path": local_chromium} if local_chromium else {"channel": "msedge"}
                    browser = playwright.chromium.launch(**options)
                    print(f"{platform.system()} browser version {browser.version}")
                    check_late_startup(browser)
                    check_desktop(browser)
                    check_narrow(browser)
                    browser.close()
            except Exception:
                log.seek(0)
                print(log.read()[-6000:])
                raise
            finally:
                server.terminate()
                server.wait(timeout=15)


if __name__ == "__main__":
    main()
