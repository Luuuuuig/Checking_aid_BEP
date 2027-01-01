"""Tests of the option template_first (aid/settings.py, aid/pipeline.py, "Known layouts first"): with an AI reader, a confirmation
PDF that a layout template fits is read by the template, without the AI service, as long as that reading is whole; else the service
reads as it does without the option. The option is off by default, and then nothing changes. Made-up data only; the AI service is a
stand-in client or the recorded answers of the test fixtures, and nothing leaves the PC."""
import json
import re
from datetime import datetime, timezone

import pytest

from aid import freeze
from aid import pipeline
from aid.decider import LlmDecider
from aid.pipeline import INCOMPLETE_RULE, TEMPLATE_FIRST_STEP, incomplete_reason, read_with_parser, run_case
from aid.readers.llm_client import RecordedClient
from aid.readers.supplier_llm import read_supplier_document
from aid.readers.supplier_parser import load_templates
from aid.review.i18n import STRINGS
from aid.runner import llm_reader
from aid.schema import DocValue
from aid.settings import Settings, load_settings
from aid.sources.upload import open_upload_case
from aid.tests.conftest import REPO_ROOT, SETTINGS, deps
from aid.tests.test_incomplete_reading import StandIn, audit, outcome, whole
from aid.tests.test_settings_tab import handler, section, tab

RECORDED = REPO_ROOT / "aid" / "tests" / "fixtures" / "recorded"
STEP_FILES = ["01_po_versions.json", "02_read_document.json", "03_version.json", "04_match.json", "05_compare.json", "06_route.json",
              "07_execute.json", "08_result.json"]
AUDIT_STEPS = ["po_versions", "read_document", "version", "match", "compare", "route", "execute", "result"]
AI_READERS = ("llm", "azure_openai", "foundry")
ENTRY_ID = re.compile(r'"entry_id": "[0-9a-f]{32}"')               # a write-log entry's id, random by design
CLOCK = datetime(2026, 12, 2, 9, 0, tzinfo=timezone.utc)            # the clock of the freeze record


@pytest.fixture
def detected(monkeypatch):
    """The calls of detect_template from the pipeline, counted: a list that gets one entry per call."""
    calls = []
    real = pipeline.detect_template

    def counted(path, templates):
        calls.append(path)
        return real(path, templates)
    monkeypatch.setattr(pipeline, "detect_template", counted)
    return calls


def with_option(d, on: bool = True, reader: str = "llm", client=None):
    """The deps with template_first set and the reader named in the settings; the reader of the run is the LLM reader over the
    client (or the parser for reader "parser")."""
    settings = d.settings.model_copy(update={"template_first": on, "reader": reader})
    run_reader = read_with_parser if reader == "parser" else llm_reader(client)
    return d.model_copy(update={"settings": settings, "reader": run_reader})


def run(d, madeup_out, case: str, po_number: str, kind: str = "confirmation", document: str | None = None):
    c = open_upload_case(d.settings.cases_root, [madeup_out / (document or f"{case}_conf.pdf")], po_number, kind, d.clock())
    return c, run_case(c, d)


def steps_of(c) -> list[str]:
    return sorted(path.name for path in (c.root / "steps").glob("*.json"))


def audit_steps(c) -> list[str]:
    return [step["name"] for step in audit(c)["steps"]]


def named_as(text: str, one_root, other_root) -> str:
    """The text of a record with the one folder named as the other. A record is JSON, so on Windows a path stands in it with each
    backslash written twice; the folder is replaced in that form first, then as the path itself."""
    for form in (lambda root: json.dumps(str(root))[1:-1], str):
        text = text.replace(form(one_root), form(other_root))
    return text


def same_steps(one, other, one_root, other_root) -> None:
    """The step files of two cases run in two folders are the same, byte for byte, once the one folder is named as the other and the
    random id of each write-log entry is left out."""
    assert steps_of(one) == steps_of(other)
    for name in steps_of(one):
        text = named_as((one.root / "steps" / name).read_text(encoding="utf-8"), one_root, other_root)
        assert ENTRY_ID.sub("", text) == ENTRY_ID.sub("", (other.root / "steps" / name).read_text(encoding="utf-8")), name


