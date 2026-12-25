"""Tests of the setting review_shortcuts (point 10 of the facts round): off by default and left out of a dump; the row above two or more open
points, the digits on the buttons and the keys, and the next case opened by itself after a close that went well, with one line above it."""
from datetime import timedelta

import gradio

from aid.review import look
from aid.review.app import decide
from aid.review.i18n import STRINGS
from aid.settings import Settings
from aid.tests.conftest import SETTINGS, deps
from aid.tests.css_rules import rule
from aid.tests.test_review import NOW, build_app, handler_of, run, shown_state

ON = SETTINGS.model_copy(update={"review_shortcuts": True})


def rendered(page, state, language="nl"):
    """What the points render: the children of the render container, rows and blocks, once the page has rendered the case."""
    from gradio.context import LocalContext
    [renderable] = page.default_config.renderables
    token = LocalContext.blocks_config.set(page.default_config)
    try:
        renderable.apply(state, language)
    finally:
        LocalContext.blocks_config.reset(token)
    return page.default_config.blocks[renderable.container_id].children


def classes(children):
    return [" ".join(getattr(child, "elem_classes", None) or []) for child in children]


def test_the_setting_is_off_by_default_and_left_out_of_a_dump():
    assert Settings.model_fields["review_shortcuts"].default is False
    assert "review_shortcuts" not in SETTINGS.model_dump(mode="json")
    assert ON.model_dump(mode="json")["review_shortcuts"] is True


def test_off_there_is_no_row_and_no_marker(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU06", "250106")
    page = build_app(d)
    kids = rendered(page, shown_state(page, c))
    assert not any("decision-bulk" in names or "decision-above" in names or "ia-shortcuts-mark" in names for names in classes(kids))


def test_on_a_row_gives_every_open_point_one_choice(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out, settings=ON)
    c, _ = run(d, madeup_out, "MU06", "250106")                  # three total-only points: Overnemen would write nothing
    page = build_app(d)
    state = shown_state(page, c)
    assert state["shortcuts"] is True
    kids = rendered(page, state)
    [row] = [kid for kid in kids if "decision-bulk" in (getattr(kid, "elem_classes", None) or [])]
    buttons = [kid for kid in row.children if isinstance(kid, gradio.Button)]
    assert [b.value for b in buttons] == ["Houden", "Vragen", "Onopgelost"]
    assert [kid.value for kid in row.children if isinstance(kid, gradio.Markdown)] == ["Alle 3:"]
    [press] = [f for f in page.default_config.fns.values() if f.targets == [(buttons[0]._id, "click")]]
    bulk = [f for f in page.default_config.fns.values() if getattr(f.fn, "__name__", "") == "bulk_saved"]
    keep = next(f for f in bulk if f.targets == [(buttons[0]._id, "click")])
    after = keep.fn("nl", state)[0]
    assert {i: r["decision"] for i, r in after["decisions"].items()} == {"RI1": "keep", "RI2": "keep", "RI3": "keep"}
    assert [json_line for json_line in (c.root / "decisions.jsonl").read_text(encoding="utf-8").splitlines()].__len__() == 3


def test_after_a_press_for_all_the_points_the_foot_says_what_the_close_does(tmp_path, madeup_out):
    """The press draws itself anew, so nothing can follow it: the foot, which counted the choices of before it, is read again once the page
    keeps the new choices (state.change)."""
    d = deps(tmp_path, madeup_out, settings=ON)
    c, _ = run(d, madeup_out, "MU06", "250106")
    page = build_app(d)
    state = shown_state(page, c)
    [row] = [kid for kid in rendered(page, state) if "decision-bulk" in (getattr(kid, "elem_classes", None) or [])]
    [asks] = [kid for kid in row.children if isinstance(kid, gradio.Button) and kid.value == "Vragen"]
    [press] = [f for f in page.default_config.fns.values() if f.targets == [(asks._id, "click")]]
    after = press.fn("nl", state)[0]
    [kept] = [block for block in page.default_config.renderables[0].inputs if isinstance(block, gradio.State)]
    told = next(f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "closing_told")
    follows = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "closing_told" and f.targets == [(kept._id, "change")]]
    assert len(follows) == 1 and follows[0].outputs == told.outputs and follows[0].inputs == told.inputs
    assert "Bij afsluiten: 3 punten blijven open." in told.fn(c.case_id, after)       # this page has no mailbox that asks


