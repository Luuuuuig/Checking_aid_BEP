"""Tests of the case file (aid/review/dossier.py): one case of each state of the made-up set, run through the aid as the page runs it (a case
the aid closed by itself, one with a price within the limits, one that came to the buyer, decided by him, undone, waiting for the supplier,
answered, failed, replaced, a cart), the sentences of each part in Dutch and in English written out here, a folder without a result, a
damaged file and a supplier named "<b>x</b>", and that nothing is written. All files are made up under tmp_path."""
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta
from html import unescape
from pathlib import Path
from typing import NamedTuple

import pytest

from aid.case import Case, load_case, open_case
from aid.comparison import Findings, Flag, Uncompared
from aid.execution import attach_marks, by_hand
from aid.execution.writer import PreparedWriter, WriteLog
from aid.messaging import FileMailer
from aid.madeup.generate import BOLD, Row, Text, pdf_bytes
from aid.pipeline import CaseResult, Deps, ReviewItem, escalate_pending, file_answer, run_case
from aid.po_store import PoStore
from aid.practice import make as m
from aid import tryout
from aid.review import dossier as dossier_module
from aid.review import look, order_blocks, status
from aid.review.app import close_case, decide, undo
from aid.review.close import finish_replaced
from aid.review.dossier import documents, dossier
from aid.review.i18n import STRINGS
from aid.review.intake import append as note_intake
from aid.schema import DocValue
from aid.versioning import VersionChoice
from aid.sources.upload import open_upload_case
from aid.tests.conftest import SETTINGS, deps
from aid.tests.fakes import case_result, entry
from aid.tests.figures_fixture import put_order
from aid.tests.test_p32_together import PO, TWO, confirmed, everything, shown
from aid.tests.test_standard_charges import carriage
from aid.tests.test_unconfirmed import snapshot
from aid.tryout_mark import FIRST_ROW

NOW = datetime(2026, 11, 12, 9, 0)                   # the clock of deps()
LIMITS = SETTINGS.model_copy(update={"authorization_limit": None, "supplier_emails": {"S07": "sales@s07.example.com", "S11": "sales@s11.example.com"}})
NL, EN = STRINGS["nl"], STRINGS["en"]
PRICE = {"price_pct": "2.0", "price_abs": "25.00"}                              # what the decision of a price rule holds of the settings
LEAD = {"lead_time_tolerance_days": 7, "supplier_lead_times": {"S07": 10}}      # and that of a delivery date rule


def at(minutes: float) -> datetime:
    return NOW + timedelta(minutes=minutes)


class Frozen(datetime):
    """The datetime of aid/review/app.py while a test decides: decide() writes the time of the PC's clock, which a test sets here."""
    moment = NOW

    @classmethod
    def now(cls, tz=None):
        return cls.moment


def decided_at(case: Case, item_id: str, choice: str, minutes: float, **more) -> None:
    """The buyer's decision on the item, made at the time `minutes` after NOW."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("aid.review.app.datetime", Frozen)
        Frozen.moment = at(minutes)
        decide(case, item_id, choice, **more)


def text_of(markup: str) -> str:
    """The words of the markup as a browser shows them: a block (heading, paragraph, item) ends the line, a span or strong breaks nothing,
    its escapes are undone and its white space is folded."""
    inline = re.sub(r"</?(?:span|strong)\b[^>]*>", "", markup)
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]*>", " ", inline))).strip()


class World(NamedTuple):
    """The cases of the module: the dependencies of a run (no authorization limit, the writer of the list In Exact invoeren), the folder
    of the cases, the made-up set, the id of each case by its name and the folder of the cases of those that have one of their own (the
    same change that two cases of one folder ask for is one change on the list, so each case that the list tells of has a folder to itself)."""
    d: Deps
    root: Path
    out: Path
    ids: dict[str, str]
    homes: dict[str, Path]

    def home(self, name: str) -> Path:
        return self.homes.get(name, self.root)


def clocked(d: Deps, moment: datetime) -> Deps:
    return d.model_copy(update={"clock": lambda: moment})


def supplier_reply(path: Path, message_id: str, subject: str = "Re: Vraag over orderbevestiging PO 250111",
                   sender: str = "Sales S11 <sales@s11.example.com>") -> Path:
    """A made-up e-mail of the supplier that names the question by its In-Reply-To header, with no Date header, so that its time is the
    time the aid filed it."""
    path.write_bytes(f"From: {sender}\nTo: aid@example.com\nSubject: {subject}\nIn-Reply-To: <{message_id}@example.com>\n\nHet klopt zo.\n".encode())
    return path


@pytest.fixture(scope="module")
def world(tmp_path_factory, madeup_out):
    tmp = tmp_path_factory.mktemp("dossier")
    d = deps(tmp, madeup_out, writer=PreparedWriter(tmp / "cases" / "prepared"), settings=LIMITS)
    root, ids, homes = d.settings.cases_root, {}, {}

    def home(name: str, limit: bool = False) -> Deps:
        """Dependencies with a folder of cases of their own, for the case of this name; with `limit` the authorization limit of the tests."""
        folder = tmp_path_factory.mktemp(f"dossier_{name}")
        own = deps(folder, madeup_out, writer=PreparedWriter(folder / "cases" / "prepared"), settings=LIMITS)
        if limit:
            own = own.model_copy(update={"settings": own.settings.model_copy(update={"authorization_limit": SETTINGS.authorization_limit}),
                                         "store": PoStore(own.store.root, SETTINGS.authorization_limit)})
        homes[name] = own.settings.cases_root
        return own

    def run(name: str, document: str, po: str, minutes: float, mail: bool = False, dd: Deps | None = None):
        """Open the case at the time `minutes` after NOW and run it with the clock at that time; with `mail` a question goes out as a file a
        minute later."""
        base = dd or d
        case = open_upload_case(base.settings.cases_root, [madeup_out / document], po, "confirmation", at(minutes))
        if mail:
            base = base.model_copy(update={"mailer": FileMailer(base.settings.cases_root.parent / "outbox", sender="aid@example.com",
                                                                 clock=lambda: at(minutes + 1))})
        run_case(case, clocked(base, at(minutes)))
        ids[name] = case.case_id
        return case

    run("silent", "MU11_conf.pdf", "250111", 15, mail=True)       # a question that nobody answers within the wait
    assert escalate_pending(root, NOW + timedelta(days=12), d.settings) == [(ids["silent"], "no answer in 3 working days")]
    run("itself", "MU01_conf.pdf", "250101", 0)                    # everything matches: the aid closes it by itself
    run("date", "MU14_conf.pdf", "250114", 2)                      # a delivery date within the lead time plus the tolerance
    run("review", "MU07_conf.pdf", "250107", 3)                    # a price above the threshold: for the buyer
    run("failed", "MU05_conf.pdf", "250105", 4)                    # a scan, which the parser has no template for
    replaced = run("replaced", "MU07_conf.pdf", "250107", 5)
    finish_replaced(replaced, ids["review"], at(6), "nl")
    ids["reading"] = open_upload_case(root, [madeup_out / "MU12_conf.pdf"], "250112", "confirmation", at(7)).case_id    # not run yet
    cart = open_upload_case(root, [madeup_out / "CART02.html"], "250202", "cart", at(8))
    flag = Flag(flag_id="F1", field="quantity", po_line_ids=["1"], doc_line_ids=["1"], po_value=DocValue(value="2", text="2"),
                doc_value=DocValue(value="3", text="3"), detail="different")
    item = ReviewItem(item_id="RI1", finding_id="F1", reason="cart: for the buyer", field="quantity", po_value=flag.po_value, doc_value=flag.doc_value)
    cart.write_step(8, "result", CaseResult(case_id=cart.case_id, status="review", version=None,
                                            findings=Findings(version=None, flags=[flag], matches=[], uncompared=[]), actions=[], write_entries=[],
                                            messages=[], review_items=[item], digest_line="voorcontrole PO 250202: ter beoordeling", supplier="S22"))
    (cart.root / "capture.json").write_text(json.dumps({"host": "shop.example.com"}), encoding="utf-8")
    ids["cart"] = cart.case_id
    run("waiting", "MU11_conf.pdf", "250111", 9, mail=True)        # a question out, no answer yet
    answered = run("answered", "MU11_conf.pdf", "250111", 12, mail=True)
    sent = json.loads((answered.root / "messages" / "sent.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert file_answer(root, supplier_reply(tmp / "answer.eml", sent["message_id"]), at(20)) == answered.case_id
    bounced = run("bounced", "MU11_conf.pdf", "250111", 24, mail=True)
    sent = json.loads((bounced.root / "messages" / "sent.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert file_answer(root, supplier_reply(tmp / "bounce.eml", sent["message_id"], "Undeliverable: Vraag over orderbevestiging PO 250111",
                                            "postmaster@example.com"), at(26)) == bounced.case_id
    run("unsent", "MU11_conf.pdf", "250111", 18)                   # no way to send it: the question is prepared and nothing more
    kept = run("kept", "MU07_conf.pdf", "250107", 50)              # he kept the price of the order
    decided_at(kept, "RI1", "keep", 51)
    assert close_case(kept, clocked(d, at(52))).status == "closed"
    pending = run("pending", "MU07_conf.pdf", "250107", 60)        # he chose and has not closed the case yet
    decided_at(pending, "RI1", "confirm", 61)

    # the cases the list In Exact invoeren tells of: each in a folder of its own
    own = home("within")
    run("within", "MU08_conf.pdf", "250108", 1, dd=own)            # a price 12,50 against 12,70, within 2 percent and 25 euro
    limited = home("approver", limit=True)
    approver = run("approver", "MU07_conf.pdf", "250107", 22, mail=True, dd=limited)    # a price above the threshold on an order above the limit
    decided_at(approver, "RI1", "confirm", 22.5, article_update=True)
    closing = limited.model_copy(update={"mailer": FileMailer(limited.settings.cases_root.parent / "outbox", sender="aid@example.com", clock=lambda: at(24)),
                                         "clock": lambda: at(23)})
    assert close_case(approver, closing).status == "closed"
    own = home("decided")
    decided = run("decided", "MU07_conf.pdf", "250107", 30, dd=own)        # the buyer took the supplier's price over, with the article's, and closed it
    decided_at(decided, "RI1", "confirm", 31, article_update=True)
    assert close_case(decided, clocked(own, at(32))).status == "closed"
    own = home("undone")
    undone = run("undone", "MU07_conf.pdf", "250107", 40, dd=own)          # the same, and then he undid both writes
    decided_at(undone, "RI1", "confirm", 41, article_update=True)
    made = close_case(undone, clocked(own, at(42))).write_entries
    undo(undone, made[0].entry_id, clocked(own, at(43)))
    undo(undone, made[1].entry_id, clocked(own, at(44)))
    own = home("itself_undone")
    itself = run("itself_undone", "MU08_conf.pdf", "250108", 70, dd=own)   # the aid closed it by itself, and the buyer undid its price
    undo(itself, json.loads((itself.root / "write_log.jsonl").read_text(encoding="utf-8").splitlines()[0])["entry_id"], clocked(own, at(71)))
    own = home("put_back")
    put_back = run("put_back", "MU07_conf.pdf", "250107", 90, dd=own)      # he took the price over, entered it in Exact, and then undid it
    decided_at(put_back, "RI1", "confirm", 91)
    price = close_case(put_back, clocked(own, at(92))).write_entries[0]

    def tick(name: str, kind: str, what: str, minutes: float, by: str = "buyer") -> None:
        """The mark of the list In Exact invoeren on the change of this kind that the case asked."""
        prepared = homes[name] / "prepared"
        found, _ = by_hand.changes(prepared)
        change = next(change for change in found if ids[name] in change.case_ids and change.kind == kind and change.rule_id != "undo")
        assert by_hand.mark(prepared, change.ids, what, at(minutes), by=by) > 0

    tick("decided", "po_line_price", "entered", 35)                # ticked by the buyer
    tick("within", "po_line_price", "seen", 37, by="version 2")    # seen in a newer print of the order
    tick("within", "article_price", "dropped", 36)                 # dropped by the buyer
    tick("approver", "po_line_price", "entered", 38, by="exact")   # put into Exact by a route
    tick("approver", "article_price", "seen", 39, by="export")     # seen in an export
    tick("put_back", "po_line_price", "entered", 95)
    undo(put_back, price.entry_id, clocked(own, at(96)))
    return World(d, root, madeup_out, ids, homes)


def said(world: World, name: str, language: str = "nl") -> str:
    """The words of the case file of the case by its name, as a browser shows them."""
    return text_of(dossier(world.home(name), world.ids[name], world.d.settings, language))


def in_order(text: str, *parts: str) -> None:
    """Every part stands in the text, one after the other."""
    found = 0
    for part in parts:
        found = text.find(part, found)
        assert found >= 0, (part, text)
        found += len(part)


def put(tmp_path: Path, name: str = "doc.pdf", content: bytes = b"%PDF-1.4\n", **case) -> tuple[Path, Case]:
    """A case folder under tmp_path/cases for the PO 250107 with a made-up document, opened at NOW; returns the cases root and the case.
    `case` is what open_case is given beside that (kind, found_by, ...)."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / name).write_bytes(content)
    cases = tmp_path / "cases"
    return cases, open_case(cases, case.pop("kind", "confirmation"), [tmp_path / name], case.pop("po", "250107"), NOW, **case)


def flag_of(flag_id: str, field: str, po: str, doc: str, line: str = "1") -> dict:
    """A flag as the audit record holds it in the findings of a decision."""
    return {"flag_id": flag_id, "field": field, "po_line_ids": [line], "doc_line_ids": [line], "detail": "different",
            "po_value": {"value": po, "text": po}, "doc_value": {"value": doc, "text": doc}}


def made_up(tmp_path: Path, rule: str, reason: str, flag: dict, threshold: dict, setting: str | None = None, base: str | None = None,
            supplier: str = "S07") -> tuple[Path, str]:
    """A case closed by itself, made up by hand: its step 06 holds one automatic action of the rule with the reason and its audit record the
    decision of it with the flag, as the pipeline writes them. Returns the cases root and the case id."""
    cases, case = put(tmp_path)
    action = {"route": "AUTO", "rule_id": rule, "finding_ids": [flag["flag_id"]], "ops": [], "message": None, "reason": reason, "base_rule_id": base}
    if setting is not None:
        action["setting"] = setting
    decision = {"rule_id": rule, "threshold": threshold, "result": "AUTO", "inputs": {"finding_ids": [flag["flag_id"]], "findings": [flag], "context": {}}}
    case.write_step(6, "route", {"context": {"supplier": supplier}, "actions": [action]})
    case.write_step(8, "result", case_result(case.case_id, "closed", supplier=supplier))
    (case.root / "audit.json").write_text(json.dumps({"decisions": [decision]}), encoding="utf-8")
    return cases, case.case_id


def review_case(tmp_path: Path, items: list[ReviewItem], findings: Findings | None = None, status: str = "review") -> tuple[Path, str]:
    """A case with a result of this status that holds these review items, made up by hand; the cases root and the case id."""
    cases, case = put(tmp_path)
    result = case_result(case.case_id, status, supplier="S07").model_copy(update={"review_items": items, "findings": findings})
    case.write_step(8, "result", result)
    return cases, case.case_id


def item_of(item_id: str, reason: str, field: str | None, po: str | None, doc: str | None, finding_id: str | None = "F1") -> ReviewItem:
    return ReviewItem(item_id=item_id, finding_id=finding_id, reason=reason, field=field,
                      po_value=DocValue(value=po, text=po) if po is not None else None, doc_value=DocValue(value=doc, text=doc) if doc is not None else None)


