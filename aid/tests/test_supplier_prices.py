import hashlib
import json

import pytest
from datetime import datetime
from openpyxl import Workbook
from reportlab.pdfgen import canvas
from aid.review import price_review as r
from aid import pricelist as pl
from aid.readers.llm_client import LlmResponse
from aid.readers.stand_in import StandIn
from aid.review import pricelist_page as pp
from aid.execution.by_hand import open_changes
from aid.tests.conftest import SETTINGS
from decimal import Decimal as D

now = datetime.now()
cols = {"item_code": "Artikel", "price": "Inkoopprijs"}


def demo(folder, cc="EUR"):
    x = folder / "exact.csv"
    x.write_text(
        "Artikel;Artikelcode leverancier;Inkoopprijs;Valuta;Eenheid\nE11;AX-12;100;"
        + cc
        + ";pcs\nE12;AX-13;12,55;"
        + cc
        + ";pcs\n"
    )
    pl.store_current(folder, x, cols, True, now, "Other")
    held = pl.stored_prices(folder)
    cross = r.crosswalk(x, cols, True, held["Other"], "Other")

    def show(path, lang="en", **reading):
        chosen = {} if r.pdf(path) else r.auto(pp.list_titles(path), {})
        return r.inspect_list(
            path, "Other", held, {"Other": cross}, {k: v for k, v in chosen.items() if v}, folder, now, lang, **reading
        )

    return show


@pytest.mark.parametrize("kind", ["xlsx", "csv", "pdf"])
def test_foreign(tmp_path, kind, monkeypatch):
    show = demo(tmp_path)
    f = tmp_path / ("supplier." + kind)
    monkeypatch.setattr(r, "rates", lambda: ("2026-12-16", {"EUR": D(1), "USD": D("1.0704")}))
    if kind == "csv":
        f.write_text("SKU;Price;Currency\nAX-12;120;USD\nAX-14;14;USD\n")
    elif kind == "xlsx":
        w = Workbook()
        w.active.append(["SKU", "Price USD"])
        w.active.append(["AX-12", 120])
        w.active.append(["AX-14", 14])
        w.save(f)
    else:
        p = canvas.Canvas(str(f))
        for y, vals in [
            (780, ["SKU", "Description", "Price USD"]),
            (760, ["AX-12", "Wrench", "120"]),
            (740, ["AX-14", "Cable", "14"]),
        ]:
            for x, v in zip([50, 155, 400], vals):
                p.drawString(x, y, v)
        p.save()
    tab, note, s = show(f)
    assert "ECB" in note and "112.11 EUR" in tab["data"][0][2], (note, tab)
    assert set(s["eligible"]) == {"E11"}
    assert len(s["checks"]) == 2
    assert not open_changes(tmp_path / "prepared")
    with pytest.raises(ValueError):
        r.prepare(f, tmp_path, s, ["E11"], [], False, now, "en")
    r.prepare(f, tmp_path, s, ["E11"], list(s["checks"]), True, now, "en")
    assert len(r.tasks(tmp_path)) == 2
    assert len(open_changes(tmp_path / "prepared")) == 1
    assert show(f)[2]["eligible"] == {}
    assert show(f)[2]["checks"] == {}


@pytest.mark.parametrize("case", ["unit", "conflict", "unsupported", "offline", "date", "unclear", "no_price"])
def test_unusable(tmp_path, case, monkeypatch):
    show = demo(tmp_path)

    def offline():
        raise OSError()

    monkeypatch.setattr(r, "rates", offline)
    raw = {
        "unit": "AX-12;90;EUR;100;",
        "conflict": "AX-12;90;EUR;1;\nAX-12;121;EUR;1;",
        "unsupported": "AX-12;90;AED;1;",
        "offline": "AX-12;90;USD;1;",
        "date": "AX-12;90;EUR;1;2020-03-15",
        "unclear": "AX-12;90;$;1;",
        "no_price": "AX-12;;EUR;1;",
    }[case]
    f = tmp_path / "list.csv"
    f.write_text("SKU;Price;Currency;basis;valid_to\n" + raw + "\n")
    tab, note, s = show(f)
    assert not s["eligible"], tab