def test_a_folder_in_a_record_is_renamed_in_the_form_windows_writes_it():
    """On Windows a path in a JSON record has its backslashes doubled. named_as replaces the folder in that form, so that the records of
    two folders compare there as they do on Linux."""
    from pathlib import PureWindowsPath
    one, other = PureWindowsPath(r"D:\a\_temp\on"), PureWindowsPath(r"D:\a\_temp\off")
    record = json.dumps({"file": str(one / "cases" / "c1" / "input" / "x.pdf"), "note": "on"})
    assert named_as(record, one, other) == json.dumps({"file": str(other / "cases" / "c1" / "input" / "x.pdf"), "note": "on"})
    assert named_as("/tmp/on/cases", "/tmp/on", "/tmp/off") == "/tmp/off/cases"


# --- T1: the option off, the default ---

def test_the_option_is_off_by_default_and_then_a_fitting_confirmation_still_goes_to_the_service(tmp_path, madeup_out, detected):
    """MU01, which the template table_nl fits, with reader "llm" and the default settings: the service reads it, no template is looked
    for, and the case's records are those it had before the option existed: the same step files, the same steps in the audit, and
    no key of the option among the settings the audit records."""
    assert Settings.model_fields["template_first"].default is False and SETTINGS.template_first is False
    client = StandIn((whole(madeup_out, "MU01"), 900))
    detected.clear()                                             # the parser's own look, for the answer of the stand-in
    d = deps(tmp_path, madeup_out)
    d = d.model_copy(update={"reader": llm_reader(client)})
    c, r = run(d, madeup_out, "MU01", "250101")
    assert len(client.requests) == 1 and detected == []
    assert c.read_step("read_document")["reader"].startswith("llm:")
    assert steps_of(c) == STEP_FILES and audit_steps(c) == AUDIT_STEPS
    record = audit(c)
    left_out = {"template_first", "always_take_delivery_date", "incoterm_not_needed_suppliers", "price_taken_over_suppliers",
                "sender_as_supplier_address", "pack_size_conversion", "combined_lines",
                 "templates_after_service_failure", "reread_missing_lines", "body_as_confirmation", "proven_by_amounts", "follow_up_messages",
                 "stuck_files_to_review", "linked_confirmations", "several_orders_to_buyer", "standard_charges", "standard_charge_words",
                 "standard_charge_max", "safety_mode", "confirmation_notes", "parallel_readings", "desktop_alerts", "non_working_days",
                 "tables_in_messages", "message_texts", "supplier_languages", "hand_helpers", "review_shortcuts", "keep_pricelist_copy", "ai_messages", "help_contact"} # left out while at their default (P26, P31, P32)
    assert "template_first" not in record["settings"] and list(record["settings"]) == [
        name for name in Settings.model_fields if name not in left_out]
    assert [(call["kind"], call["output_tokens"]) for call in record["calls"]] == [("reader", 900)]
    assert r.status == "closed"


# --- T2: the option on, a template fits and reads whole ---

@pytest.mark.parametrize("reader", AI_READERS)
def test_a_confirmation_a_template_reads_whole_is_read_without_the_service(tmp_path, madeup_out, reader):
    """MU01 with the option on: the template table_nl reads it whole, so the service's client gets no call at all, not for the reading
    and not for a decision. The case ends as it ends with reader "parser" on the same documents. The step record of the reading and
    the audit name the template, and no tokens and no call are recorded."""
    client = StandIn()                                           # any call would fail: it holds no answer
    d = with_option(deps(tmp_path / "on", madeup_out), reader=reader, client=client)
    d = d.model_copy(update={"decider": LlmDecider(client)})
    c, r = run(d, madeup_out, "MU01", "250101")
    _, parsed = run(deps(tmp_path / "parser", madeup_out).model_copy(
        update={"settings": SETTINGS.model_copy(update={"reader": "parser", "cases_root": tmp_path / "parser" / "cases"})}),
        madeup_out, "MU01", "250101")
    assert client.requests == []
    assert outcome(r) == outcome(parsed) and r.status == parsed.status
    assert c.read_step("read_document")["reader"] == "parser:table_nl"
    assert c.read_step("template_first") == {"read_by": "template", "template": "table_nl", "reason": None}
    record = audit(c)
    assert record["calls"] == [] and [model["role"] for model in record["model"]] == ["decider"]      # no model read the document
    [step] = [step for step in record["steps"] if step["name"] == "template_first"]
    assert step["payload"] == {"read_by": "template", "template": "table_nl", "reason": None}
    assert audit_steps(c)[:3] == ["po_versions", "template_first", "read_document"]
    assert record["settings"]["template_first"] is True and record["settings"]["reader"] == reader
    assert steps_of(c) == sorted([*STEP_FILES, TEMPLATE_FIRST_STEP])