# --- the head ---

def test_the_head_of_a_case_the_aid_closed_by_itself(world):
    assert said(world, "itself").startswith("Inkooporder 250101 S01, 12-11-2026 om 09:00, Vanzelf afgesloten ")
    assert said(world, "itself", "en").startswith("Purchase order 250101 S01, 12-11-2026 at 09:00, Closed by itself ")


def test_the_case_file_is_a_block_with_a_title_a_lead_and_parts(world):
    markup = dossier(world.home("itself"), world.ids["itself"], world.d.settings, "nl")
    assert markup.startswith('<div class="ia-dossier"><h2 class="ia-dossier-title">Inkooporder 250101</h2><p class="ia-state ia-dossier-state">')
    assert markup.count('<div class="ia-dossier-parts">') == 1 and markup.count("<div") == markup.count("</div>") == 2    # the parts scroll together
    assert markup.endswith("</div>") and re.findall(r"<h3>(.*?)</h3>", markup)[0] == "Waarom de assistent het zelf afsloot"
    assert '<section class="ia-dossier-part"><h3>Waarom de assistent het zelf afsloot</h3><p>Alles viel binnen uw regels.</p></section>' in markup


def test_the_head_names_the_version_a_case_was_compared_with_when_the_order_has_more_than_one(tmp_path):
    cases, case = put(tmp_path)
    settings = LIMITS.model_copy(update={"po_store_root": tmp_path / "store"})
    version = put_order(tmp_path / "store", "250107", "S07")
    case.write_step(1, "po_versions", {"po_number": "250107", "versions": [version.model_dump(mode="json")]})
    case.write_step(8, "result", case_result(case.case_id, "review", supplier="S07").model_copy(
        update={"version": VersionChoice(version=1, method="reference", reason="", confidence=1.0)}))
    head = lambda: text_of(dossier(cases, case.case_id, settings, "nl"))
    assert "Vergeleken met versie" not in head()                                         # the order has one version
    second = tmp_path / "store" / "250107" / "v2" / "po.json"
    second.parent.mkdir()
    second.write_text(version.model_copy(update={"version": 2}).model_dump_json(), encoding="utf-8")
    assert "Ter beoordeling Vergeleken met versie 1 van de inkooporder." in head()
    assert "Compared with version 1 of the purchase order." in text_of(dossier(cases, case.case_id, settings, "en"))


@pytest.mark.parametrize("intake, words_nl, words_en", [
    (("20261112T080000_0123456789ab.eml/MU01_conf.pdf", "case"), "Het kwam binnen via het postvak.", "It came in through the mailbox."),
    (("MU01_conf.pdf", "case"), "Het kwam binnen via de map die de assistent bewaakt.", "It came in through the folder the assistant watches."),
    (("Orderbevestiging.eml/MU01_conf.pdf", "guess"), "Het kwam binnen via de map die de assistent bewaakt.",
     "It came in through the folder the assistant watches."),
    (("MU01_conf.pdf", "recheck_manual"), "U hebt de zaak zelf opnieuw laten controleren.", "You had the case checked again yourself."),
    (("MU01_conf.pdf", "recheck"), "De assistent controleerde de zaak opnieuw, omdat de inkooporder inmiddels binnen was.",
     "The assistant checked the case again, because the purchase order had come in by then."),
])
def test_how_a_case_came(tmp_path, intake, words_nl, words_en):
    cases, case = put(tmp_path)
    note_intake(cases, [(intake[0], intake[1], case.case_id), ("other.pdf", "case", "250199_20261112T090000")], NOW)
    assert f"Inkooporder 250107 12-11-2026 om 09:00, Wordt gelezen {words_nl} " in text_of(dossier(cases, case.case_id, LIMITS, "nl"))
    assert f"Purchase order 250107 12-11-2026 at 09:00, Being read {words_en} " in text_of(dossier(cases, case.case_id, LIMITS, "en"))


def test_a_document_the_buyer_placed_on_an_order_says_so(tmp_path):
    cases, case = put(tmp_path, found_by="buyer")
    note_intake(cases, [("doc.pdf", "case", case.case_id)], NOW)
    nl = text_of(dossier(cases, case.case_id, LIMITS, "nl"))
    assert "U hebt het document zelf bij deze inkooporder gezet." in nl and "Het kwam binnen via" not in nl
    assert "You placed the document on this purchase order yourself." in text_of(dossier(cases, case.case_id, LIMITS, "en"))


def test_a_case_that_came_no_way_the_aid_knows_says_nothing_of_it(world):
    assert "Het kwam binnen" not in said(world, "itself") and "It came in" not in said(world, "itself", "en")
    assert 'class="ia-dossier-lead"' not in dossier(world.home("itself"), world.ids["itself"], world.d.settings, "nl")


def test_a_cart_came_through_the_pre_check(world):
    assert said(world, "cart").startswith("Inkooporder 250202 S22, 12-11-2026 om 09:08, Ter beoordeling "
                                         "Het kwam binnen via de voorcontrole in de browser. ")
    assert said(world, "cart", "en").startswith("Purchase order 250202 S22, 12-11-2026 at 09:08, For review "
                                               "It came in through the pre-check in the browser. ")


def test_a_cart_that_was_given_by_hand_and_not_captured_says_nothing_of_how_it_came(tmp_path):
    cases, case = put(tmp_path, "cart.html", b"<html></html>", kind="cart")
    assert "Het kwam binnen" not in text_of(dossier(cases, case.case_id, LIMITS, "nl"))


def test_a_trial_says_so(tmp_path):
    cases, case = put(tmp_path, "PROEF orderbevestiging 250107.pdf", pdf_bytes([[Row([Text(0, FIRST_ROW, BOLD, 14)])]], "made-up try-out"))
    assert "Wordt gelezen Dit is een proefdocument." in text_of(dossier(cases, case.case_id, LIMITS, "nl"))
    assert "Being read This is a try-out document." in text_of(dossier(cases, case.case_id, LIMITS, "en"))


def test_a_case_without_a_result_is_being_read(world):
    assert said(world, "reading") == "Inkooporder 250112 12-11-2026 om 09:07, Wordt gelezen Documenten MU12_conf.pdf: 1 pagina"
    assert said(world, "reading", "en") == "Purchase order 250112 12-11-2026 at 09:07, Being read Documents MU12_conf.pdf: 1 page"


def test_a_replaced_case_says_by_what_and_when(world):
    assert said(world, "replaced").startswith("Inkooporder 250107 12-11-2026 om 09:05, Vervangen door een nieuwe zaak "
                                              "Op 12-11-2026 om 09:06 is deze zaak vervangen door een nieuwe zaak. De nieuwe zaak kwam binnen op 12-11-2026 om 09:03.")
    assert said(world, "replaced", "en").startswith("Purchase order 250107 12-11-2026 at 09:05, Replaced by a new case "
                                                    "On 12-11-2026 at 09:06 this case was replaced by a new case. The new case came in on 12-11-2026 at 09:03.")
    in_order(said(world, "replaced"), "Waarom het naar u kwam", "Prijsverschil boven de drempel (regel 1):")      # as for the case it was
    in_order(said(world, "replaced", "en"), "Why it came to you", "(line 1):")


def test_a_replaced_case_whose_new_case_is_gone_says_only_that_it_was_replaced(world, tmp_path):
    cases, case = put(tmp_path)
    case.write_step(8, "result", case_result(case.case_id, "closed"))
    finish_replaced(case, "250107_20261112T099999", at(1), "nl")
    assert "Op 12-11-2026 om 09:01 is deze zaak vervangen door een nieuwe zaak." in text_of(dossier(cases, case.case_id, LIMITS, "nl"))
    assert "kwam binnen op" not in text_of(dossier(cases, case.case_id, LIMITS, "nl")).partition("vervangen")[2]


def test_a_case_of_the_capture_server_marked_as_replaced_says_so(tmp_path):
    cases, case = put(tmp_path, "doc.html", b"<html></html>", kind="cart")
    case.write_step(8, "result", case_result(case.case_id, "review", supplier="S22"))
    (case.root / "capture.json").write_text(json.dumps({"host": "shop.example.com", "replaced_by": "250202_20261112T091000"}), encoding="utf-8")
    assert "12-11-2026 om 09:00, Vervangen door een nieuwe zaak" in text_of(dossier(cases, case.case_id, LIMITS, "nl"))
    assert "12-11-2026 at 09:00, Replaced by a new case" in text_of(dossier(cases, case.case_id, LIMITS, "en"))


# --- why it came to the buyer, or why the aid closed it by itself ---

def test_a_case_with_everything_within_the_rules(world):
    assert said(world, "itself").startswith("Inkooporder 250101 S01, 12-11-2026 om 09:00, Vanzelf afgesloten "
                                            "Waarom de assistent het zelf afsloot Alles viel binnen uw regels.")
    assert said(world, "itself", "en").startswith("Purchase order 250101 S01, 12-11-2026 at 09:00, Closed by itself "
                                                  "Why the assistant closed it itself Everything was within your rules.")
    assert "Waarom het naar u kwam" not in said(world, "itself") and "Why it came to you" not in said(world, "itself", "en")


def test_a_price_within_the_threshold_with_the_values_and_the_limits_that_held(world):
    in_order(said(world, "within"), "Waarom de assistent het zelf afsloot", "Alles viel binnen uw regels.",
             "Prijs binnen uw drempel (2% en 25,00 euro): 12,50 werd 12,70, dat is 1,6% meer.")
    in_order(said(world, "within", "en"), "Why the assistant closed it itself", "Everything was within your rules.",
             "Price within your threshold (2% and 25.00 euro): 12.50 became 12.70, which is 1.6% more.")


def test_the_limits_that_held_then_are_those_of_the_decision_and_not_of_the_settings(world):
    other = world.d.settings.model_copy(update={"price_pct": "9.0", "price_abs": "99.00"})
    assert "(2% en 25,00 euro)" in text_of(dossier(world.home("within"), world.ids["within"], other, "nl"))


def test_a_delivery_date_within_the_lead_time_and_the_tolerance(world):
    assert ("Leverdatum binnen de levertijd van 10 dagen en de marge van 7 dagen: 16-11-2026 werd week 48 (2026): 23-11-2026 t/m 27-11-2026."
            in said(world, "date"))
    assert ("Delivery date within the lead time of 10 days and the margin of 7 days: 16-11-2026 became week 48 (2026): 23-11-2026 to 27-11-2026."
            in said(world, "date", "en"))


@pytest.mark.parametrize("rule, reason, flag, threshold, setting, base, sentence_nl, sentence_en", [
    ("R04", "price within threshold", flag_of("F1", "price", "12.50", "12.30"), PRICE, None, None,
     "Prijs binnen uw drempel (2% en 25,00 euro): 12,50 werd 12,30, dat is 1,6% minder.",
     "Price within your threshold (2% and 25.00 euro): 12.50 became 12.30, which is 1.6% less."),
    ("R04", "price within threshold; article price not changed for this supplier", flag_of("F1", "price", "12.50", "12.70"),
     {**PRICE, "price_taken_over_suppliers": ["S07"]}, "price_taken_over_suppliers", None,
     "Prijs binnen uw drempel (2% en 25,00 euro): 12,50 werd 12,70, dat is 1,6% meer.",
     "Price within your threshold (2% and 25.00 euro): 12.50 became 12.70, which is 1.6% more."),
    ("R04", "price taken over: no threshold for this supplier; article price not changed for this supplier", flag_of("F1", "price", "12.50", "14.00"),
     {**PRICE, "price_taken_over_suppliers": ["S07"]}, "price_taken_over_suppliers", None,
     "Prijs overgenomen: voor deze leverancier geldt geen drempel. 12,50 werd 14,00, dat is 12,0% meer.",
     "Price taken over: there is no threshold for this supplier. 12.50 became 14.00, which is 12.0% more."),
    ("R10", "re-approval requested; R04 price within threshold", flag_of("F1", "price", "100.00", "100.50"),
     {**PRICE, "authorization_limit": "set"}, None, "R04",
     "Prijs binnen uw drempel (2% en 25,00 euro): 100,00 werd 100,50, dat is 0,5% meer.",
     "Price within your threshold (2% and 25.00 euro): 100.00 became 100.50, which is 0.5% more."),
    ("R04", "price within threshold", flag_of("F1", "price", "12.50", "12.60"), {"price_pct": "2.5", "price_abs": "0.50"}, None, None,
     "Prijs binnen uw drempel (2,5% en 0,50 euro): 12,50 werd 12,60, dat is 0,8% meer.",
     "Price within your threshold (2.5% and 0.50 euro): 12.50 became 12.60, which is 0.8% more."),
    ("R02", "delivery date within the lead time plus the tolerance", flag_of("F1", "delivery_date", "2026-11-16", "2026-11-18"), LEAD, None, None,
     "Leverdatum binnen de levertijd van 10 dagen en de marge van 7 dagen: 16-11-2026 werd 18-11-2026.",
     "Delivery date within the lead time of 10 days and the margin of 7 days: 16-11-2026 became 18-11-2026."),
    ("R02", "delivery date earlier than the PO date", flag_of("F1", "delivery_date", "2026-11-16", "2026-11-12"), LEAD, None, None,
     "Leverdatum eerder dan besteld: 16-11-2026 werd 12-11-2026.", "Delivery date earlier than ordered: 16-11-2026 became 12-11-2026."),
    ("R02", "delivery date taken over: always take over the supplier's date", flag_of("F1", "delivery_date", "2026-11-16", "2026-11-30"),
     {**LEAD, "always_take_delivery_date": True}, "always_take_delivery_date", None,
     "Leverdatum overgenomen: u hebt ingesteld dat de assistent de datum van de leverancier altijd overneemt. 16-11-2026 werd 30-11-2026.",
     "Delivery date taken over: you set the assistant to always take over the supplier's date. 16-11-2026 became 30-11-2026."),
    ("R08", "required information not needed for this supplier", flag_of("F1", "required_info", "FCA", ""),
     {"messages_off_suppliers": [], "incoterm_not_needed_suppliers": ["S07"]}, "incoterm_not_needed_suppliers", None,
     "Vereiste informatie ontbrak op het document: voor deze leverancier is dat niet nodig.",
     "Required information was missing on the document: this is not needed for this supplier."),
    ("R04", "a reason of a later version", flag_of("F1", "price", "12.50", "12.70"), PRICE, None, None,
     "De assistent nam dit zelf over binnen uw regels.", "The assistant took this over by itself, within your rules."),
])
def test_each_difference_the_aid_took_over_in_the_words_of_the_rule(tmp_path, rule, reason, flag, threshold, setting, base, sentence_nl, sentence_en):
    cases, case_id = made_up(tmp_path, rule, reason, flag, threshold, setting, base)
    nl, en = text_of(dossier(cases, case_id, LIMITS, "nl")), text_of(dossier(cases, case_id, LIMITS, "en"))
    assert f"Alles viel binnen uw regels. {sentence_nl}" in nl and f"Everything was within your rules. {sentence_en}" in en
    assert not re.search(r"\bR\d\d\b|price_|_suppliers|within threshold|\bPO\b", nl + en)       # no rule number, no word of the code