def test_overnemen_is_in_the_row_only_when_each_point_writes(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out, settings=ON)
    c, _ = run(d, madeup_out, "MU06", "250106")
    page = build_app(d)
    state = shown_state(page, c)
    state["writes"] = ["RI1", "RI2", "RI3"]
    [row] = [kid for kid in rendered(page, state) if "decision-bulk" in (getattr(kid, "elem_classes", None) or [])]
    assert [b.value for b in row.children if isinstance(b, gradio.Button)] == ["Overnemen", "Houden", "Vragen", "Onopgelost"]


def test_a_single_open_point_has_no_row(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out, settings=ON)
    c, _ = run(d, madeup_out, "MU07", "250107")
    page = build_app(d)
    kids = rendered(page, shown_state(page, c))
    assert not any("decision-bulk" in names for names in classes(kids))
    assert any("ia-shortcuts-mark" in names for names in classes(kids))              # the marker of the keys is there, and takes no room
    assert "#review-panel .block.ia-shortcuts-mark { display: none; }" in look.PAGE_CSS


def test_a_fold_of_the_panel_that_a_press_opens_comes_into_view():
    """The message that goes out stands under the last point: opened there, its text would lie below the button "Zaak afsluiten"."""
    js = look.PAGE_JS
    at = js.index("event.target.closest('#review-panel summary')")
    assert "if (fold.open) fold.scrollIntoView({ block: 'nearest' });" in js[at:at + 400]


def test_the_keys_and_the_digits_are_in_the_page_script():
    js = look.PAGE_JS
    assert "ia-shortcuts-on" in js and "{ '1': 'confirm', '2': 'keep', '3': 'ask', '4': 'unresolved' }" in js and "label.dataset.key" in js
    assert "label[data-key]::after" in look.PAGE_CSS or "label[data-key]::after" in look.REVIEW_CSS


def test_after_a_close_that_went_well_the_next_case_opens_with_a_line(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out, settings=ON)
    first, _ = run(d, madeup_out, "MU07", "250107")
    second, _ = run(d, madeup_out, "MU15", "250115", now=NOW + timedelta(minutes=1))
    page = build_app(d)
    decide(first, "RI1", "keep")
    close = handler_of(page, "close").fn
    text, update = close(first.case_id, "nl")
    assert update.get("value") is None
    shown = handler_of(page, "after_shown").fn(None)                  # the list going to none: the browser fires this first
    assert shown["visible"] is False
    opened = handler_of(page, "auto_opened").fn("nl")
    assert opened["value"] == second.case_id
    line = handler_of(page, "after_shown").fn(second.case_id)
    assert line["visible"] is True and "Zojuist afgesloten: 250107." in line["value"] and "case-after tone-done" in line["value"]
    assert rule(look.PAGE_CSS, "#review-panel #review-after .case-after *")["color"] == "inherit"       # not the ink of the library: its link looks like a link
    assert handler_of(page, "after_shown").fn(second.case_id) == {"__type__": "update"}    # the same choice told again: it stays
    assert handler_of(page, "after_shown").fn(first.case_id)["visible"] is False            # said once: gone with the next
    assert handler_of(page, "after_shown").fn(second.case_id)["visible"] is False


def test_the_line_over_the_next_case_says_what_the_close_did_and_leads_to_exact(tmp_path, madeup_out):
    """Design section 21.2: the case that opened by itself hid what the close did. The line above it says it as the panel does when no other
    case opens (case_view.did_of), in both languages, with the way to the order on "In Exact invoeren"."""
    d = deps(tmp_path, madeup_out, settings=ON)
    first, _ = run(d, madeup_out, "MU07", "250107")
    second, _ = run(d, madeup_out, "MU15", "250115", now=NOW + timedelta(minutes=1))
    page = build_app(d)
    decide(first, "RI1", "confirm")
    handler_of(page, "close").fn(first.case_id, "nl")
    assert handler_of(page, "auto_opened").fn("nl")["value"] == second.case_id
    line = handler_of(page, "after_shown").fn(second.case_id)["value"]
    assert "In Exact nog: 1 wijziging" in line and "Still in Exact: 1 change" in line
    assert '<a class="ia-go" href="?tab=invoeren&amp;order=250107">' in line and "ia-both" in line