# --- T3: the option on, no template fits ---

def test_when_no_template_fits_the_service_reads_and_the_records_say_so(tmp_path, madeup_out, monkeypatch):
    """MU01 while the templates hold no table_nl: no template fits it, so the service reads it as without the option, and the
    records say that no template fitted."""
    client = StandIn((whole(madeup_out, "MU01"), 900))
    monkeypatch.setattr(pipeline, "load_templates", lambda: [t for t in load_templates() if t.name != "table_nl"])
    c, r = run(with_option(deps(tmp_path, madeup_out), client=client), madeup_out, "MU01", "250101")
    assert len(client.requests) == 1 and c.read_step("read_document")["reader"].startswith("llm:")
    expected = {"read_by": "service", "template": None, "reason": "no template fits the document"}
    assert c.read_step("template_first") == expected
    assert [step["payload"] for step in audit(c)["steps"] if step["name"] == "template_first"] == [expected]
    assert [call["output_tokens"] for call in audit(c)["calls"]] == [900] and r.status == "closed"


# --- T4: the option on, a template fits but its reading is not whole ---

def dropped(c) -> dict:
    """The record of the template that was tried, from the step file, checked against the audit's step."""
    record = c.read_step("template_first")
    assert [step["payload"] for step in audit(c)["steps"] if step["name"] == "template_first"] == [record]
    return record


def test_a_template_reader_that_raises_leaves_the_reading_to_the_service(tmp_path, madeup_out, monkeypatch):
    def raises(path, template):
        raise ValueError("no row contains 'Pos', so the template does not fit this PDF")
    client = StandIn((whole(madeup_out, "MU01"), 900))
    monkeypatch.setattr(pipeline, "read_with_template", raises)
    c, r = run(with_option(deps(tmp_path, madeup_out), client=client), madeup_out, "MU01", "250101")
    assert len(client.requests) == 1 and c.read_step("read_document")["reader"].startswith("llm:")
    assert dropped(c) == {"read_by": "service", "template": "table_nl",
                          "reason": "the template reader failed: ValueError: no row contains 'Pos', so the template does not fit this PDF"}
    assert r.status == "closed"


def test_a_template_reading_without_lines_leaves_the_reading_to_the_service(tmp_path, madeup_out, monkeypatch):
    real = pipeline.read_with_template
    client = StandIn((whole(madeup_out, "MU01"), 900))
    monkeypatch.setattr(pipeline, "read_with_template", lambda path, template: real(path, template).model_copy(update={"lines": []}))
    c, r = run(with_option(deps(tmp_path, madeup_out), client=client), madeup_out, "MU01", "250101")
    assert len(client.requests) == 1 and c.read_step("read_document")["reader"].startswith("llm:")
    assert dropped(c) == {"read_by": "service", "template": "table_nl", "reason": "the template reading has no lines"}


def test_a_line_without_a_quantity_leaves_the_reading_to_the_service(tmp_path, madeup_out, monkeypatch):
    """A quantity that could not be read is a DocValue whose value is None (an empty cell, or a text the normaliser cannot read)."""
    real = pipeline.read_with_template

    def unread_quantity(path, template):
        doc = real(path, template)
        second = doc.lines[1].model_copy(update={"quantity": DocValue(text="drie", uncertain=True)})
        return doc.model_copy(update={"lines": [doc.lines[0], second, *doc.lines[2:]]})
    client = StandIn((whole(madeup_out, "MU01"), 900))
    monkeypatch.setattr(pipeline, "read_with_template", unread_quantity)
    c, r = run(with_option(deps(tmp_path, madeup_out), client=client), madeup_out, "MU01", "250101")
    assert len(client.requests) == 1 and c.read_step("read_document")["reader"].startswith("llm:")
    assert dropped(c) == {"read_by": "service", "template": "table_nl", "reason": "line 2 has no quantity that could be read"}


