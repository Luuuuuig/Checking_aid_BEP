import hashlib
import json

import pytest
from datetime import datetime, timedelta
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
    assert r.keep_export_codes(folder, x, cols, True, "Other")
    held = pl.stored_prices(folder)

    def show(path, lang="en", **reading):
        chosen = {} if r.pdf(path) else r.auto(pp.list_titles(path), {})
        return r.inspect_list(
            path, "Other", held, {k: v for k, v in chosen.items() if v}, folder, now, lang, **reading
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


@pytest.mark.parametrize(
    "text,code",
    [
        (n, "EUR") for n in ["euro", "Euro", "EURO", "euro's", "euros", "Euro\u2019s"]
    ]
    + [
        (n, "USD")
        for n in ["US dollar", "US-dollar", "US-Dollar", "U.S. dollar", "us dollars", "Amerikaanse dollar", "amerikanischer Dollar"]
    ]
    + [
        (n, "GBP")
        for n in ["pound sterling", "Pond sterling", "Britse pond", "Brits pond", "British pound", "Pfund Sterling", "britisches Pfund"]
    ]
    + [("EUR", "EUR"), ("usd", "USD"), ("\u20ac", "EUR"), ("$", "$"), ("\u00a3", "GBP")],
)
def test_a_plain_currency_name_is_read_as_its_code(text, code):
    """Euro, US dollar and pound sterling in Dutch, English and German are read as EUR, USD and GBP, whatever the capitals."""
    assert r.explicit(text) == code and r.currency("Prijs (" + text + ")") == code


@pytest.mark.parametrize("text", ["dollar", "Dollar", "DOLLAR", "pond", "pound", "Pfund", "Brits", "sterling"])
def test_a_bare_dollar_or_pound_stays_unclear(text):
    """A name that several currencies carry is no single currency."""
    assert r.explicit(text) == "?" and r.currency(text) == ""


@pytest.mark.parametrize("text", ["Europe", "Europalette", "Eurocent", "Euroland", "neuro", "Pounds"])
def test_a_word_that_only_contains_a_currency_name_is_no_currency(text):
    """Only a whole word or phrase counts."""
    assert r.currency(text) == "" and r.explicit(text) == "?"


def test_two_names_for_two_currencies_are_unclear():
    """A text that names the euro and the pound sterling names no single currency."""
    assert r.currency("Euro", "Britse pond") == "?"


def test_a_spreadsheet_with_a_currency_column_euro_is_no_longer_unclear(tmp_path):
    """A made-up list whose currency column says Euro is compared in euro, and a column that says dollar stays unclear."""
    show = demo(tmp_path)
    f = tmp_path / "supplier.csv"
    f.write_text("SKU;Price;Currency\nAX-12;120;Euro\nAX-13;12,55;dollar\n")
    tab, _, s = show(f)
    rows = {row[0].split(" / ")[0]: row for row in tab["data"]}
    assert rows["E11"][2] == "120.00 EUR" and "Unclear currency" not in rows["E11"][4]
    assert "Unclear currency" in rows["E12"][4]
    assert set(s["eligible"]) == {"E11"}


@pytest.mark.parametrize(
    "title",
    [
        "adviesprijs", "Adviesprijzen", "Adviesverkoopprijs", "Adviesverkoopprijzen", "Verkoopadviesprijs", "Consumentenprijs", "Consumentenadviesprijs", "Brutoprijs",
        "Bruto prijs", "Catalogusprijs", "Lijstprijs", "list price", "Listprice", "Retail price", "Recommended retail price",
        "suggested retail price", "RRP", "MSRP", "Gross price", "Consumer price", "UVP", "Unverbindliche Preisempfehlung",
        "Listenpreis", "Bruttopreis", "Brutto-Preis", "Katalogpreis", "Endverbraucherpreis", "Prix public",
        "Prix de vente conseillé", "Prix publics", "Prix catalogue", "Prix brut", "Prix de liste", "Prix conseillé",
    ],
)
def test_the_usual_titles_of_an_advisory_price_are_recognised(title):
    """Titles of an advisory, list, gross or consumer price in Dutch, English, German and French count, in any capitals."""
    assert r.retail(title) and r.retail(title.upper()) and r.retail(title.lower())
    assert r.retail("Prijs: " + title + " per stuk")


@pytest.mark.parametrize(
    "title",
    ["Nettopreis", "nettoprijs", "Net price", "Netto-Listenpreis", "Nettolistenpreis", "net list price", "netto lijstprijs",
     "Net list price", "Netto-Preis", "Prix net", "Inkoopprijs", "Einkaufspreis", "Verkoopprijs", "Verkaufspreis",
     "Prix de vente", "Prijs", "Price", "Retailer code", "Unvp", "Pvcx", "PVC", "PVC buis 32 mm", "Prijslijst PVC-buizen 2027"],
)
def test_a_net_or_ambiguous_title_is_no_advisory_price(title):
    """A net or purchase price is never an advisory price, and the ambiguous sales price stays unmarked."""
    assert not r.retail(title)


def header_pdf(path, header):
    """A made-up price list as a PDF with text whose header row is `header` (at x 50, 155 and 400) and one row, AX-12 at 120."""
    page = canvas.Canvas(str(path))
    for y, values in [(780, header), (760, ["AX-12", "Wrench", "120"])]:
        for x, value in zip([50, 155, 400], values):
            page.drawString(x, y, value)
    page.save()
    return path


def test_a_lone_currency_name_in_the_header_row_is_not_the_price_column(tmp_path):
    """In the header row of a PDF a word that is only a currency name (Euro) is no price column, while a title that holds the
    word Price and a currency name (Prijs (Euro)) still is."""
    with pytest.raises(ValueError):
        r.readpdf(header_pdf(tmp_path / "lone.pdf", ["SKU", "Description", "Euro"]))
    items, _, missed = r.readpdf(header_pdf(tmp_path / "title.pdf", ["SKU", "Description", "Prijs (Euro)"]))
    assert [(i[0], i[1], i[2]) for i in items] == [("AX-12", D("120"), "EUR")] and missed == 0


def advisory_view(tmp_path, title):
    """The view of a made-up list whose price column has `title`, with its state."""
    show = demo(tmp_path)
    f = tmp_path / "supplier.csv"
    f.write_text("SKU;" + title + ";Currency\nAX-12;120;EUR\nNEW-1;5;EUR\n")
    return show(f, "nl")


def test_a_price_choice_and_a_task_of_an_advisory_list_carry_the_mark(tmp_path):
    """A list with advisory prices marks its price choices and its tasks in the buyer's language; a normal list marks nothing."""
    _, _, s = advisory_view(tmp_path, "Adviesprijs")
    assert s["checks"] and all(v["advisory"] is True for v in s["checks"].values())
    nl = r.choices(gradio_stub(), s, "nl")
    en = r.choices(gradio_stub(), s, "en")
    assert nl[1]["choices"] and all(label.endswith(" · adviesprijs") for label, _ in nl[1]["choices"])
    assert all(label.endswith(" · adviesprijs") for label, _ in nl[2]["choices"])
    assert all(label.endswith(" · advisory price") for label, _ in en[1]["choices"] + en[2]["choices"])
    _, _, plain = advisory_view(tmp_path, "Price")
    assert plain["checks"] and all("advisory" not in v for v in plain["checks"].values())
    shown = r.choices(gradio_stub(), plain, "nl")
    assert not any("adviesprijs" in label for label, _ in shown[1]["choices"] + shown[2]["choices"])


class gradio_stub:
    """The little of gradio that the pure parts of price_review use: update gives its keywords."""

    @staticmethod
    def update(**kw):
        return kw


def test_the_panel_marks_a_task_of_an_advisory_list_and_an_old_task_shows_as_before(tmp_path, monkeypatch):
    """A stored task with advisory shows the mark in both languages; one stored before the field existed shows without it."""
    made = {}

    class Box:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    class Gr(gradio_stub):
        Column = Row = Markdown = Button = CheckboxGroup = State = Box
        Box.click = lambda self, *a, **k: None

        @staticmethod
        def on(**kw):
            made.update(kw)

    base = dict(name="Other", kind="new", price="5.00 EUR", where="row 3", file="a.csv", digest="x")
    (tmp_path / "pricelists").mkdir()
    (tmp_path / "pricelists" / "article_checks.json").write_text(
        json.dumps({"k1": dict(base, code="NEW-1", advisory=True), "k2": dict(base, code="OLD-2")})
    )
    fake = Box()
    fake.load = fake.select = fake.click = fake.change = None
    fake.click = lambda *a, **k: None
    r.panel(Gr, fake, fake, fake, fake, tmp_path)()
    labels = {k: label for label, k in made["fn"]("nl")[2]["choices"]}
    assert labels["k1"] == "NEW-1 · 5.00 EUR · Niet in Exact-export · adviesprijs · Other · row 3"
    assert labels["k2"] == "OLD-2 · 5.00 EUR · Niet in Exact-export · Other · row 3"
    assert made["fn"]("en")[2]["choices"][0][0].endswith("Missing from Exact export · advisory price · Other · row 3")


# --- the price shown with a task of an article the export lacks: currency and price basis (point 4) ---


def missing_task(tmp_path, csv, monkeypatch, lang="en"):
    """The one task for the article AX-99, which the made-up export lacks, that a made-up list gives in `csv`. The buyer's choice of
    the price column is its second column and a column "Price per" is the basis column, as the buyer can choose a title that the aid would not pick by itself."""
    f = tmp_path / "list.csv"
    f.write_text(csv)
    head = csv.split("\n")[0].split(";")
    chosen = {"item_code": "SKU", "price": head[1]} | ({"basis": "Price per"} if "Price per" in head else {})
    monkeypatch.setattr(r, "auto", lambda titles, filled: chosen)
    checks = demo(tmp_path)(f, lang)[2]["checks"]
    (task,) = [v for v in checks.values() if v["code"] == "AX-99"]
    return task


@pytest.mark.parametrize(
    "csv, nl, en",
    [
        ("SKU;Price;Currency;Price per\nAX-99;28,50;EUR;10\n", "28,50 EUR per 10 stuks", "28.50 EUR per 10 pieces"),
        ("SKU;Price;Currency\nAX-99;28,50;USD\n", "28,50 USD", "28.50 USD"),
        ("SKU;Price\nAX-99;28,50\n", "28,50 (geen valuta op de lijst)", "28.50 (the list names no currency)"),
        (
            "SKU;Price;Currency;Price per\nAX-99;28,50;EUR;per 2,5\n",
            "28,50 EUR (prijs misschien niet per stuk)",
            "28.50 EUR (price may not be per piece)",
        ),
        ("SKU;Price;Currency;Unit\nAX-99;28,50;EUR;doos\n", "28,50 EUR (prijs misschien niet per stuk)", "28.50 EUR (price may not be per piece)"),
        ("SKU;Price per 10 pcs EUR\nAX-99;28,50\n", "28,50 EUR per 10 stuks", "28.50 EUR per 10 pieces"),
        ("SKU;Staffelprijs EUR\nAX-99;28,50\n", "28,50 EUR (prijs misschien niet per stuk)", "28.50 EUR (price may not be per piece)"),
    ],
)
def test_a_task_names_the_currency_and_the_basis_of_the_price(tmp_path, monkeypatch, csv, nl, en):
    """A made-up list with a price per 10, one in USD, one without a currency, one with a basis that cannot be read and one with a
    tier title: the task says the same in both languages from its fields, and never reads as a price per piece when it is not."""
    task = missing_task(tmp_path, csv, monkeypatch)
    assert {"amount", "currency", "basis"} <= set(task)
    assert r.task_price(task, "nl") == nl and r.task_price(task, "en") == en
    assert not {"\u2013", "\u2014"} & set(nl + en)


def test_an_unclear_currency_and_an_old_task_show_as_before():
    """A currency the list names twice is said to be unclear; a task stored before the fields existed shows its price as stored."""
    new = dict(amount="5.00", currency="?", basis="1", price="5,00 ?")
    assert r.task_price(new, "nl") == "5,00 (valuta onduidelijk)" and r.task_price(new, "en") == "5.00 (currency unclear)"
    old = dict(price="5.00 EUR")
    assert r.task_price(old, "nl") == r.task_price(old, "en") == "5.00 EUR"


def test_the_panel_formats_the_price_of_a_task_in_the_language_shown(tmp_path):
    """The panel line of a task with fields follows the language switch; a task without fields keeps its stored price."""
    made = {}

    class Box:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        click = load = select = change = lambda self, *a, **k: None

    class Gr(gradio_stub):
        Column = Row = Markdown = Button = CheckboxGroup = State = Box

        @staticmethod
        def on(**kw):
            made.update(kw)

    base = dict(name="Other", kind="new", where="row 3", file="a.csv", digest="x")
    (tmp_path / "pricelists").mkdir()
    (tmp_path / "pricelists" / "article_checks.json").write_text(
        json.dumps(
            {
                "k1": dict(base, code="NEW-1", price="28.50 EUR", amount="28.50", currency="EUR", basis="10"),
                "k2": dict(base, code="OLD-2", price="5.00 EUR"),
            }
        )
    )
    fake = Box()
    r.panel(Gr, fake, fake, fake, fake, tmp_path)()
    nl = {k: label for label, k in made["fn"]("nl")[2]["choices"]}
    en = {k: label for label, k in made["fn"]("en")[2]["choices"]}
    assert nl["k1"] == "NEW-1 · 28,50 EUR per 10 stuks · Niet in Exact-export · Other · row 3"
    assert en["k1"] == "NEW-1 · 28.50 EUR per 10 pieces · Missing from Exact export · Other · row 3"
    assert nl["k2"] == "OLD-2 · 5.00 EUR · Niet in Exact-export · Other · row 3"


def fresh_read(folder, path, lang="en"):
    """A comparison as the first one after a start of the page makes it: the stored prices are read from the disk, and nothing is
    handed over from the filing of the export."""
    chosen = {} if r.pdf(path) else r.auto(pp.list_titles(path), {})
    return r.inspect_list(path, "Other", pl.stored_prices(folder), {k: v for k, v in chosen.items() if v}, folder, now, lang)


def csv_list(folder, name="list.csv"):
    """A made-up price list of the supplier, which names its two articles by the supplier's own codes."""
    f = folder / name
    f.write_text("SKU;Price\nAX-12;110\nAX-13;12,55\n")
    return f


LEGACY_LINE_EN = "File the export again with Inkoopprijzen opnemen to use the supplier's own codes."


def test_the_codes_of_the_export_are_kept_on_disk_and_the_comparison_needs_nothing_in_memory(tmp_path):
    """A comparison right after a start of the page (nothing but the disk) matches the list's supplier codes to the Exact codes and
    reads the currency of the export, and shows no line about missing codes."""
    demo(tmp_path)
    table, note, state = fresh_read(tmp_path, csv_list(tmp_path))
    rows = {row[0]: row for row in table["data"]}
    assert rows["E11 / AX-12"][1] == "100.00 EUR" and "Higher" in rows["E11 / AX-12"][4] and "Equal" in rows["E12 / AX-13"][4]
    assert LEGACY_LINE_EN not in note
    assert pl.stored_prices(tmp_path)["Other"].codes["E11"] == ("E11", "AX-12", "EUR", "pcs")


def test_storing_prices_anew_replaces_the_codes_and_a_removal_takes_them_away(tmp_path):
    """The codes are written with the supplier's prices and belong to them: the next store of the supplier leaves the earlier
    codes out, a later keep_codes for the earlier prices is refused, and remove_stored takes the codes with the prices."""
    demo(tmp_path)
    first = pl.stored_prices(tmp_path)["Other"]
    assert first.codes is not None and "codes" in json.loads((tmp_path / "exact" / pl.ARTICLES_FILE).read_text(encoding="utf-8"))["suppliers"]["Other"]
    y = tmp_path / "newer.csv"
    y.write_text("Artikel;Artikelcode leverancier;Inkoopprijs\nE11;AX-12;101\nE12;AX-13;12,55\n")
    pl.store_current(tmp_path, y, cols, True, now + timedelta(minutes=1), "Other")
    assert pl.stored_prices(tmp_path)["Other"].codes is None                                  # replaced with the prices
    assert not pl.keep_codes(tmp_path, "Other", first, first.codes)                           # codes of the earlier export: refused
    assert pl.stored_prices(tmp_path)["Other"].codes is None
    assert r.keep_export_codes(tmp_path, y, cols, True, "Other")
    assert pl.stored_prices(tmp_path)["Other"].codes["E11"] == ("E11", "AX-12", "", "")
    assert pl.remove_stored(tmp_path, "Other") == "Other"
    assert "Other" not in pl.stored_prices(tmp_path) and "AX-12" not in (tmp_path / "exact" / pl.ARTICLES_FILE).read_text(encoding="utf-8")


def test_codes_of_an_earlier_export_are_never_used_for_later_prices(tmp_path):
    """After a new store the list's supplier codes no longer match: the comparison is by the Exact code, with the line saying so."""
    demo(tmp_path)
    y = tmp_path / "newer.csv"
    y.write_text("Artikel;Inkoopprijs\nE11;101\nE12;12,55\n")
    pl.store_current(tmp_path, y, cols, True, now + timedelta(minutes=1), "Other")
    table, note, _ = fresh_read(tmp_path, csv_list(tmp_path))
    assert "AX-12" not in " ".join(row[0] for row in table["data"] if "E11" in row[0]) and LEGACY_LINE_EN in note
    assert sorted(row[0] for row in table["data"] if row[1]) == ["E11", "E12"]


def test_prices_stored_before_the_codes_were_kept_are_compared_by_the_exact_code_with_one_line(tmp_path):
    """A store without codes (written before this change) is read, compared by the Exact code alone and says in both languages,
    in one line under the table, how to get the supplier's own codes."""
    path = tmp_path / "exact" / pl.ARTICLES_FILE
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"suppliers": {"Other": {"stored_at": now.isoformat(timespec="seconds"), "file": "old.csv",
                                                       "prices": {"E11": "100.00", "E12": "12.55"}}}}), encoding="utf-8")
    assert pl.stored_prices(tmp_path)["Other"].codes is None
    f = tmp_path / "list.csv"
    f.write_text("SKU;Price\nE11;110\nE12;12,55\nAX-99;1\n")
    table, note, _ = fresh_read(tmp_path, f)
    assert [row[4].split(" · ")[0] for row in table["data"] if row[0] == "E11"] == ["↑ Higher"]
    assert note.count(LEGACY_LINE_EN) == 1 and sum("File the export again" in line for line in note.split("\n")) == 1
    assert "Missing from Exact export" in " ".join(row[4] for row in table["data"] if row[0] == "AX-99")
    _, note_nl, _ = fresh_read(tmp_path, f, "nl")
    assert note_nl.count("Neem de export opnieuw op met Inkoopprijzen opnemen") == 1