def test_the_decisions_of_the_audit_record_are_read_when_step_06_cannot_be_read(tmp_path):
    cases, case_id = made_up(tmp_path, "R04", "price within threshold", flag_of("F1", "price", "12.50", "12.70"), PRICE)
    (cases / case_id / "steps" / "06_route.json").write_text("{", encoding="utf-8")
    assert "Prijs binnen uw drempel (2% en 25,00 euro): 12,50 werd 12,70, dat is 1,6% meer." in text_of(dossier(cases, case_id, LIMITS, "nl"))
    (cases / case_id / "steps" / "06_route.json").unlink()
    assert "Prijs binnen uw drempel (2% en 25,00 euro): 12,50 werd 12,70, dat is 1,6% meer." in text_of(dossier(cases, case_id, LIMITS, "nl"))


def test_a_case_that_came_to_the_buyer_says_why_with_the_two_values(world):
    in_order(said(world, "review"), ", Ter beoordeling ", "Waarom het naar u kwam",
             "Prijsverschil boven de drempel (regel 1): op de inkooporder staat 12,50, de leverancier bevestigt 14,00.")
    in_order(said(world, "review", "en"), ", For review ", "Why it came to you",
             "Price difference above the threshold (line 1): the purchase order says 12.50, the supplier confirms 14.00.")
    assert "Waarom de assistent het zelf afsloot" not in said(world, "review") and "closed it itself" not in said(world, "review", "en")


def test_a_cart_says_why_it_came_to_the_buyer(world):
    assert "Winkelwagen: voor de inkoper (regel 1): op de inkooporder staat 2, in de winkelwagen staat 3." in said(world, "cart")
    assert "Cart: for the buyer (line 1): the purchase order says 2, the cart holds 3." in said(world, "cart", "en")


def test_the_case_file_of_a_cart_speaks_of_the_cart_and_never_of_a_confirmation(tmp_path):
    cases, case = put(tmp_path, name="cart.html", content=b"<html></html>", kind="cart")
    values = {"price": ("12.50", "14.00"), "line_presence": (None, "KM-2")}       # as the comparison puts them in the findings of a cart
    flags = [Flag(flag_id=f"F{n}", field=field, po_line_ids=po, doc_line_ids=["1"], detail="different",
                  po_value=DocValue(value=values[field][0], text=values[field][0]) if values[field][0] else None,
                  doc_value=DocValue(value=values[field][1], text=values[field][1]))
             for n, (field, po) in enumerate((("price", ["1"]), ("price", ["2"]), ("line_presence", [])), 1)]
    items = [item_of("RI1", "cart: for the buyer", "price", "12.50", "14.00", "F1"), item_of("RI2", "cart: for the buyer", "price", "2.00", "2.50", "F2"),
             item_of("RI3", OTHER_ORDER, "line_presence", None, "KM-2", "F3"), item_of("RI4", "reading incomplete: 2", None, None, None, None)]
    result = case_result(case.case_id, "review", supplier="S07").model_copy(update={"review_items": items,
                                                                                     "findings": Findings(version=1, flags=flags, matches=[], uncompared=[])})
    case.write_step(8, "result", result)
    decided_at(case, "RI1", "confirm", 5)
    decided_at(case, "RI2", "confirm", 6, article_update=True)
    nl, en = text_of(dossier(cases, case.case_id, LIMITS, "nl")), text_of(dossier(cases, case.case_id, LIMITS, "en"))
    in_order(nl, "Winkelwagen: voor de inkoper:", "Regel 1: op de inkooporder staat 12,50, in de winkelwagen staat 14,00.",
             "Regel 2: op de inkooporder staat 2,00, in de winkelwagen staat 2,50.",
             "De winkelwagen noemt een ander inkoopordernummer (999999) dan dat van deze zaak (250107). De assistent bereidde niets voor: "
             "kijk na of dit de goede inkooporder is.", "Regel 1: in de winkelwagen staat KM-2.",
             "De lezing van de winkelwagen is onvolledig. Regels die erin staan maar in de lezing ontbreken: 2. De assistent bereidde niets voor: "
             "controleer de winkelwagen zelf.",
             "op 12-11-2026 om 09:05 nam u de waarde uit de winkelwagen over.",
             "op 12-11-2026 om 09:06 nam u de waarde uit de winkelwagen over en paste u ook de artikelprijs aan.")
    in_order(en, "Cart: for the buyer:", "Line 1: the purchase order says 12.50, the cart holds 14.00.",
             "Line 2: the purchase order says 2.00, the cart holds 2.50.",
             "The cart names another purchase order (999999) than the one of this case (250107). The assistant prepared nothing: check that this "
             "is the right purchase order.", "Line 1: the cart holds KM-2.",
             "The reading of the cart is incomplete. Lines that stand in it but are missing in the reading: 2. The assistant prepared nothing: "
             "check the cart yourself.",
             "on 12-11-2026 at 09:05 you took over the value of the cart.",
             "on 12-11-2026 at 09:06 you took over the value of the cart and also updated the article price.")
    assert "bevestig" not in nl.lower() and "leverancier" not in nl.lower()
    assert "confirm" not in en.lower() and "supplier" not in en.lower()


def test_the_values_of_a_reason_in_the_form_of_the_page(tmp_path):
    flags = [Flag(flag_id=f"F{n}", field=field, po_line_ids=lines, doc_line_ids=["1"], po_value=None, doc_value=None, detail="different")
             for n, (field, lines) in enumerate((("delivery_date", ["2"]), ("quantity", ["1", "3"]), ("unit", ["1"]), ("price", ["1"])), 1)]
    items = [item_of("RI1", "no lead time known for the supplier", "delivery_date", "2026-11-16", "2026-W48", "F1"),
             item_of("RI2", "different", "quantity", "10", None, "F2"),
             item_of("RI3", "missing on the document", "unit", None, "pc", "F3"),
             item_of("RI4", "different", "price", None, None, "F4"),
             item_of("RI5", "a reason without a label", None, None, None, None)]
    cases, case_id = review_case(tmp_path, items, Findings(version=1, flags=flags, matches=[], uncompared=[]))
    nl, en = text_of(dossier(cases, case_id, LIMITS, "nl")), text_of(dossier(cases, case_id, LIMITS, "en"))
    in_order(nl, "Geen levertijd bekend voor de leverancier (regel 2): op de inkooporder staat 16-11-2026, de leverancier bevestigt week 48 (2026): "
                 "23-11-2026 t/m 27-11-2026.", "Verschil:", "Regel 1, 3: op de inkooporder staat 10.", "Regel 1.",
             "Ontbreekt op het document (regel 1): de leverancier bevestigt st.", "Andere reden.")
    in_order(en, "No lead time known for the supplier (line 2): the purchase order says 16-11-2026, the supplier confirms week 48 (2026): "
                 "23-11-2026 to 27-11-2026.", "Different:", "Line 1, 3: the purchase order says 10.", "Line 1.",
             "Missing on the document (line 1): the supplier confirms pc.", "Another reason.")
    assert "a reason without a label" not in nl + en


OTHER_ORDER = "document names another order: 999999|250107"
OTHER_NL = ("Op de orderbevestiging staat een ander inkoopordernummer (999999) dan dat van deze zaak (250107). De assistent vroeg de leverancier "
            "niets en schrijft bij deze order niets, ook niet bij het afsluiten. Hoort het document bij de andere order, verwerk het dan zelf in Exact "
            "bij die order.")
OTHER_EN = ("The confirmation names another purchase order (999999) than the one of this case (250107). The assistant asked the supplier nothing "
            "and writes nothing for this order, also not at the close. If the document belongs to the other order, enter it in Exact for that order "
            "yourself.")


def test_a_reason_stands_once_with_a_line_for_each_of_its_points(tmp_path):
    flags = [Flag(flag_id=f"F{n}", field=field, po_line_ids=po, doc_line_ids=doc, po_value=None, doc_value=None, detail="different")
             for n, (field, po, doc) in enumerate((("line_presence", ["1"], []), ("line_presence", [], ["1"]), ("line_presence", [], ["2"]),
                                                   ("price", ["1"], ["1"]), ("price", ["2"], ["2"]), ("quantity", ["3"], ["3"])), 1)]
    items = [item_of("RI1", OTHER_ORDER, "line_presence", "KM-1", None, "F1"), item_of("RI2", OTHER_ORDER, "line_presence", None, "KM-2", "F2"),
             item_of("RI3", OTHER_ORDER, "line_presence", None, "KM-3", "F3"), item_of("RI4", "price above threshold", "price", "12.50", "14.00", "F4"),
             item_of("RI5", "price above threshold", "price", "2.00", "2.50", "F5"), item_of("RI6", "new supplier", "quantity", "1", "2", "F6"),
             item_of("RI7", "no reply within the wait time", None, None, None, None)]
    cases, case_id = review_case(tmp_path, items, Findings(version=1, flags=flags, matches=[], uncompared=[]))
    page = dossier(cases, case_id, LIMITS, "nl")
    nl, en = text_of(page), text_of(dossier(cases, case_id, LIMITS, "en"))
    in_order(nl, "Waarom het naar u kwam " + OTHER_NL, "Regel 1: op de inkooporder staat KM-1.", "Regel 1: de leverancier bevestigt KM-2.",
             "Regel 2: de leverancier bevestigt KM-3.", "Prijsverschil boven de drempel:",
             "Regel 1: op de inkooporder staat 12,50, de leverancier bevestigt 14,00.",
             "Regel 2: op de inkooporder staat 2,00, de leverancier bevestigt 2,50.",
             "Nieuwe leverancier (regel 3): op de inkooporder staat 1, de leverancier bevestigt 2.")
    in_order(en, "Why it came to you " + OTHER_EN, "Line 1: the purchase order says KM-1.", "Line 1: the supplier confirms KM-2.",
             "Line 2: the supplier confirms KM-3.", "Price difference above the threshold:",
             "Line 1: the purchase order says 12.50, the supplier confirms 14.00.", "Line 2: the purchase order says 2.00, the supplier confirms 2.50.",
             "New supplier (line 3): the purchase order says 1, the supplier confirms 2.")
    assert nl.count("verwerk het dan zelf in Exact bij die order.") == 1 and nl.count("Prijsverschil boven de drempel") == 1
    assert ". (regel" not in nl and ". (line" not in en and ".." not in nl + en
    assert page.split("<h3>Documenten</h3>")[0].count("<ul") == 3             # the list, and one under each of the two reasons with lines


def test_a_reason_that_is_a_sentence_stands_alone_and_its_point_is_named_by_its_field(tmp_path):
    flags = [Flag(flag_id="F1", field="line_presence", po_line_ids=["1"], doc_line_ids=[], po_value=None, doc_value=None, detail="different")]
    items = [item_of("RI1", OTHER_ORDER, "line_presence", "KM-1", None, "F1"), item_of("RI2", "sentence addressed to a program", None, None, None, None)]
    cases, case_id = review_case(tmp_path, items, Findings(version=1, flags=flags, matches=[], uncompared=[]))
    nl = text_of(dossier(cases, case_id, LIMITS, "nl"))
    assert f"{OTHER_NL} Regel 1: op de inkooporder staat KM-1." in nl
    assert "controleer de orderbevestiging zelf. " in nl and "zelf.." not in nl
    decided_at(load_case(cases, case_id), "RI1", "keep", 5)
    decided_at(load_case(cases, case_id), "RI2", "keep", 6)
    nl, en = text_of(dossier(cases, case_id, LIMITS, "nl")), text_of(dossier(cases, case_id, LIMITS, "en"))
    in_order(nl, "Wat u besloot", "Regel aanwezig (regel 1): op 12-11-2026 om 09:05 hield u de waarde van de inkooporder.",
             "Op 12-11-2026 om 09:06 vinkte u een punt over de hele zaak af.")
    in_order(en, "What you decided", "Line present (line 1): on 12-11-2026 at 09:05 you kept the value of the purchase order.",
             "On 12-11-2026 at 09:06 you ticked off a point about the whole case.")
    assert nl.count("controleer de orderbevestiging zelf.") == 1 and ". (regel" not in nl


# --- what the buyer chose where the close writes nothing ---

def nothing_written_case(tmp_path: Path) -> tuple[Path, str]:
    """A case for the buyer with a missing incoterm, another unit on line 1 and, for that unit, the price and the quantity of line 1 that
    could not be compared."""
    flags = [Flag(flag_id="F1", field="required_info", po_line_ids=[], doc_line_ids=[], po_value=DocValue(value="DAP", text="DAP"),
                  doc_value=None, detail="missing on the document"),
             Flag(flag_id="F2", field="unit", po_line_ids=["1"], doc_line_ids=["1"], po_value=DocValue(value="pc", text="st"),
                  doc_value=DocValue(value="m", text="m"), detail="different")]
    uncompared = [Uncompared(field=field, po_line_ids=["1"], doc_line_ids=["1"], reason="unknown unit conversion") for field in ("price", "quantity")]
    items = [item_of("RI1", "messages off for this supplier", "required_info", "DAP", None, "F1"),
             item_of("RI2", "messages off for this supplier", "unit", "pc", "m", "F2"),
             item_of("RI3", "unknown unit conversion", "price", None, None, "U1"),
             item_of("RI4", "unknown unit conversion", "quantity", None, None, "U2")]
    return review_case(tmp_path, items, Findings(version=1, flags=flags, matches=[], uncompared=uncompared))


def test_a_take_over_that_writes_nothing_is_not_told_as_taken_over_and_names_the_field(tmp_path):
    cases, case_id = nothing_written_case(tmp_path)
    for item_id in ("RI1", "RI2", "RI3", "RI4"):
        decided_at(load_case(cases, case_id), item_id, "confirm", 5)
    nl, en = text_of(dossier(cases, case_id, LIMITS, "nl")), text_of(dossier(cases, case_id, LIMITS, "en"))
    off = "De assistent stuurt deze leverancier uit zichzelf geen vragen"
    in_order(nl, "Wat u besloot", f"{off} (leveringsconditie): op 12-11-2026 om 09:05 zag u dit.",
             f"{off} (eenheid, regel 1): op 12-11-2026 om 09:05 koos u Overnemen; de assistent zette niets klaar.",
             "Omrekening van de eenheid onbekend (prijs, regel 1): op 12-11-2026 om 09:05 koos u Overnemen; de assistent zette niets klaar.",
             "Omrekening van de eenheid onbekend (aantal, regel 1): op 12-11-2026 om 09:05 koos u Overnemen; de assistent zette niets klaar.")
    in_order(en, "What you decided", "(delivery terms): on 12-11-2026 at 09:05 you saw this.",
             "(unit, line 1): on 12-11-2026 at 09:05 you chose Take over; the assistant prepared nothing.",
             "(price, line 1): on 12-11-2026 at 09:05 you chose Take over; the assistant prepared nothing.",
             "(quantity, line 1): on 12-11-2026 at 09:05 you chose Take over; the assistant prepared nothing.")
    assert "nam u de waarde van de leverancier over" not in nl and "Dit is nog niet uitgevoerd." not in nl
    assert "you took over" not in en and "This has not been carried out yet." not in en


def test_two_points_of_one_line_that_would_read_the_same_name_their_fields(tmp_path):
    cases, case_id = nothing_written_case(tmp_path)
    decided_at(load_case(cases, case_id), "RI3", "keep", 5)
    decided_at(load_case(cases, case_id), "RI4", "keep", 6)
    in_order(text_of(dossier(cases, case_id, LIMITS, "nl")),
             "Omrekening van de eenheid onbekend (prijs, regel 1): op 12-11-2026 om 09:05 hield u de waarde van de inkooporder.",
             "Omrekening van de eenheid onbekend (aantal, regel 1): op 12-11-2026 om 09:06 hield u de waarde van de inkooporder.")