def test_a_line_without_a_price_leaves_the_reading_to_the_service(tmp_path, madeup_out, detected):
    """MU06 prints a total per line and no unit price: table_nl reads its lines without a price, so the service reads it."""
    client = StandIn((whole(madeup_out, "MU06"), 900))
    detected.clear()                                             # the parser's own look, for the answer of the stand-in
    c, r = run(with_option(deps(tmp_path, madeup_out), client=client), madeup_out, "MU06", "250106")
    assert len(client.requests) == 1 and len(detected) == 1 and c.read_step("read_document")["reader"].startswith("llm:")
    assert dropped(c) == {"read_by": "service", "template": "table_nl", "reason": "line 1 has no price that could be read"}


def test_a_template_reading_that_leaves_out_an_item_code_of_the_order_leaves_the_reading_to_the_service(tmp_path, madeup_out,
                                                                                                         monkeypatch):
    """MU04 read by its template with 5 of its 32 lines: 27 item codes of the order stand in the text and in no read line (the check
    of the guard against a partly read document), so the service reads it, whole, and the case goes as with the service alone."""
    real = pipeline.read_with_template
    client, plain_client = StandIn((whole(madeup_out, "MU04"), 16400)), StandIn((whole(madeup_out, "MU04"), 16400))
    monkeypatch.setattr(pipeline, "read_with_template", lambda path, template: real(path, template).model_copy(
        update={"lines": real(path, template).lines[:5]}))
    c, r = run(with_option(deps(tmp_path / "on", madeup_out), client=client), madeup_out, "MU04", "250104")
    _, plain = run(deps(tmp_path / "off", madeup_out).model_copy(update={"reader": llm_reader(plain_client)}), madeup_out, "MU04", "250104")
    assert len(client.requests) == 1 and c.read_step("read_document")["reader"].startswith("llm:")
    record = dropped(c)
    assert (record["read_by"], record["template"]) == ("service", "table_de")
    assert record["reason"].startswith("27 item codes of the order stand in the document but in no line of the template reading: KM-0406, ")
    assert outcome(r) == outcome(plain) and not (c.root / "steps" / "02_completeness.json").exists()


# --- T5: the option on with reader "parser" ---

def test_with_reader_parser_the_option_changes_nothing(tmp_path, madeup_out):
    """Reader "parser": the option has no effect. The parser reads as it does, and the records are those without the option but for
    the value of the option among the settings."""
    off = with_option(deps(tmp_path / "off", madeup_out), on=False, reader="parser")
    on = with_option(deps(tmp_path / "on", madeup_out), on=True, reader="parser")
    c_off, r_off = run(off, madeup_out, "MU01", "250101")
    c_on, r_on = run(on, madeup_out, "MU01", "250101")
    assert outcome(r_on) == outcome(r_off) and steps_of(c_on) == steps_of(c_off) == STEP_FILES
    assert audit_steps(c_on) == audit_steps(c_off) == AUDIT_STEPS
    same_steps(c_on, c_off, tmp_path / "on", tmp_path / "off")
    assert audit(c_on)["calls"] == audit(c_off)["calls"] == []


# --- T6: the template reading dropped, and the service's reading leaves out lines ---

def test_after_a_dropped_template_reading_the_guard_works_as_without_the_option(tmp_path, madeup_out, monkeypatch):
    """MU04: its template reading leaves out lines, so it is dropped; the service then reads 5 of the 32 lines twice. The guard reads
    once more and gives the whole case to the buyer by rule I01, as it does without the option, and the records keep the template's
    name and why its reading was dropped."""
    real = pipeline.read_with_template
    client = StandIn((whole(madeup_out, "MU04", 5), 3300), (whole(madeup_out, "MU04", 5), 3310))
    monkeypatch.setattr(pipeline, "read_with_template", lambda path, template: real(path, template).model_copy(
        update={"lines": real(path, template).lines[:5]}))
    c, r = run(with_option(deps(tmp_path, madeup_out), client=client), madeup_out, "MU04", "250104")
    assert len(client.requests) == 2
    assert [(a.rule_id, a.reason) for a in r.actions] == [(INCOMPLETE_RULE, incomplete_reason(27))]
    assert (r.status, r.messages, r.write_entries) == ("review", [], [])
    completeness = c.read_step("completeness")
    assert completeness["complete"] is False and [len(reading["left_out"]) for reading in completeness["readings"]] == [27, 27]
    assert [call["output_tokens"] for call in audit(c)["calls"]] == [3300, 3310]
    record = dropped(c)
    assert (record["read_by"], record["template"]) == ("service", "table_de") and record["reason"].startswith("27 item codes")
    assert audit_steps(c)[:4] == ["po_versions", "template_first", "completeness", "read_document"]


