"""Tests of the guard against an incomplete reading (aid/pipeline.py, "An incomplete reading"): a reading by an AI service that left
out lines whose item codes stand in the text layer of the confirmation is read once more, and when the second reading leaves lines
out as well, the whole case goes to the buyer by the pipeline's rule I01. Made-up data only; the AI service is a stand-in client that
returns a chosen reading, and nothing leaves the PC."""
import json
from datetime import date

from aid.notify import build_digest
from aid.pipeline import INCOMPLETE_RULE, incomplete_reason, read_with_parser, run_case
from aid.readers.llm_client import LlmResponse, ReaderError, RecordedClient
from aid.readers.supplier_llm import read_supplier_document, reading_request
from aid.review.app import load_case_view, page_rows
from aid.review.i18n import STRINGS, reason_label
from aid.sources.upload import open_upload_case
from aid.tests.conftest import REPO_ROOT, deps

RECORDED = REPO_ROOT / "aid" / "tests" / "fixtures" / "recorded"
NOW_STEPS = "02_completeness.json"
LABEL = {"nl": ("De lezing van de orderbevestiging is onvolledig. Regels die op het document staan maar in de lezing ontbreken: 27. De "
                "assistent vroeg de leverancier niets en bereidde niets voor: controleer de orderbevestiging zelf."),
         "en": ("The reading of the confirmation is incomplete. Lines that stand on the document but are missing in the reading: 27. "
                "The assistant asked the supplier nothing and prepared nothing: check the confirmation yourself.")}


class StandIn:
    """A stand-in for the AI service: it answers the requests with the given texts in turn, with the given output tokens, and calls
    no model. An answer that is an exception is raised."""
    name = "stand-in"

    def __init__(self, *answers):
        self.answers, self.requests = list(answers), []

    def complete(self, req):
        self.requests.append(req)
        answer, tokens = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return LlmResponse(text=answer, model="stand-in-model", input_tokens=9000, output_tokens=tokens, seconds=1.0,
                           request_id=f"r{len(self.requests)}")


def reader_of(client):
    return lambda path, kind: read_supplier_document(path, client, kind)


def whole(madeup_out, case: str, keep: int | None = None) -> str:
    """The parser's reading of the made-up confirmation as the answer of the service, with its first `keep` lines only."""
    doc = read_with_parser(madeup_out / f"{case}_conf.pdf", "confirmation")
    return doc.model_copy(update={"lines": doc.lines[:keep] if keep is not None else doc.lines}).model_dump_json()


def run(d, madeup_out, case: str, po_number: str, client, document: str | None = None):
    c = open_upload_case(d.settings.cases_root, [madeup_out / (document or f"{case}_conf.pdf")], po_number, "confirmation", d.clock())
    return c, run_case(c, d.model_copy(update={"reader": reader_of(client)}))


def parsed(tmp_path, madeup_out, case: str, po_number: str):
    """The result of the case read by the template parser, in a folder of its own: the outcome without the guard."""
    d = deps(tmp_path / "parsed", madeup_out)
    return run_case(open_upload_case(d.settings.cases_root, [madeup_out / f"{case}_conf.pdf"], po_number, "confirmation", d.clock()), d)


def audit(c) -> dict:
    return json.loads((c.root / "audit.json").read_text(encoding="utf-8"))


def outcome(r) -> tuple:
    return (r.status, [(a.rule_id, a.route, a.finding_ids) for a in r.actions], [(m["rule_id"], m["template"]) for m in r.messages],
            [(e.rule_id, e.op.kind, e.status) for e in r.write_entries], [(i.finding_id, i.reason) for i in r.review_items])