def test_a_take_over_of_a_closed_case_is_told_by_what_the_close_wrote(tmp_path):
    flags = [Flag(flag_id="F1", field="price", po_line_ids=["1"], doc_line_ids=["1"], po_value=DocValue(value="12.50", text="12,50"),
                  doc_value=DocValue(value="14.00", text="14,00"), detail="different")]
    cases, case_id = review_case(tmp_path, [item_of("RI1", "price above threshold", "price", "12.50", "14.00", "F1")],
                                 Findings(version=1, flags=flags, matches=[], uncompared=[]))
    case = load_case(cases, case_id)
    decided_at(case, "RI1", "confirm", 5)
    chosen = dossier_module._decision_log(case)[0]["RI1"]
    record = {"action": "close", "status": "closed", "at": "2026-11-12T09:06:00", "carried_out": {"RI1": chosen}, "write_entries": []}

    def told(*writes: dict) -> str:
        (case.root / "steps" / "09_close.json").write_text(json.dumps({"records": [record | {"write_entries": list(writes)}]}), encoding="utf-8")
        return text_of(dossier(cases, case_id, LIMITS, "nl"))

    assert "(prijs, regel 1): op 12-11-2026 om 09:05 koos u Overnemen; de assistent zette niets klaar." in told()
    row = {"status": "prepared", "evidence": {"item_id": "RI1"}, "op": {"kind": "po_line_price", "line_id": "1", "old_value": "12.50",
                                                                           "new_value": "14.00"}}
    assert "Prijsverschil boven de drempel (regel 1): op 12-11-2026 om 09:05 nam u de waarde van de leverancier over." in told(row)


# --- delivery terms that the confirmation leaves out ---

def terms_flag(flag_id: str = "F1") -> Flag:
    return Flag(flag_id=flag_id, field="required_info", po_line_ids=[], doc_line_ids=[], po_value=DocValue(value="DAP", text="DAP"), doc_value=None,
                detail="missing on the document")


NO_TERMS = "Leveringsconditie: op de inkooporder staat DAP, de bevestiging noemt er geen."
OFF = "De assistent stuurt deze leverancier uit zichzelf geen vragen"


def test_delivery_terms_that_the_confirmation_leaves_out_are_said_in_those_words(tmp_path):
    items = [item_of("RI1", "messages off for this supplier", "required_info", "DAP", None, "F1")]
    cases, case_id = review_case(tmp_path, items, Findings(version=1, flags=[terms_flag()], matches=[], uncompared=[]))
    assert f"Waarom het naar u kwam {OFF}. {NO_TERMS}" in text_of(dossier(cases, case_id, LIMITS, "nl"))
    assert ("Why it came to you The aid sends this supplier no questions by itself. Delivery terms: the purchase order says DAP, "
            "the confirmation names none.") in text_of(dossier(cases, case_id, LIMITS, "en"))
    cases, case_id = review_case(tmp_path / "second", [item_of("RI1", "missing on the document", "required_info", "DAP", None, "F1")],
                                 Findings(version=1, flags=[terms_flag()], matches=[], uncompared=[]))
    nl = text_of(dossier(cases, case_id, LIMITS, "nl"))
    assert f"Waarom het naar u kwam {NO_TERMS}" in nl and "Ontbreekt op het document" not in nl
    decided_at(load_case(cases, case_id), "RI1", "keep", 5)
    assert "Leveringsconditie: op 12-11-2026 om 09:05 hield u de waarde van de inkooporder." in text_of(dossier(cases, case_id, LIMITS, "nl"))


def test_delivery_terms_stand_under_a_reason_with_other_points_and_in_the_question(tmp_path):
    price = Flag(flag_id="F2", field="price", po_line_ids=["1"], doc_line_ids=["1"], po_value=DocValue(value="12.50", text="12,50"),
                 doc_value=DocValue(value="14.00", text="14,00"), detail="different")
    items = [item_of("RI1", "messages off for this supplier", "required_info", "DAP", None, "F1"),
             item_of("RI2", "messages off for this supplier", "price", "12.50", "14.00", "F2")]
    cases, case_id = review_case(tmp_path, items, Findings(version=1, flags=[terms_flag(), price], matches=[], uncompared=[]))
    result = load_case(cases, case_id).read_step("result")
    result["messages"] = [{"template": "missing_info", "status": "sent", "message_id": "m1", "to": ["sales@s07.example.com"],
                           "sent_at": "2026-11-12T09:01:00", "items": [{"field": "required_info", "po_value": "DAP", "doc_value": "",
                                                                        "po_line_ids": "", "doc_line_ids": ""}]}]
    (cases / case_id / "steps" / "08_result.json").write_text(json.dumps(result), encoding="utf-8")
    nl = text_of(dossier(cases, case_id, LIMITS, "nl"))
    in_order(nl, f"{OFF}:", NO_TERMS, "Regel 1: op de inkooporder staat 12,50, de leverancier bevestigt 14,00.", "Wat er is gevraagd", NO_TERMS)


def test_a_case_that_failed_says_why_in_the_words_of_the_page(world):
    assert ("Waarom het mislukte De zaak is niet afgemaakt: de assistent herkent de opmaak van dit document niet. "
            "Het ging mis tijdens het lezen van het document.") in said(world, "failed")
    assert ("Why it failed The case was not finished: the assistant does not recognise the layout of this document. "
            "It went wrong while reading the document.") in said(world, "failed", "en")
    assert ", Mislukt " in said(world, "failed") and ", Failed " in said(world, "failed", "en")
    assert "no template" not in said(world, "failed") and "ReaderError" not in said(world, "failed")


def test_a_failed_case_the_buyer_handled_says_so(tmp_path):
    cases, case = put(tmp_path)
    case.write_step(8, "result", case_result(case.case_id, "failed", supplier="S05").model_copy(update={"error": f"{status.UNREAD_SCAN}: no text layer"}))
    (case.root / "handled_by_hand.json").write_text(json.dumps({"at": "2026-11-12T10:30:00"}), encoding="utf-8")
    nl, en = text_of(dossier(cases, case.case_id, LIMITS, "nl")), text_of(dossier(cases, case.case_id, LIMITS, "en"))
    assert ", Mislukt, door u afgehandeld " in nl and ", Failed, handled by you " in en
    assert "het document is een scan zonder leesbare tekst." in nl and "the document is a scan without readable text." in en
    assert "U hebt de zaak op 12-11-2026 om 10:30 zelf afgehandeld." in nl and "You handled the case yourself on 12-11-2026 at 10:30." in en


# --- what cannot be read ---

def test_a_part_that_cannot_be_read_says_so_in_one_line_and_the_rest_stands(tmp_path):
    cases, case = put(tmp_path)
    (case.root / "steps" / "08_result.json").write_text('{"case_id": "250107_2026', encoding="utf-8")
    nl, en = text_of(dossier(cases, case.case_id, LIMITS, "nl")), text_of(dossier(cases, case.case_id, LIMITS, "en"))
    assert nl.startswith("Inkooporder 250107 12-11-2026 om 09:00 De uitkomst van de zaak kan nu niet worden gelezen.")
    assert en.startswith("Purchase order 250107 12-11-2026 at 09:00 The outcome of the case cannot be read now.")
    assert nl.count("De uitkomst van de zaak kan nu niet worden gelezen.") == 1 and "12-11-2026 om 09:00," not in nl and "12-11-2026 at 09:00," not in en
    assert nl.endswith("Wat er is gevraagd De berichten van de zaak kunnen nu niet worden gelezen. Documenten doc.pdf: kan nu niet worden gelezen")


def test_the_audit_record_that_cannot_be_read_leaves_the_rest(tmp_path):
    cases, case_id = made_up(tmp_path, "R04", "price within threshold", flag_of("F1", "price", "12.50", "12.70"), PRICE)
    (cases / case_id / "audit.json").write_text("not json", encoding="utf-8")
    nl, en = text_of(dossier(cases, case_id, LIMITS, "nl")), text_of(dossier(cases, case_id, LIMITS, "en"))
    assert nl.startswith("Inkooporder 250107 S07, 12-11-2026 om 09:00, Vanzelf afgesloten "
                         "Waarom de assistent het zelf afsloot De beslissingen van de assistent kunnen nu niet worden gelezen.")
    assert "Why the assistant closed it itself The decisions of the assistant cannot be read now." in en
    assert "Alles viel binnen uw regels" not in nl and "Everything was within your rules" not in en       # not said when it cannot be known


@pytest.mark.parametrize("what", ["nothing", "a folder without a case", "a damaged case file", "a name that is no folder", "an empty name"])
def test_a_case_that_cannot_be_read_at_all_is_one_line(tmp_path, what):
    cases = tmp_path / "cases"
    (cases / "250107_20261112T090000").mkdir(parents=True)
    if what == "a damaged case file":
        (cases / "250107_20261112T090000" / "case.json").write_text("{", encoding="utf-8")
    case_id = {"nothing": "250199_20261112T090000", "a name that is no folder": "../cases", "an empty name": ""}.get(what, "250107_20261112T090000")
    assert dossier(cases, case_id, LIMITS, "nl") == '<p class="ia-dossier-unreadable">Deze zaak kan nu niet worden gelezen.</p>'
    assert dossier(cases, case_id, LIMITS, "en") == '<p class="ia-dossier-unreadable">This case cannot be read now.</p>'


def test_a_folder_that_is_being_written_has_no_file_that_is_half_read(tmp_path):
    cases, case = put(tmp_path)
    (case.root / "steps" / "08_result.json.tmp").write_text('{"case_id": "250107_', encoding="utf-8")        # the file the next write makes first
    (case.root / "case.json.tmp").write_text('{"case_id": "250107_', encoding="utf-8")
    assert ", Wordt gelezen " in text_of(dossier(cases, case.case_id, LIMITS, "nl"))


# --- what was asked ---

ASKED_NL = ("Op 12-11-2026 om 09:10 is aan sales@s11.example.com gevraagd naar het aantal of de eenheid. Aantal (regel 1): op de inkooporder staat 10, "
            "de leverancier bevestigt 12.")
ASKED_EN = ("On 12-11-2026 at 09:10 sales@s11.example.com was asked about the quantity or unit. Quantity (line 1): the purchase order says 10, "
            "the supplier confirms 12.")


def test_a_question_that_waits_for_the_answer(world):
    in_order(said(world, "waiting"), ", Wacht op de leverancier ", "Wat er is gevraagd", ASKED_NL, "Er is nog geen antwoord.")
    in_order(said(world, "waiting", "en"), ", Waits for the supplier ", "What was asked", ASKED_EN, "There is no answer yet.")
    assert "Waarom" not in said(world, "waiting") and "Why" not in said(world, "waiting", "en")          # the aid asked it itself: no reason to tell


def test_a_question_that_was_answered_says_when_the_answer_came(world):
    nl, en = said(world, "answered"), said(world, "answered", "en")
    in_order(nl, ", Ter beoordeling ", "Waarom het naar u kwam", "De leverancier heeft geantwoord: lees het antwoord.", "Wat er is gevraagd",
             ASKED_NL.replace("09:10", "09:13"), "Het antwoord kwam op 12-11-2026 om 09:20.")
    in_order(en, ", For review ", "Why it came to you", "The supplier answered: read the reply.", "What was asked",
             ASKED_EN.replace("09:10", "09:13"), "The answer came on 12-11-2026 at 09:20.")


def test_the_answer_of_the_supplier_is_quoted_under_what_was_asked_and_stands_with_the_documents(world):
    nl, en = said(world, "answered"), said(world, "answered", "en")
    in_order(nl, "Wat er is gevraagd", "Het antwoord kwam op 12-11-2026 om 09:20.",
             "Antwoord van Sales S11 <sales@s11.example.com> op 12-11-2026 om 09:20:", "Het klopt zo.", "Documenten",
             "answer.eml: antwoord van Sales S11 <sales@s11.example.com>")
    in_order(en, "What was asked", "Answer from Sales S11 <sales@s11.example.com> on 12-11-2026 at 09:20:", "Het klopt zo.", "Documents",
             "answer.eml: answer from Sales S11 <sales@s11.example.com>")


def copy_of(world: World, name: str, tmp_path: Path) -> tuple[Path, Path]:
    """A copy of the case of this name under a cases root of its own; returns the root and the case folder."""
    root = tmp_path / "cases"
    folder = root / world.ids[name]
    shutil.copytree(world.home(name) / world.ids[name], folder)
    return root, folder


def test_a_quoted_answer_is_escaped_without_the_earlier_message_and_cut_when_it_is_long(world, tmp_path):
    root, folder = copy_of(world, "answered", tmp_path)
    [reply] = (folder / "messages" / "replies").iterdir()
    head = reply.read_bytes().split(b"\n\n")[0]
    body = ("De prijs <b>klopt</b>. " + "Wij leveren in week 48. " * 100 + "\n\n"
            "Op do 12 nov 2026 om 09:13 schreef Inkoop <aid@example.com>:\n> Kunt u de prijs bevestigen?\n")
    reply.write_bytes(head + b"\nContent-Type: text/plain; charset=utf-8\n\n" + body.encode())
    markup = dossier(root, folder.name, LIMITS, "nl")
    assert "De prijs &lt;b&gt;klopt&lt;/b&gt;." in markup and "<b>klopt" not in markup
    nl = text_of(markup)
    assert "Kunt u de prijs bevestigen" not in nl and "schreef Inkoop" not in nl
    quoted = nl[nl.index("De prijs <b>klopt</b>."):nl.index("(ingekort)")]
    assert 1400 <= len(quoted) <= 1520 and not quoted.rstrip().endswith("week")
    assert "(shortened)" in text_of(dossier(root, folder.name, LIMITS, "en"))


@pytest.mark.parametrize("text, kept", [
    ("Akkoord.\n\nVan: Inkoop\nVerzonden: donderdag 12 november 2026\nAan: Sales\nOnderwerp: PO 250111\nKunt u bevestigen?", "Akkoord."),
    ("Agreed.\n\nFrom: Purchasing\nSent: Thursday\nTo: Sales\n\nPlease confirm.", "Agreed."),
    ("Einverstanden.\n-----Ursprüngliche Nachricht-----\nBitte bestätigen.", "Einverstanden."),
    ("Yes.\n________________________________\nFrom: Purchasing", "Yes."),
    ("Ja.\n\nOn Thu, 12 Nov 2026 at 09:13, Purchasing <aid@example.com>\nwrote:\n> Please confirm.", "Ja."),
    ("> Kunt u bevestigen?\nJa, dat klopt.\n> En de datum?\nWeek 48.", "Ja, dat klopt.\nWeek 48."),
    ("Op do 12 nov 2026 om 09:13 schreef Inkoop <aid@example.com>:\n> Vraag\n\nAkkoord, zie boven.", "Akkoord, zie boven."),
    ("Op 12-11 schreef u over regel 2:\nde prijs is goed.", "Op 12-11 schreef u over regel 2:\nde prijs is goed."),
    ("> alleen de vraag", "> alleen de vraag"),
])
def test_the_earlier_message_is_cut_from_a_quoted_answer_where_it_is_easy_to_tell(text, kept):
    assert dossier_module._unquoted(text) == kept


def test_a_question_that_nobody_answered_in_time(world):
    nl, en = said(world, "silent"), said(world, "silent", "en")
    in_order(nl, "Waarom het naar u kwam", "Geen antwoord binnen de wachttijd.", "Wat er is gevraagd", ASKED_NL.replace("09:10", "09:16"),
             "Er kwam geen antwoord binnen de wachttijd van 3 werkdagen.")
    in_order(en, "Why it came to you", "No answer within the wait.", "What was asked", ASKED_EN.replace("09:10", "09:16"),
             "No answer came within the wait of 3 working days.")


