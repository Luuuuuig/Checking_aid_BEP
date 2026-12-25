"""What the safe mode would have meant: the closed cases of the last days held against the mode, without the AI service.

The company will want to know what the setting safety_mode costs before it turns it on. The model's own answers stand in steps/02_order_check.json of
each case, in the form of the check, so the mode can be tried on them: each closed case is run again in a temporary folder, with a stand-in client
that gives the recorded answer, against its own document and the version of the order it was closed with (steps 01 and 03 of the case; a version the
store got later is not used), with the mode on. A case counts as one that would have come to the buyer only when a rule of the safe mode (S01 to S08)
stops it. The case folders, the store and the
settings are only read; nothing is written but in the temporary folder, which is removed, and no message is sent and no change prepared. A case that
cannot be judged is counted apart ("not judged") with its cause: no saved answer (no record of a check and no Document of the reading path), another
reader (a layout template, or a check that was not used or failed), not exactly one version of the order (the case's record names none) or a case that
could not be run again. A case of the reading path (the LLM reader without the order in hand) is run again from the Document that step 02 recorded.
A case that the mode would send to the buyer is told apart from one that would only wait for the supplier (a question is asked), and the folders
under the cases folder that could not be read are counted. The settings that send a whole case to the buyer (first_cases_review,
review_suppliers, messages_off_suppliers, authorization_limit) are off in the trial: the case closed by itself, so none of them held for it then,
and one turned on since is not the safe mode's work.

    python -m aid.safety_check --settings <file> [--days 30] [--cases <folder>] [--csv <file>]

prints a short table in the language of the settings: how many cases closed by themselves, how many of those would have come to the buyer, and for each
of those its lines and the reason; --csv writes the rows. trial gives the same as a Report, sentence one sentence of it and page_sentence the sentence
for the page, computed on a press of its button and never on a load. A fault never raises out of page_sentence.
"""
import argparse
import csv
import json
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel

from aid.case import load_case, open_case
from aid.decider import NoDecider
from aid.execution.writer import PreparedWriter
from aid.pipeline import Deps, read_with_parser, run_case
from aid.po_store import PoStore, PoVersion
from aid.pricelist import _as_text
from aid.readers.llm_client import LlmResponse
from aid.readers.order_check import order_checker
from aid.review import status as aid_status
from aid.review.i18n import STRINGS, reason_label
from aid.schema import Document
from aid.settings import Settings, load_settings

DAYS = 30                                        # the days looked back when no number is given
ASKS = ("R06", "R07", "R08")                     # the routing's rules that ask the supplier: a case they hold would wait, not close
# The rules that hold a case only with the safe mode on: its own (aid/safe_mode.py), the total of a confirmation with a text layer (C03) and the other
# orders a document names (M01).
SAFE_RULES = frozenset({*(f"S{number:02d}" for number in range(1, 9)), "C03", "M01"})


# The settings that send a whole case to the buyer whatever its findings, at the value that sends none: a switch turned on after a case closed by itself
# is not the safe mode's work (first_cases_review 0: the case did close by itself then).
_NO_SWITCH = {"first_cases_review": 0, "review_suppliers": [], "messages_off_suppliers": [], "authorization_limit": None}
CAUSES = ("no_answer", "other_reader", "no_order", "failed")      # why a case could not be judged


class Row(BaseModel):
    """A closed case as the trial judged it: its id, its order and supplier, whether it could be judged (and if not, `cause`), whether it would come
    to the buyer or only wait for the supplier, the rules that say so and the lines and reasons in plain words."""
    case_id: str
    po_number: str | None = None
    supplier: str | None = None
    judged: bool
    cause: str | None = None
    comes_to_buyer: bool = False
    waits: bool = False
    rules: list[str] = []
    lines: list[str] = []


