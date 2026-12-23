"""Tests of the section "Extra functies" on the settings tab (aid/review/extras_section.py, aid/review/page.py), in the manner of
test_template_first.py and test_settings_tab.py: the section stands after "Koppeling met Exact", every tick saves at once and writes its
own key alone, a tick whose need is missing is refused with the reason, and everything but the reading of scans is off by default."""
import json


from aid.review import extras
from aid.review.i18n import STRINGS
from aid.review.page import import_gradio
from aid.settings import load_settings
from aid.tests.test_settings_tab import section, tab

NINE = ("scan_reading", "pack_size_conversion", "combined_lines", "proven_by_amounts", "follow_up_messages", "templates_after_service_failure",
        "reread_missing_lines", "body_as_confirmation", "stuck_files_to_review")


def saver(page, setting: str):
    """The handler that saves the row of the setting: the function whose first input is the control of that row."""
    found = [f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "").startswith("extra_") and f.inputs and
             getattr(f.inputs[0], "elem_id", None) == f"extra-{setting}"]
    assert len(found) == 1, setting
    return found[0]


def named(page, name: str):
    return next(f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == name)


def inside(block) -> list:
    return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]


def test_the_section_stands_after_the_connection_with_exact_and_holds_a_row_for_each_setting_that_exists(tmp_path, madeup_out):
    gr = import_gradio()
    path, page, _ = tab(tmp_path, madeup_out)
    [sections] = [block for block in page.blocks.values() if isinstance(block, gr.Tabs) and block.elem_id == "settings-sections"]
    ids = [child.id for child in sections.children]
    assert ids.index("extras") == ids.index("exact") + 1 and ids[-1] == "assistent"
    boxes = [block for block in inside(section(page, "extras")) if isinstance(block, gr.Checkbox)]
    ticks = [extra for extra in extras.present() if extra.kind == "tick"]
    assert [box.elem_id for box in boxes] == [f"extra-{extra.setting}" for extra in ticks]
    controls = {getattr(block, "elem_id", None): block for block in inside(section(page, "extras"))}
    for extra in extras.present():                  # a row that is no tick has a control of its own, and so has each field under a tick
        if extra.kind != "tick":
            assert isinstance(controls[f"extra-{extra.setting}"], gr.Radio if extra.kind == "number" else gr.Textbox), extra.setting
        for name in extras.under_present(extra):
            assert isinstance(controls[f"extra-{name}"], gr.Textbox), name
    assert {name for name in NINE} <= {box.elem_id.removeprefix("extra-") for box in boxes}
    assert all(box.value is False for box in boxes)
    nl = STRINGS["nl"]
    assert [box.label for box in boxes][0] == nl["extra:scan_reading:label"] and boxes[0].info == nl["extra:scan_reading:sentence"]


def test_the_rows_stand_under_small_headings_in_the_order_of_the_table(tmp_path, madeup_out):
    gr = import_gradio()
    path, page, _ = tab(tmp_path, madeup_out)
    [rows] = [block for block in inside(section(page, "extras")) if getattr(block, "elem_id", None) == "extras-rows"]
    texts = [block.value for block in inside(rows) if isinstance(block, gr.Markdown)]
    heads = [text for text in texts if text.startswith("### ")]
    present = {extra.group for extra in extras.present()}
    assert heads == [f"### {STRINGS['nl'][f'extra_group:{group}']}" for group in extras.GROUPS if group in present]


def test_the_tab_opens_with_what_the_file_holds(tmp_path, madeup_out):
    path, page, _ = tab(tmp_path, madeup_out, scan_reading=True, combined_lines=True)
    opened = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "extras_opened" and f.outputs and f.trigger_after is None and
              getattr(f.outputs[0], "elem_id", None) == f"extra-{extras.present()[0].setting}"]
    assert len(opened) == 1
    values = opened[0].fn("nl")
    on = {extra.setting for extra, value in zip(extras.present(), values) if value is True}
    assert on == {"scan_reading", "combined_lines"}
    assert all("Nodig:" in html for html in values[-len(extras.present()):])
    by_row = dict(zip((extra.setting for extra in extras.present()), values))
    assert by_row["parallel_readings"] == "1" and by_row["non_working_days"] == ""