def test_a_question_that_bounced(world):
    nl, en = said(world, "bounced"), said(world, "bounced", "en")
    in_order(nl, ", Wacht op de leverancier ", "Wat er is gevraagd", ASKED_NL.replace("09:10", "09:25"), "Het bericht kwam terug: het is niet bezorgd.")
    in_order(en, ", Waits for the supplier ", "What was asked", ASKED_EN.replace("09:10", "09:25"), "The message came back: it was not delivered.")
    assert "Er is nog geen antwoord" not in nl


def test_a_question_that_could_not_be_sent(world):
    assert ("Op 12-11-2026 om 09:18 is een vraag over het aantal of de eenheid klaargezet, maar niet verstuurd. Aantal (regel 1): op de inkooporder "
            "staat 10, de leverancier bevestigt 12.") in said(world, "unsent")
    assert ("On 12-11-2026 at 09:18 a question about the quantity or unit was prepared but not sent. Quantity (line 1): the purchase order says 10, "
            "the supplier confirms 12.") in said(world, "unsent", "en")
    assert "Er is nog geen antwoord" not in said(world, "unsent") and "approver" not in said(world, "unsent")


def test_the_request_to_the_approver_is_a_question_to_him(world):
    in_order(said(world, "approver"), "Wat er is gevraagd", "Op 12-11-2026 om 09:24 is aan approver@example.com gevraagd de inkooporder opnieuw te "
                                                              "fiatteren, omdat de assistent de inkooporder heeft gewijzigd.")
    in_order(said(world, "approver", "en"), "What was asked", "On 12-11-2026 at 09:24 approver@example.com was asked to approve the purchase order again, "
                                                              "because the assistant changed the purchase order.")


def test_a_case_that_asked_nothing_has_no_such_part(world):
    for name in ("itself", "within", "review", "failed", "replaced", "reading", "cart"):
        assert "Wat er is gevraagd" not in said(world, name) and "What was asked" not in said(world, name, "en"), name


def messages_by_hand(tmp_path: Path, records: list[dict], sent: list[dict], replies: dict[str, tuple[str, datetime]] | None = None) -> tuple[Path, str]:
    """A case that holds these message records in its result, these lines in messages/sent.jsonl and these filed replies (a file name and
    the message it names with the time it was filed), made up by hand."""
    cases, case = put(tmp_path)
    case.write_step(8, "result", case_result(case.case_id, "waiting", supplier="S11").model_copy(update={"messages": records}))
    messages = case.root / "messages"
    (messages / "sent.jsonl").write_text("".join(json.dumps(line) + "\n" for line in sent), encoding="utf-8")
    for name, (message_id, filed) in (replies or {}).items():
        (messages / "replies").mkdir(exist_ok=True)
        path = supplier_reply(messages / "replies" / name, message_id)
        os.utime(path, (filed.timestamp(), filed.timestamp()))
    return cases, case.case_id


def sent_record(message_id: str, template: str, items: list[dict], minute: int, to: str = "sales@s11.example.com") -> tuple[dict, dict]:
    """The record of a question in the result and its line in sent.jsonl."""
    moment = at(minute).isoformat()
    return ({"rule_id": "R06", "template": template, "items": items, "finding_ids": ["F1"], "status": "sent", "timestamp": moment, "message_id": message_id,
             "to": [to], "subject": "Vraag", "sent_at": moment, "refused_cc": 0},
            {"message_id": message_id, "to": [to], "subject": "Vraag", "sent_at": moment, "template": template, "refused_cc": 0})


def test_two_questions_one_answered_and_one_not_and_each_item_in_words(tmp_path):
    items = [{"po_line_ids": "1", "doc_line_ids": "1", "field": "quantity", "po_value": "10", "doc_value": "12"},
             {"po_line_ids": "2", "doc_line_ids": "2", "field": "price", "po_value": "12.50", "doc_value": "12.70"}]
    gone = [{"po_line_ids": "3", "doc_line_ids": "", "field": "line_presence", "po_value": "", "doc_value": ""}]
    first, line_one = sent_record("a" * 32, "quantity_unit", items, 10)
    second, line_two = sent_record("b" * 32, "line_missing_extra", gone, 11, to="inkoop@s11.example.com")
    cases, case_id = messages_by_hand(tmp_path, [first, second], [line_one, line_two], {"reply.eml": ("a" * 32, at(30))})
    nl, en = text_of(dossier(cases, case_id, LIMITS, "nl")), text_of(dossier(cases, case_id, LIMITS, "en"))
    in_order(nl, "Wat er is gevraagd",
             "Op 12-11-2026 om 09:10 is aan sales@s11.example.com gevraagd naar het aantal en de prijs. Aantal (regel 1): op de inkooporder staat 10, de "
             "leverancier bevestigt 12. Prijs (regel 2): op de inkooporder staat 12,50, de leverancier bevestigt 12,70. "
             "Het antwoord kwam op 12-11-2026 om 09:30.",
             "Op 12-11-2026 om 09:11 is aan inkoop@s11.example.com gevraagd naar een regel die ontbreekt of te veel is. Regel aanwezig (regel 3). "
             "Er is nog geen antwoord.")
    in_order(en, "What was asked",
             "On 12-11-2026 at 09:10 sales@s11.example.com was asked about the quantity and the price. Quantity (line 1): the purchase order "
             "says 10, the supplier confirms 12. Price (line 2): the purchase order says 12.50, the supplier confirms 12.70. "
             "The answer came on 12-11-2026 at 09:30.",
             "On 12-11-2026 at 09:11 inkoop@s11.example.com was asked about a line that is missing or extra. Line present (line 3). There is no answer yet.")


def test_a_reply_that_names_no_question_answers_the_latest_question_sent_before_it(tmp_path):
    first, line_one = sent_record("a" * 32, "quantity_unit", [], 10)
    second, line_two = sent_record("b" * 32, "missing_info", [], 20)
    cases, case_id = messages_by_hand(tmp_path, [first, second], [line_one, line_two])
    (cases / case_id / "messages" / "replies").mkdir()
    path = cases / case_id / "messages" / "replies" / "loose.eml"
    path.write_bytes(b"From: sales@s11.example.com\nTo: aid@example.com\nSubject: Antwoord\n\nHet klopt.\n")
    os.utime(path, (at(15).timestamp(), at(15).timestamp()))                       # filed after the first question and before the second
    nl = text_of(dossier(cases, case_id, LIMITS, "nl"))
    assert nl.count("Het antwoord kwam op 12-11-2026 om 09:15.") == 1 and nl.count("Er is nog geen antwoord.") == 1
    assert nl.index("Het antwoord kwam") < nl.index("ontbrekende informatie") < nl.index("Er is nog geen antwoord.")


def test_a_message_of_a_kind_the_page_does_not_know_is_a_point_of_the_case(tmp_path):
    item = {"po_line_ids": "1", "doc_line_ids": "1", "field": "a_later_field", "po_value": "x", "doc_value": ""}
    record, line = sent_record("a" * 32, "a_later_template", [item], 10)
    cases, case_id = messages_by_hand(tmp_path, [record], [line])
    assert ("gevraagd naar een punt van deze zaak. Punt (regel 1): op de inkooporder staat x." in text_of(dossier(cases, case_id, LIMITS, "nl")))
    assert "about a point of this case. Point (line 1): the purchase order says x." in text_of(dossier(cases, case_id, LIMITS, "en"))


def test_the_answer_that_cannot_be_read_is_one_line_and_the_question_stands(tmp_path):
    record, line = sent_record("a" * 32, "quantity_unit", [], 10)
    cases, case_id = messages_by_hand(tmp_path, [record], [line], {"reply.eml": ("a" * 32, at(30))})
    (cases / case_id / "messages" / "sent.jsonl").write_text("not a line of the file\n" + json.dumps(line) + "\n{", encoding="utf-8")
    nl = text_of(dossier(cases, case_id, LIMITS, "nl"))
    assert "gevraagd naar het aantal of de eenheid." in nl and "Of er antwoord is gekomen, kan nu niet worden gelezen." in nl
    assert "Of er antwoord is gekomen" not in text_of(dossier(cases, case_id, LIMITS, "en")) and \
        "Whether an answer came cannot be read now." in text_of(dossier(cases, case_id, LIMITS, "en"))


def test_messages_that_cannot_be_read_are_one_line(tmp_path):
    cases, case = put(tmp_path)
    (case.root / "steps" / "08_result.json").write_text("{", encoding="utf-8")
    nl = text_of(dossier(cases, case.case_id, LIMITS, "nl"))
    assert "Wat er is gevraagd De berichten van de zaak kunnen nu niet worden gelezen." in nl
    assert "What was asked The messages of the case cannot be read now." in text_of(dossier(cases, case.case_id, LIMITS, "en"))


# --- what the buyer decided ---

def test_what_the_buyer_decided_with_what_it_changed(world):
    nl, en = said(world, "decided"), said(world, "decided", "en")
    in_order(nl, ", Door u afgesloten ", "Waarom het naar u kwam", "Wat u besloot",
             "Prijsverschil boven de drempel (regel 1): op 12-11-2026 om 09:31 nam u de waarde van de leverancier over en paste u ook de artikelprijs aan. "
             "Voor Exact klaargezet: de prijs van regel 1 van 12,50 naar 14,00 en de artikelprijs van KM-0701 naar 14,00.",
             "U sloot de zaak af op 12-11-2026 om 09:32.")
    in_order(en, ", Closed by you ", "Why it came to you", "What you decided",
             "Price difference above the threshold (line 1): on 12-11-2026 at 09:31 you took over the supplier's value and also updated the article price. "
             "Prepared for Exact: the price of line 1 from 12.50 to 14.00 and the article price of KM-0701 to 14.00.",
             "You closed the case on 12-11-2026 at 09:32.")


def test_what_the_buyer_undid(world):
    in_order(said(world, "undone"), "Wat u besloot",
             "Prijsverschil boven de drempel (regel 1): op 12-11-2026 om 09:41 nam u de waarde van de leverancier over",
             "U sloot de zaak af op 12-11-2026 om 09:42.",
             "Op 12-11-2026 om 09:43 maakte u dit ongedaan: de wijziging van de prijs van regel 1 naar 14,00.",
             "Op 12-11-2026 om 09:44 maakte u dit ongedaan: de wijziging van de artikelprijs van KM-0701 naar 14,00.")
    in_order(said(world, "undone", "en"), "What you decided",
             "Price difference above the threshold (line 1): on 12-11-2026 at 09:41 you took over",
             "You closed the case on 12-11-2026 at 09:42.", "On 12-11-2026 at 09:43 you undid this: the change of the price of line 1 to 14.00.",
             "On 12-11-2026 at 09:44 you undid this: the change of the article price of KM-0701 to 14.00.")


def test_a_decision_that_changed_nothing(world):
    nl, en = said(world, "kept"), said(world, "kept", "en")
    assert ("Prijsverschil boven de drempel (regel 1): op 12-11-2026 om 09:51 hield u de waarde van de inkooporder. "
            "U sloot de zaak af op 12-11-2026 om 09:52.") in nl
    assert ("Price difference above the threshold (line 1): on 12-11-2026 at 09:51 you kept the value of the purchase order. "
            "You closed the case on 12-11-2026 at 09:52.") in en
    assert "Dat veranderde" not in nl and "That changed" not in en


def test_a_decision_that_was_not_carried_out_yet_says_so(world):
    nl, en = said(world, "pending"), said(world, "pending", "en")
    assert ("Prijsverschil boven de drempel (regel 1): op 12-11-2026 om 10:01 nam u de waarde van de leverancier over. "
            "Dit is nog niet uitgevoerd: de zaak is nog niet afgesloten.") in nl
    assert ("Price difference above the threshold (line 1): on 12-11-2026 at 10:01 you took over the supplier's value. This has not been carried out yet: "
            "the case has not been closed.") in en
    assert ", Ter beoordeling " in nl and "U sloot de zaak af" not in nl and "Dat veranderde" not in nl


def test_a_case_the_aid_closed_by_itself_that_the_buyer_undid_a_write_of(world):
    nl, en = said(world, "itself_undone"), said(world, "itself_undone", "en")
    in_order(nl, ", Vanzelf afgesloten ", "Waarom de assistent het zelf afsloot", "Wat u besloot",
             "Op 12-11-2026 om 10:11 maakte u dit ongedaan: de wijziging van de prijs van regel 1 naar 12,70.")
    in_order(en, ", Closed by itself ", "Why the assistant closed it itself", "What you decided",
             "On 12-11-2026 at 10:11 you undid this: the change of the price of line 1 to 12.70.")
    assert "nam u de waarde" not in nl and "U sloot de zaak af" not in nl


def test_the_last_decision_of_a_point_counts(tmp_path):
    cases, case = put(tmp_path)
    result = case_result(case.case_id, "review", supplier="S07")
    case.write_step(8, "result", result.model_copy(update={"review_items": [item_of("RI1", "different", "price", "1", "2")], "findings": None}))
    lines = [{"item_id": "RI1", "decision": "keep", "article_update": False, "at": "2026-11-12T09:30:00"},
             {"item_id": "RI1", "decision": "unresolved", "article_update": False, "at": "2026-11-12T09:40:00"},
             {"item_id": "RI9", "decision": "ask", "article_update": False, "at": "2026-11-12T09:35:00"}]
    (case.root / "decisions.jsonl").write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")
    nl = text_of(dossier(cases, case.case_id, LIMITS, "nl"))
    assert nl.count("liet u dit onopgelost") == 1 and "Verschil: op 12-11-2026 om 09:40 liet u dit onopgelost." in nl and "hield u" not in nl
    assert "Punt: op 12-11-2026 om 09:35 koos u ervoor de leverancier te vragen." in nl and nl.index("09:35") < nl.index("09:40")     # by time
    assert nl.count("Dit is nog niet uitgevoerd") == 1      # the question of the point asked: leaving a point open has nothing to carry out
    en = text_of(dossier(cases, case.case_id, LIMITS, "en"))
    assert "Different: on 12-11-2026 at 09:40 you left this open." in en and "Point: on 12-11-2026 at 09:35 you chose to ask the supplier." in en


def test_a_decision_to_ask_is_told_and_its_question_is_told_beside_it(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out, settings=LIMITS)
    d = d.model_copy(update={"mailer": FileMailer(tmp_path / "outbox", sender="aid@example.com", clock=lambda: at(81))})
    case = open_upload_case(d.settings.cases_root, [madeup_out / "MU07_conf.pdf"], "250107", "confirmation", at(80))
    run_case(case, clocked(d, at(80)))
    decided_at(case, "RI1", "ask", 80.5)
    assert close_case(case, clocked(d, at(82))).status == "waiting"
    nl = text_of(dossier(d.settings.cases_root, case.case_id, d.settings, "nl"))
    in_order(nl, "Wat er is gevraagd", "Op 12-11-2026 om 10:21 is aan sales@s07.example.com gevraagd naar", "Wat u besloot",
             "op 12-11-2026 om 10:20 koos u ervoor de leverancier te vragen.")
    assert "Dit is nog niet uitgevoerd" not in nl


