"""Tests of the plain words of each reason (aid/review/reason_words.py): every reason of the manual's table 2.4 has its sentence, in both
languages, and a reason without one shows nothing."""
import re
from pathlib import Path

from aid.review.i18n import STRINGS, reason_label
from aid.review.reason_words import help_html, reason_help

MANUAL = Path(__file__).resolve().parents[1] / "MANUAL.md"


def manual_reasons() -> list[str]:
    """The reasons of the first column of the two tables of section 2.4 of the manual, a number written N and a tail written ... made
    into a real number and a real tail."""
    text = MANUAL.read_text(encoding="utf-8")
    section = text[text.index("### 2.4 What the review reasons mean"):text.index("### 2.5 ")]
    found = []
    for row in section.splitlines():
        cells = [cell.strip() for cell in row.strip().strip("|").split("|")]
        if row.startswith("|") and len(cells) == 4 and cells[0] not in ("Reason in the records", "---"):
            found.append(re.sub(r"\bN\b", "3", cells[0]).replace(" ...", " x").replace("...", "x").replace("any other", "other"))
    return found


def test_every_reason_of_the_manual_has_a_label_and_a_sentence_in_both_languages():
    reasons = manual_reasons()
    assert len(reasons) >= 50
    for reason in reasons:
        for language in ("nl", "en"):
            strings = STRINGS[language]
            assert reason_label(reason, strings) is not None, reason
            sentence = reason_help(reason, strings)
            assert sentence and len(sentence) > 10, (reason, language)
            assert "—" not in sentence and "–" not in sentence


def test_the_languages_hold_the_same_help_keys_and_no_english_in_dutch():
    keys = lambda language: {key for key in STRINGS[language] if key.startswith("reason_help:")}
    assert keys("nl") == keys("en")
    assert reason_help("merged line", STRINGS["nl"]) == "De leverancier zette meer dan een orderregel op een regel. Tel de bedragen op en vergelijk met de bevestiging."
    assert reason_help("merged line", STRINGS["en"]).startswith("The supplier put more than one order line")


def test_every_reason_with_a_label_has_its_sentence_and_no_sentence_lacks_its_label():
    """The labels of the reasons and their sentences stand apart in aid/review/i18n.py: a new reason needs both, in both languages."""
    for language in ("nl", "en"):
        labels = {key[len("reason:"):] for key in STRINGS[language] if key.startswith("reason:")}
        assert labels == {key[len("reason_help:"):] for key in STRINGS[language] if key.startswith("reason_help:")}


def test_a_reason_without_a_sentence_shows_nothing():
    assert reason_help("a reason nobody wrote", STRINGS["nl"]) is None and help_html("a reason nobody wrote", STRINGS["nl"]) == ""
    assert help_html("total only", STRINGS["nl"]).startswith('<p class="ia-point-help">')