class Report(BaseModel):
    """The trial: the days, the cases that closed by themselves in them, those that could be judged and those not, how many would have come to the
    buyer, and a row for each case."""
    days: int
    rows: list[Row]
    unreadable: int = 0                          # the folders under the cases folder that could not be read

    @property
    def closed(self) -> int:
        return len(self.rows)

    @property
    def judged(self) -> int:
        return sum(row.judged for row in self.rows)

    @property
    def not_judged(self) -> int:
        return self.closed - self.judged

    @property
    def to_buyer(self) -> int:
        return sum(row.comes_to_buyer for row in self.rows)

    @property
    def to_wait(self) -> int:
        return sum(row.waits for row in self.rows)

    def not_judged_by(self, cause: str) -> int:
        return sum(1 for row in self.rows if not row.judged and row.cause == cause)


class _Recorded:
    """The client of a trial: it answers the question and the form with the recorded texts and calls no model."""
    name = "recorded"

    def __init__(self, free: str, form: dict):
        self.answers = [json.dumps({"answer": free}), json.dumps(form)]

    def complete(self, request) -> LlmResponse:
        return LlmResponse(text=self.answers.pop(0), model="recorded", input_tokens=0, output_tokens=0, seconds=0.0, request_id="recorded")


def trial(settings: Settings, days: int = DAYS, now: datetime | None = None, cases_root: Path | None = None) -> Report:
    """The trial of the module docstring over the cases closed by themselves in the last `days` days under `cases_root` (the settings' own cases
    folder when none is given). Writes nothing and changes no case."""
    root = Path(cases_root) if cases_root is not None else Path(settings.cases_root)
    now = now or datetime.now()
    lines = [line for line in aid_status.case_lines(root, now, days) if line.state == "closed_itself" and line.opened_at >= now.replace(tzinfo=None) - _days(days)]
    rows = [_judge(settings, root, line, now) for line in sorted(lines, key=lambda line: (line.opened_at, line.case_id))]
    return Report(days=days, rows=rows, unreadable=_unreadable(root))


def _unreadable(root: Path) -> int:
    """The folders under the cases folder that could not be read as a case (the review page's own reading fails on them)."""
    try:
        folders = [path for path in root.iterdir() if path.is_dir() and not path.name.startswith(".")]
    except OSError:
        return 0
    return sum(1 for path in folders if aid_status._stats(path) is not None and aid_status._read(root, path) is aid_status._FAILED)


def _days(days: int):
    from datetime import timedelta
    return timedelta(days=days)


def _judge(settings: Settings, root: Path, line: aid_status.CaseLine, now: datetime) -> Row:
    """The row of one closed case."""
    row = Row(case_id=line.case_id, po_number=line.po_number, supplier=line.supplier, judged=False)
    work = Path(tempfile.mkdtemp(prefix="safety_check_"))
    try:
        case = load_case(root, line.case_id)
        try:
            record = case.read_step("order_check")
        except (OSError, ValueError):
            record = None
        checked = bool(record) and record.get("used") is True and isinstance(record.get("answer"), dict)
        reading = None if checked else _reading(case)                     # the reading path: the Document the case recorded
        if not case.input_files or not (checked or reading is not None):
            return row.model_copy(update={"cause": "no_answer" if record is None else "other_reader"})
        version = _closed_with(case)
        if version is None:
            return row.model_copy(update={"cause": "no_order"})
        trial_settings = settings.model_copy(update={"cases_root": work / "cases", "safety_mode": True, **_NO_SWITCH})
        again = open_case(work / "cases", case.kind, [case.input_files[0]], case.po_number, now)
        deps = Deps(settings=trial_settings, store=_ClosedWith(settings.po_store_root, version, trial_settings.authorization_limit), reader=read_with_parser if reading is None else lambda path, kind: reading,
                    decider=NoDecider(), writer=PreparedWriter(work / "prepared"), mailer=None, clock=lambda: now,
                    checker=order_checker(_Recorded(record.get("free_answer") or "", record["answer"]), True) if checked else None)
        result = run_case(again, deps)
        if checked and again.read_step("order_check").get("used") is not True:
            return row.model_copy(update={"cause": "failed"})
        row.judged = True
        if result.status == "waiting":
            row.waits, row.rules, row.lines = True, [action.rule_id for action in result.actions], _reasons(result, settings.language)
        elif result.status != "closed" and SAFE_RULES.intersection(action.rule_id for action in result.actions):
            row.comes_to_buyer, row.rules, row.lines = True, [action.rule_id for action in result.actions], _reasons(result, settings.language)
        else:
            row.rules = [action.rule_id for action in result.actions]
    except Exception:
        return row.model_copy(update={"judged": False, "comes_to_buyer": False, "waits": False, "cause": "failed"})
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return row