def test_a_reading_of_5_of_the_32_lines_of_mu04_is_read_again_and_the_whole_second_reading_is_used(tmp_path, madeup_out):
    """MU04 as an AI service once read it: 5 of its 32 lines, a valid answer. The 27 left out stand on the document, so the
    document is read once more; the second reading is whole and the case goes on as with a whole reading the first time. The record
    shows both readings with their tokens."""
    d = deps(tmp_path, madeup_out)
    client = StandIn((whole(madeup_out, "MU04", 5), 3300), (whole(madeup_out, "MU04"), 16400))
    c, r = run(d, madeup_out, "MU04", "250104", client)
    _, plain = run(deps(tmp_path / "plain", madeup_out), madeup_out, "MU04", "250104", StandIn((whole(madeup_out, "MU04"), 16400)))
    assert len(client.requests) == 2 and client.requests[0] == client.requests[1] == reading_request(madeup_out / "MU04_conf.pdf")
    assert outcome(r) == outcome(plain) and r.status == "closed"
    assert len(c.read_step("read_document")["lines"]) == 32
    completeness = c.read_step("completeness")
    assert completeness["used"] == 2 and completeness["complete"] is True
    first, second = completeness["readings"]
    assert (len(first["document"]["lines"]), len(first["left_out"]), first["output_tokens"]) == (5, 27, 3300)
    assert (second["lines"], second["left_out"], second["output_tokens"]) == (32, [], 16400)
    assert first["left_out"][0] == "KM-0406" and "document" not in second
    calls = [(call["kind"], call["output_tokens"], call["request_id"]) for call in audit(c)["calls"]]
    assert calls == [("reader", 3300, "r1"), ("reader", 16400, "r2")]
    assert [step["name"] for step in audit(c)["steps"]][:3] == ["po_versions", "completeness", "read_document"]


def test_a_second_reading_that_leaves_lines_out_again_gives_the_case_to_the_buyer(tmp_path, madeup_out):
    """Both readings give 5 of the 32 lines: one REVIEW action of the pipeline's rule I01 for the whole case, with the reason that
    counts the 27 lines; no question to the supplier and no change prepared. The review page and the digest name the reason by its
    label, with the count, in both languages."""
    d = deps(tmp_path, madeup_out)
    c, r = run(d, madeup_out, "MU04", "250104", StandIn((whole(madeup_out, "MU04", 5), 3300), (whole(madeup_out, "MU04", 5), 3310)))
    reason = incomplete_reason(27)
    assert INCOMPLETE_RULE == "I01" and reason == "reading incomplete: 27 lines that stand on the document are missing in the reading"
    finding_ids = [flag.flag_id for flag in r.findings.flags]
    assert len(finding_ids) == 27 and {flag.field for flag in r.findings.flags} == {"line_presence"}
    assert [(a.rule_id, a.route, a.finding_ids, a.reason) for a in r.actions] == [("I01", "REVIEW", finding_ids, reason)]
    assert (r.status, r.messages, r.write_entries) == ("review", [], [])
    assert {item.reason for item in r.review_items} == {reason} and len(r.review_items) == 27
    assert [decision["rule_id"] for decision in audit(c)["decisions"]] == ["I01"]
    assert not (d.settings.cases_root / "prepared").exists() or not any((d.settings.cases_root / "prepared").iterdir())
    completeness = c.read_step("completeness")
    assert completeness["complete"] is False and [len(reading["left_out"]) for reading in completeness["readings"]] == [27, 27]
    assert [call["output_tokens"] for call in audit(c)["calls"]] == [3300, 3310]
    for language in ("nl", "en"):
        assert reason_label(reason, STRINGS[language]) == LABEL[language]
        assert LABEL[language] in str(page_rows(load_case_view(c).flags, language)), language
        digest = build_digest([r], [], d.settings.model_copy(update={"language": language}), date(2026, 12, 2))
        assert LABEL[language] in digest.text, language
    assert reason_label(incomplete_reason(1), STRINGS["nl"]) == LABEL["nl"].replace(": 27.", ": 1.")