# --- T7: the setting, the settings tab and the freeze record ---

def settings_text(tmp_path, **values) -> str:
    data = json.loads((REPO_ROOT / "aid" / "settings.example.json").read_text(encoding="utf-8")) | values
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_the_setting_loads_from_the_settings_file_and_refuses_an_unknown_value(tmp_path):
    assert load_settings(REPO_ROOT / "aid" / "settings.example.json").template_first is False
    assert json.loads((REPO_ROOT / "aid" / "settings.example.json").read_text(encoding="utf-8"))["template_first"] is False
    assert load_settings(settings_text(tmp_path, template_first=True)).template_first is True
    assert load_settings(settings_text(tmp_path, template_first=False)).template_first is False
    for value in ("maybe", 2, [True]):
        with pytest.raises(ValueError, match="template_first") as refused:
            load_settings(settings_text(tmp_path, template_first=value))
        assert "maybe" not in str(refused.value)
    for name in ("test_mode", "template_first"):                       # refused as the other booleans are
        with pytest.raises(ValueError, match=name):
            load_settings(settings_text(tmp_path, **{name: "maybe"}))


TEXTS = {"nl": ("Bekende indelingen eerst zonder AI lezen",
                "Past een sjabloon op de orderbevestiging, dan leest de assistent die zonder de AI-dienst. De AI-dienst leest alleen als "
                "geen sjabloon past of als er iets ontbreekt."),
         "en": ("Read known layouts without AI first",
                "If a template fits the confirmation, the assistant reads it without the AI service. The AI service reads only when no "
                "template fits or something is missing.")}


def test_the_settings_tab_shows_the_tick_box_in_both_languages_and_saves_it(tmp_path, madeup_out):
    from aid.review.page import import_gradio
    gr = import_gradio()
    path, page, _ = tab(tmp_path, madeup_out, reader="llm")
    for language, (label, help_text) in TEXTS.items():
        assert (STRINGS[language]["settings_template_first"], STRINGS[language]["settings_template_first_help"]) == (label, help_text)

    def inside(block) -> list:
        return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]
    [box] = [block for block in inside(section(page, "lezen")) if isinstance(block, gr.Checkbox)
             and block.label == TEXTS["nl"][0]]
    # the box has one short line; the whole help stands behind the "?" of the step
    assert box.info == STRINGS["nl"]["stair:first_say"] and box.value is False
    assert handler(page, "template_first_opened")("nl") is False
    relabel = next(f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "ai_relabel")
    assert relabel.outputs[-1] is box                                    # the language switch relabels the box last
    for language, (label, help_text) in TEXTS.items():
        assert relabel.fn(language, None)[-1] == {"__type__": "update", "label": label, "info": STRINGS[language]["stair:first_say"]}
    saved = handler(page, "save_template_first")
    assert saved(True, "nl") == (True, STRINGS["nl"]["settings_buyer_saved"])
    assert load_settings(path).template_first is True and json.loads(path.read_text(encoding="utf-8"))["template_first"] is True
    assert handler(page, "template_first_opened")("en") is True
    assert saved(False, "en") == (False, STRINGS["en"]["settings_buyer_saved"])
    assert load_settings(path).template_first is False and load_settings(path).reader == "llm"


def test_the_freeze_record_names_the_option_beside_the_reader(tmp_path, monkeypatch):
    monkeypatch.setattr(freeze, "PIP_FREEZE", ["no-such-command-for-the-freeze"])
    for on in (False, True):
        path = tmp_path / f"settings_{on}.json"
        path.write_text(SETTINGS.model_copy(update={"template_first": on}).model_dump_json(indent=2), encoding="utf-8")
        record = freeze.freeze_record(path, freeze.load_settings(path), tmp_path, lambda: CLOCK, environ={})
        assert record["template_first"] is on and record["settings"]["reader"] == "llm"


# --- T8: what is no confirmation PDF with a text layer goes as it goes today ---

class Counted:
    """The recorded answers of the test fixtures, with the requests counted."""
    name = "recorded"

    def __init__(self):
        self.client, self.requests = RecordedClient(RECORDED), []

    def complete(self, req):
        self.requests.append(req)
        return self.client.complete(req)