def _closed_with(case) -> PoVersion | None:
    """The version of the order the case was closed with: the one step 03 chose, as step 01 held it; None when the record names none."""
    try:
        chosen = case.read_step("version").get("version")
        held = [PoVersion.model_validate(one) for one in case.read_step("po_versions")["versions"]]
    except (OSError, ValueError, KeyError, AttributeError):
        return None
    return next((one for one in held if chosen is not None and one.version == chosen), None)


class _ClosedWith(PoStore):
    """The store of a trial: what a case is matched against is the version it was closed with, whatever the store got later."""

    def __init__(self, root: Path, version: PoVersion, authorization_limit=None):
        super().__init__(root, authorization_limit)
        self.version = version

    def candidates(self, po_number: str, kind: str) -> list[PoVersion]:
        return [self.version] if po_number == self.version.po_number else []


def _reading(case) -> Document | None:
    """The Document that the LLM reader of the reading path gave for a case, as step 02 holds it; None for any other reading."""
    try:
        doc = Document.model_validate(case.read_step("read_document"))
    except (OSError, ValueError):
        return None
    return doc if doc.reader.startswith("llm:") else None


def _reasons(result, language: str) -> list[str]:
    """The lines and the reasons of a case that would come to the buyer, in plain words: the sentence of each action that is a review, and of each flag
    or item left to the buyer the difference it found."""
    strings, found = STRINGS[language], []
    for action in result.actions:
        if action.route in ("REVIEW", "ASK"):
            found.append(reason_label(action.reason, strings) or action.reason)
    for flag in (result.findings.flags if result.findings is not None else []):
        found.append(f"{strings.get(f'field:{flag.field}', flag.field)}: {reason_label(flag.detail, strings) or flag.detail}")
    return list(dict.fromkeys(found))


_CAUSE_WORDS = {"nl": {"no_answer": "geen bewaard antwoord", "other_reader": "een andere lezer", "no_order": "niet precies een versie van de order",
                       "failed": "niet opnieuw te draaien"},
                "en": {"no_answer": "no saved answer", "other_reader": "another reader", "no_order": "not exactly one version of the order",
                       "failed": "could not be run again"}}


def sentence(report: Report, language: str) -> str:
    """One sentence of the trial: "In de laatste 30 dagen sloten 42 zaken vanzelf af; met de veilige stand waren 5 daarvan bij u gekomen (3 niet
    beoordeeld)."; a case that would only wait for the supplier is named apart; when no case could be judged the sentence says so and gives no
    number of cases for the buyer; the folders that could not be read are named."""
    nl = language == "nl"
    if report.closed and not report.judged:
        text = (f"In de laatste {report.days} dagen sloten {report.closed} zaken vanzelf af, maar geen ervan kon worden beoordeeld"
                if nl else f"In the last {report.days} days {report.closed} cases closed by themselves, but none of them could be judged")
        return text + (_why_not(report, language) or ".") + _unreadable_words(report, language)
    if nl:
        text = (f"In de laatste {report.days} dagen sloten {report.closed} zaken vanzelf af; met de veilige stand {'was' if report.to_buyer == 1 else 'waren'} "
                f"{report.to_buyer} daarvan bij u "
                f"gekomen")
        text += f" en had de assistent bij {report.to_wait} de leverancier om iets gevraagd" if report.to_wait else ""
    else:
        text = f"In the last {report.days} days {report.closed} cases closed by themselves; with the safe mode {report.to_buyer} of them would have come to you"
        text += f" and the assistant would have asked the supplier about {report.to_wait}" if report.to_wait else ""
    return text + (_why_not(report, language, True) or ".") + _unreadable_words(report, language)