def test_a_second_reading_that_fails_leaves_the_first_reading_and_the_case_to_the_buyer(tmp_path, madeup_out):
    """The second request is refused (a ReaderError of the client): the case goes on with the first reading and goes to the buyer by
    I01, as when the second reading leaves lines out."""
    d = deps(tmp_path, madeup_out)
    refused = ReaderError("refused", LlmResponse(text="", model="stand-in-model", input_tokens=9000, output_tokens=0, seconds=1.0, request_id="r2"))
    c, r = run(d, madeup_out, "MU04", "250104", StandIn((whole(madeup_out, "MU04", 5), 3300), (refused, 0)))
    assert [(a.rule_id, a.reason) for a in r.actions] == [("I01", incomplete_reason(27))] and (r.messages, r.write_entries) == ([], [])
    assert len(c.read_step("read_document")["lines"]) == 5 and [call["request_id"] for call in audit(c)["calls"]] == ["r1", "r2"]
    assert c.read_step("completeness")["readings"][1]["error"].startswith("ReaderError")


def test_a_document_without_a_text_layer_is_not_checked(tmp_path, madeup_out):
    """MU05 is a scan: its reading with one of its three lines is taken as it is and read once; the guard does not check it."""
    d = deps(tmp_path, madeup_out)
    recorded = json.loads(RecordedClient(RECORDED).complete(reading_request(madeup_out / "MU05_conf.pdf")).text)
    one = json.dumps(recorded | {"lines": recorded["lines"][:1]})
    client = StandIn((one, 400))
    c, r = run(d, madeup_out, "MU05", "250105", client)
    assert len(client.requests) == 1 and not (c.root / "steps" / NOW_STEPS).exists()
    assert INCOMPLETE_RULE not in [a.rule_id for a in r.actions] and r.status != "failed"


def test_a_po_line_whose_code_stands_nowhere_on_the_confirmation_is_handled_as_before(tmp_path, madeup_out):
    """MU17: a line of the PO is not on the confirmation, so its code stands nowhere in the text. A whole reading is read once, and
    the case ends as it does without the guard: the missing line is asked of the supplier."""
    client = StandIn((whole(madeup_out, "MU17"), 900))
    c, r = run(deps(tmp_path, madeup_out), madeup_out, "MU17", "250117", client)
    plain = parsed(tmp_path, madeup_out, "MU17", "250117")
    assert len(client.requests) == 1 and not (c.root / "steps" / NOW_STEPS).exists()
    assert outcome(r) == outcome(plain) and any(a.rule_id == "R07" for a in r.actions)


def test_an_extra_line_on_the_confirmation_is_handled_as_before(tmp_path, madeup_out):
    """MU18: the confirmation has a line that the PO does not have. Read once, and the case ends as it does without the guard."""
    client = StandIn((whole(madeup_out, "MU18"), 900))
    c, r = run(deps(tmp_path, madeup_out), madeup_out, "MU18", "250118", client)
    plain = parsed(tmp_path, madeup_out, "MU18", "250118")
    assert len(client.requests) == 1 and not (c.root / "steps" / NOW_STEPS).exists() and outcome(r) == outcome(plain)


def test_a_merged_line_carries_the_codes_it_names(tmp_path, madeup_out):
    """MU19 prints "KM-1901 / KM-1902" on one line: the reading carries both codes, so nothing is left out and it is read once."""
    client = StandIn((whole(madeup_out, "MU19"), 900))
    c, r = run(deps(tmp_path, madeup_out), madeup_out, "MU19", "250119", client)
    assert len(client.requests) == 1 and not (c.root / "steps" / NOW_STEPS).exists()


def test_the_template_reader_is_not_checked(tmp_path, madeup_out):
    """A reader that is no AI service's (the template parser) is taken as it is, also when its reading lacks lines that stand on the
    document: read once, and the case goes on as without the guard, the missing lines asked of the supplier."""
    calls = []

    def short(path, kind):
        calls.append(path)
        doc = read_with_parser(path, kind)
        return doc.model_copy(update={"lines": doc.lines[:5]})
    d = deps(tmp_path, madeup_out).model_copy(update={"reader": short})
    c = open_upload_case(d.settings.cases_root, [madeup_out / "MU04_conf.pdf"], "250104", "confirmation", d.clock())
    r = run_case(c, d)
    assert len(calls) == 1 and not (c.root / "steps" / NOW_STEPS).exists()
    assert INCOMPLETE_RULE not in [a.rule_id for a in r.actions] and any(a.rule_id == "R07" for a in r.actions)


