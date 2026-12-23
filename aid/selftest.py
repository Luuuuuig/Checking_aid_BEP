"""The self-test of the set-up: one press runs a few of the project's own made-up confirmations through the whole chain in a temporary
folder, with the reader without AI and every message written to a file only, and says "5 van 5 goed" or which step failed and what to do.
It shows that the program works on this PC: its packages (the modules the start checks), the fonts and the pictures of a page, writing and
renaming a file, the made-up cases through the intake, the reading, the comparison and the routing, and the text recognition when it is
there. It does not import the page library.

What it never touches: the folder of the cases, the store of the orders, the inbox, the lists and the settings of the assistant. All of
its files stand in a folder of its own under the PC's temporary folder (CASES of aid/madeup/out are read, never written), removed when the
test ends. It makes no web call and sends nothing to any AI service, and a step that would run on past DEADLINE seconds in all is told as
too slow, so that a test never holds a window for more than a minute. It runs from the portable folder, which holds aid/madeup/out
(PROGRAM_FOLDERS of aid/portable.py).

run gives a Result of Checks, one for each step: the pieces of the PC (parts, pictures, writing), each made-up case of CASES, and the text
recognition (skipped while it is not on this PC). sentence tells a result in a language.
"""
import contextlib
import io
import os
import shutil
import tempfile
import time
from pathlib import Path
from typing import NamedTuple

from aid import batch, demo
from aid.case import load_case
from aid.patient_replace import patient_replace
from aid.readers import ocr_text
from aid.readers.ocr_text import installed
from aid.settings import load_settings

CASES = ("MU01", "MU02", "MU03", "MU04", "MU06")      # confirmations of the made-up set that the parser reads (MU06 goes to review)
DEADLINE = 50.0                                       # seconds in all, after which a step is not started
OCR_WAIT = 40.0                                       # seconds the text recognition may take on its one small picture


class Check(NamedTuple):
    """One step of the test: its key (the text of its name and of what to do stands under "selftest:<key>"), whether it went well, None
    when it was left out, and the detail for the page when it did not."""
    key: str
    ok: bool | None
    detail: str = ""


class Result(NamedTuple):
    """What a run found."""
    checks: tuple[Check, ...]
    seconds: float

    @property
    def done(self) -> list[Check]:
        """The steps that ran (not the ones that were left out)."""
        return [check for check in self.checks if check.ok is not None]

    @property
    def good(self) -> int:
        """How many of them went well."""
        return sum(1 for check in self.done if check.ok)


def run(*, ocr: bool | None = None, cases: tuple[str, ...] = CASES, now=time.monotonic) -> Result:
    """Run the test (see the module docstring). `ocr` forces the text recognition step on or off; None looks whether it is here."""
    started = now()
    folder = Path(tempfile.mkdtemp(prefix="inkoop-zelftest-"))
    checks: list[Check] = []

    def step(key: str, work) -> None:
        if now() - started > DEADLINE:
            checks.append(Check(key, False, "too slow"))
            return
        try:
            work(checks)
        except Exception as error:                # a step never stops the others; its class is all the page shows of it
            checks.append(Check(key, False, type(error).__name__))

    try:
        step("parts", lambda out: out.append(_parts()))
        step("pictures", lambda out: out.append(_pictures()))
        step("writing", lambda out: out.append(_writing(folder)))
        step("cases", lambda out: out.extend(_cases(folder, cases)))
        wanted = installed() if ocr is None else ocr         # packages that are there and do not start are a fault to show
        if wanted:
            step("ocr", lambda out: out.append(_ocr()))
        else:
            checks.append(Check("ocr", None))
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    return Result(tuple(checks), now() - started)


def _parts() -> Check:
    """The modules the start checks can be imported (aid/portable.py self_check)."""
    from aid import portable
    missing = portable.self_check()
    return Check("parts", not missing, ", ".join(str(name) for name in missing))