def test_a_supplier_without_stored_prices_is_refused_with_its_sentence(tmp_path):
    """Nothing stored for the supplier: the comparison says so, as the tab does, and does not fall back to anything."""
    with pytest.raises(LookupError, match="Other"):
        r.inspect_list(csv_list(tmp_path), "Other", {}, {"item_code": "SKU", "price": "Price"}, tmp_path, now, "nl")


def test_each_task_of_a_missing_article_carries_the_price_of_its_own_row(tmp_path, monkeypatch):
    """A made-up list with three articles the export lacks (other amount, currency and basis each) and a known article last: no task
    takes the amount, currency or basis of the last row."""
    f = tmp_path / "list.csv"
    f.write_text(
        "SKU;Price;Currency;Price per\nAX-97;5,00;USD;1\nAX-98;28,50;EUR;10\nAX-99;7,25;GBP;100\nAX-12;90,00;EUR;1\n"
    )
    monkeypatch.setattr(r, "auto", lambda titles, filled: {"item_code": "SKU", "price": "Price", "basis": "Price per"})
    checks = demo(tmp_path)(f, "en")[2]["checks"]
    got = {v["code"]: (v["amount"], v["currency"], v["basis"]) for v in checks.values() if v["kind"] == "new"}
    assert got == {"AX-97": ("5.00", "USD", "1"), "AX-98": ("28.50", "EUR", "10"), "AX-99": ("7.25", "GBP", "100")}