def test_a_decision_stands_when_the_result_cannot_be_read(tmp_path):
    cases, case = put(tmp_path)
    (case.root / "steps" / "08_result.json").write_text("{", encoding="utf-8")
    (case.root / "decisions.jsonl").write_text(json.dumps({"item_id": "RI1", "decision": "keep", "article_update": False, "at": "2026-11-12T09:30:00"}) + "\n",
                                               encoding="utf-8")
    assert "Wat u besloot Punt: op 12-11-2026 om 09:30 hield u de waarde van de inkooporder." in text_of(dossier(cases, case.case_id, LIMITS, "nl"))
    assert "What you decided Point: on 12-11-2026 at 09:30 you kept the value of the purchase order." in text_of(dossier(cases, case.case_id, LIMITS, "en"))


def test_decisions_that_cannot_be_read_are_one_line(tmp_path):
    cases, case = put(tmp_path)
    result = case_result(case.case_id, "review", supplier="S07")
    case.write_step(8, "result", result.model_copy(update={"review_items": [item_of("RI1", "different", "price", "1", "2")]}))
    (case.root / "decisions.jsonl").write_text("not a decision\n", encoding="utf-8")
    assert "Wat u besloot Uw besluiten kunnen nu niet worden gelezen." in text_of(dossier(cases, case.case_id, LIMITS, "nl"))
    assert "What you decided Your decisions cannot be read now." in text_of(dossier(cases, case.case_id, LIMITS, "en"))


def test_a_case_without_a_decision_has_no_such_part(world):
    for name in ("itself", "within", "review", "failed", "replaced", "reading", "cart", "waiting"):
        assert "Wat u besloot" not in said(world, name) and "What you decided" not in said(world, name, "en"), name


# --- what had to be done in Exact ---

SHOWN_NL = ("De bevestiging MU07_conf.pdf bijvoegen bij de inkooporder. Klaargezet: dit doet u zelf in Exact. "
            "De status van de inkooporder zetten van Besteld op Bevestigd. Klaargezet: dit doet u zelf in Exact.")
SHOWN_EN = ("Attach the confirmation MU07_conf.pdf to the purchase order. Prepared: you do this yourself in Exact. "
            "Set the status of the purchase order from Besteld to Bevestigd. Prepared: you do this yourself in Exact.")


def test_what_had_to_be_done_in_exact_and_what_became_of_it(world):
    in_order(said(world, "decided"), "Wat er in Exact moest",
             "Prijs van regel 1: 12,50 wordt 14,00. Door u in Exact ingevoerd op 12-11-2026 om 09:35.",
             "Artikelprijs van KM-0701 wordt 14,00. Nog in te voeren in Exact.", SHOWN_NL)
    in_order(said(world, "decided", "en"), "What had to be done in Exact",
             "Price of line 1: 12.50 becomes 14.00. Entered in Exact by you on 12-11-2026 at 09:35.",
             "Article price of KM-0701 becomes 14.00. Still to be entered in Exact.", SHOWN_EN)


def test_a_change_seen_in_exact_and_one_the_buyer_dropped(world):
    in_order(said(world, "within"), "Wat er in Exact moest",
             "Prijs van regel 1: 12,50 wordt 12,70. Gezien in Exact: versie 2 van de inkooporder toont deze waarde (op 12-11-2026 om 09:37).",
             "Artikelprijs van KM-0801 wordt 12,70. U liet dit vallen op 12-11-2026 om 09:36: het hoeft niet meer in Exact.")
    in_order(said(world, "within", "en"), "What had to be done in Exact",
             "Price of line 1: 12.50 becomes 12.70. Seen in Exact: version 2 of the purchase order shows this value (on 12-11-2026 at 09:37).",
             "Article price of KM-0801 becomes 12.70. You dropped this on 12-11-2026 at 09:36: it no longer has to be done in Exact.")


def test_a_change_the_assistant_put_into_exact_and_one_seen_in_an_export(world):
    in_order(said(world, "approver"), "Wat er in Exact moest",
             "Prijs van regel 1: 12,50 wordt 14,00. Door de assistent in Exact gezet op 12-11-2026 om 09:38.",
             "Artikelprijs van KM-0701 wordt 14,00. Gezien in Exact: een export uit Exact toont deze waarde (op 12-11-2026 om 09:39).")
    in_order(said(world, "approver", "en"), "Price of line 1: 12.50 becomes 14.00. Put into Exact by the assistant on 12-11-2026 at 09:38.",
             "Article price of KM-0701 becomes 14.00. Seen in Exact: an export from Exact shows this value (on 12-11-2026 at 09:39).")


def test_a_delivery_date_the_aid_prepared_waits_for_the_buyer(world):
    assert ("Leverdatum van regel 1: 16-11-2026 wordt week 48 (2026): 23-11-2026 t/m 27-11-2026. Nog in te voeren in Exact.") in said(world, "date")
    assert ("Delivery date of line 1: 16-11-2026 becomes week 48 (2026): 23-11-2026 to 27-11-2026. Still to be entered in Exact.") in said(world, "date", "en")


def test_a_case_that_changed_nothing_in_a_price_still_has_its_confirmation_and_status_to_enter(world):
    assert ("Alles viel binnen uw regels. Wat er in Exact moest De bevestiging MU01_conf.pdf bijvoegen bij de inkooporder. "
            "Klaargezet: dit doet u zelf in Exact. De status van de inkooporder zetten van Besteld op Bevestigd. "
            "Klaargezet: dit doet u zelf in Exact.") in said(world, "itself")
    assert ("Everything was within your rules. What had to be done in Exact Attach the confirmation MU01_conf.pdf "
            "to the purchase order. Prepared: you do this yourself in Exact. Set the status of the purchase order "
            "from Besteld to Bevestigd. Prepared: you do this yourself in Exact.") in said(world, "itself", "en")


def test_changes_that_were_undone_before_they_were_entered_need_nothing(world):
    nl, en = said(world, "undone"), said(world, "undone", "en")
    in_order(nl, "Wat er in Exact moest", "Prijs van regel 1: 12,50 wordt 14,00. Ongedaan gemaakt: er hoeft niets in Exact te gebeuren.",
             "Artikelprijs van KM-0701 wordt 14,00. Ongedaan gemaakt: er hoeft niets in Exact te gebeuren.", SHOWN_NL)
    in_order(en, "What had to be done in Exact", "Price of line 1: 12.50 becomes 14.00. Undone: nothing has to be done in Exact.",
             "Article price of KM-0701 becomes 14.00. Undone: nothing has to be done in Exact.", SHOWN_EN)
    assert "Terugzetten" not in nl and "Put back" not in en               # the undo rows only cancel what was never entered


def test_a_change_that_was_entered_and_then_undone_is_put_back_in_exact(world):
    in_order(said(world, "put_back"), "Wat er in Exact moest",
             "Prijs van regel 1: 12,50 wordt 14,00. Door u in Exact ingevoerd op 12-11-2026 om 10:35.",
             "Terugzetten: Prijs van regel 1: 14,00 wordt 12,50. Nog in te voeren in Exact.")
    in_order(said(world, "put_back", "en"), "Price of line 1: 12.50 becomes 14.00. Entered in Exact by you on 12-11-2026 at 10:35.",
             "Put back: Price of line 1: 14.00 becomes 12.50. Still to be entered in Exact.")


def test_a_closed_case_the_aid_undid_by_itself_has_its_price_cancelled(world):
    assert "Prijs van regel 1: 12,50 wordt 12,70. Ongedaan gemaakt: er hoeft niets in Exact te gebeuren." in said(world, "itself_undone")


def test_the_part_is_left_out_for_a_case_that_asked_nothing_of_exact(world):
    for name in ("review", "failed", "replaced", "reading", "cart", "waiting"):
        assert "Wat er in Exact moest" not in said(world, name) and "What had to be done in Exact" not in said(world, name, "en"), name


def test_a_write_the_assistant_made_in_exact_itself_is_told_by_its_write_log(tmp_path):
    cases, case = put(tmp_path)
    case.write_step(8, "result", case_result(case.case_id, "closed", supplier="S07"))
    log = WriteLog(case.root)
    for kind, old, new, entry_id, update in (("po_line_price", "12.50", "14.00", "e1", {}),
                                             ("po_line_quantity", "10", "12", "e2", {"error": "the value read back differs"}),
                                             ("po_line_date", "2026-11-16", "2026-11-18", "e3", {"status": "failed"})):
        log.append(entry(kind, old, new, entry_id).model_copy(update={"case_id": case.case_id} | update))
    nl, en = text_of(dossier(cases, case.case_id, LIMITS, "nl")), text_of(dossier(cases, case.case_id, LIMITS, "en"))
    in_order(nl, "Wat er in Exact moest",
             "Prijs van regel 1: 12,50 wordt 14,00. De assistent heeft dit in Exact gedaan.",
             "Aantal van regel 1: 10 wordt 12. De assistent heeft dit in Exact gedaan, maar de controle erna lukte niet.",
             "Leverdatum van regel 1: 16-11-2026 wordt 18-11-2026. Mislukt: er is niets gewijzigd.")
    in_order(en, "Price of line 1: 12.50 becomes 14.00. The assistant did this in Exact.",
             "Quantity of line 1: 10 becomes 12. The assistant did this in Exact, but the check afterwards failed.",
             "Delivery date of line 1: 16-11-2026 becomes 18-11-2026. Failed: nothing was changed.")


def test_an_attached_confirmation_that_was_undone_is_said_so(tmp_path):
    cases, case = put(tmp_path)
    case.write_step(8, "result", case_result(case.case_id, "closed", supplier="S07"))
    from aid.execution.ops import WriteOp
    from aid.execution.writer import WriteLogEntry
    attach = WriteOp(kind="attach_document", po_number="250107", version=1, document=str(case.root / "input" / "doc.pdf"))
    first = WriteLogEntry(entry_id="a1", case_id=case.case_id, op=attach, status="prepared", previous=None, new=None, rule_id="R01", evidence={},
                          timestamp=at(1).isoformat())
    back = first.model_copy(update={"entry_id": "a2", "op": attach.model_copy(update={"kind": "detach_document"}), "rule_id": "undo", "undo_of": "a1",
                                    "timestamp": at(2).isoformat()})
    WriteLog(case.root).append(first)
    WriteLog(case.root).append(back)
    assert "De bevestiging doc.pdf bijvoegen bij de inkooporder. Ongedaan gemaakt." in text_of(dossier(cases, case.case_id, LIMITS, "nl"))
    assert "Attach the confirmation doc.pdf to the purchase order. Undone." in text_of(dossier(cases, case.case_id, LIMITS, "en"))


def filed_twice(tmp_path: Path, madeup_out: Path, times: int = 1) -> tuple[Path, list[str]]:
    """The confirmation MU01 (everything matches: closed by itself) run `times` times into one folder of cases, a minute apart: the folder
    and the id of each case."""
    d = deps(tmp_path, madeup_out, writer=PreparedWriter(tmp_path / "cases" / "prepared"), settings=LIMITS)
    root, ids = d.settings.cases_root, []
    for minute in range(times):
        case = open_upload_case(root, [madeup_out / "MU01_conf.pdf"], "250101", "confirmation", at(minute))
        run_case(case, clocked(d, at(minute)))
        ids.append(case.case_id)
    return root, ids


def step_ids(root: Path, case_id: str) -> tuple[str, str]:
    """The entry ids of the write log of the case that attach its confirmation and set the status of its order."""
    entries = {entry.op.kind: entry.entry_id for entry in WriteLog(root / case_id).entries()}
    return entries["attach_document"], entries["set_status"]


def exact_of(root: Path, case_id: str, language: str) -> str:
    """The words of the part about Exact of the case file."""
    words = text_of(dossier(root, case_id, LIMITS, language))
    start = words.index("Wat er in Exact moest" if language == "nl" else "What had to be done in Exact")
    return words[start:words.index("Documenten" if language == "nl" else "Documents", start)]


ATTACH_NL = "De bevestiging MU01_conf.pdf bijvoegen bij de inkooporder."
STATUS_NL = "De status van de inkooporder zetten van Besteld op Bevestigd."
ATTACH_EN = "Attach the confirmation MU01_conf.pdf to the purchase order."
STATUS_EN = "Set the status of the purchase order from Besteld to Bevestigd."
TODO_NL, TODO_EN = "Klaargezet: dit doet u zelf in Exact.", "Prepared: you do this yourself in Exact."


def test_a_step_that_the_buyer_ticked_says_when_and_a_tick_taken_back_does_not_count(tmp_path, madeup_out, monkeypatch):
    root, [case_id] = filed_twice(tmp_path, madeup_out)
    attach, to_set = step_ids(root, case_id)
    prepared = root / "prepared"
    assert exact_of(root, case_id, "nl") == f"Wat er in Exact moest {ATTACH_NL} {TODO_NL} {STATUS_NL} {TODO_NL} "
    assert attach_marks.mark_done(prepared, [attach], at(5)) == 1
    assert exact_of(root, case_id, "nl") == f"Wat er in Exact moest {ATTACH_NL} Door u in Exact bijgevoegd op 12-11-2026 om 09:05. {STATUS_NL} {TODO_NL} "
    assert attach_marks.mark_done(prepared, [to_set], at(6)) == 1
    assert exact_of(root, case_id, "nl") == (f"Wat er in Exact moest {ATTACH_NL} Door u in Exact bijgevoegd op 12-11-2026 om 09:05. "
                                              f"{STATUS_NL} Door u in Exact gezet op 12-11-2026 om 09:06. ")
    assert exact_of(root, case_id, "en") == (f"What had to be done in Exact {ATTACH_EN} Attached in Exact by you on 12-11-2026 at 09:05. "
                                              f"{STATUS_EN} Set in Exact by you on 12-11-2026 at 09:06. ")
    assert attach_marks.reopen(prepared, [attach], at(7)) == 1
    assert exact_of(root, case_id, "nl") == f"Wat er in Exact moest {ATTACH_NL} {TODO_NL} {STATUS_NL} Door u in Exact gezet op 12-11-2026 om 09:06. "
    reads, real = [], attach_marks.done

    def counting(folder):
        reads.append(folder)
        return real(folder)

    monkeypatch.setattr(attach_marks, "done", counting)
    dossier(root, case_id, LIMITS, "nl")
    assert len(reads) == 1                                                    # the ticks are read once for a case file


def test_the_one_step_of_a_confirmation_filed_twice_counts_for_both_cases(tmp_path, madeup_out):
    root, [first, second] = filed_twice(tmp_path, madeup_out, 2)
    prepared = root / "prepared"
    [item] = order_blocks.confirmation_state(prepared, at(10)).open                   # the page has one step of each kind for the two cases
    assert attach_marks.mark_done(prepared, [entry_id for _, entry_id in item["steps"]], at(10)) == 2
    assert not order_blocks.confirmation_state(prepared, at(11)).open
    for case_id in (first, second):
        assert exact_of(root, case_id, "nl") == (f"Wat er in Exact moest {ATTACH_NL} Door u in Exact bijgevoegd op 12-11-2026 om 09:10. "
                                                  f"{STATUS_NL} Door u in Exact gezet op 12-11-2026 om 09:10. "), case_id


def test_a_tick_of_another_confirmation_does_not_count(tmp_path, madeup_out):
    root, [first] = filed_twice(tmp_path, madeup_out)
    d = deps(tmp_path, madeup_out, writer=PreparedWriter(root / "prepared"), settings=LIMITS)
    other = open_upload_case(root, [madeup_out / "MU08_conf.pdf"], "250108", "confirmation", at(3))
    run_case(other, clocked(d, at(3)))
    attach, to_set = step_ids(root, other.case_id)
    assert attach_marks.mark_done(root / "prepared", [attach, to_set], at(5)) == 2
    assert exact_of(root, first, "nl") == f"Wat er in Exact moest {ATTACH_NL} {TODO_NL} {STATUS_NL} {TODO_NL} "


