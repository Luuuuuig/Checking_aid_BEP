"""Verify a made-up confirmation from upload through the runner to buyer review."""

import argparse
import io
import json
import os
import platform
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager, redirect_stdout
from decimal import Decimal
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

from playwright.sync_api import expect, sync_playwright

from aid import demo, runner
from aid.audit import AUDIT_FILE, sha256_file
from aid.pipeline import RESULT_FILE, CaseResult
from aid.readers.llm_client import RecordedClient
from aid.readers.stand_in import MadeUpDecider
from aid.settings import load_settings


CONFIRMATION = demo.MADEUP_OUT / "MU07_conf.pdf"
PO_NUMBER = "250107"
PRICES = (Decimal("12.50"), Decimal("14.00"))
LOCAL_HTTP = build_opener(ProxyHandler({}))


def reader_deps(settings, reader, copilot_settings):
    if reader == "recorded":
        client = RecordedClient(demo.RECORDED_DIR)
        return runner.build_deps(settings, {}).model_copy(update={
            "reader": runner.llm_reader(client), "decider": MadeUpDecider(),
        })

    settings = settings.model_copy(update={"reader": "llm", "test_mode": True})
    if reader == "copilot":
        account = load_settings(copilot_settings)
        settings = settings.model_copy(update={"ms_tenant_id": account.ms_tenant_id, "ms_client_id": account.ms_client_id})
        return runner.build_deps(settings, {})
    return runner.build_deps(settings, os.environ | {"AID_STAND_IN": reader})


@contextmanager
def review_page(settings_path):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    env = {key: value for key, value in os.environ.items() if not key.lower().endswith("_proxy")}
    for key in ("AID_STAND_IN", "ANTHROPIC_API_KEY", "AZURE_OPENAI_API_KEY", "ANTHROPIC_FOUNDRY_API_KEY"):
        env.pop(key, None)
    env.update(GRADIO_SERVER_PORT=str(port), GRADIO_NUM_PORTS="1")
    with (settings_path.parent / "review.log").open("w+", encoding="utf-8") as log:
        server = subprocess.Popen([sys.executable, "-u", "-B", "-m", "aid.review", "--settings", str(settings_path)],
                                  env=env, stdout=log, stderr=log)
        try:
            for _ in range(120):
                try:
                    with LOCAL_HTTP.open(f"{url}/config", timeout=1):
                        break
                except OSError:
                    if server.poll() is not None:
                        raise RuntimeError("The review page exited during startup")
                    time.sleep(0.5)
            else:
                raise TimeoutError("The review page did not start")
            yield url
        except Exception:
            log.seek(0)
            print(log.read()[-6000:])
            raise
        finally:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()


def check_result(deps, stop_file):
    assert runner.run_loop(deps, stop_file, max_passes=1) == 1, "Expected one runner pass"
    paths = list(deps.settings.cases_root.glob(f"*/steps/{RESULT_FILE}"))
    assert len(paths) == 1, f"Expected one finished case after upload, found {len(paths)}"
    path = paths[0]
    result = CaseResult.model_validate_json(path.read_text(encoding="utf-8"))
    assert result.case_id.startswith(f"{PO_NUMBER}_"), f"The upload opened case {result.case_id}"
    assert result.status == "review", f"Expected a price decision for the buyer, got {result.status}"
    assert result.version and result.version.version == 1, "Expected PO version 1"
    assert result.findings is not None, "The reader did not produce a comparison"
    assert not result.findings.uncompared, "The comparison left fields unchecked"
    assert len(result.findings.flags) == 1, "Expected exactly one difference"
    flag = result.findings.flags[0]
    assert (flag.field, flag.po_line_ids) == ("price", ["1"]), "Expected a price difference on line 1"
    assert flag.po_value and flag.doc_value, "Both prices must be present"
    actual_prices = Decimal(flag.po_value.value), Decimal(flag.doc_value.value)
    assert actual_prices == PRICES, f"Expected prices {PRICES}, found {actual_prices}"
    assert [item.finding_id for item in result.review_items] == [flag.flag_id], "Expected one point to decide"
    assert not result.write_entries and not result.messages, "The price difference should be left to the buyer"

    audit = json.loads((path.parents[1] / AUDIT_FILE).read_text(encoding="utf-8"))
    confirmation_hash = sha256_file(CONFIRMATION)
    assert any(entry["sha256"] == confirmation_hash for entry in audit["inputs"]), "Compared a different document"
    models = sorted({call["model"] for call in audit["calls"] if call["kind"] == "reader"})
    assert models, "Expected an AI reader call in the audit"
    print(f"{CONFIRMATION.name}: PO {PO_NUMBER} v1, one price difference ({PRICES[0]} vs {PRICES[1]} EUR), reader: {', '.join(models)}")


def check_upload(browser, url, deps, stop_file):
    page = browser.new_page(viewport={"width": 390, "height": 780})
    page.goto(url)
    page.get_by_role("tab", name="Bestanden", exact=True).click()
    choose = page.locator("#files-upload")
    submit = page.locator("#files-give")
    expect(submit).to_be_disabled()
    assert submit.bounding_box()["y"] >= choose.bounding_box()["y"] + choose.bounding_box()["height"], "Upload controls overlap"
    choose.locator("input[type=file]").set_input_files(CONFIRMATION)
    expect(submit).to_be_enabled()
    submit.click()
    expect(page.locator("#files-note")).to_contain_text("staat in de wachtrij")
    check_result(deps, stop_file)
    page.locator("#files-refresh-press button").click()
    expect(page.locator("#files-list")).to_contain_text(f"Zaak geopend voor inkooporder {PO_NUMBER}")
    page.close()