def test_what_was_closed_is_said_in_the_window_that_closed_it(tmp_path, madeup_out, monkeypatch):
    """Two windows of one page, or two people: the line stood in the window that chose a case first, and the one that closed said nothing."""
    from aid.review import seen
    d = deps(tmp_path, madeup_out, settings=ON)
    first, _ = run(d, madeup_out, "MU07", "250107")
    second, _ = run(d, madeup_out, "MU15", "250115", now=NOW + timedelta(minutes=1))
    page, windows, now = build_app(d), {"a": {}, "b": {}}, ["a"]
    monkeypatch.setattr(seen.Windows, "here", lambda self: windows[now[0]])
    decide(first, "RI1", "keep")
    handler_of(page, "close").fn(first.case_id, "nl")
    now[0] = "b"
    assert handler_of(page, "auto_opened").fn("nl") == {"__type__": "update"}
    assert handler_of(page, "after_shown").fn(second.case_id)["visible"] is False
    now[0] = "a"
    assert handler_of(page, "auto_opened").fn("nl")["value"] == second.case_id
    assert "Zojuist afgesloten: 250107." in handler_of(page, "after_shown").fn(second.case_id)["value"]


def test_a_case_chosen_before_anything_was_closed_has_no_line_and_no_error(tmp_path, madeup_out):
    """The line over the case is asked for at every choice of "Zaak", also on a page where nothing was closed yet, with the setting off
    as with it on: it is then not shown, and the press does not fail."""
    d = deps(tmp_path, madeup_out)
    first, _ = run(d, madeup_out, "MU07", "250107")
    page = build_app(d)
    assert handler_of(page, "after_shown").fn(first.case_id)["visible"] is False


def test_with_the_setting_off_nothing_opens_by_itself(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out)
    first, _ = run(d, madeup_out, "MU07", "250107")
    run(d, madeup_out, "MU15", "250115", now=NOW + timedelta(minutes=1))
    page = build_app(d)
    decide(first, "RI1", "keep")
    handler_of(page, "close").fn(first.case_id, "nl")
    assert handler_of(page, "auto_opened").fn("nl") == {"__type__": "update"}
    assert handler_of(page, "after_shown").fn(None)["visible"] is False


def test_the_keys_still_work_on_a_point_without_overnemen_and_go_on_to_the_next(tmp_path):
    """The handler of the keys of the page script, run in a browser on two rows: a point of a line that could not be paired has no
    Overnemen, so the key 1 does nothing there, the keys 2, 3 and 4 choose on it, and once it is decided the keys go on to the next point."""
    import json
    import shutil
    import subprocess
    if shutil.which("node") is None or not __import__("os").path.isdir("/opt/node-tools/node_modules/playwright"):
        import pytest
        pytest.skip("no browser tooling here")
    js = look.PAGE_JS
    start = js.index("document.addEventListener('keydown', (event) => {\n    if (!document.getElementById('ia-shortcuts-on')")
    block = js[start:js.index("}, true);", start) + len("}, true);")]
    row = lambda values: '<div class="decision-row"><div class="wrap">' + "".join(
        f'<label><input type="radio" name="r{{n}}" value="{v}"><span>{v}</span></label>' for v in values) + "</div></div>"
    html = ('<div id="review-panel"><span id="ia-shortcuts-on"></span>' + row(["keep", "ask", "unresolved"]).replace("{n}", "1")
            + row(["confirm", "keep", "ask", "unresolved"]).replace("{n}", "2") + "</div>")
    script = tmp_path / "keys.js"
    script.write_text("""const { chromium } = require('/opt/node-tools/node_modules/playwright');
(async () => {
  const browser = await chromium.launch(); const page = await browser.newPage();
  await page.setContent(%s); await page.evaluate(%s);
  const seen = [];
  for (const key of ['1', '2', '1', '4']) {
    await page.keyboard.press(key);
    seen.push(await page.evaluate(() => Array.from(document.querySelectorAll('.decision-row')).map((r) => { const c = r.querySelector('input:checked'); return c ? c.value : ''; })));
  }
  console.log(JSON.stringify(seen)); await browser.close();
})();
""" % (json.dumps(html), json.dumps(block)), encoding="utf-8")
    done = subprocess.run(["node", str(script)], capture_output=True, text=True, timeout=90)
    assert json.loads(done.stdout.strip().splitlines()[-1]) == [["", ""], ["keep", ""], ["keep", "confirm"], ["keep", "confirm"]], done.stderr