def test_a_ticked_step_that_was_undone_says_that_he_puts_it_back_himself(tmp_path, madeup_out):
    root, [case_id] = filed_twice(tmp_path, madeup_out)
    attach, to_set = step_ids(root, case_id)
    assert attach_marks.mark_done(root / "prepared", [attach, to_set], at(5)) == 2
    d = deps(tmp_path, madeup_out, writer=PreparedWriter(root / "prepared"), settings=LIMITS)
    case = load_case(root, case_id)
    for entry_id in (attach, to_set):
        assert undo(case, entry_id, clocked(d, at(20))) is not None
    assert exact_of(root, case_id, "nl") == (
        f"Wat er in Exact moest {ATTACH_NL} Ongedaan gemaakt. U had het al bijgevoegd (op 12-11-2026 om 09:05): maak het in Exact zelf los. "
        f"{STATUS_NL} Ongedaan gemaakt. U had de status al gezet (op 12-11-2026 om 09:05): zet hem in Exact zelf terug. ")
    assert exact_of(root, case_id, "en") == (
        f"What had to be done in Exact {ATTACH_EN} Undone. You had attached it already (on 12-11-2026 at 09:05): detach it in Exact yourself. "
        f"{STATUS_EN} Undone. You had set the status already (on 12-11-2026 at 09:05): put it back in Exact yourself. ")


def test_a_list_for_exact_that_cannot_be_read_is_one_line(tmp_path):
    cases, case = put(tmp_path)
    case.write_step(8, "result", case_result(case.case_id, "closed", supplier="S07"))
    (cases / "prepared").mkdir()
    (cases / "prepared" / "prepared_changes.csv").write_text(f"a;b;c\n{case.case_id};2;3\n", encoding="utf-8")
    nl, en = text_of(dossier(cases, case.case_id, LIMITS, "nl")), text_of(dossier(cases, case.case_id, LIMITS, "en"))
    assert "Wat er in Exact moest De lijst met wijzigingen voor Exact kan nu niet worden gelezen." in nl
    assert "What had to be done in Exact The list of changes for Exact cannot be read now." in en
    assert nl.startswith("Inkooporder 250107 S07, ") and ", Vanzelf afgesloten " in nl


def test_a_list_that_does_not_name_the_case_says_nothing_of_it_whether_or_not_it_can_be_read(tmp_path):
    cases, case = put(tmp_path)
    case.write_step(8, "result", case_result(case.case_id, "closed", supplier="S07"))
    (cases / "prepared").mkdir()
    (cases / "prepared" / "prepared_changes.csv").write_text("a;b;c\n1;2;3\n", encoding="utf-8")
    assert "Exact" not in text_of(dossier(cases, case.case_id, LIMITS, "nl"))


# --- the list is read once, and only for a case it names ---

def counted(monkeypatch) -> list[Path]:
    """by_hand.changes with a count of its calls: the folder of each."""
    calls, real = [], by_hand.changes

    def counting(prepared):
        calls.append(Path(prepared))
        return real(prepared)
    monkeypatch.setattr(by_hand, "changes", counting)
    return calls


def prepare(cases: Path, case_id: str, new: str, line: str = "1", kind: str = "po_line_price", old: str = "12.50", article: str | None = None) -> None:
    """A row of the list In Exact invoeren, written by the prepared writer, for a case of PO 250107."""
    from aid.execution.ops import WriteOp
    op = WriteOp(kind=kind, po_number="250107", version=1, line_id=None if article else line, article_code=article, old_value=old, new_value=new)
    PreparedWriter(cases / "prepared").apply(op, case_id, "R04", {}, NOW)


def test_the_list_is_not_read_for_a_case_it_does_not_name(world, monkeypatch):
    monkeypatch.setattr(dossier_module, "_LISTS", {})            # as it is before any case file was asked for
    calls = counted(monkeypatch)
    for name in ("review", "waiting", "reading", "failed", "cart"):
        dossier(world.home(name), world.ids[name], world.d.settings, "nl")
    assert calls == []
    dossier(world.home("itself"), world.ids["itself"], world.d.settings, "nl")
    assert calls == [world.root / "prepared"]


def test_the_list_is_read_again_only_when_it_or_its_marks_change(tmp_path, monkeypatch):
    cases, case = put(tmp_path)
    case.write_step(8, "result", case_result(case.case_id, "closed", supplier="S07"))
    prepare(cases, case.case_id, "14.00")
    calls = counted(monkeypatch)
    first = text_of(dossier(cases, case.case_id, LIMITS, "nl"))
    assert "Prijs van regel 1: 12,50 wordt 14,00. Nog in te voeren in Exact." in first and len(calls) == 1
    assert text_of(dossier(cases, case.case_id, LIMITS, "en")) != first and len(calls) == 1
    found, _ = by_hand.changes(cases / "prepared")
    assert by_hand.mark(cases / "prepared", found[0].ids, "entered", at(5)) == 1
    calls.clear()                                # mark() reads the list itself
    assert "Door u in Exact ingevoerd op 12-11-2026 om 09:05." in text_of(dossier(cases, case.case_id, LIMITS, "nl")) and len(calls) == 1
    prepare(cases, case.case_id, "15.00", line="2", old="9.00")
    assert "Prijs van regel 2: 9,00 wordt 15,00. Nog in te voeren in Exact." in text_of(dossier(cases, case.case_id, LIMITS, "nl")) and len(calls) == 2
    dossier(cases, case.case_id, LIMITS, "nl")
    assert len(calls) == 2


def test_a_list_that_cannot_be_read_is_read_again_at_the_next_call(tmp_path, monkeypatch):
    cases, case = put(tmp_path)
    case.write_step(8, "result", case_result(case.case_id, "closed", supplier="S07"))
    (cases / "prepared").mkdir()
    (cases / "prepared" / "prepared_changes.csv").write_text(f"a;b;c\n{case.case_id};2;3\n", encoding="utf-8")
    calls = counted(monkeypatch)
    for _ in range(2):
        assert "kan nu niet worden gelezen" in text_of(dossier(cases, case.case_id, LIMITS, "nl"))
    assert len(calls) == 2
    (cases / "prepared" / "prepared_changes.csv").unlink()
    prepare(cases, case.case_id, "14.00")
    assert "Prijs van regel 1: 12,50 wordt 14,00." in text_of(dossier(cases, case.case_id, LIMITS, "nl"))


def test_a_change_asked_by_two_cases_of_one_order_is_told_in_both(tmp_path):
    cases, first = put(tmp_path)
    first.write_step(8, "result", case_result(first.case_id, "closed", supplier="S07"))
    second = open_case(cases, "confirmation", [tmp_path / "doc.pdf"], "250107", NOW + timedelta(minutes=5))
    second.write_step(8, "result", case_result(second.case_id, "closed", supplier="S07"))
    prepare(cases, first.case_id, "14.00")
    prepare(cases, second.case_id, "14.00")
    found, _ = by_hand.changes(cases / "prepared")
    assert len(found) == 1 and set(found[0].case_ids) == {first.case_id, second.case_id}
    for one in (first, second):
        assert "Prijs van regel 1: 12,50 wordt 14,00. Nog in te voeren in Exact." in text_of(dossier(cases, one.case_id, LIMITS, "nl"))


# --- the documents in the case file ---

def headings(world, name: str, language: str = "nl") -> list[str]:
    return re.findall(r"<h3>(.*?)</h3>", dossier(world.home(name), world.ids[name], world.d.settings, language))


def test_the_parts_stand_in_the_order_of_the_case_file(world):
    assert headings(world, "itself") == ["Waarom de assistent het zelf afsloot", "Wat er in Exact moest", "Documenten"]
    assert headings(world, "decided") == ["Waarom het naar u kwam", "Wat u besloot", "Wat er in Exact moest", "Documenten"]
    assert headings(world, "answered") == ["Waarom het naar u kwam", "Wat er is gevraagd", "Documenten"]
    assert headings(world, "undone") == ["Waarom het naar u kwam", "Wat u besloot", "Wat er in Exact moest", "Documenten"]
    assert headings(world, "failed") == ["Waarom het mislukte", "Documenten"]
    assert headings(world, "approver") == ["Waarom het naar u kwam", "Wat er is gevraagd", "Wat u besloot", "Wat er in Exact moest", "Documenten"]
    assert headings(world, "decided", "en") == ["Why it came to you", "What you decided", "What had to be done in Exact", "Documents"]


def test_the_documents_by_name_with_their_pages(world):
    assert said(world, "itself").endswith("Documenten MU01_conf.pdf: 1 pagina") and said(world, "itself", "en").endswith("Documents MU01_conf.pdf: 1 page")
    markup = dossier(world.home("itself"), world.ids["itself"], world.d.settings, "nl")
    assert markup.endswith('<section class="ia-dossier-part"><h3>Documenten</h3><ul class="ia-dossier-list">'
                           '<li data-file="MU01_conf.pdf" data-pages="1">MU01_conf.pdf: 1 pagina</li></ul></section></div></div>')


def test_documents_of_every_kind(tmp_path):
    drawn = [[Row([Text(0, f"pagina {word}", BOLD, 14)])] for word in ("een", "twee", "drie")]
    pages = pdf_bytes(drawn, "drie pagina's")
    names = {"drie.pdf": pages, "foto.png": b"\x89PNG\r\n\x1a\n", "winkelwagen.html": b"<html></html>", "mail.eml": b"Subject: x\n\n", "stuk.pdf": b"not a pdf"}
    for name, content in names.items():
        (tmp_path / name).write_bytes(content)
    case = open_case(tmp_path / "cases", "confirmation", [tmp_path / name for name in names], "250107", NOW)
    (case.root / "input" / "mail.eml").unlink()
    nl, en = text_of(dossier(tmp_path / "cases", case.case_id, LIMITS, "nl")), text_of(dossier(tmp_path / "cases", case.case_id, LIMITS, "en"))
    assert nl.endswith("Documenten drie.pdf: 3 pagina's foto.png: 1 pagina winkelwagen.html: geen pagina's om te tonen "
                       "mail.eml: staat niet meer op deze pc stuk.pdf: kan nu niet worden gelezen")
    assert en.endswith("Documents drie.pdf: 3 pages foto.png: 1 page winkelwagen.html: no pages to show "
                       "mail.eml: is no longer on this PC stuk.pdf: cannot be read now")
    markup = dossier(tmp_path / "cases", case.case_id, LIMITS, "nl")
    assert re.findall(r'<li data-file="([^"]*)"(?: data-pages="(\d+)")?>', markup) == [
        ("drie.pdf", "3"), ("foto.png", "1"), ("winkelwagen.html", "0"), ("mail.eml", ""), ("stuk.pdf", "")]


def test_the_pages_of_a_picture_file_are_its_frames(tmp_path):
    from PIL import Image
    frames = [Image.new("RGB", (20, 20), colour) for colour in ("white", "black")]
    frames[0].save(tmp_path / "scan.tif", save_all=True, append_images=frames[1:])
    Image.new("RGB", (20, 20), "white").save(tmp_path / "foto.jpg")
    case = open_case(tmp_path / "cases", "confirmation", [tmp_path / "scan.tif", tmp_path / "foto.jpg"], "250107", NOW)
    assert "scan.tif: 2 pagina's foto.jpg: 1 pagina" in text_of(dossier(tmp_path / "cases", case.case_id, LIMITS, "nl"))


@pytest.mark.skipif(os.name == "nt", reason="Windows allows none of these signs in the name of a file")
def test_a_name_with_markup_is_text_in_its_line_and_in_its_attribute(tmp_path):
    cases, case = put(tmp_path, '<b>"x".png', b"\x89PNG\r\n\x1a\n")
    markup = dossier(cases, case.case_id, LIMITS, "nl")
    assert '<li data-file="&lt;b&gt;&quot;x&quot;.png" data-pages="1">&lt;b&gt;&quot;x&quot;.png: 1 pagina</li>' in markup
    assert "<b>" not in markup


def test_a_case_without_a_document_has_no_such_part(tmp_path):
    cases, case = put(tmp_path)
    (case.root / "case.json").write_text(json.dumps({"case_id": case.case_id, "kind": "confirmation", "po_number": "250107", "opened_at": NOW.isoformat(),
                                                     "files": []}), encoding="utf-8")
    assert "Documenten" not in text_of(dossier(cases, case.case_id, LIMITS, "nl"))


# --- the documents of a case ---

