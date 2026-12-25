"""Tests of the person who helps (setting help_contact of aid/settings.py, aid/review/contact.py, the chip of aid/review/rail.py): while
the setting is empty every sentence of the page is what it was, "de onderzoeker" included, and once it is filled each sentence that
holds that word names the contact instead."""
import json
import re
from pathlib import Path

import pytest

from aid.review import contact, rail
from aid.review.i18n import STRINGS
from aid.review.layout import LAYOUT_JS, SKELETON_CSS, bar_foot_html, both
from aid.review.setup_css import SETUP_CSS
from aid.settings import Settings, load_settings
from aid.tests.conftest import SETTINGS
from aid.tests.css_rules import blocks, rule

WORDS = {"nl": "onderzoeker", "en": "researcher"}
CONTACT = "IT-helpdesk, 088 123 45 67"


@pytest.fixture(autouse=True)
def no_contact():
    """Every test starts and ends with no contact in use."""
    contact.use(None)
    yield
    contact.use(None)


def test_the_setting_is_empty_by_default_and_left_out_of_a_dump_while_it_is():
    assert SETTINGS.help_contact is None
    assert "help_contact" not in json.loads(SETTINGS.model_dump_json())
    filled = SETTINGS.model_copy(update={"help_contact": CONTACT})
    assert json.loads(filled.model_dump_json())["help_contact"] == CONTACT


def test_the_example_file_does_not_need_the_setting():
    assert load_settings(Path("aid/settings.example.json")).help_contact is None


@pytest.mark.parametrize("value, expected", [("  IT-helpdesk  ", "IT-helpdesk"), ("", None), ("   ", None), (None, None)])
def test_the_setting_is_one_trimmed_line_and_empty_counts_as_none(value, expected):
    assert Settings.model_validate(SETTINGS.model_dump() | {"help_contact": value}).help_contact == expected


@pytest.mark.parametrize("value", ["two\nlines", "x" * 201, "with {braces}", 5])
def test_a_contact_that_is_no_one_short_line_is_refused_by_its_field_and_never_by_its_value(tmp_path, value):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(json.loads(SETTINGS.model_dump_json()) | {"help_contact": value}), encoding="utf-8")
    with pytest.raises(ValueError, match="help_contact") as refused:
        load_settings(path)
    assert "braces}" not in str(refused.value) and "xxx" not in str(refused.value)


@pytest.mark.parametrize("language", ["nl", "en"])
def test_without_a_contact_every_string_is_what_it_was(language):
    plain = {key: dict.__getitem__(STRINGS[language], key) for key in STRINGS[language]}
    assert {key: STRINGS[language][key] for key in plain} == plain
    assert [key for key, text in plain.items() if WORDS[language] in text.lower()], "the page names the researcher today"


@pytest.mark.parametrize("language", ["nl", "en"])
def test_with_a_contact_no_string_names_the_researcher_and_each_names_the_contact(language):
    contact.use(CONTACT)
    held = [key for key, text in dict.items(STRINGS[language]) if WORDS[language] in text.lower()]
    assert len(held) >= 20
    for key in held:
        text = STRINGS[language][key]
        assert WORDS[language] not in text.lower() and CONTACT in text, key
        assert STRINGS[language].get(key) == text
    other = next(key for key in STRINGS[language] if key not in held)
    assert STRINGS[language][other] == dict.__getitem__(STRINGS[language], other)


def test_named_is_the_one_function_that_does_the_change():
    assert contact.named("Geef dit door aan de onderzoeker.", None) == "Geef dit door aan de onderzoeker."
    assert contact.named("Geef dit door aan de onderzoeker.", CONTACT) == f"Geef dit door aan {CONTACT}."
    assert contact.named("Laat de onderzoeker kijken.", CONTACT) == f"Laat {CONTACT} kijken."
    assert contact.named("De onderzoeker kijkt.", CONTACT) == f"{CONTACT} kijkt."
    assert contact.named("Pass this on to the researcher.", CONTACT) == f"Pass this on to {CONTACT}."
    assert contact.named("The researcher knows.", CONTACT) == f"{CONTACT} knows."
    assert contact.named("Nothing to change.", CONTACT) == "Nothing to change."


def test_the_formatted_strings_still_format_with_a_contact():
    contact.use("IT, {x}".replace("{x}", "tel 1"))
    text = STRINGS["nl"]["assistant_pass_old"]
    assert CONTACT.split(",")[0] not in text and "tel 1" in text and text.format(time="10:00")