def _why_not(report: Report, language: str, bracket: bool = False) -> str:
    """The cases not judged, with their causes: " (3 niet beoordeeld: 2 een andere lezer, 1 geen bewaard antwoord)." or, without a bracket, ": ..."."""
    parts = [f"{report.not_judged_by(cause)} {_CAUSE_WORDS[language][cause]}" for cause in CAUSES if report.not_judged_by(cause)]
    if not parts:
        return ""
    head = ("niet beoordeeld" if language == "nl" else "not judged")
    return f" ({report.not_judged} {head}: {', '.join(parts)})." if bracket else f"; {head}: {', '.join(parts)}."


def _unreadable_words(report: Report, language: str) -> str:
    """The words of the folders that could not be read, "" when there are none."""
    if not report.unreadable:
        return ""
    if report.unreadable == 1:
        return " 1 map kon niet worden gelezen." if language == "nl" else " 1 folder could not be read."
    return (f" {report.unreadable} mappen konden niet worden gelezen." if language == "nl" else f" {report.unreadable} folders could not be read.")


def page_sentence(settings: Settings, language: str, days: int = DAYS) -> str:
    """The sentence for the page beside the switch, computed when the buyer presses the button: the trial over the settings' own cases, and on a
    fault a sentence that says it did not work, never an exception."""
    try:
        return sentence(trial(settings, days), language)
    except Exception:
        return "Dit lukte niet: de zaken zijn niet gelezen." if language == "nl" else "This did not work: the cases were not read."


def table(report: Report, language: str) -> str:
    """The short table of the trial in plain Dutch or English: the sentence, then each case that would come to the buyer with its lines and reasons."""
    head = [sentence(report, language)]
    if report.to_buyer or report.to_wait:
        head.append("Zaak | Inkooporder | Leverancier | Regels en reden" if language == "nl" else "Case | Order | Supplier | Lines and reason")
    for row in report.rows:
        if row.comes_to_buyer or row.waits:
            head.append(f"{row.case_id} | {row.po_number or '-'} | {row.supplier or '-'} | " + ("[leverancier] " if row.waits and language == "nl" else
                                                                                               "[supplier] " if row.waits else "") + " / ".join(row.lines))
    return "\n".join(head)


def write_csv(report: Report, path: Path) -> None:
    """The rows of the trial as a CSV file: one row per closed case. A name or a reason of a supplier that Excel would read as a formula stands
    as text (_as_text of aid/pricelist.py)."""
    with Path(path).open("w", encoding="utf-8", newline="") as target:
        out = csv.writer(target)
        out.writerow(["case_id", "po_number", "supplier", "judged", "cause", "comes_to_buyer", "waits_for_supplier", "rules", "reasons"])
        for row in report.rows:
            out.writerow([_as_text(cell) for cell in (
                row.case_id, row.po_number or "", row.supplier or "", int(row.judged), row.cause or "", int(row.comes_to_buyer), int(row.waits),
                " ".join(row.rules), " / ".join(row.lines))])


def main(argv: list[str] | None = None) -> int:
    """The command of the module docstring. Returns 0, or 2 for a settings file that cannot be read."""
    parser = argparse.ArgumentParser(prog="python -m aid.safety_check", description="What the safe mode would have meant for the closed cases.")
    parser.add_argument("--settings", required=True, type=Path)
    parser.add_argument("--days", type=int, default=DAYS)
    parser.add_argument("--cases", type=Path, default=None, help="a cases folder to read instead of the one of the settings")
    parser.add_argument("--csv", type=Path, default=None, help="write the rows to this file")
    parser.add_argument("--now", default=None, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    try:
        settings = load_settings(args.settings)
    except (OSError, ValueError) as error:
        print(f"The settings cannot be read: {type(error).__name__}", file=sys.stderr)
        return 2
    report = trial(settings, args.days, datetime.fromisoformat(args.now) if args.now else None, args.cases)
    print(table(report, settings.language))
    if args.csv is not None:
        write_csv(report, args.csv)
    return 0


if __name__ == "__main__":
    sys.exit(main())