def seen_in_browser(tmp_path, html: str, block: str, steps: str) -> str:
    """Run a block of the page script in a browser on the made rows, then the steps, and give what they print."""
    import json
    import os
    import shutil
    import subprocess

    import pytest
    if shutil.which("node") is None or not os.path.isdir("/opt/node-tools/node_modules/playwright"):
        pytest.skip("no browser tooling here")
    script = tmp_path / "keys.js"
    script.write_text("""const { chromium } = require('/opt/node-tools/node_modules/playwright');
(async () => {
  const browser = await chromium.launch(); const page = await browser.newPage();
  await page.setContent(%s); await page.evaluate(%s);
  const chosen = () => page.evaluate(() => Array.from(document.querySelectorAll('.decision-row')).map((r) => { const c = r.querySelector('input:checked'); return c ? c.value : ''; }));
  %s
  await browser.close();
})();
""" % (json.dumps(html), json.dumps(block), steps), encoding="utf-8")
    done = subprocess.run(["node", str(script)], capture_output=True, text=True, timeout=90)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip().splitlines()[-1]


def keys_seen(tmp_path, html: str, steps: str) -> str:
    """seen_in_browser with the handler of the keys of the page script."""
    js = look.PAGE_JS
    start = js.index("document.addEventListener('keydown', (event) => {\n    if (!document.getElementById('ia-shortcuts-on')")
    block = js[start:js.index("}, true);", start) + len("}, true);")]
    return seen_in_browser(tmp_path, html, block, steps)


def rows_html(count: int, hidden: bool = False) -> str:
    row = "".join('<div class="decision-row"><div class="wrap">' + "".join(
        f'<label><input type="radio" name="r{n}" value="{v}"><span>{v}</span></label>' for v in ("confirm", "keep", "ask", "unresolved"))
        + "</div></div>" for n in range(count))
    return f'<div id="review-panel" style="{"display:none" if hidden else ""}"><span id="ia-shortcuts-on"></span>{row}</div>'


def test_a_key_held_down_decides_one_point(tmp_path):
    steps = """await page.keyboard.down('2'); for (let i = 0; i < 3; i++) await page.keyboard.down('2'); await page.keyboard.up('2');
  console.log(JSON.stringify(await chosen()));"""
    assert keys_seen(tmp_path, rows_html(3), steps) == '["keep","",""]'


def test_the_keys_do_nothing_while_another_tab_is_shown(tmp_path):
    steps = "await page.keyboard.press('2'); console.log(JSON.stringify(await chosen()));"
    assert keys_seen(tmp_path, rows_html(2, hidden=True), steps) == '["",""]'


def test_the_row_above_is_one_line_of_words():
    """At 1366 px the row was a heading over three full buttons. It is one line: its words, and each choice as a press in the line."""
    button = rule(look.PAGE_CSS, "#review-panel .decision-bulk button")
    assert (button["flex"], button["min-width"], button["min-height"]) == ("0 0 auto", "0", "24px")
    assert (button["background"], button["border"], button["color"]) == ("none", "0", "var(--ia-ring)")
    title = rule(look.PAGE_CSS, "#review-panel .decision-bulk .decision-bulk-title p")
    assert (title["margin"], title["font-size"], title["line-height"]) == ("0", "13px", "24px")
    # on half a screen the panel has 299 px: "Alle 3:" (38 px), the four words (240 px) and four gaps fit in it, with a point between two words
    half, row = "(min-width: 860px) and (max-width: 1099.98px)", "#review-panel#review-panel .decision-bulk"
    assert rule(look.PAGE_CSS, row, half)["gap"] == "0 5px" and 38 + 240 + 4 * 5 <= 299
    assert rule(look.PAGE_CSS, f"{row} button:not(:last-child)::after", half)["right"] == "-5px"


def test_a_close_that_leaves_a_point_open_and_one_that_empties_the_list_say_no_line(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out, settings=ON)
    c, _ = run(d, madeup_out, "MU07", "250107")
    page = build_app(d)
    handler_of(page, "close").fn(c.case_id, "nl")                       # nothing decided: the case stays
    assert handler_of(page, "after_shown").fn(c.case_id)["visible"] is False
    assert handler_of(page, "auto_opened").fn("nl") == {"__type__": "update"}
    decide(c, "RI1", "keep")
    handler_of(page, "close").fn(c.case_id, "nl")                       # the last case of the list
    assert handler_of(page, "after_shown").fn(None)["visible"] is False
    assert handler_of(page, "auto_opened").fn("nl") == {"__type__": "update"}
    assert handler_of(page, "after_shown").fn(None)["visible"] is False