@pytest.mark.parametrize("case, po_number, kind, document", [("CART01", "250201", "cart", "CART01.html"),
                                                             ("CART02", "250202", "cart", "CART02.png"),
                                                             ("MU05", "250105", "confirmation", "MU05_conf.pdf")])
def test_a_cart_page_a_file_that_is_no_pdf_and_a_scan_go_as_they_go_without_the_option(tmp_path, madeup_out, detected, case, po_number,
                                                                                       kind, document):
    """A cart page saved as HTML, a cart screenshot (no PDF) and a scan (a PDF without a text layer) with the option on: no template
    is looked for, the reader is called as without the option, and the step files are the same, byte for byte."""
    results = {}
    for on in (False, True):
        client = Counted()
        d = with_option(deps(tmp_path / str(on), madeup_out), on=on, client=client)
        if case.startswith("CART"):
            d.store.from_export(madeup_out / f"{case}_export.csv", {})
        c, r = run(d, madeup_out, case, po_number, kind=kind, document=document)
        results[on] = (c, r, len(client.requests))
    (c_off, r_off, n_off), (c_on, r_on, n_on) = results[False], results[True]
    assert detected == [] and n_on == n_off and outcome(r_on) == outcome(r_off)
    assert steps_of(c_on) == steps_of(c_off) and TEMPLATE_FIRST_STEP not in steps_of(c_on)
    assert audit_steps(c_on) == audit_steps(c_off)
    same_steps(c_on, c_off, tmp_path / "True", tmp_path / "False")
    assert audit(c_on)["calls"] == audit(c_off)["calls"]


def test_the_manual_and_the_readme_name_the_setting_with_the_page_s_own_words():
    """The manual's paragraph on the settings tab quotes the tick box and its help as the page shows them, in both languages, the
    table of settings holds the setting, and the Dutch guide names the tick box; the README lists the setting."""
    manual = (REPO_ROOT / "aid" / "MANUAL.md").read_text(encoding="utf-8")
    nl, en = STRINGS["nl"], STRINGS["en"]
    assert (f'the tick box "{nl["settings_template_first"]}", with the help "{nl["settings_template_first_help"]}" (in English '
            f'"{en["settings_template_first"]}": "{en["settings_template_first_help"]}")') in manual
    assert f'says "{nl["settings_buyer_saved"]}" It is off by default.' in manual
    assert "| `template_first` | `false` |" in manual and "**Known layouts first.**" in manual
    guide = manual.split("## 7. Korte handleiding voor de inkoper")[1]
    assert f'Staat het vinkje "{nl["settings_template_first"]}" aan' in guide
    assert "`template_first` (default `false`)" in (REPO_ROOT / "aid" / "README.md").read_text(encoding="utf-8")


# --- Added by the review: the kind and the suffix are checked on their own, and a leftover step file goes ---

def test_only_a_confirmation_kind_with_a_pdf_suffix_goes_to_the_templates(tmp_path, madeup_out):
    """A PDF with a text layer opened as a cart, and the same PDF under a name that is no PDF, are not offered to the templates:
    the kind and the suffix are each checked, not only the text layer. The same file as a confirmation PDF is."""
    settings = SETTINGS.model_copy(update={"template_first": True, "reader": "llm"})
    pdf = madeup_out / "MU01_conf.pdf"
    renamed = tmp_path / "MU01_conf.png"
    renamed.write_bytes(pdf.read_bytes())
    assert pipeline._template_first(settings, pdf, "confirmation") is True
    assert pipeline._template_first(settings, pdf, "cart") is False
    assert pipeline._template_first(settings, renamed, "confirmation") is False


def test_a_step_file_of_the_option_that_an_earlier_attempt_left_is_removed_when_the_option_is_off(tmp_path, madeup_out):
    """MU01 read by its template with the option on writes step 02_template_first; run again with the option off, the service
    reads it and the step file of the earlier attempt is gone, so the records are those of a run without the option."""
    d = with_option(deps(tmp_path, madeup_out), client=StandIn())
    c, _ = run(d, madeup_out, "MU01", "250101")
    assert (c.root / "steps" / TEMPLATE_FIRST_STEP).exists()
    client = StandIn((whole(madeup_out, "MU01"), 900))
    again = run_case(c, with_option(d, on=False, client=client), rerun=True)
    assert len(client.requests) == 1 and again.status == "closed"
    assert not (c.root / "steps" / TEMPLATE_FIRST_STEP).exists() and steps_of(c) == STEP_FILES