def _pictures() -> Check:
    """A page of a made-up confirmation can be drawn as a picture, with a box and a number on it, in the fonts of the program."""
    import pypdfium2 as pdfium
    from PIL import ImageDraw, ImageFont
    pdf = pdfium.PdfDocument(str(demo.MADEUP_OUT / "MU01_conf.pdf"))
    try:
        picture = pdf[0].render(scale=1.0).to_pil().convert("RGB")
    finally:
        pdf.close()
    draw = ImageDraw.Draw(picture)
    draw.rectangle((10, 10, 120, 40), outline="red", width=2)
    draw.text((14, 14), "1", fill="red", font=ImageFont.load_default())
    buffer = io.BytesIO()
    picture.save(buffer, "PNG")
    return Check("pictures", picture.width > 100 and picture.height > 100 and buffer.tell() > 1000)


def _writing(folder: Path) -> Check:
    """A file can be written, flushed, renamed over another and read back in a folder of this PC."""
    target = folder / "writing.txt"
    temporary = folder / ".writing.tmp"
    with open(temporary, "wb") as handle:
        handle.write(b"first")
    patient_replace(temporary, target)
    with open(temporary, "wb") as handle:
        handle.write("tweede é".encode())
        handle.flush()
        os.fsync(handle.fileno())
    patient_replace(temporary, target)
    return Check("writing", target.read_text(encoding="utf-8") == "tweede é" and not temporary.exists())


def _cases(folder: Path, cases: tuple[str, ...]) -> list[Check]:
    """The made-up cases through the whole chain with the parser as reader and messages as files only, in a folder of their own. One
    check for each case: it went well when the case has a result that is not a failure; a failure names the step it failed at."""
    from aid.review import status
    out = folder / "chain"
    out.mkdir()
    settings_path = demo.write_settings(out, files_only=True)
    cases_path = demo.write_cases(out, list(cases))
    (out / "inbox").mkdir()
    sink = io.StringIO()
    with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
        batch.main(["--cases", str(cases_path), "--po-dir", str(demo.MADEUP_OUT), "--settings", str(settings_path), "--reader", "parser",
                    "--out", str(out / "summary.csv")])
    root = load_settings(settings_path).cases_root
    found = []
    for case_id in sorted(path.name for path in root.iterdir() if (path / "case.json").exists()):
        try:
            result = load_case(root, case_id).read_step("result")["status"]
        except (OSError, ValueError, KeyError):
            result = "failed"
        step = status.failed_step(root, case_id) if result == "failed" else None
        found.append(Check("case", result != "failed", step or ""))
    missing = len(cases) - len(found)
    return found + [Check("case", False, "no result")] * max(missing, 0)


def _ocr() -> Check:
    """The text recognition reads a small picture with a printed number, within OCR_WAIT seconds."""
    import threading
    from PIL import Image, ImageDraw
    picture = Image.new("RGB", (420, 90), "white")
    ImageDraw.Draw(picture).text((10, 20), "ORDER 250101  12,50", fill="black", font=_big_font())
    found: list = []
    worker = threading.Thread(target=lambda: found.append(ocr_text._engine().read(picture)), daemon=True)
    worker.start()
    worker.join(OCR_WAIT)
    return Check("ocr", bool(found and found[0].segments), "" if found else "too slow")


def _big_font():
    """A font large enough to read: the one of the platform when PIL finds it, else the small default one."""
    from PIL import ImageFont
    try:
        return ImageFont.load_default(size=40)
    except TypeError:                              # an old PIL: no sized default
        return ImageFont.load_default()


def sentence(result: Result, strings: dict[str, str]) -> str:
    """The result in words: "5 van 5 goed", and, for each step that failed, its name, the step it failed at and what to do."""
    total = len(result.done)
    head = strings["selftest_result"].format(good=result.good, total=total)
    failed = [check for check in result.done if not check.ok]
    if not failed:
        return head
    lines = []
    for check in failed:
        name = strings[f"selftest:{check.key}"]
        step_words = strings.get(f"fail_step:{check.detail}") if check.key == "case" else None
        where = strings["selftest_at"].format(step=step_words) if step_words else ""
        lines.append(f"{name}{where}: {strings[f'selftest_fix:{check.key}']}")
    return " ".join([head + ".", *lines])