def test_the_sign_opens_a_box_with_the_contact_and_there_is_none_without_one():
    """"Hulp" is the third sign at the foot of the bar, in the form of the two above it, in both languages at once. Its box holds the whole
    contact and the way to the button that makes the help file; Escape, a press elsewhere and a press on that way close it."""
    assert rail.help_sign_html(None) == "" == rail.help_sign_html("")
    sign = rail.help_sign_html(CONTACT)
    assert sign.startswith('<div class="ia-both"><details class="ia-help-sign"><summary class="ia-sig"><svg class="ia-icon ia-icon-help"')
    summary, _, box = sign.partition("</summary>")
    assert both("help_sign") in summary and CONTACT not in summary                    # the bar is 84 px wide: the contact stands in the box
    assert box.startswith(f'<div class="ia-help-box"><p><b>{CONTACT}</b></p><p>{both("help_sign_text")}</p>')
    assert re.findall(r'data-ia-go="(\w+)"', box) == ["hulpbestand"] and both("support_button") in box
    assert (STRINGS["nl"]["help_sign"], STRINGS["en"]["help_sign"]) == ("Hulp", "Help")
    assert "&lt;b&gt;" in rail.help_sign_html("<b>x</b>") and "<b>x" not in rail.help_sign_html("<b>x</b>")
    assert "Escape" in rail.HELP_SIGN_JS and "[data-ia-go]" in rail.HELP_SIGN_JS
    assert "hulpbestand: 'assistent'" in LAYOUT_JS and "[data-act=\"support-make\"]" in LAYOUT_JS
    test_chip = rail.chip_html(STRINGS["nl"])                 # where only its icon shows, the words are its name and title
    assert 'role="img" aria-label="Proefstand aan" title="Proefstand aan"' in test_chip


def test_the_words_of_the_test_mode_stay_in_the_bar_also_while_somebody_is_named():
    """The head of before had no room for "Proefstand aan" with "Hulp" beside it. In the bar each has a row of its own, so the words of the test
    mode stay beside their icon, whoever helps; only the bar in one row, below 560 px, takes its words to a screen reader."""
    foot, own = rule(SKELETON_CSS, "#bar-foot"), rule(SKELETON_CSS, "#page-head > #help-chip")
    assert (foot["grid-row"], own["grid-row"]) == ("3", "4") and foot["width"] == own["width"] == "var(--ia-bar-w)"
    said = bar_foot_html("running", True)
    assert "Proefstand" in said and "Test mode" in said and "bar-foot" not in SETUP_CSS
    assert not [head for rules in blocks(SKELETON_CSS + SETUP_CSS).values() for head, _ in rules if "help-chip" in head and "ia-sig" in head]


def test_use_keeps_the_contact_for_the_next_lookup_and_none_clears_it():
    contact.use(CONTACT)
    assert contact.current() == CONTACT
    contact.use("   ")
    assert contact.current() is None


HELPDESK = "IT-helpdesk, 088 123 45 67"
MAKER = re.compile(r"onderzoeker|researcher", re.IGNORECASE)


def test_every_sentence_that_names_the_researcher_reads_right_with_the_contact_at_its_end():
    """With a contact set no text names the researcher, and no sentence goes on after the number: a name with a number in the middle of a
    sentence reads wrong ("laat IT-helpdesk, 088 123 45 67 de grens instellen")."""
    from aid.review.i18n import STRINGS
    found = {}
    try:
        contact.use(HELPDESK)
        for language, table in STRINGS.items():
            keys = [key for key, text in dict(table).items() if isinstance(text, str) and re.search("onderzoeker|researcher|uw beheerder|your administrator",
                                                                                                    text, re.IGNORECASE)]
            found[language] = len(keys)
            for key in keys:
                text = table[key]
                assert not MAKER.search(text), (language, key)
                after = text.split(HELPDESK, 1)[1] if HELPDESK in text else ""
                assert text == HELPDESK or after == "" or after.startswith((".", ";")), (language, key, text)
    finally:
        contact.use(None)
    assert found["nl"] == found["en"] >= 24


def test_the_digest_names_who_helps_while_that_is_set_and_is_unchanged_without(tmp_path):
    from datetime import date
    from aid.notify import build_digest
    from aid.tests.conftest import SETTINGS
    plain = SETTINGS.model_copy(update={"cases_root": tmp_path})
    helped = plain.model_copy(update={"help_contact": HELPDESK})
    try:
        without = build_digest([], [], plain, date(2026, 12, 22), mailbox_lapsed=True)
        named = build_digest([], [], helped, date(2026, 12, 22), mailbox_lapsed=True)
        assert f"Hulp: {HELPDESK}" in named.text and "Hulp: IT-helpdesk" in named.html
        assert "Hulp:" not in without.text and named.text.replace(f"\nHulp: {HELPDESK}", "") == without.text
        english = build_digest([], [], helped.model_copy(update={"language": "en"}), date(2026, 12, 22))
        assert f"Help: {HELPDESK}" in english.text
    finally:
        contact.use(None)