def test_a_document_to_look_at_yourself_is_not_called_a_case(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out, settings=ON)
    c, _ = run(d, madeup_out, "MU07", "250107")
    page = build_app(d)
    decide(c, "RI1", "keep")
    handler_of(page, "close").fn(c.case_id, "nl")
    handler_of(page, "after_shown").fn(None)
    line = handler_of(page, "after_shown").fn("item-0123456789ab")
    assert "Zojuist afgesloten: 250107." in line["value"] and "zaak" not in line["value"]
    assert handler_of(page, "after_shown").fn("item-0123456789ab") == {"__type__": "update"}     # said twice by the browser: it stays
    assert handler_of(page, "after_shown").fn(c.case_id)["visible"] is False


def press_of(page, state, label):
    [row] = [kid for kid in rendered(page, state) if "decision-bulk" in (getattr(kid, "elem_classes", None) or [])]
    [button] = [b for b in row.children if isinstance(b, gradio.Button) and b.value == label]
    return next(f.fn for f in page.default_config.fns.values() if f.targets == [(button._id, "click")])


def test_vragen_in_the_row_leaves_a_point_that_offers_none_alone_and_says_which(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out, settings=ON)
    c, _ = run(d, madeup_out, "MU06", "250106")
    page = build_app(d)
    state = shown_state(page, c)
    state["askable"] = frozenset({"RI1", "RI3"})
    after = press_of(page, state, "Vragen")("nl", state)[0]
    assert {i: r["decision"] for i, r in after["decisions"].items()} == {"RI1": "ask", "RI3": "ask"}
    notes = [k.value for k in rendered(page, after) if "decision-bulk-note" in (getattr(k, "elem_classes", None) or [])]
    assert notes == ["Niet gevraagd bij punt 2: daar is geen vraag aan de leverancier te stellen."]


def test_vragen_in_the_row_on_a_try_out_says_that_nothing_is_sent(tmp_path, madeup_out, monkeypatch):
    from aid.review import app
    from aid.review import page as pages
    d = deps(tmp_path, madeup_out, settings=ON)
    c, _ = run(d, madeup_out, "MU06", "250106")
    for module in (app, pages):
        monkeypatch.setattr(module, "tryout_case", lambda case: True)
    page = build_app(d)
    state = shown_state(page, c)
    after = press_of(page, state, "Vragen")("nl", state)[0]
    assert after["decisions"] == {}
    notes = [k.value for k in rendered(page, after) if "decision-bulk-note" in (getattr(k, "elem_classes", None) or [])]
    assert notes == ["Niet gevraagd bij punten 1, 2 en 3: van een try-out document verstuurt de assistent niets."]


def test_a_press_in_the_row_answers_with_the_banner_and_the_line_of_what_is_left(tmp_path, madeup_out):
    """The row is drawn anew by its own press, so what follows the choices is in its answer and not in a listener bound in the drawing."""
    d = deps(tmp_path, madeup_out, settings=ON)
    c, _ = run(d, madeup_out, "MU06", "250106")
    page = build_app(d)
    state = shown_state(page, c)
    press = press_of(page, state, "Houden")
    [bound] = [f for f in page.default_config.fns.values() if f.fn is press]
    assert len(bound.outputs) == 3
    answer = press("nl", state)
    assert len(answer) == 3 and answer[1] and answer[2]["visible"] is False


def test_the_line_of_an_earlier_close_goes_when_the_close_button_is_pressed(tmp_path, madeup_out):
    """A close that leaves a point open changes no choice, so nothing else would take the line away."""
    d = deps(tmp_path, madeup_out, settings=ON)
    run(d, madeup_out, "MU07", "250107")
    page = build_app(d)
    [button] = [b for b in page.default_config.blocks.values() if isinstance(b, gradio.Button) and b.value == STRINGS["nl"]["close"]]
    [after] = [b for b in page.default_config.blocks.values() if getattr(b, "elem_id", None) == "review-after"]
    cleared = [f.fn() for f in page.default_config.fns.values()
               if f.targets == [(button._id, "click")] and f.outputs == [after]]
    assert [update["visible"] for update in cleared] == [False]


def test_the_row_offers_no_vragen_when_no_open_point_does(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out, settings=ON)
    c, _ = run(d, madeup_out, "MU06", "250106")
    page = build_app(d)
    state = shown_state(page, c)
    state["askable"] = frozenset()
    [row] = [kid for kid in rendered(page, state) if "decision-bulk" in (getattr(kid, "elem_classes", None) or [])]
    assert [b.value for b in row.children if isinstance(b, gradio.Button)] == ["Houden", "Onopgelost"]


