"""Faults that a second reader found in the browser on the points of the review page: the handlers are called here in the order in which the
browser fires them, on a page built as the launcher builds it. Made-up documents only; nothing is sent."""
from datetime import timedelta

import gradio

from aid.case import load_case
from aid.execution.by_hand import FOLDER
from aid.execution.writer import PreparedWriter
from aid.review.app import close_case, decide
from aid.review.close import ask_now
from aid.review.effects import sentences
from aid.review.facts_data import load_data
from aid.review.i18n import STRINGS
from aid.tests.conftest import deps
from aid.tests.test_review import NOW, Unreachable, build_app, handler_of, mailing, rendered, run, shown_state


def test_choosing_a_case_on_a_fresh_page_shows_no_line_and_raises_nothing(tmp_path, madeup_out):
    """The listener of the case list that says the line over a case opened by itself: with nothing to say it answers, on a page just built."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    assert handler_of(build_app(d), "after_shown").fn(c.case_id) == {"__type__": "update", "value": "", "visible": False}
    assert handler_of(build_app(d), "after_shown").fn(None)["visible"] is False


def choices_of(page, c) -> dict[str, list[str]]:
    state = shown_state(page, c)
    return {str(b.key).rsplit("-", 1)[-1]: [v for _, v in b.choices] for b in rendered(page, state) if isinstance(b, gradio.Radio)}


class Sends:
    """A mailbox that sends: what it was given is kept, nothing leaves the machine."""
    test_mode = False

    def __init__(self):
        self.sent = []

    def send(self, message):
        self.sent.append(message)
        return f"<{len(self.sent)}@made-up.example.com>"


def test_vragen_on_a_price_without_a_unit_is_offered_and_sent(tmp_path, madeup_out):
    """MU13: the confirmation states no unit, so the price is not compared; "Vragen" is offered on it and the close sends the question."""
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "out")
    d = d.model_copy(update={"settings": d.settings.model_copy(update={"supplier_emails": {"S13": "s13@example.com"}})})
    c, result = run(d.model_copy(update={"mailer": None}), madeup_out, "MU13", "250113")      # the run's own question did not go
    page = build_app(d)
    [price] = [i.item_id for i in result.review_items if i.field == "price"]
    assert "ask" in choices_of(page, c)[price]
    assert price in ask_now(load_case(d.settings.cases_root, c.case_id), d).askable
    decide(c, price, "ask")
    close_case(c, d)
    text = " ".join(path.read_text(encoding="utf-8", errors="replace") for path in (tmp_path / "out").glob("*.eml"))
    assert "zonder eenheid" in text.replace("=\n", "") or "geen eenheid" in text.replace("=\n", "")


def test_the_sentence_of_a_unit_that_is_not_stated_reads_in_the_three_languages():
    from aid.messaging import sentences as words
    item = {"kind": "unit_conversion", "po_line_ids": "1", "line_id": "1", "item_code": "KM-1301", "po_qty": "10", "po_unit": "pc",
            "doc_price": "12.50", "currency": "EUR", "field": "price"}
    assert words.sentence(item, "nl") == ("Regel 1, KM-1301: op uw bevestiging staat geen eenheid. Wij bestelden 10 stuks; "
                                          "voor welke eenheid geldt uw prijs van EUR 12,50?")
    assert words.sentence(item, "en").endswith("to which unit does your price of EUR 12.50 apply?")
    assert words.sentence(item, "de").endswith("Für welche Einheit gilt Ihr Preis von 12,50 EUR?")
    quantity = item | {"field": "quantity", "doc_price": "", "doc_qty": "10"}
    assert words.sentence(quantity, "nl").endswith("in welke eenheid geldt uw aantal van 10?")
    for language in words.LANGUAGES:
        for kind in ("unit_conversion", "uncertain"):
            assert words.sentence({"kind": kind, "po_line_ids": "1"}, language)


def test_what_is_offered_is_what_the_close_asks_on_every_made_up_case(tmp_path, madeup_out):
    """"Vragen" stands on a point only where the close makes a question of it, by the one function of the close."""
    from aid.tests.helpers import po_number_of
    d = deps(tmp_path, madeup_out)
    for number in range(1, 23):
        name = f"MU{number:02d}"
        if not (madeup_out / f"{name}_conf.pdf").exists():
            continue
        c, result = run(d, madeup_out, name, po_number_of(name), now=NOW + timedelta(minutes=number))
        if result.status != "review":
            continue
        page = build_app(d)
        now = ask_now(load_case(d.settings.cases_root, c.case_id), d)
        for item_id, choices in choices_of(page, c).items():
            assert ("ask" in choices) is (item_id in now.askable), (name, item_id)


def test_a_point_whose_question_is_out_says_no_second_message(tmp_path, madeup_out):
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "out")
    d = d.model_copy(update={"settings": d.settings.model_copy(update={"supplier_emails": {"S07": "s07@example.com"}})})
    c, _ = run(d, madeup_out, "MU07", "250107")
    decide(c, "RI1", "ask")
    close_case(c, d)
    page = build_app(d)
    state = shown_state(page, c)
    assert state["asked_out"] == {"RI1": "12-11-2026"}
    assert state["effects"]["nl"]["RI1"]["ask"].startswith("Er gaat geen tweede bericht: uw vraag over dit punt staat sinds 12-11-2026 uit.")
    rendered(page, state)
    [save] = [f.fn for f in page.default_config.fns.values() if getattr(f.fn, "__name__", "") == "save"][:1]
    note = save("ask", False, "nl", state)[0]["value"]
    assert "Er gaat geen tweede bericht" in note and "Bij afsluiten gaat er een vraag" not in note


def test_the_lines_of_a_choice_say_that_the_row_is_on_the_list_already(tmp_path, madeup_out):
    from aid.execution.by_hand import mark, open_changes
    d = deps(tmp_path, madeup_out, writer=PreparedWriter(tmp_path / "cases" / FOLDER))        # as the launcher builds it
    c, _ = run(d, madeup_out, "MU07", "250107")
    decide(c, "RI1", "confirm", False)
    close_case(c, d)
    page = build_app(d)
    nl = shown_state(page, c)["effects"]["nl"]["RI1"]
    listed = "Deze wijziging staat al op het tabblad In Exact invoeren. Kies daar Niet invoeren als u haar niet wilt."
    assert nl["keep"] == listed and nl["confirm"] == listed and nl["unresolved"] == listed
    assert "Ook de artikelprijs" in nl["confirm+article"]
    prepared = d.settings.cases_root / FOLDER
    for change in open_changes(prepared):
        mark(prepared, change.ids, "entered", NOW + timedelta(hours=1))
    entered = shown_state(build_app(d), c)["effects"]["nl"]["RI1"]
    for choice in ("keep", "confirm", "unresolved"):
        assert entered[choice].startswith("Deze wijziging is op het tabblad In Exact invoeren al afgevinkt als ingevoerd.")
        assert "Weer op de lijst zetten" in entered[choice] and "Oude waarde op de lijst zetten" in entered[choice]


def test_while_a_question_is_out_the_line_says_that_the_case_waits(tmp_path, madeup_out):
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "out")
    d = d.model_copy(update={"settings": d.settings.model_copy(update={"supplier_emails": {"S06": "s06@example.com"}})})
    c, _ = run(d, madeup_out, "MU06", "250106")
    decide(c, "RI1", "ask")
    close_case(c, d)
    nl = shown_state(build_app(d), c)["effects"]["nl"]["RI1"]
    for choice in ("keep", "confirm"):
        assert "afwijkt" not in nl[choice] and "sluit wel af" not in nl[choice]
        assert nl[choice].endswith("Uw vraag over deze regel staat nog uit sinds 12-11-2026; de zaak wacht op het antwoord.")


def test_a_message_not_sent_has_a_line_of_its_own(tmp_path, madeup_out):
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "out")
    c, _ = run(d, madeup_out, "MU07", "250107")
    decide(c, "RI1", "confirm", True)
    close_case(c, d.model_copy(update={"mailer": Unreachable()}))
    data = load_data(load_case(d.settings.cases_root, c.case_id))
    [item_id] = [i for i, (item, _) in data.items.items() if item.reason == "message not sent"]
    found = shown_state(build_app(d), c)["effects"]["nl"][item_id]
    assert found["keep"] == found["confirm"] == ("Het verzoek om opnieuw te fiatteren is nog niet verstuurd. Bij afsluiten probeert de assistent "
                                                 "het opnieuw, welke keuze u hier ook maakt.")


def test_an_order_without_a_price_basis_writes_the_price_the_supplier_states(tmp_path, madeup_out):
    from aid.pipeline import run_case
    from aid.sources.upload import open_upload_case
    from aid.tests.fakes import confirmation, line
    from aid.tests.helpers import ANDERS_LAYOUT, ANDERS_PO
    d = deps(tmp_path, madeup_out)
    d.store.add(ANDERS_PO, layout=ANDERS_LAYOUT)
    doc = confirmation([line("KM-2301", "200", "12.50", unit="pc", basis="100", date="2026-11-16")], currency="EUR")
    doc = doc.model_copy(update={"po_reference": doc.po_reference.model_copy(update={"value": "IB-2600417", "text": "IB-2600417"})})
    d = d.model_copy(update={"reader": lambda path, kind: doc})
    c = open_upload_case(d.settings.cases_root, [madeup_out / "MU09_conf.pdf"], "IB-2600417", "confirmation", NOW)
    run_case(c, d)
    data = load_data(c)
    [item_id] = [i for i, (item, _) in data.items.items() if item.field == "price"]
    assert "0,125" in sentences(data, item_id, STRINGS["nl"], "nl", None, False)["confirm"]
    decide(c, item_id, "confirm", False)
    assert [e.op.new_value for e in close_case(c, d).write_entries if e.op.kind == "po_line_price"] == ["0.125"]


def test_a_price_on_an_order_line_of_nothing_is_over_the_percentage(tmp_path, madeup_out):
    from aid.review.size_facts import size_of
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    data = load_data(c)
    flag = data.items["RI1"][1].model_copy(update={"po_value": data.items["RI1"][1].po_value.model_copy(update={"value": "0"})})
    data = data._replace(items={"RI1": (data.items["RI1"][0], flag)})
    line = size_of(data, "RI1", STRINGS["nl"], "nl").line
    assert "uw grenzen zijn 2 % en 25,00 per regel" in line and "binnen uw grenzen" not in line


def test_a_week_is_written_as_the_point_writes_it():
    from aid.review.size_facts import day_words
    assert day_words("2026-W48", "nl") == "week 48 (2026): 23-11-2026 t/m 27-11-2026"
    assert day_words("2026-W48", "en") == "week 48 (2026): 23-11-2026 to 27-11-2026"


def test_vragen_always_ends_in_a_question_or_says_why(tmp_path, madeup_out):
    """A reason no clearer sentence can be made of (a price the reader could not read) is asked in a fixed sentence, and a supplier
    without an address gets the point that says so."""
    from aid.comparison import Uncompared
    from aid.messaging import sentences as words
    from aid.review.close import _Close, _saved_result
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "out")
    c, _ = run(d, madeup_out, "MU07", "250107")
    close = _Close(c, d, _saved_result(c))
    for field, reason in (("price", "unreadable or unverified source"), ("quantity", "no PO quantity"), ("delivery_date", "no PO date")):
        item = close.question_item(Uncompared(field=field, po_line_ids=["1"], doc_line_ids=["1"], reason=reason), "point_other")
        for language in words.LANGUAGES:
            assert words.sentence(item, language)
        assert words.sentence(item, "nl").startswith("Regel 1") and "kunnen wij" not in words.sentence(item, "nl")
    assert words.sentence(item, "nl").endswith("wij kunnen de leverdatum op uw bevestiging niet met onze order vergelijken. "
                                               "Kunt u de leverdatum bevestigen?")
