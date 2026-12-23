"""The two functions the review page calls for the notes of a case (aid/review/notes_view.py), tested without the page library."""
import json

from aid.review.i18n import STRINGS
from aid.review.notes_view import case_notes, notes_markdown, row_text, row_texts


def case_with(tmp_path, notes, name="c1"):
    root = tmp_path / name
    (root / "steps").mkdir(parents=True)
    if notes is not None:
        (root / "steps" / "02_notes.json").write_text(json.dumps(notes), encoding="utf-8")
    return root


BANK = {"kind": "bank", "page": 1, "line": 12, "text": "IBAN NL91 ABNA 0417 1643 00 <b>new</b>", "warn": True}
FREIGHT = {"kind": "freight", "page": 1, "line": 13, "text": "Vrachtkosten EUR 35,00", "warn": False}


def test_the_notes_of_a_case_come_with_a_label_in_the_language_and_the_text_as_printed(tmp_path):
    root = case_with(tmp_path, [BANK, FREIGHT])
    nl, en = case_notes(root, "nl"), case_notes(root, "en")
    assert [(n.kind, n.label, n.warn) for n in nl] == [("bank", "Bankgegevens op de bevestiging", True),
                                                       ("freight", "Buiten de regels staan vracht- of verpakkingskosten. "
                                                        "Voeg ze zelf toe in Exact als ze voor deze order gelden.", False)]
    assert en[0].label == "Bank details on the confirmation" and nl[0].text == BANK["text"]


def test_a_case_without_notes_a_missing_file_and_a_damaged_file_show_nothing(tmp_path):
    assert case_notes(case_with(tmp_path, None), "nl") == [] and notes_markdown([], "nl") == "" and row_text(case_with(tmp_path, None, "d"), "nl") == ""
    bad = case_with(tmp_path, None, "b")
    (bad / "steps" / "02_notes.json").write_text("{not json", encoding="utf-8")
    assert case_notes(bad, "nl") == [] and row_text(bad, "nl") == ""
    assert case_notes(tmp_path / "gone", "nl") == []
    odd = case_with(tmp_path, [{"kind": "unknown kind", "text": "x"}, 5, BANK], "o")
    assert [n.kind for n in case_notes(odd, "nl")] == ["bank"]


def test_the_block_above_the_points_names_the_header_and_escapes_the_text(tmp_path):
    block = notes_markdown(case_notes(case_with(tmp_path, [BANK]), "nl"), "nl")
    assert block.startswith("**Let op: dit staat ook op de bevestiging, buiten de regels:**")
    assert "<b>" not in block and "\\<b\\>" in block and "Bankgegevens op de bevestiging" in block
    assert notes_markdown(case_notes(case_with(tmp_path, [BANK], "e"), "en"), "en").startswith("**Note: the confirmation also says, outside the lines:**")


def test_the_short_text_of_a_row(tmp_path):
    assert row_text(case_with(tmp_path, [BANK]), "nl") == "Let op: bankgegevens op de bevestiging"
    assert row_text(case_with(tmp_path, [BANK], "e"), "en") == "Note: bank details on the confirmation"
    assert row_text(case_with(tmp_path, [FREIGHT], "f"), "nl").startswith("Buiten de regels staan vracht- of verpakkingskosten.")


def test_row_texts_reads_each_case_of_the_cases_root_once_and_leaves_out_the_others(tmp_path):
    case_with(tmp_path, [BANK], "a")
    case_with(tmp_path, None, "b")
    assert row_texts(tmp_path, ["a", "b", "../x", "missing"], "nl") == {"a": "Let op: bankgegevens op de bevestiging"}


def test_every_kind_has_a_label_in_both_languages_without_a_dash():
    for language in ("nl", "en"):
        for kind in ("instruction", "bank", "surcharge", "minimum", "price_not_binding", "payment", "address", "partial", "freight", "bank_other"):
            text = STRINGS[language][f"note_kind:{kind}"]
            assert text and not {chr(8212), chr(8211)} & set(text)
        assert STRINGS[language]["note_header"]


def test_the_table_of_all_cases_shows_the_note_in_place_of_nothing_to_do():
    from datetime import datetime

    from aid.review import status as aid_status
    from aid.review.page import _all_html
    line = aid_status.CaseLine("c1", "250101", "S01", datetime(2026, 11, 16, 8, 0), "closed_itself", None)
    plain = _all_html([line], set(), "nl")
    noted = _all_html([line], set(), "nl", noted={"c1": "Let op: bankgegevens op de bevestiging"})
    assert "Niets te doen." in plain and "Let op: bankgegevens op de bevestiging" in noted and "Niets te doen." not in noted
    other = _all_html([line._replace(case_id="c2")], set(), "nl", noted={"c1": "Let op: x <b>"})
    assert other == plain.replace("c1", "c2")