def open_case(page, url):
    page.goto(url)
    page.locator("#review-case-list label", has_text=PO_NUMBER).click()
    expect(page.locator("#review-case-title")).to_contain_text(PO_NUMBER)
    expect(page.locator(".decision-row")).to_have_count(1)
    expect(page.locator(".ia-point-head")).to_contain_text("Prijs, regel 1")
    expect(page.locator(".ia-point-value strong")).to_have_text([str(price).replace(".", ",") for price in PRICES])
    expect(page.locator("#review-documents .doc-view")).to_have_count(2)
    page.wait_for_function("""() => Array.from(document.querySelectorAll('#review-documents .doc-view'))
        .every(frame => frame.querySelector('.gallery-item img')?.naturalWidth > 0)""")


def open_during_startup(page, url):
    with LOCAL_HTTP.open(f"{url}/config", timeout=5) as response:
        dependencies = json.load(response)["dependencies"]
    opened = next(item["id"] for item in dependencies if item["api_name"] == "opened")
    followed = next(item["id"] for item in dependencies if item["trigger_after"] == opened)
    pending = []

    def delay_opened(route):
        if route.request.post_data_json["fn_index"] == opened:
            pending.append(route)
        else:
            route.continue_()

    def follows_case(response):
        request = response.request
        return request.method == "POST" and "/gradio_api/" in response.url and (
            request.post_data_json or {}
        ).get("fn_index") == followed

    page.route("**/gradio_api/queue/join**", delay_opened)
    open_case(page, url)
    assert len(pending) == 1, "Expected the initial case update to remain pending"
    first = page.locator("#review-case-list label", has_text=PO_NUMBER).locator("input")
    expect(first).to_be_checked()
    with page.expect_response(follows_case) as settled:
        pending[0].continue_()
    assert settled.value.json()["data"][0]["value"] == first.input_value(), "Late initial load cleared the selected case"
    print("The initial load kept the case selected while it was pending")


def check_desktop(browser, url):
    page = browser.new_page(viewport={"width": 1366, "height": 768})
    open_during_startup(page, url)
    expect(page.locator("#review-next-point")).to_be_hidden()  # the one open point is in view: the button would lead nowhere
    close = page.get_by_role("button", name="Zaak afsluiten", exact=True)
    for width, height in ((1366, 768), (1280, 720)):
        page.set_viewport_size({"width": width, "height": height})
        page.get_by_role("button", name="Toon op documenten voor punt 1").click()
        expect(page.locator(".ia-evidence-order .ia-active-mark")).to_be_in_viewport()
        expect(page.locator(".ia-evidence-supplier .ia-active-mark")).to_be_in_viewport()
        expect(close).to_be_in_viewport()
        assert page.evaluate("() => [document.documentElement.scrollWidth, document.documentElement.scrollHeight]") == [width, height]
        print(f"Correct review values, both highlights and close control visible at {width} x {height}")
    page.close()


def check_narrow(browser, url):
    page = browser.new_page(viewport={"width": 683, "height": 384})
    open_case(page, url)
    expect(page.locator("#review-next-point")).to_be_visible()  # the choice of the point lies under the foot of this low window
    evidence = page.get_by_role("button", name="Toon op documenten voor punt 1")
    evidence.evaluate("(el) => el.scrollIntoView({block: 'center', inline: 'nearest'})")
    evidence.click()
    expect(page.locator(".ia-evidence-order .ia-active-mark")).to_be_in_viewport()
    expect(page.locator("#review-return-point")).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator(".ia-point-head")).to_be_focused()
    print("Narrow evidence jump and keyboard return passed")
    evidence.click()
    page.locator("#review-next-point").press("Enter")
    expect(page.locator(".ia-point-head")).to_be_focused()
    print("The next open point is offered while it is out of view, and the keyboard goes to it")
    page.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", choices=("msedge", "chromium"), default="msedge")
    parser.add_argument("--browser-executable", type=Path, help="Use an installed Chromium-based browser at this path")
    parser.add_argument("--reader", choices=("recorded", "copilot", "azure_openai", "foundry", "anthropic"), default="recorded",
                        help="Replay the recorded fixture (default) or call a configured service on the made-up confirmation")
    parser.add_argument("--copilot-settings", type=Path, help="Read the tenant and client IDs for the existing Copilot sign-in")
    args = parser.parse_args()
    if (args.reader == "copilot") != (args.copilot_settings is not None):
        parser.error("Use --copilot-settings with --reader copilot")

    launch = {"channel": "msedge"} if args.browser == "msedge" else {}
    if args.browser_executable:
        launch = {"executable_path": args.browser_executable}
    with tempfile.TemporaryDirectory(prefix="buyer-verification-") as directory:
        work = Path(directory)
        with redirect_stdout(io.StringIO()):
            assert demo.main(["--out", directory, "--prepare-only"]) == 0, "Could not prepare the demo"
        settings_path = work / "settings.json"
        try:
            deps = reader_deps(load_settings(settings_path), args.reader, args.copilot_settings)
        except (OSError, ValueError) as error:
            parser.error(str(error))
        with review_page(settings_path) as url, sync_playwright() as playwright:
            expect.set_options(timeout=30000)
            browser = playwright.chromium.launch(**launch)
            print(f"{platform.system()} browser {browser.version}, reader mode: {args.reader}")
            check_upload(browser, url, deps, work / runner.STOP_FILE)
            check_desktop(browser, url)
            check_narrow(browser, url)
            browser.close()


if __name__ == "__main__":
    main()