def test_a_case_that_ran_before_the_guard_opens_and_runs_again(tmp_path, madeup_out):
    """A case folder as an earlier version left it, without the step of the guard, opens on the review page like any other; run
    again with a whole reading it writes no step of the guard, and a step file of the guard that an earlier attempt left is
    removed."""
    d = deps(tmp_path, madeup_out)
    c, r = run(d, madeup_out, "MU04", "250104", StandIn((whole(madeup_out, "MU04"), 16400)))
    assert not (c.root / "steps" / NOW_STEPS).exists()
    assert page_rows(load_case_view(c).flags, "nl") is not None
    (c.root / "steps" / NOW_STEPS).write_text("{}", encoding="utf-8")         # left by an earlier attempt
    again = run_case(c, d.model_copy(update={"reader": reader_of(StandIn((whole(madeup_out, "MU04"), 16400)))}), rerun=True)
    assert again.status == r.status and not (c.root / "steps" / NOW_STEPS).exists()


def test_the_reason_is_in_the_manuals_table_in_both_languages():
    """The table of reasons in MANUAL 2.4 holds the reason of I01 with its two labels, the count written N."""
    manual = (REPO_ROOT / "aid" / "MANUAL.md").read_text(encoding="utf-8")
    row = (f"| {incomplete_reason(27).replace('27', 'N')} | {LABEL['nl'].replace(': 27.', ': N.')} | "
           f"{LABEL['en'].replace(': 27.', ': N.')} |")
    assert row in manual


def test_a_failure_of_the_service_during_the_second_reading_leaves_the_case_for_the_next_pass(tmp_path, madeup_out):
    """The service fails as a whole (as a refused key or no connection does) while the document is read the second
    time: the runner's rules for such a failure hold, as for a first reading. The case keeps no result and no step of the guard, and
    the next pass reads it from the start: there the second reading is whole and the case goes on as usual."""
    from aid.case import open_case
    from aid.readers.copilot_client import CopilotError
    from aid.runner import run_loop
    d = deps(tmp_path, madeup_out)
    client = StandIn((whole(madeup_out, "MU04", 5), 3300), (CopilotError("no connection"), 0),
                     (whole(madeup_out, "MU04", 5), 3300), (whole(madeup_out, "MU04"), 16400))
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    d = d.model_copy(update={"reader": reader_of(client), "settings": d.settings.model_copy(update={"watched_folder": inbox})})
    c = open_case(d.settings.cases_root, "confirmation", [madeup_out / "MU04_conf.pdf"], "250104", d.clock())
    run_loop(d, tmp_path / "STOP", poll_seconds=0, max_passes=1)
    assert len(client.requests) == 2 and not (c.root / "steps" / "08_result.json").exists()
    assert not (c.root / "steps" / NOW_STEPS).exists()
    assert (d.settings.cases_root / "runner.log").read_text(encoding="utf-8").strip().endswith("CopilotError: no connection")
    run_loop(d, tmp_path / "STOP", poll_seconds=0, max_passes=1)
    assert len(client.requests) == 4 and c.read_step("result")["status"] == "closed"
    assert c.read_step("completeness")["used"] == 2


def test_the_reason_of_one_line_left_out_speaks_of_one_line():
    """The reason in the records reads right for one line as for more, and the page's label still finds its count."""
    assert incomplete_reason(1) == "reading incomplete: 1 line that stands on the document is missing in the reading"
    assert incomplete_reason(2) == "reading incomplete: 2 lines that stand on the document are missing in the reading"
    assert reason_label(incomplete_reason(1), STRINGS["en"]) == LABEL["en"].replace(": 27.", ": 1.")