def test_a_tick_saves_at_once_writes_its_own_key_alone_and_keeps_every_other_character(tmp_path, madeup_out, monkeypatch):
    monkeypatch.setattr(extras, "ocr_found", lambda: True)
    path, page, _ = tab(tmp_path, madeup_out)
    before = path.read_text(encoding="utf-8")
    ticked = saver(page, "combined_lines")(True, "nl")
    assert ticked[0] is True and ticked[1]["value"] == STRINGS["nl"]["extra_saved"] and "tone-done" in ticked[1]["elem_classes"]
    after = path.read_text(encoding="utf-8")
    assert after.startswith(before.rstrip("}").rstrip()) and json.loads(after)["combined_lines"] is True
    assert {key: value for key, value in json.loads(after).items() if key != "combined_lines"} == json.loads(before)
    assert load_settings(path).combined_lines is True
    back = saver(page, "combined_lines")(False, "en")
    assert back[0] is False and back[1]["value"] == STRINGS["en"]["extra_saved"] and load_settings(path).combined_lines is False


def test_a_tick_that_needs_text_recognition_is_refused_with_the_reason_while_it_is_missing(tmp_path, madeup_out, monkeypatch):
    monkeypatch.setattr(extras, "ocr_found", lambda: False)
    path, page, _ = tab(tmp_path, madeup_out)
    before = path.read_bytes()
    refused = saver(page, "scan_reading")(True, "nl")
    assert refused[0] is False and refused[1]["value"] == STRINGS["nl"]["extra_refuse:scan_reading"] and "tone-problem" in refused[1]["elem_classes"]
    assert "niet gevonden" in refused[2] and path.read_bytes() == before
    monkeypatch.setattr(extras, "ocr_found", lambda: True)
    assert saver(page, "scan_reading")(True, "nl")[0] is True and load_settings(path).scan_reading is True


def test_a_row_whose_need_is_only_partly_there_may_be_ticked_and_says_what_is_missing(tmp_path, madeup_out):
    path, page, _ = tab(tmp_path, madeup_out, reader="parser")
    done = saver(page, "reread_missing_lines")(True, "nl")
    assert done[0] is True and load_settings(path).reread_missing_lines is True
    assert "tone-attention" in done[2] and "Copilot als lezer" in done[2]


def test_a_file_that_cannot_be_read_refuses_the_tick_with_its_line_and_writes_nothing(tmp_path, madeup_out):
    path, page, _ = tab(tmp_path, madeup_out)
    path.write_text(path.read_text(encoding="utf-8").replace('"reader": "parser"', '"reader": Parser'), encoding="utf-8")
    before = path.read_bytes()
    refused = saver(page, "combined_lines")(True, "nl")
    assert refused[0] is False and "kan niet worden gelezen" in refused[1]["value"] and "Regel" in refused[1]["value"]
    assert path.read_bytes() == before


def test_only_the_reading_of_scans_is_on_by_default_and_the_others_stay_out_of_a_dump(tmp_path, madeup_out):
    path, page, _ = tab(tmp_path, madeup_out)
    dump = json.loads(load_settings(path).model_dump_json())
    assert {name for name in NINE if name in dump} == {"scan_reading"} and dump["scan_reading"] is True
    saver(page, "scan_reading")  # the row is there
    assert extras.count_on(load_settings(path)) == 1


def test_the_rail_counts_what_is_on(tmp_path, madeup_out, monkeypatch):
    monkeypatch.setattr(extras, "ocr_found", lambda: True)
    path, page, _ = tab(tmp_path, madeup_out, scan_reading=False)
    style, _chip = named(page, "rail_filled")("nl")
    assert "Alles uit" in style
    saver(page, "scan_reading")(True, "nl")
    saver(page, "combined_lines")(True, "nl")
    style, _chip = named(page, "rail_filled")("nl")
    assert "2 aan" in style
    assert "2 on" in named(page, "rail_filled")("en")[0]


def test_the_language_switch_relabels_the_rows_and_empties_the_answer(tmp_path, madeup_out):
    path, page, _ = tab(tmp_path, madeup_out)
    relabel = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "extras_relabelled" and f.outputs and
               getattr(f.outputs[0], "elem_id", None) == "extras-intro"]
    assert len(relabel) == 1
    out = relabel[0].fn("en")
    assert out[0] == STRINGS["en"]["extra_intro"] and out[1] == ""
    labels = [item for item in out if isinstance(item, dict) and "label" in item]
    assert labels[0]["label"] == STRINGS["en"]["extra:scan_reading:label"] and labels[0]["info"] == STRINGS["en"]["extra:scan_reading:sentence"]