def test_edited(tmp_path):
    show = demo(tmp_path)
    f = tmp_path / "list.csv"
    f.write_text("SKU;Price\nAX-12;122\n")
    s = show(f)[2]
    f.write_text("SKU;Price\nAX-12;123\n")
    with pytest.raises(ValueError):
        r.prepare(f, tmp_path, s, ["E11"], [], True, now, "en")


# --- what may go to an AI service: a made-up PDF behind the stand-in's guard, and nothing else (18 December 2026) ---

AI = SETTINGS.model_copy(update={"reader": "azure_openai", "test_mode": True})      # an exploration reader chosen, in the test mode


class Service:
    """A service that keeps what it is sent and answers one price list: AX-12 at 120 USD on page 1."""

    name = "made-up-model"

    def __init__(self, incomplete=False, failure=None):
        self.sent, self.incomplete, self.failure = [], incomplete, failure

    def complete(self, request):
        self.sent.append(request)
        if self.failure is not None:
            raise self.failure
        rows = [{"code": "AX-12", "price": "120", "currency": "USD", "location": 1, "review": False}]
        answer = {"rows": rows, "retail": False, "incomplete": self.incomplete}
        return LlmResponse(text=json.dumps(answer), model=self.name, input_tokens=1200, output_tokens=80, seconds=1.0)


def price_pdf(path):
    """A made-up price list as a PDF with text: AX-12 at 120 and AX-14 at 14, in USD."""
    page = canvas.Canvas(str(path))
    for y, values in [(780, ["SKU", "Description", "Price USD"]), (760, ["AX-12", "Wrench", "120"]), (740, ["AX-14", "Cable", "14"])]:
        for x, value in zip([50, 155, 400], values):
            page.drawString(x, y, value)
    page.save()
    return path


def guard_of(service, *allowed):
    """The stand-in's guard over the service, letting through the files given and no other document."""
    return StandIn(service, allowed=frozenset(hashlib.sha256(path.read_bytes()).hexdigest() for path in allowed))


@pytest.fixture
def usd(monkeypatch):
    monkeypatch.setattr(r, "rates", lambda: ("2026-12-16", {"EUR": D(1), "USD": D("1.0704")}))


def test_a_pdf_that_is_no_made_up_file_never_reaches_an_ai_service_and_is_read_on_this_pc(tmp_path, monkeypatch, usd):
    """The settings name an AI service of the test mode and the list is a PDF that the stand-in's guard does not know: nothing is
    sent, the list is read on this PC by the parser, and the first line of the note says so in the language. The view is carried
    out from that reading, again without a request."""
    show, service = demo(tmp_path), Service()
    monkeypatch.setattr(r, "choose_reader", lambda settings, keys: guard_of(service))
    listed = price_pdf(tmp_path / "list.pdf")
    table, note, state = show(listed, settings=AI, keys=None)
    assert service.sent == []
    assert state["reading"] == {"mode": "parser", "label": r.NOT_SENT["en"]} and note.startswith(r.NOT_SENT["en"])
    assert set(state["eligible"]) == {"E11"} and "112.11 EUR" in table["data"][0][2]          # the parser's comparison
    assert show(listed, settings=AI, keys=None, preview_state=state)[2] == state and service.sent == []
    assert show(listed, "nl", settings=AI, keys=None)[1].startswith(
        "Gelezen op deze pc, zonder AI. De AI-dienst van de proefstand leest alleen verzonnen documenten.")