def test_a_converted_amount_of_the_last_row_never_lands_in_a_task(tmp_path, monkeypatch):
    """The last row is a known article in USD, converted with a rate: the tasks keep their own listed amounts."""
    f = tmp_path / "list.csv"
    f.write_text("SKU;Price;Currency;Price per\nAX-98;28,50;EUR;10\nAX-99;7,25;GBP;100\nAX-12;100,00;USD;1\n")
    monkeypatch.setattr(r, "rates", lambda: ("2026-12-16", {"EUR": D(1), "USD": D("1.0704"), "GBP": D("0.85")}))
    monkeypatch.setattr(r, "auto", lambda titles, filled: {"item_code": "SKU", "price": "Price", "basis": "Price per"})
    checks = demo(tmp_path)(f, "en")[2]["checks"]
    got = {v["code"]: (v["amount"], v["currency"], v["basis"]) for v in checks.values() if v["kind"] == "new"}
    assert got == {"AX-98": ("28.50", "EUR", "10"), "AX-99": ("7.25", "GBP", "100")}


def test_the_view_says_of_each_row_what_can_be_ticked(tmp_path):
    """The view keeps beside its table, row by row and in the same order, what the page needs to draw a tick box in it: the group of the
    row, the article or the task that the box chooses, and its place in the list. Each price to be changed and each task stands in one
    row only, and a task that is on the list already stands in none."""
    show = demo(tmp_path)
    f = tmp_path / "list.csv"
    f.write_text("SKU;Price\nAX-12;104\nAX-99;7\n;8\n", encoding="utf-8")
    table, note, view = show(f, "nl")
    rows = {row[0].split(" / ")[0]: about for row, about in zip(table["data"], view["rows"], strict=True)}
    assert rows["E11"] == {"group": "up", "pick": "E11", "task": "", "place": rows["E11"]["place"], "advisory": False, "paired": False,
                           "price": "", "how": []}                               # a price that stands on the list as it is compared
    assert table["data"][0][-1].endswith(" · " + rows["E11"]["place"]) and rows["E11"]["place"]
    assert (rows["AX-99"]["group"], rows["AX-99"]["pick"]) == ("new", "") and rows["E12"]["pick"] == ""
    assert [row["pick"] for row in view["rows"] if row["pick"]] == list(view["eligible"])
    assert sorted(row["task"] for row in view["rows"] if row["task"]) == sorted(view["checks"]) and view["checks"]
    said = " ".join([*view["notices"], *view["facts"]])
    assert all(line in note for line in (*view["notices"], *view["facts"])) and said
    r.prepare(f, tmp_path, view, [], list(view["checks"]), False, now, "nl")
    again = show(f, "nl")[2]
    assert [row["group"] for row in again["rows"]] == [row["group"] for row in view["rows"]] and not any(row["task"] for row in again["rows"])