def test_the_row_above_counts_the_points_without_a_choice(tmp_path):
    """A single choice does not draw the row again, so the page script keeps its number, and takes the row away below two. The mark that
    takes it away stands on the panel and not on the row: the page library uses the element of the row again for a point of the next
    case, and a style on it hid that point (every point decided one by one, then a case with one point: an empty panel)."""
    import json
    start = look.PAGE_JS.index("    const above = document.querySelector('#review-panel .decision-bulk');")
    block = "window.count = () => {\n" + look.PAGE_JS[start:look.PAGE_JS.index("    // each document frame names its pages", start)] + "};"
    title = '<div class="decision-bulk"><div class="decision-bulk-title"><p>Alle 3 open punten:</p></div></div>'
    html = rows_html(3).replace('<span id="ia-shortcuts-on"></span>', title)
    steps = """const seen = [];
  for (const name of ['r0', 'r1']) { await page.locator('input[name=' + name + '][value=keep]').check(); await page.evaluate(() => window.count());
    seen.push(await page.evaluate(() => { const row = document.querySelector('.decision-bulk');
      return [document.querySelector('p').textContent, getComputedStyle(row).display === 'none', row.getAttribute('style')]; })); }
  await page.evaluate(() => { const row = document.querySelector('.decision-bulk'); row.className = 'decision-row'; });     // the next case
  seen.push(await page.evaluate(() => getComputedStyle(document.querySelector('.decision-row')).display === 'none'));
  await page.evaluate(() => window.count());
  seen.push(await page.evaluate(() => document.querySelector('#review-panel').dataset.bulk || ''));
  console.log(JSON.stringify(seen));"""
    rule = "#review-panel[data-bulk='off'] .decision-bulk { display: none; }"
    assert rule in look.PAGE_CSS
    assert json.loads(seen_in_browser(tmp_path, f"<style>{rule}</style>{html}", block, steps)) == [
        ["Alle 2 open punten:", False, None], ["Alle 2 open punten:", True, None], False, ""]


def test_the_digits_stand_on_the_first_open_point_only():
    """The digits 1 to 4 choose on the first point without a choice, so they stand on the choices of that point and of no other."""
    [marks] = [line for line in look.PAGE_CSS.splitlines() if "attr(data-key)" in line]
    undecided = ".decision-row:not(:has(.wrap > label > input:checked))"
    assert f"#review-panel {undecided}:not({undecided} ~ .decision-row) .wrap > label[data-key]::after" in marks


def test_a_case_the_buyer_left_open_does_not_open_by_itself_again(tmp_path, madeup_out):
    """A case of which every point is decided and one was left unresolved was looked at: after another close the next one opens, never this
    one, and when only such a case waits the page opens none; the button for the oldest case still does."""
    d = deps(tmp_path, madeup_out, settings=ON)
    left, _ = run(d, madeup_out, "MU07", "250107")
    first, one_result = run(d, madeup_out, "MU15", "250115", now=NOW + timedelta(minutes=1))
    second, two_result = run(d, madeup_out, "MU10", "250110", now=NOW + timedelta(minutes=2))
    page = build_app(d)
    decide(left, "RI1", "unresolved")
    for one, result, after in ((first, one_result, second.case_id), (second, two_result, None)):
        for item in result.review_items:
            decide(one, item.item_id, "keep")
        assert handler_of(page, "close").fn(one.case_id, "nl")[1].get("value") is None
        assert handler_of(page, "auto_opened").fn("nl").get("value") == after
        handler_of(page, "after_shown").fn(after)
    assert handler_of(page, "oldest_opened").fn("nl")["value"] == left.case_id


def test_a_case_with_a_point_still_to_decide_opens_by_itself(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out, settings=ON)
    started, result = run(d, madeup_out, "MU12", "250112")
    first, _ = run(d, madeup_out, "MU07", "250107", now=NOW + timedelta(minutes=1))
    page = build_app(d)
    assert len(result.review_items) > 1
    decide(started, result.review_items[0].item_id, "unresolved")
    decide(first, "RI1", "keep")
    handler_of(page, "close").fn(first.case_id, "nl")
    assert handler_of(page, "auto_opened").fn("nl")["value"] == started.case_id


def test_a_line_over_the_points_keeps_its_height_on_a_case_with_many_points():
    """The panel scrolls inside itself, so a block over the points shrank to a strip of half a line once the points filled the panel:
    "Zojuist afgesloten: inkooporder ..." could not be read."""
    assert rule(look.PAGE_CSS, "#review-case > .block.notice")["flex"] == rule(look.PAGE_CSS, "#review-panel #review-after")["flex"] == "none"