def test_a_made_up_pdf_goes_out_once_with_nothing_of_the_export_and_the_view_is_carried_out_without_a_second_request(
        tmp_path, monkeypatch, usd):
    """A PDF that the guard knows as a made-up file goes to the service: one request that holds the PDF and the fixed question and
    nothing of the Exact export. The note begins with the model and the tokens. Carrying the view out takes the answer from the
    view: the service is not asked again, and the view is the same."""
    show, service = demo(tmp_path), Service()
    listed = price_pdf(tmp_path / "list.pdf")
    monkeypatch.setattr(r, "choose_reader", lambda settings, keys: guard_of(service, listed))
    table, note, state = show(listed, settings=AI, keys=None)
    [request] = service.sent
    assert request.pdf == listed.read_bytes() and request.images == [] and request.user_text == r.LIST_PROMPT
    assert not any(word in request.user_text + request.system for word in ("E11", "E12", "AX-13", "12,55", "Other"))
    assert state["reading"]["mode"] == "ai" and note.startswith("AI · made-up-model · 1200 in / 80 out")
    assert set(state["eligible"]) == {"E11"} and "112.11 EUR" in table["data"][0][2]
    assert show(listed, settings=AI, keys=None, preview_state=state)[2] == state and len(service.sent) == 1
    # another effort than the view's: the answer of the view no longer counts, and nothing is asked in its place
    with pytest.raises(LookupError, match="View the list again"):
        show(listed, settings=AI.model_copy(update={"effort": "high"}), keys=None, preview_state=state)
    assert len(service.sent) == 1


def test_a_reading_that_the_service_calls_incomplete_can_be_carried_out(tmp_path, monkeypatch, usd):
    """The service says that it could not read every product: the first line of the note says so once, the comparison is marked
    incomplete, and the view compared again for the press is the view that was shown."""
    show, service = demo(tmp_path), Service(incomplete=True)
    listed = price_pdf(tmp_path / "list.pdf")
    monkeypatch.setattr(r, "choose_reader", lambda settings, keys: guard_of(service, listed))
    _, note, state = show(listed, settings=AI, keys=None)
    assert state["reading"]["label"] == "AI · made-up-model · 1200 in / 80 out · Incomplete, check the source."
    assert "Comparison incomplete." in note
    again = show(listed, settings=AI, keys=None, preview_state=state)
    assert again[2] == state and again[2]["reading"]["label"].count("Incomplete") == 1 and len(service.sent) == 1


def test_a_spreadsheet_is_read_on_this_pc_whatever_reader_the_settings_name(tmp_path, monkeypatch):
    """A spreadsheet list never goes to a service: no service is looked for, and the note begins with the line of a list read on
    this PC."""
    show = demo(tmp_path)

    def never(settings, keys):
        raise AssertionError("a service was looked for to read a spreadsheet")
    monkeypatch.setattr(r, "choose_reader", never)
    listed = tmp_path / "list.csv"
    listed.write_text("SKU;Price\nAX-12;122\n")
    _, note, state = show(listed, settings=AI, keys=None)
    assert state["reading"] == {"mode": "parser", "label": r.READ_HERE["en"]} and note.startswith("Read on this PC, without AI.")
    assert set(state["eligible"]) == {"E11"}


def test_a_failure_of_the_service_is_a_sentence_for_the_buyer(tmp_path, monkeypatch, usd):
    """The service fails on a made-up PDF: the buyer reads that the AI service could not read the list, with the class of the
    failure and never its text, and nothing is compared."""
    show, service = demo(tmp_path), Service(failure=RuntimeError("a text that the buyer never reads"))
    listed = price_pdf(tmp_path / "list.pdf")
    monkeypatch.setattr(r, "choose_reader", lambda settings, keys: guard_of(service, listed))
    with pytest.raises(LookupError) as refused:
        show(listed, settings=AI, keys=None)
    assert str(refused.value).startswith(r.AI_FAILED["en"]) and "never reads" not in str(refused.value)


def test_no_service_is_chosen_outside_the_test_mode_or_without_its_settings(monkeypatch):
    """Which service may read a price list: none for the parser, none outside the test mode (the key is not even looked for), none
    for Copilot, which is not connected to the price lists, and none for an exploration reader whose address and key are not
    set. So each of these reads the list on this PC."""
    def no_look(**kwargs):
        raise AssertionError("the key store was looked at")
    monkeypatch.delenv("AID_STAND_IN", raising=False)
    assert r.choose_reader(None, no_look) is None
    assert r.choose_reader(SETTINGS.model_copy(update={"reader": "parser", "test_mode": True}), no_look) is None
    assert r.choose_reader(AI.model_copy(update={"test_mode": False}), no_look) is None
    assert r.choose_reader(SETTINGS.model_copy(update={"reader": "llm", "test_mode": True}), no_look) is None
    assert r.choose_reader(AI, lambda **kwargs: {}) is None                   # no address, no deployment, no key