def test_the_documents_of_a_case_are_its_input_files_in_the_order_of_its_case_file(world, tmp_path):
    assert documents(world.root, world.ids["itself"]) == [world.root / world.ids["itself"] / "input" / "MU01_conf.pdf"]
    (tmp_path / "b.pdf").write_bytes(b"%PDF-1.4\n")
    (tmp_path / "a.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    case = open_case(tmp_path / "cases", "confirmation", [tmp_path / "b.pdf", tmp_path / "a.png"], "250107", NOW)
    (case.root / "input" / "b.ocr.json").write_text("{}", encoding="utf-8")                  # the record beside a searchable copy is no document
    assert documents(tmp_path / "cases", case.case_id) == [case.root / "input" / "b.pdf", case.root / "input" / "a.png"]


def test_a_document_that_is_no_longer_there_is_left_out(tmp_path):
    cases, case = put(tmp_path)
    (case.root / "input" / "doc.pdf").unlink()
    assert documents(cases, case.case_id) == []


@pytest.mark.parametrize("case_id", ["250199_20261112T090000", "../cases", "", "250107_20261112T090000/../250107_20261112T090000", ".", ".."])
def test_the_documents_of_a_case_that_is_not_there_or_has_no_name_are_none(tmp_path, case_id):
    put(tmp_path)
    assert documents(tmp_path / "cases", case_id) == []


def test_the_documents_of_a_case_whose_case_file_is_damaged_are_none(tmp_path):
    cases, case = put(tmp_path)
    (case.root / "case.json").write_text("{", encoding="utf-8")
    assert documents(cases, case.case_id) == []


# --- the markup, the page library and what is written ---

def test_a_supplier_named_with_markup_is_text_in_every_part(tmp_path):
    cases, case_id = made_up(tmp_path, "R04", "price within threshold", flag_of("F1", "price", "12.50", "12.70"), PRICE, supplier="<b>x</b>")
    markup = dossier(cases, case_id, LIMITS, "nl")
    assert "<b>" not in markup and "<span>&lt;b&gt;x&lt;/b&gt;, " in markup
    items = [item_of("RI1", "different", "required_info", "<i>FCA</i>", "<u>EXW</u>")]
    other, other_id = review_case(tmp_path / "second", items, Findings(version=1, flags=[], matches=[], uncompared=[]))
    shown = dossier(other, other_id, LIMITS, "en")
    assert "<i>" not in shown and "<u>" not in shown and "the purchase order says &lt;i&gt;FCA&lt;/i&gt;, the supplier confirms &lt;u&gt;EXW&lt;/u&gt;" in shown


def test_no_case_file_holds_a_rule_number_or_a_word_of_the_code(world):
    for name in world.ids:
        for language in ("nl", "en"):
            words = said(world, name, language)
            assert not re.search(r"\bR\d\d\b|\b[a-z]+_[a-z_]+\b|\b(?:rule|entry|case)_id\b|\.jsonl?\b|\bNone\b|\bnull\b|\{|\}", words), (name, language, words)


def test_every_class_the_case_file_uses_has_a_rule(world):
    shown = [dossier(world.home(name), case_id, world.d.settings, "nl") for name, case_id in world.ids.items()]
    shown.append(dossier(world.root, "no such case", world.d.settings, "nl"))
    names = {each for markup in shown for found in re.findall(r'class="([^"]*)"', markup) for each in found.split()}
    assert {"ia-dossier", "ia-dossier-parts", "ia-dossier-lead", "ia-dossier-part", "ia-dossier-list", "ia-dossier-unreadable", "ia-nowrap"} <= names
    names -= {"ia-dossier-title", "ia-dossier-state", "ia-state"}                    # the title and the line under it are those of every view of the tab
    assert all(re.search(rf"\.{each}[ ,.:{{]", look.FIND_CSS) for each in names), names
    assert "ia-state" in look.PAGE_CSS


def test_a_day_is_never_broken_over_two_lines(world):
    markup = dossier(world.home("decided"), world.ids["decided"], world.d.settings, "nl")
    assert '<span class="ia-nowrap">12-11-2026</span>' in markup and len(re.findall(r"[0-9]{2}-[0-9]{2}-[0-9]{4}", markup)) == markup.count("ia-nowrap")
    assert re.sub(r'</?span[^>]*>', "", markup).count("12-11-2026") == markup.count("ia-nowrap")


def test_the_case_file_is_read_only_and_writes_nothing(world):
    roots = [world.root, *world.homes.values()]
    before = [snapshot(root) for root in roots]
    for name in world.ids:
        for language in ("nl", "en"):
            markup = dossier(world.home(name), world.ids[name], world.d.settings, language)
            assert not re.search(r"<(button|form|input|textarea|select|script|a )|onclick|href=", markup), (name, language)
    assert [snapshot(root) for root in roots] == before


def test_the_markup_is_its_own_and_nothing_else(world):
    for name, case_id in world.ids.items():
        markup = dossier(world.home(name), case_id, world.d.settings, "nl")
        assert set(re.findall(r"</?([a-z0-9]+)", markup)) <= {"div", "h2", "h3", "p", "section", "ul", "li", "span", "strong"}, name


def test_the_texts_of_the_case_file_are_in_both_languages_with_the_same_fields():
    keys = {key for key in NL if key.startswith("dossier_")}
    assert keys == {key for key in EN if key.startswith("dossier_")} and len(keys) >= 30
    for key in keys:
        assert re.findall(r"\{(\w+)\}", NL[key]) == re.findall(r"\{(\w+)\}", EN[key]), key
        assert "\u2014" not in NL[key] + EN[key] and "\u2013" not in NL[key] + EN[key], key
        assert NL[key].strip() and EN[key].strip() and NL[key] != EN[key], key


def test_the_case_file_needs_no_page_library():
    found = subprocess.run([sys.executable, "-B", "-c", "import sys, aid.review.dossier; print('gradio' in sys.modules)"], capture_output=True,
                           text=True, check=True)
    assert found.stdout.strip() == "False" and dossier_module.__doc__


# --- the second reading: every switch on (made-up cases of aid/tests/test_p32_together.py) ---

def only(world_) -> str:
    """The id of the one case of a runner of test_p32_together."""
    [case_id] = world_.cases()
    return case_id


def read_nl(world_, case_id: str) -> str:
    """The Dutch words of the case file of a case of such a runner."""
    return text_of(dossier(world_.root, case_id, world_.deps.settings, "nl"))


def test_a_freight_line_the_aid_added_itself_is_told_and_listed(tmp_path, madeup_out):
    world_ = everything(tmp_path, madeup_out, order=TWO)
    world_.put("conf.pdf", confirmed(shown(price="12,70"), m.Shown("2", "KM-3141", "Filter 3/4 inch", "4", "st", "8,10", "", m.DAY), carriage(), order=TWO))
    world_.run()
    case_id = only(world_)
    nl = read_nl(world_, case_id)
    in_order(nl, ", Vanzelf afgesloten ", "Alles viel binnen uw regels.",
             "Regel 1: prijs binnen uw drempel (2% en 25,00 euro): 12,50 werd 12,70, dat is 1,6% meer.",
             "Regel 2: prijs binnen uw drempel (2% en 25,00 euro): 8,00 werd 8,10, dat is 1,3% meer.",
             "Vracht- of verpakkingskosten overgenomen als nieuwe regel: Transportkosten, 45,00.",
             "Wat er in Exact moest", "Regel toevoegen aan de inkooporder: Transportkosten, 45,00 (artikel INK, aantal 1). Nog in te voeren in Exact.")
    en = text_of(dossier(world_.root, case_id, world_.deps.settings, "en"))
    in_order(en, "Line 1: price within your threshold", "Line 2: price within your threshold",
             "Freight or packing costs taken over as a new line: Transportkosten, 45.00.",
             "Add a line to the purchase order: Transportkosten, 45.00 (article INK, quantity 1).")


def test_a_freight_line_taken_over_at_the_close_is_no_reason_and_is_listed(tmp_path, madeup_out):
    world_ = everything(tmp_path, madeup_out, first_cases_review=5)
    world_.put("conf.pdf", confirmed(shown(price="14,00"), carriage()))
    world_.run()
    case_id = only(world_)
    [open_item] = [item for item in world_.result(case_id).review_items if not item.settled]
    decided_at(load_case(world_.root, case_id), open_item.item_id, "confirm", 30)
    close_case(load_case(world_.root, case_id), world_.deps)
    nl = read_nl(world_, case_id)
    assert "Kostenregel" not in nl
    in_order(nl, "Waarom het naar u kwam", "Nieuwe leverancier (regel 1)", "Wat u besloot",
             "Voor Exact klaargezet: de prijs van regel 1 van 12,50 naar 14,00.", "Wat er in Exact moest",
             "Regel toevoegen aan de inkooporder: Transportkosten, 45,00 (artikel INK, aantal 1).")


def test_a_freight_line_the_buyer_took_over_and_one_he_undid_have_words(tmp_path):
    cases, case = put(tmp_path)
    op = {"kind": "po_line_add", "po_number": "250107", "version": 1, "line_id": None, "article_code": None, "old_value": None,
          "new_value": "95.00", "document": None, "description": "Transportkosten", "quantity": "1"}
    record = {"action": "close", "at": "2026-11-12T09:10:00", "status": "closed",
              "carried_out": {"RI1": {"item_id": "RI1", "decision": "confirm", "article_update": False, "at": "2026-11-12T09:05:00"}},
              "write_entries": [{"entry_id": "E1", "status": "prepared", "op": op, "evidence": {"item_id": "RI1"}}]}
    undone = {"action": "undo", "at": "2026-11-12T09:20:00", "entry_id": "E1",
              "undo": {"entry_id": "E2", "status": "prepared", "op": op | {"old_value": "95.00", "new_value": None}}}
    case.write_step(9, "close", {"records": [record, undone]})
    (case.root / "decisions.jsonl").write_text(json.dumps(record["carried_out"]["RI1"]) + "\n", encoding="utf-8")
    nl = text_of(dossier(cases, case.case_id, LIMITS, "nl"))
    assert "Voor Exact klaargezet: een nieuwe regel Transportkosten van 95,00." in nl
    assert "Op 12-11-2026 om 09:20 maakte u dit ongedaan: het toevoegen van de regel Transportkosten." in nl
    en = text_of(dossier(cases, case.case_id, LIMITS, "en"))
    assert "Prepared for Exact: a new line Transportkosten of 95.00." in en and "you undid this: adding the line Transportkosten." in en


def test_a_question_written_as_a_file_is_not_told_as_sent(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out, settings=LIMITS)
    d = d.model_copy(update={"mailer": FileMailer(d.settings.cases_root / "outbox", sender="aid@example.com", clock=lambda: at(61))})
    case = open_upload_case(d.settings.cases_root, [madeup_out / "MU07_conf.pdf"], "250107", "confirmation", at(60))
    run_case(case, clocked(d, at(60)))
    decided_at(case, "RI1", "ask", 61)
    assert close_case(case, clocked(d, at(61))).status == "waiting"
    nl = text_of(dossier(d.settings.cases_root, case.case_id, LIMITS, "nl"))
    in_order(nl, "Wat er is gevraagd",
             "Op 12-11-2026 om 10:01 is een vraag aan sales@s07.example.com over de prijs als bestand klaargezet (cases/outbox), niet verstuurd.",
             "Prijs (regel 1)", "Er is nog geen antwoord.")
    assert "om 10:01 is aan sales" not in nl
    en = text_of(dossier(d.settings.cases_root, case.case_id, LIMITS, "en"))
    assert ("On 12-11-2026 at 10:01 a question to sales@s07.example.com about the price was written as a file (cases/outbox) "
            "and not sent.") in en


def test_a_message_that_may_have_left_and_one_not_confirmed_say_so(tmp_path):
    cases, case = put(tmp_path)
    item = {"po_line_ids": "1", "doc_line_ids": "1", "field": "price", "po_value": "12.50", "doc_value": "14.00"}
    first = {"rule_id": "B01", "template": "point_other", "items": [item], "status": "not sent (message may have left: look in Sent items)",
             "timestamp": "2026-11-12T09:10:00", "cause": "may_have_left"}      # as the close writes it: an earlier message has no outcome
    second = {"rule_id": "B01", "template": "quantity_unit", "items": [item, item | {"field": "quantity"}], "status": "sent",
              "timestamp": "2026-11-12T09:20:00", "message_id": "abc", "to": ["sales@s07.example.com"], "sent_at": "2026-11-12T09:20:00",
              "unconfirmed": True}
    case.write_step(8, "result", case_result(case.case_id, "waiting", supplier="S07").model_copy(update={"messages": [first, second]}))
    nl = text_of(dossier(cases, case.case_id, LIMITS, "nl"))
    in_order(nl, ("Op 12-11-2026 om 09:10 is een vraag over de prijs klaargezet, maar niet verstuurd: een eerder bericht van deze zaak is "
                  "mogelijk al weg. Kijk in Verzonden items."),
             "Op 12-11-2026 om 09:20 is aan sales@s07.example.com gevraagd naar de prijs en het aantal.",
             "De verzending is niet bevestigd: kijk in Verzonden items.")
    en = text_of(dossier(cases, case.case_id, LIMITS, "en"))
    assert "was prepared but not sent: an earlier message of this case may already have gone. Look in Sent items." in en
    assert "asked about the price and the quantity." in en and "The sending was not confirmed: look in Sent items." in en


def test_an_answer_that_came_after_the_wait_is_told(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out, settings=LIMITS)
    root = d.settings.cases_root
    d = d.model_copy(update={"mailer": FileMailer(tmp_path / "outbox", sender="aid@example.com", clock=lambda: at(1))})
    case = open_upload_case(root, [madeup_out / "MU11_conf.pdf"], "250111", "confirmation", at(0))
    run_case(case, clocked(d, at(0)))
    assert escalate_pending(root, NOW + timedelta(days=12), d.settings)
    sent = json.loads((case.root / "messages" / "sent.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert file_answer(root, supplier_reply(tmp_path / "late.eml", sent["message_id"]), NOW + timedelta(days=13, minutes=5)) == case.case_id
    nl = text_of(dossier(root, case.case_id, LIMITS, "nl"))
    assert "Er kwam geen antwoord binnen de wachttijd van 3 werkdagen; het antwoord kwam later, op 25-11-2026 om 09:05." in nl
    en = text_of(dossier(root, case.case_id, LIMITS, "en"))
    assert "No answer came within the wait of 3 working days; the answer came later, on 25-11-2026 at 09:05." in en


def test_nothing_of_a_try_out_is_to_be_done_in_exact(tmp_path, madeup_out):
    world_ = everything(tmp_path, madeup_out)
    po = world_.deps.store.versions(PO)[-1]
    path = tmp_path / tryout.file_name(po, world_.now[0])
    path.write_bytes(tryout.confirmation_pdf(po, "price_large", world_.now[0]))
    case = open_upload_case(world_.root, [path], PO, "confirmation", world_.now[0])
    for item in run_case(case, world_.deps).review_items:
        decide(case, item.item_id, "confirm")
    close_case(case, world_.deps)
    nl = read_nl(world_, case.case_id)
    in_order(nl, "Dit is een proefdocument.", "Wat er in Exact zou moeten", "Uit een proefdocument: niet in Exact doen.")
    en = text_of(dossier(world_.root, case.case_id, world_.deps.settings, "en"))
    assert "Wat er in Exact moest" not in nl and "What would have to be done in Exact" in en and "What had to be done in Exact" not in en
    assert "Nog in te voeren in Exact." not in nl and "Klaargezet: dit doet u zelf in Exact." not in nl
    assert nl.count("Uit een proefdocument: niet in Exact doen.") == 3          # the price, the confirmation and the status


@pytest.mark.parametrize("language,seen", [("nl", "Op 12-11-2026 om 09:30 vinkte u dit punt af: De leverancier heeft geantwoord: lees het antwoord."),
                                           ("en", "On 12-11-2026 at 09:30 you ticked this point off: The supplier answered: read the reply.")])
def test_a_point_without_a_value_is_ticked_off_and_keeps_no_value(tmp_path, language, seen):
    items = [item_of("RI1", "supplier answered: read the reply", None, None, None, None), item_of("RI2", "no answer in 3 working days", None, None, None, None)]
    cases, case_id = review_case(tmp_path, items)
    decided_at(load_case(cases, case_id), "RI1", "keep", 30)
    text = text_of(dossier(cases, case_id, LIMITS, language))
    assert seen in text and "hield u" not in text and "you kept" not in text
    assert "Dit is nog niet uitgevoerd" not in text and "not been carried out" not in text          # a tick is done the moment it is made


@pytest.mark.parametrize("language,seen", [("nl", "Op 12-11-2026 om 09:30 vinkte u het punt af."),
                                           ("en", "On 12-11-2026 at 09:30 you ticked the point off.")])
def test_the_only_point_of_a_case_without_a_value_is_not_told_twice(tmp_path, language, seen):
    cases, case_id = review_case(tmp_path, [item_of("RI1", "supplier answered: read the reply", None, None, None, None)])
    decided_at(load_case(cases, case_id), "RI1", "keep", 30)
    text = text_of(dossier(cases, case_id, LIMITS, language))
    assert seen in text and text.count("lees het antwoord" if language == "nl" else "read the reply") == 1


def test_a_charge_the_close_takes_over_is_no_point_when_one_is_counted(tmp_path):
    charge = item_of("RI2", "standard charge taken over when the case closes: 45,00", "line_presence", None, "45.00", "F2")
    items = [item_of("RI1", "supplier answered: read the reply", None, None, None, None), charge.model_copy(update={"settled": True})]
    cases, case_id = review_case(tmp_path, items)
    decided_at(load_case(cases, case_id), "RI1", "keep", 30)
    assert "Op 12-11-2026 om 09:30 vinkte u het punt af." in text_of(dossier(cases, case_id, LIMITS, "nl"))


def test_a_change_looked_at_in_exact_says_what_the_buyer_did_with_it(tmp_path):
    cases, case_id = review_case(tmp_path, [item_of("RI1", "write made, not verified: check in Exact", None, None, None, None)])
    decided_at(load_case(cases, case_id), "RI1", "confirm", 30)
    nl = text_of(dossier(cases, case_id, LIMITS, "nl"))
    assert "op 12-11-2026 om 09:30 liet u de wijziging staan." in nl and "Dit is nog niet uitgevoerd" not in nl
    decided_at(load_case(cases, case_id), "RI1", "keep", 31)
    assert ("on 12-11-2026 at 09:31 you chose to put the old value back. This has not been carried out yet: the case has not been closed."
            in text_of(dossier(cases, case_id, LIMITS, "en")))