def test_help_contact_is_saved_when_the_field_is_left_and_then_names_the_contact(tmp_path, madeup_out):
    from aid.review import contact
    path, page, _ = tab(tmp_path, madeup_out)
    try:
        saved = named(page, "help_contact_saved")("IT-helpdesk, 088 123 45 67", "nl")
        assert saved[0] == "IT-helpdesk, 088 123 45 67" and saved[1]["value"] == STRINGS["nl"]["help_contact_saved"]
        assert load_settings(path).help_contact == "IT-helpdesk, 088 123 45 67" and contact.current() == "IT-helpdesk, 088 123 45 67"
        assert "IT-helpdesk" in STRINGS["nl"]["assistant_pass_none"] and "onderzoeker" not in STRINGS["nl"]["assistant_pass_none"]
        refused = named(page, "help_contact_saved")("two\nlines", "nl")
        assert "tone-problem" in refused[1]["elem_classes"] and load_settings(path).help_contact == "IT-helpdesk, 088 123 45 67"
        named(page, "help_contact_saved")("", "nl")
        assert load_settings(path).help_contact is None and "help_contact" not in json.loads(load_settings(path).model_dump_json())
        assert contact.current() is None and "onderzoeker" in STRINGS["nl"]["assistant_pass_none"]
    finally:
        contact.use(None)


def test_the_chip_in_the_head_names_the_contact_while_it_is_set(tmp_path, madeup_out):
    from aid.review import contact
    path, page, _ = tab(tmp_path, madeup_out, help_contact="IT-helpdesk, 088 123 45 67")
    try:
        shown = named(page, "help_filled")("nl")
        assert shown["visible"] is True and "Hulp: IT-helpdesk, 088 123 45 67" in shown["value"]
    finally:
        contact.use(None)
    path2, page2, _ = tab(tmp_path / "b", madeup_out)
    assert named(page2, "help_filled")("nl")["visible"] is False


def test_the_page_says_the_authorization_limit_is_set_or_not_by_its_state_and_never_by_its_amount(tmp_path, madeup_out):
    nl, en = STRINGS["nl"], STRINGS["en"]
    path, page, _ = tab(tmp_path, madeup_out, authorization_limit="5000.00")
    shown = named(page, "limit_shown")
    on = shown("nl")
    assert on["value"] == nl["settings_limit_set"] and "ia-limit-unset" not in on["elem_classes"] and "5000" not in on["value"]
    assert shown("en")["value"] == en["settings_limit_set"]
    path.write_text(path.read_text(encoding="utf-8").replace('"authorization_limit": "5000.00"', '"authorization_limit": null'), encoding="utf-8")
    off = shown("nl")
    assert off["value"] == nl["settings_limit_unset"] and "ia-limit-unset" in off["elem_classes"]
    assert shown("en")["value"] == en["settings_limit_unset"]
    relabel = named(page, "buyer_relabel")("en", "daily", "nl", None)
    assert en["settings_limit_unset"] in relabel and "5000" not in str(relabel)


# --- the block "Aanbevolen voor de start", the trial of the safe mode and the two rows that hang together ---

LLM = {"reader": "llm", "ms_tenant_id": "contoso.example.com", "ms_client_id": "11111111-1111-1111-1111-111111111111"}


def on_in(path) -> set[str]:
    return {name for name, value in json.loads(path.read_text(encoding="utf-8")).items() if value is True}


def test_one_press_turns_the_advised_functions_on_and_a_second_puts_exactly_those_back(tmp_path, madeup_out, monkeypatch):
    monkeypatch.setattr(extras, "ocr_found", lambda: True)
    path, page, _ = tab(tmp_path, madeup_out, safety_mode=True, combined_lines=True, scan_reading=False)
    nl = STRINGS["nl"]
    listed, press = named(page, "advised_shown")("nl")[:2]
    assert nl["extra:review_shortcuts:short"] in listed and nl["extra:safety_mode:short"] not in listed
    assert press["value"] == nl["advised_button_many"].format(n=10) and press["visible"] is True
    before = json.loads(path.read_text(encoding="utf-8"))
    answer, put_on = named(page, "advised_pressed")([], "nl")
    wanted = {extra.setting for extra in extras.advised(extras.Facts(True, 0, True))} - {"safety_mode"}
    assert set(put_on) == wanted and on_in(path) >= wanted | {"safety_mode", "combined_lines"}
    assert nl["extra:review_shortcuts:short"] in answer["value"]
    assert {k: v for k, v in json.loads(path.read_text(encoding="utf-8")).items() if k not in wanted} == {k: v for k, v in before.items() if k not in wanted}
    listed, press = named(page, "advised_shown")("nl")[:2]
    assert listed == nl["advised_all_on"] and press["visible"] is False
    back, left = named(page, "advised_put_back")(put_on, "nl")
    assert left == [] and on_in(path) & (wanted | {"safety_mode"}) == {"safety_mode"} and load_settings(path).combined_lines is True
    assert back["value"] == nl["advised_put_back_done"].format(n=10)


def test_without_text_recognition_the_press_leaves_scans_alone(tmp_path, madeup_out, monkeypatch):
    monkeypatch.setattr(extras, "ocr_found", lambda: False)
    path, page, _ = tab(tmp_path, madeup_out, scan_reading=False)
    _, put_on = named(page, "advised_pressed")([], "en")
    assert "scan_reading" not in put_on and load_settings(path).scan_reading is False


def test_a_file_that_cannot_be_read_takes_the_press_for_nothing(tmp_path, madeup_out):
    path, page, _ = tab(tmp_path, madeup_out)
    path.write_text("{", encoding="utf-8")
    answer, put_on = named(page, "advised_pressed")([], "nl")
    assert put_on == [] and "tone-problem" in answer["elem_classes"] and path.read_text(encoding="utf-8") == "{"


def test_the_advised_rows_carry_a_chip_and_no_other_row(tmp_path, madeup_out, monkeypatch):
    monkeypatch.setattr(extras, "ocr_found", lambda: True)
    gr = import_gradio()
    path, page, _ = tab(tmp_path, madeup_out)
    boxes = [block for block in inside(section(page, "extras")) if isinstance(block, gr.Checkbox)]
    chipped = {box.elem_id.removeprefix("extra-") for box in boxes if "ia-advised" in box.elem_classes}
    assert chipped == set(extras.ADVISED)


def test_the_ai_message_tick_is_refused_without_plain_messages_and_turning_them_off_says_that_it_does_nothing(tmp_path, madeup_out):
    path, page, _ = tab(tmp_path, madeup_out, **LLM)
    nl = STRINGS["nl"]
    refused = saver(page, "ai_messages")(True, "nl")
    assert refused[0] is False and refused[1]["value"] == nl["extra_refuse:ai_messages"] and load_settings(path).ai_messages is False
    saver(page, "plain_messages")(True, "nl")
    assert saver(page, "ai_messages")(True, "nl")[0] is True
    off = saver(page, "plain_messages")(False, "nl")
    assert off[1]["value"] == f"{nl['extra_saved']} {nl['extra_idle:ai_messages']}"
    assert load_settings(path).ai_messages is True and load_settings(path).plain_messages is False


def test_the_button_under_the_safe_mode_first_says_to_wait_then_gives_the_one_sentence_and_changes_nothing(tmp_path, madeup_out, monkeypatch):
    from aid import safety_check
    asked = []
    monkeypatch.setattr(safety_check, "page_sentence", lambda settings, language, days=30: asked.append(language) or "Een zin <b>.")
    path, page, _ = tab(tmp_path, madeup_out)
    before = path.read_bytes()
    assert asked == []
    handler = next(f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "safety_trial")
    assert handler.queue is not False
    steps = list(handler.fn("nl"))
    assert [step["value"] for step in steps] == [STRINGS["nl"]["safety_trial_wait"], "Een zin &lt;b&gt;."] and asked == ["nl"]
    assert path.read_bytes() == before


def test_the_line_above_ready_for_use_changes_with_the_language(tmp_path, madeup_out):
    """The sentence under the head of the fold "Klaar voor gebruik?" is named anew at a switch of the language, with the self-test."""
    _, page, _ = tab(tmp_path, madeup_out)
    assert named(page, "selftest_relabelled")("en")[0] == STRINGS["en"]["ready_lead"]
