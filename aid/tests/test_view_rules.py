"""Tests of the layout of "Uw regels" and "Leveranciers" (design of 22 December 2026, sections 6.3 and 6.4): the HTML of
aid/review/rules_view.py, the sentences in which the page puts its fields, the head, the table and the form of the suppliers, the
style rules and the script of aid/review/view_rules.py. The handlers behind them are tested in test_rules_section.py and
test_suppliers_section.py."""
import json
import re
import shutil
import subprocess
from html import escape, unescape

import pytest

from aid.review import layout, look, rules_view, view_rules, view_texts
from aid.review.buyer_settings import BUYER_FIELDS, BUYER_SWITCHES, SUPPLIER_TICKS
from aid.review.i18n import STRINGS
from aid.review.layout import both
from aid.review.looks import LOOKS, look_tokens
from aid.review.page import import_gradio
from aid.review.rail import css_string
from aid.review.rows import ICONS
from aid.tests.css_rules import blocks, rule
from aid.tests.test_settings_tab import BUYER, contrast, section, tab

NL, EN = STRINGS["nl"], STRINGS["en"]
NARROW, LOW, SMALL = "(max-width: 1099.98px)", "(max-height: 740px)", "(max-width: 760px)"
ROWS = [(row, fields) for rows in rules_view.RULE_ROWS.values() for row, fields in rows]


def words(html: str, language: str) -> str:
    """The text of a piece of HTML as the page shows it in one language: the other language's spans, the marks and the pieces for a
    screen reader alone left out."""
    other = "en" if language == "nl" else "nl"
    html = re.sub(r'<span class="ia-sr">.*?</span></span>', "", html)
    html = re.sub(rf'<span lang="{other}">[^<]*</span>', "", html)
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


def sentence(row: str, language: str) -> str:
    """The sentence of a rule in one language, each field as its setting between brackets."""
    fields = dict(ROWS)[row]
    return " ".join(words(what, language) if kind == "words" else f"[{what}]" for kind, what in rules_view.rule_sentence(row, fields))


# --- the sentences of "Uw regels" ---

def test_each_rule_of_the_form_stands_in_one_sentence():
    """Each of the fourteen settings of the form has its field in one row and no other, under the three headings of the design."""
    assert list(rules_view.RULE_ROWS) == ["handle", "messages", "digest"]
    assert sorted(field for _, fields in ROWS for field in fields) == sorted(BUYER_FIELDS)
    assert [row for row, _ in ROWS] == ["price", "date", "new", "answer", "no_address", "you", "language", "approver", "test_mode", "digest"]
    heads = [rules_view.group_head_html(group) for group in rules_view.RULE_ROWS]
    assert [words(head, "nl") for head in heads] == ["Zelf afhandelen", "Vragen en fiattering", "Dagoverzicht en uiterlijk"]
    assert [words(head, "en") for head in heads] == ["Handle by itself", "Questions and approval", "Digest and look"]
    assert all(head.startswith('<div class="ia-both ia-rule-group"><h3>') for head in heads)


def test_the_language_of_the_messages_says_what_it_is_the_language_of():
    """The row "Taal" set the language of the digest and of the messages to suppliers, while NL and EN in the bar set that of the page.
    Its name says so now, in the row and in the save bar, and it stands right under the name and the address that end those messages."""
    rows = [row for row, _ in rules_view.RULE_ROWS["messages"]]
    assert rows[rows.index("you") + 1] == "language" and "language" not in dict(rules_view.RULE_ROWS["digest"])
    for strings, name in ((NL, "Taal van de berichten"), (EN, "Message language")):
        assert strings["rule_name:language"] == strings["settings_field:language"] == name


def test_a_help_does_not_look_for_a_field_below_that_stands_beside_it():
    """The fields of a rule stand beside each other in one sentence, so no help behind a "?" of these rules says "hieronder"."""
    for row, fields in ROWS:
        for field in fields:
            assert "hieronder" not in NL[f"settings_help:{field}"] and "below" not in EN[f"settings_help:{field}"], field


def test_a_rule_reads_as_a_sentence_in_both_languages():
    assert {row: sentence(row, "nl") for row, _ in ROWS} == {
        "price": "Een verschil overnemen tot [price_pct] % en hoogstens [price_abs] euro per regel",
        "date": "Een latere datum overnemen tot [lead_time_tolerance_days] dagen na de levertijd [always_take_delivery_date]",
        "new": "De eerste [first_cases_review] zaken komen altijd naar u",
        "answer": "Na [ask_wait_working_days] werkdagen zonder antwoord komt de zaak naar u",
        "no_address": "[sender_as_supplier_address]",
        "you": "[buyer_name] [buyer_email]",
        "approver": "[approver_email] bij een wijziging boven de fiatteringsgrens nog geen fiatteringsgrens ingesteld",      # one of the two shows
        "test_mode": "[own_addresses] alleen hierheen gaan berichten",
        "digest": "[digest] vanaf [digest_time] uur",
        "language": "[language]"}
    assert sentence("price", "en") == "Take over a difference of up to [price_pct] % and at most [price_abs] euro per line"
    assert sentence("answer", "en") == "After [ask_wait_working_days] working days without an answer the case comes to you"
    assert [row for row, fields in ROWS if any("is-quiet" in what for _, what in rules_view.rule_sentence(row, fields))] == ["approver", "test_mode"]


def test_no_words_of_a_rule_are_left_over():
    """Each text of the sentences has its place: a row for its name and its last words, a field for the words before it, a switch for
    the words beside its tick; and each switch has them."""
    rows, fields = {row for row, _ in ROWS}, set(BUYER_FIELDS)
    for key in (key for key in NL if key.startswith("rule_")):
        family, name = key.split(":")
        assert name in {"rule_name": rows | {"texts"}, "rule_end": rows, "rule_say": fields | {"texts"},
                        "rule_tick": set(BUYER_SWITCHES), "rule_ticked": set(BUYER_SWITCHES), "rule_placeholder": fields}[family], key    # texts: the page
    assert all(f"rule_tick:{field}" in NL for field in BUYER_SWITCHES) and all(f"rule_name:{row}" in NL for row in rows)


@pytest.mark.parametrize("row, fields", ROWS)
def test_the_question_mark_holds_the_whole_help_of_each_field(row, fields):
    """Behind the "?" stands today's help word for word in both languages, each under the label of its field; the mark itself is
    hidden from a screen reader, which hears "Meer uitleg" with the name of the rule. Opening it asks the server nothing. The rows low
    on the page open their help above the mark, where there is room for it."""
    name = rules_view.rule_name_html(row, fields)
    assert name.startswith('<div class="ia-both ia-rule-name"') and f"<span>{both(f'rule_name:{row}')}</span><details" in name
    for field in fields:
        assert f'<p><b>{both(f"settings_field:{field}")}</b>{both(f"settings_help:{field}")}</p>' in name, field
    assert [both(f"settings_limit_{state}") in name for state in ("set", "unset")] == [row == "approver"] * 2
    assert f'<span aria-hidden="true">?</span><span class="ia-sr">{both("rules_more")}: {both(f"rule_name:{row}")}</span></summary>' in name
    kind = "ia-question is-up" if row in ("language", "approver", "test_mode", "digest") else "ia-question"
    assert name.count("<details") == 1 and f'<details class="{kind}" name="ia-settings-help">' in name


def test_the_rule_of_the_approver_says_whether_a_limit_is_set(tmp_path, madeup_out):
    """The rule has no line of its own under it for that: its last words tell above what the approver is asked, or, with the sign and the
    tone of attention, that no limit is set yet; the whole sentence stands behind the "?" in the same state. Which of the two shows
    follows the class of the hidden sentence in the row, which limit_shown fills, and the amount stands in neither."""
    said = rules_view.limit_words_html()
    assert both("rule_end:approver") in said and ICONS["attention"] in said.split("ia-limit-is-not")[1] and both("settings_limit_none") in said
    helps = rules_view.rule_name_html("approver", ("approver_email",))
    assert f'<p class="ia-limit-is-set">{both("settings_limit_set")}</p>' in helps and f'<p class="ia-limit-is-not">{both("settings_limit_unset")}</p>' in helps
    css, gr = view_rules.CSS, import_gradio()
    assert rule(css, ".ia-rule:has(.ia-limit-unset) .ia-limit-is-set") == rule(css, ".ia-rule:not(:has(.ia-limit-unset)) .ia-limit-is-not") == {"display": "none"}
    assert rule(css, ".ia-rule:has(.ia-limit-unset) .ia-rule-words .ia-limit-is-not")["color"] == "var(--ia-attention)"
    path, page, _ = tab(tmp_path, madeup_out, **{**BUYER, "authorization_limit": "777.77"})
    [row] = [block for block in inside(section(page, "regels")) if getattr(block, "elem_classes", None) == ["ia-rule"]
             and both("rule_name:approver") in str(block.children[0].value)]
    [carrier] = [block for block in inside(row) if isinstance(block, gr.Markdown)]
    assert carrier.elem_classes == ["ia-rules-limit", "ia-hidden-carrier"] and "777" not in carrier.value
    shown = next(f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == "limit_shown")
    assert shown("nl")["elem_classes"] == ["ia-rules-limit", "ia-hidden-carrier"]
    path.write_text(path.read_text(encoding="utf-8").replace('"777.77"', "null"), encoding="utf-8")
    assert shown("nl")["elem_classes"] == ["ia-rules-limit", "ia-hidden-carrier", "ia-limit-unset"]


def test_the_look_has_a_row_with_its_own_help():
    name = rules_view.look_name_html()
    assert words(name.split("<details")[0], "nl") == "Uiterlijk" and f"<p>{both('look_choice_help')}</p>" in name and "is-up" in name


def test_the_empty_name_shows_words_in_the_language_of_the_page():
    """The page library takes the words of an empty field in one language, so the row of the buyer's name carries them in both, as
    data that the script of the section writes into the field."""
    name = rules_view.rule_name_html("you", ("buyer_name", "buyer_email"))
    assert 'data-placeholder-nl="Naam onder de berichten" data-placeholder-en="Name under the messages">' in name
    assert "data-placeholder" not in rules_view.rule_name_html("approver", ("approver_email",))


def test_the_classes_of_a_field_say_how_it_stands_in_its_sentence():
    """A choice side by side, a tick with a class of its own (its words are drawn by the style rules), and a field of a width that
    fits what it holds; the marks of a change and of a refusal come after them."""
    given = {field: rules_view.rule_classes(field) for field in BUYER_FIELDS}
    assert given["digest"] == given["language"] == ["ia-seg"]
    assert given["always_take_delivery_date"] == ["ia-tick", "ia-tick-always-take-delivery-date"]
    assert given["sender_as_supplier_address"] == ["ia-tick", "ia-tick-sender-as-supplier-address"]
    widths = {"is-number": ("price_pct", "lead_time_tolerance_days", "first_cases_review", "ask_wait_working_days"),
              "is-amount": ("price_abs", "digest_time"), "is-middle": ("buyer_name", "buyer_email", "approver_email"), "is-long": ("own_addresses",)}
    for width, fields in widths.items():
        assert all(given[field] == ["ia-inline", width] for field in fields), width
    assert rules_view.rule_classes("price_pct", "ia-changed", "ia-refused", "ia-problem-percent") == [
        "ia-inline", "is-number", "ia-changed", "ia-refused", "ia-problem-percent"]


def test_the_head_of_the_rules_is_the_head_of_every_tab():
    head = rules_view.rules_head_html()
    assert head.startswith('<div class="ia-both"><header class="ia-head"><div class="ia-head-text"><h2>')
    assert words(head, "nl") == "Uw regels Wat de assistent zelf mag doen, en wanneer een zaak naar u komt."
    assert words(head, "en") == "Your rules What the assistant may do by itself, and when a case comes to you."


# --- "Leveranciers" ---

def test_the_head_of_the_suppliers_holds_the_help_of_the_section():
    title = rules_view.suppliers_title_html()
    assert f"<h2>{both('settings_section:suppliers')}</h2><details" in title and f"<p>{both('settings_suppliers_help')}</p>" in title
    assert f'<p><b>{both("settings_supplier_language")}</b>{both("settings_supplier_language_info")}</p>' in title      # the form has no room for it
    assert words(rules_view.suppliers_line_html(), "nl") == "Klik op een leverancier om die te wijzigen."


def test_the_exceptions_say_what_each_tick_does():
    """The four ticks have the short names in the form that head their columns in the table; the "?" beside their heading says of each
    what it does and what still comes to the buyer, under the tick's own name."""
    head = rules_view.exceptions_head_html()
    assert tuple(rules_view.EXCEPTIONS) == tuple(SUPPLIER_TICKS)
    assert f'<h4 class="ia-sub">{both("suppliers_exceptions")}</h4><details' in head
    for part, tick in rules_view.EXCEPTIONS.items():
        assert f'<p><b>{both(tick)}</b>{both(f"suppliers_tick_help:{part}")}</p>' in head, part
    assert [NL[tick] for tick in rules_view.EXCEPTIONS.values()] == ["Altijd naar u", "Geen vragen", "Zonder Incoterm", "Prijs altijd overnemen"]
    assert [EN[tick] for tick in rules_view.EXCEPTIONS.values()] == ["Always to you", "No questions", "No Incoterm", "Always take the price"]


ALL_TICKS = [["S01", "s01@example.com", 10, False, False, False, False], ["S11", "s11@example.com", 1, True, True, True, True],
             ["S15", "", "", False, False, True, False]]


def cells(html: str) -> list[list[str]]:
    """The cells of the table's body, row by row."""
    body = html.split("<tbody>")[1].split("</tbody>")[0]
    return [re.findall(r"<td[^>]*>(.*?)</td>", row) for row in re.findall(r"<tr[^>]*>(.*?)</tr>", body)]


def test_the_table_has_one_line_per_supplier_with_its_exceptions():
    """Name, address, lead time and a column for each exception, whose head is the word of the tick in the form, in two lines, and whose
    cell only shows a check mark, with "ja" for a screen reader; what is missing is said in words, and a missing address with an icon,
    since such a supplier is asked nothing. The mark is no control: a press on the row opens the form as anywhere on it."""
    table = rules_view.suppliers_table_html(ALL_TICKS, None, "")
    heads = re.findall(r"<th[^>]*>(.*?)</th>", table)
    in_one = [head.replace("<br>", " ") for head in heads]
    ticks = list(rules_view.EXCEPTIONS.values())
    assert [words(head, "nl") for head in in_one] == ["Leverancier", "E-mailadres", "Levertijd", *(NL[tick] for tick in ticks)]
    assert [words(head, "en") for head in in_one] == ["Supplier", "E-mail address", "Lead time", *(EN[tick] for tick in ticks)]
    assert [re.sub(r"<[^b][^>]*>", "", head.split("</span>")[0]) for head in heads[3:]] == ["Altijd<br>naar u", "Geen<br>vragen", "Zonder<br>Incoterm", "Prijs altijd<br>overnemen"]
    shown = [[words(cell.replace("<wbr>", ""), "nl") for cell in row] for row in cells(table)]
    assert [row[:3] for row in shown] == [["S01", "s01@example.com", "10 dagen"], ["S11", "s11@example.com", "1 dag"],
                                          ["S15", "geen e-mailadres", "geen levertijd"]]
    marks = [[ICONS["check"] in cell and f'<span class="ia-sr">{both("suppliers_marked")}</span>' in cell for cell in row[3:]] for row in cells(table)]
    assert marks == [row[3:] for row in ALL_TICKS] and all(cell == "" for row in cells(table) for cell in row[3:] if ICONS["check"] not in cell)
    assert (NL["suppliers_marked"], EN["suppliers_marked"]) == ("ja", "yes")
    assert ICONS["info"] in cells(table)[2][1] and words(cells(table)[1][2], "en") == "1 day" and "<input" not in table
    assert rules_view.suppliers_table_html([], None, "") == ""


def test_the_language_has_a_narrow_column_only_while_a_supplier_has_one():
    """Its head is one word, and a supplier with the usual language has an empty cell. In a window under 1200 px the column goes, so that
    the name keeps its room; the form shows the language of the supplier in every window."""
    rows = [["S01", "s01@example.com", 10, False, False, False, False, "de"], ["S02", "", "", True, False, False, False, ""]]
    table = rules_view.suppliers_table_html(rows, None, "")
    heads = re.findall(r"<th[^>]*>(.*?)</th>", table)
    assert (words(heads[-1], "nl"), words(heads[-1], "en")) == ("Taal", "Language") and len(heads) == 8
    assert [words(row[-1], "nl") for row in cells(table)] == ["Deutsch", ""]
    assert table.count('class="ia-mark ia-mark-word"') == 3
    assert "ia-mark-word" not in rules_view.suppliers_table_html([row[:7] + [""] for row in rows], None, "")
    assert rule(view_rules.CSS, ".ia-suppliers .ia-mark-word", "(max-width: 1199.98px)") == {"display": "none"}


def test_the_language_of_a_supplier_stands_beside_the_lead_time(tmp_path, madeup_out):
    """The form is as high as without it: the choice stands at the right of the lead time, in the height of that field, and its help is
    for a screen reader and behind the "?" of the section."""
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    [row] = [block for block in inside(section(page, "leveranciers")) if getattr(block, "elem_id", None) == "supplier-lead"]
    fields = [block.label for block in inside(row) if getattr(block, "label", None)]
    assert fields == [NL["suppliers_column:lead_time"], NL["settings_supplier_language"]]
    css = view_rules.CSS
    assert rule(css, "#supplier-lead > .form:has(#supplier-message-language)") == {"margin-left": "auto"}
    assert rule(css, "#supplier-message-language .info-text")["position"] == "absolute"
    # the edge of the choice and its room of 30 px are as high as the field of the lead time
    assert int(rule(css, "#supplier-message-language .wrap-inner")["min-height"].removesuffix("px")) + 2 == 32
    assert rule(css, "#supplier-lead textarea")["min-height"] == "32px"


def test_a_row_is_a_press_that_names_its_supplier():
    """A row carries its supplier's name as data and holds one button, its name; the row of the supplier chosen is the current one,
    for the style rules and, on its button, for a screen reader."""
    table = rules_view.suppliers_table_html(ALL_TICKS, "S11", "")
    assert table.count('<tr class="is-press" data-supplier="') == 3 and table.count("<button") == 3
    assert '<tr class="is-press" data-supplier="S11" aria-current="true"><td><button type="button" class="ia-cut" title="S11" aria-current="true">S11</button></td>' in table
    assert table.count('aria-current="true"') == 2 and "<table class=\"ia-table ia-suppliers\">" in table
    assert "aria-current" not in rules_view.suppliers_table_html(ALL_TICKS, "(new supplier)", "")


def test_a_name_with_signs_stays_text():
    """A supplier's name and address, and what is typed in the search, are text in the page, in an attribute too."""
    name = '<b>"A&B"</b>'
    table = rules_view.suppliers_table_html([[name, "<i>@example.com", 5, False, False, False, False]], name, "")
    assert "<b>" not in table and "<i>" not in table and f'data-supplier="{escape(name)}"' in table and f">{escape(name)}</button>" in table
    assert table.count(f'title="{escape(name)}"') == 1 and 'title="&lt;i&gt;@example.com"' in table
    assert "<script" not in rules_view.suppliers_table_html(ALL_TICKS, None, "<script>") and "<b>" not in rules_view.supplier_removed_html(name)
    assert rules_view.supplier_title_html(name) == f'<h3 class="ia-both ia-supplier-title">{escape(name)}</h3>'
    question = rules_view.remove_question_html(name)
    assert "<b>" not in question and words(question, "nl").startswith('<b>"A&B"</b> verwijderen? Alles wat')


def test_the_search_finds_a_name_or_an_address():
    def names(query: str) -> list[str]:
        return re.findall(r'<tr class="is-press" data-supplier="([^"]*)"', rules_view.suppliers_table_html(ALL_TICKS, None, query))
    assert names("s1") == ["S11", "S15"] and names("  S01@EXAMPLE ") == ["S01"] and names("") == ["S01", "S11", "S15"]
    none = rules_view.suppliers_table_html(ALL_TICKS, None, " zz ")
    assert words(none, "nl") == 'Geen leverancier gevonden voor "zz".' and words(none, "en") == 'No supplier found for "zz".'


def test_the_count_is_a_sentence():
    def count(rows, query, language="nl") -> str:
        return words(rules_view.suppliers_count_html(rows, query), language).replace(" ,", ",").replace(" .", ".")
    assert count(ALL_TICKS, "") == "3 leveranciers, 1 zonder e-mailadres." and count(ALL_TICKS, "", "en") == "3 suppliers, 1 without an e-mail address."
    assert count(ALL_TICKS[:1], None) == "1 leverancier." and count(ALL_TICKS, " s1 ") == "2 van 3 leveranciers."
    assert rules_view.suppliers_count_html([], "s1") == ""
    # after a removal the line says that first, in the same line under the title
    assert [words(rules_view.supplier_removed_html("S11"), language) for language in ("nl", "en")] == ["S11 is verwijderd.", "S11 is removed."]


def test_the_form_is_headed_by_the_supplier():
    assert words(rules_view.supplier_title_html(None), "nl") == "Nieuwe leverancier" and words(rules_view.supplier_title_html("S11"), "en") == "S11"
    assert (words(rules_view.lead_unit_html(), "nl"), words(rules_view.lead_unit_html(), "en")) == ("dagen", "days")


# --- the page around it ---

def inside(block) -> list:
    return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]


def test_the_page_puts_each_field_between_the_words_of_its_sentence(tmp_path, madeup_out):
    """Under each heading stand its rules, each a row of the name with its "?" and the sentence, in which the fields of the form stand
    between the words as rule_sentence gives them; the last row is the look of the page."""
    gr = import_gradio()
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    [rules] = [block for block in inside(section(page, "regels")) if getattr(block, "elem_id", None) == "rules-compact"]
    fields = {NL[f"settings_field:{field}"]: field for field in BUYER_FIELDS}

    def read(sentence) -> list[tuple[str, str]]:
        return [("words", block.value) if isinstance(block, gr.HTML) else ("field", fields[block.label]) for block in inside(sentence)
                if isinstance(block, (gr.HTML, gr.Textbox, gr.Radio, gr.Checkbox))]

    found = []
    for block in inside(rules):
        if isinstance(block, gr.HTML) and "ia-rule-group" in block.value:
            found.append(block.value)
        elif getattr(block, "elem_classes", None) == ["ia-rule"]:
            name, *beside = block.children
            found.append((name.value, read(beside[0]) if getattr(beside[0], "elem_classes", None) == ["ia-rule-say"] else beside))
    wanted = [piece for group, rows in rules_view.RULE_ROWS.items() for piece in
              (rules_view.group_head_html(group), *((rules_view.rule_name_html(row, names), rules_view.rule_sentence(row, names)) for row, names in rows))]
    name, beside = found.pop()
    assert found == wanted and name == rules_view.look_name_html()
    assert "look-choice" in [getattr(block, "elem_id", None) for part in beside for block in inside(part)]


def test_the_headings_of_the_two_sections_skip_no_level(tmp_path, madeup_out):
    """Under the page's one h1 each section has its title as h2; the groups of the rules and the supplier of the form are h3, and the
    exceptions in the form h4."""
    gr = import_gradio()
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)

    def headings(tab_id: str) -> list[str]:
        shown = "".join(block.value or "" for block in inside(section(page, tab_id)) if isinstance(block, gr.HTML))
        return [f"{level} {words(text, 'nl')}" for level, text in re.findall(r"<(h[1-6])[^>]*>(.*?)</h[1-6]>", shown)]

    assert headings("regels") == ["h2 Uw regels", "h3 Zelf afhandelen", "h3 Vragen en fiattering", "h3 Dagoverzicht en uiterlijk",
                                  "h2 Teksten van de vragen", "h3 Een vraag over een bevestiging", "h3 De vraag achter een verschil",
                                  "h3 De herinnering"]                       # the page of the set texts, which stands in place of the rules
    assert headings("leveranciers") == ["h2 Leveranciers", "h3 Nieuwe leverancier", "h4 Uitzonderingen"]


# --- the style rules ---

def test_the_words_that_the_style_rules_draw_stand_in_both_languages():
    """What the page library cannot hold in two languages is drawn by the style rules, in the language of the root: the mark of a
    changed rule, why a value was refused, for each kind of refusal, the short words beside the two ticks, and the lines that say that
    the assistant is at work or gave no answer."""
    for selector, strings in ((":root", NL), (':root[lang="en"]', EN)):
        root = rule(view_rules.CSS, selector)
        for name in ("changed", "refused", "busy", "failed"):
            assert root[f"--ia-rule-{name}"] == css_string(strings[f"rules_{name}"]), name
        kinds = [key.split(":")[1] for key in strings if key.startswith("settings_problem:")]
        assert list(view_rules.PROBLEMS) == kinds and len(kinds) == 14
        for kind in kinds:
            assert root[f"--ia-rule-problem-{kind}"] == css_string(f"{strings['rules_refused']}: {strings[f'settings_problem:{kind}']}"), kind
        for field in BUYER_SWITCHES:
            own = rules_view.tick_class(field)
            assert root[f"--ia-rule-{own[3:]}"] == css_string(strings[f"rule_tick:{field}"])
            assert rule(view_rules.CSS, f"#rules-compact .{own} .label-text::after")["content"].startswith(f"var(--ia-rule-{own[3:]})")
    assert NL["settings_problem:percent"] in rule(view_rules.CSS, ":root")["--ia-rule-problem-percent"]


def test_a_refused_value_says_why_under_the_sentence_of_its_own_rule():
    """A refused field gives its row the words of its kind; the sentence says them on a line of its own, one line for each refused
    field of the rule, and nothing while none is refused. The field has the edge of a problem, a changed one that of attention."""
    css = view_rules.CSS
    line = rule(css, ".ia-rule:has(.ia-refused) .ia-rule-say::after")
    for kind in view_rules.PROBLEMS:
        assert rule(css, f".ia-rule:has(.ia-problem-{kind})") == {f"--ia-wrong-{kind}": f'var(--ia-rule-problem-{kind}) "\\A"'}, kind
        assert f'var(--ia-wrong-{kind}, "")' in line["content"], kind
    assert rule(css, '.ia-rule:has(.ia-refused:not([class*="ia-problem-"]))') == {"--ia-wrong-other": 'var(--ia-rule-refused) "\\A"'}
    assert (line["flex"], line["white-space"], line["color"]) == ("1 0 100%", "pre-line", "var(--ia-problem)")
    for mark, tone in (("changed", "attention"), ("refused", "problem")):
        edge = rule(css, f"#rules-compact .ia-{mark} textarea:not(:focus)")
        assert edge == {"border-color": f"var(--ia-{tone})", "box-shadow": f"0 0 0 1px var(--ia-{tone})"}, mark
    mark = rule(css, ".ia-rule:has(.ia-changed):not(:has(.ia-refused)) .ia-rule-name::after")
    assert (mark["content"], mark["color"]) == ("var(--ia-rule-changed)", "var(--ia-attention)")


def test_a_refused_value_of_a_supplier_says_why_under_its_own_field():
    """Design section 13: a refused value of the settings says why at its own place, with a red edge at its field. The form of a supplier
    does it with the words of the kind that "Uw regels" uses; the lead time stands in a row with its unit, so the words come under that
    row. The answer under the buttons may be as high as its text."""
    css = view_rules.CSS
    for part in ("#rules-compact", "#supplier-form"):
        assert rule(css, f"{part} .ia-refused textarea:not(:focus)") == {"border-color": "var(--ia-problem)", "box-shadow": "0 0 0 1px var(--ia-problem)"}
        assert rule(css, f"{part} .ia-refused textarea:focus") == {"border-color": "var(--ia-problem)"}
    for at, kind in (("#supplier-form .ia-problem-supplier_name::after", "supplier_name"), ("#supplier-form .ia-problem-address::after", "address"),
                     ("#supplier-lead:has(.ia-problem-days)::after", "days")):
        words_ = rule(css, at)
        assert words_["content"] == f"var(--ia-rule-problem-{kind})" and kind in view_rules.PROBLEMS
        assert (words_["font-size"], words_["line-height"], words_["color"]) == ("13px", "18px", "var(--ia-problem)")
    assert rule(css, "#supplier-lead:has(.ia-problem-days)::after")["flex"] == "1 0 100%" and rule(css, "#supplier-lead")["flex-wrap"] == "wrap"
    assert rule(css, "#settings-supplier-note")["max-height"] == "none"
    assert rule(css, "#settings-supplier-note .prose p")["scroll-margin"] == "14px 0"         # brought into view, it keeps off the edge


# Where a handler that fills a form anew is at work: at the line of the settings file, or, for another supplier, at the ticks of the form.
WORKS = "#settings-file-line:has(.progress-text) ~ #settings-sections"
FORM_WORKS = f":is({WORKS} #supplier-form, #supplier-form:has(.ia-tick .progress-text))"


def test_no_press_lands_in_a_field_until_the_answer_that_fills_it_anew_stands():
    """A save, another supplier and the language switch fill the fields anew: a letter typed before their answer would be lost, where the
    page of before the redesign had a cover over each field. Meanwhile no press lands in a field or on a tick, and the pointer says why.
    The signs of the page library, a counter or "Fout" over each name, are left out in both sections."""
    css = view_rules.CSS
    for fields in (f"{WORKS} .ia-rule-say", f"{FORM_WORKS} > :is(.form, #supplier-lead)"):
        assert rule(css, fields)["pointer-events"] == "none", fields
    for part in (f"{WORKS} #rules-compact", FORM_WORKS):
        assert rule(css, part) == {"cursor": "progress"}
    for part in ("#rules-compact", "#rules-savebar", "#supplier-form"):
        assert rule(css, f'{part} [data-testid="status-tracker"]') == {"display": "none"}


def test_a_section_at_work_says_so_in_the_place_of_its_answer():
    """A press on a save that takes a while showed nothing at all in "Uw regels". After a moment, so that a quick answer does not
    flicker, the fields stand faint and one line says that the assistant is at work: in the save bar over the count of the changes,
    which keeps its room, so that no rule moves, and in the form where the answer of a save comes. What stood there is drawn with no
    ink, and stays in the page for a screen reader, which hears the answer when it takes that place."""
    css, late = view_rules.CSS, {"transition": "opacity 0s 0.4s", "opacity": "0"}
    for fields in (f"{WORKS} .ia-rule-say", f"{FORM_WORKS} > :is(.form, #supplier-lead)"):
        assert (rule(css, fields)["opacity"], rule(css, fields)["transition"]) == ("0.55", "opacity 0.1s 0.4s")
    bar, note = f"{WORKS} #rules-savebar > .column", f"{FORM_WORKS} > #settings-supplier-note"
    for place in (bar, note):
        line = rule(css, f"{place}::before")
        assert (line["content"], line["position"], line["animation"]) == ("var(--ia-rule-busy)", "absolute", "ia-late 0s 0.4s backwards")
    assert rule(css, f"{bar} > *") == late and rule(css, f'{note} > [data-testid="markdown-wrapper"]') == late
    assert rule(css, "#rules-savebar > .column")["position"] == "relative"
    assert rule(css, note) == {"height": "auto", "min-height": "20px", "margin-top": "12px"}
    assert "@keyframes ia-late { from { visibility: hidden; } }" in css


def test_the_line_of_an_answer_stays_in_the_page_while_it_is_empty():
    """The answer of a save is a polite live region (PAGE_JS of aid/review/look.py): a screen reader reads what changes in it, as long
    as it stands in the page before. So the empty line takes no room and is not taken out of the page, in both sections."""
    css = view_rules.CSS
    assert rule(css, "#settings-buyer-note:not(:has(p))") == {"height": "0", "min-height": "0", "margin-top": "-2px"}
    assert rule(css, "#rules-savebar > .column")["gap"] == "2px"                 # the room above it, taken back
    assert rule(css, "#settings-supplier-note:not(:has(p))") == {"height": "0", "min-height": "0", "margin-top": "0"}
    for head, body in blocks(css)[""]:
        assert body.get("display") != "none" or not re.search(r"#settings-(buyer|supplier)-note(:not\(.*\))?$", head), head


def test_a_handler_that_gives_no_answer_says_so_where_the_answer_would_stand():
    """The page library drew "Fout" over every field of the form, and in "Uw regels" nothing. One line says it: in the save bar, beside
    the change that is not saved, and in the form under the buttons, each in the place of an answer of before."""
    css = view_rules.CSS
    for place in ('#settings-buyer-note:has(> [data-testid="status-tracker"] > .error)', "#supplier-form:has(.ia-tick .error) > #settings-supplier-note"):
        assert rule(css, place)["height"] == "auto" and rule(css, f'{place} > [data-testid="markdown-wrapper"]') == {"display": "none"}
        assert (rule(css, f"{place}::before")["content"], rule(css, f"{place}::before")["color"]) == ("var(--ia-rule-failed)", "var(--ia-problem)")


def test_the_marks_of_a_form_at_work_are_those_of_the_handlers_that_fill_it_anew(tmp_path, madeup_out):
    """The page library marks what a handler writes while it works, as long as no quiet handler that writes the same ends: the letter
    typed just before a press on the save would take the marks from the fields. So the rules above read the mark of the line of the
    settings file, which every handler writes that fills a form anew from the file, with its progress shown, and no other handler, but for
    the one that puts the last working copy of the file back, after which the forms are read anew; and for another supplier, whose handler reads no line, that of the ticks."""
    page = tab(tmp_path, madeup_out, **BUYER)[1]
    [line] = [block._id for block in page.blocks.values() if getattr(block, "elem_id", None) == "settings-file-line"]
    writers = {getattr(f.fn, "__name__", ""): f for f in page.fns.values() if line in {block._id for block in f.outputs}}
    assert sorted(writers) == ["buyer_opened", "buyer_relabel", "remove_supplier", "restore_pressed", "save_buyer", "save_supplier"]
    [chosen] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "supplier_chosen"]
    [form] = [block for block in page.blocks.values() if getattr(block, "elem_id", None) == "supplier-form"]
    ticks = {block._id for block in inside(form) if "ia-tick" in (getattr(block, "elem_classes", None) or [])}
    assert len(ticks) == 4 and ticks <= {block._id for block in chosen.outputs}
    assert {f.show_progress for name, f in writers.items() if name != "restore_pressed"} | {chosen.show_progress} == {"full"}


def test_with_nothing_left_to_save_the_button_is_drawn_as_one_that_does_nothing():
    """After a save the bar stays with the answer, and its filled button asked for a second save. "Ongedaan maken" stands in the bar
    only while something is changed: without it the button takes the colours of an inactive one. It stays in the page, so that a
    keyboard that pressed it keeps its place."""
    css = view_rules.CSS
    idle = rule(css, "#rules-savebar:not(:has(#rules-undo)) > button.primary")
    assert idle == {"color": "var(--ia-muted)", "background": "var(--ia-surface-2)", "border-color": "var(--ia-rule)", "box-shadow": "none", "cursor": "default"}
    shared = rule(layout.LAYOUT_CSS, ".ia-btn.is-primary:disabled")
    assert {name: shared[name] for name in ("color", "background", "border-color")} == {name: idle[name] for name in ("color", "background", "border-color")}


def test_the_save_bar_never_lies_over_a_field():
    """The rules scroll inside themselves and the save bar stands under them, outside that scroll. In a narrow window the whole tab
    scrolls and the bar keeps to its foot; the tab then keeps room above it for a field that the Tab key reaches: that of the bar with
    its count, an answer of the most height that the page's shared rule gives one, and their padding. A field reached upwards keeps
    its edge in sight, also one of two lines, since the browser itself brings only the line of the caret into view."""
    css = view_rules.CSS
    scrolled, bar = rule(css, "#rules-compact"), rule(css, "#rules-savebar")
    assert (scrolled["flex"], scrolled["min-height"], scrolled["overflow"]) == ("0 1 auto", "0", "auto")
    assert (bar["flex"], bar["position"]) == ("none", "static")
    assert rule(css, "#settings-sections > .tabitem:has(#rules-compact) > .column")["height"] == "100%"
    assert rule(css, "#rules-compact", NARROW)["overflow"] == "visible"
    narrow = rule(css, "#rules-savebar", NARROW)
    assert (narrow["position"], narrow["bottom"]) == ("sticky", "0")
    top, _, bottom = (int(size.removesuffix("px")) for size in rule(css, ".page-tabs > .tabitem:has(#rules-savebar)", NARROW)["scroll-padding"].split())
    answer = int(rule(look.RULES_CSS, ".block.ia-answer")["max-height"].removesuffix("px"))
    assert top >= 1 + 6 + 20 and bottom > 12 + 20 + 2 + answer + 14
    assert scrolled["scroll-padding"] == "36px 0 12px"


def test_the_two_sections_are_no_wider_than_the_design_lets_them_be():
    """In a wide window the content of the work is at most 960 px wide, so that the eye does not travel (design section 5): the save bar
    then keeps its buttons near the rules, as the other sections of the settings do. The suppliers, a table with a form beside it, take
    the width that the design gives a table of each day. Neither measure touches a window of 1366 px."""
    css = view_rules.CSS
    column = "#settings-sections > .tabitem:has({}) > .column"
    assert rule(css, column.format("#rules-compact"))["max-width"] == rule(layout.LAYOUT_CSS, ".ia-fit")["max-width"] == "960px"
    assert rule(css, column.format("#suppliers-body"))["max-width"] == "var(--ia-day-w)"


def test_the_rules_move_closer_before_they_scroll():
    """A rule is a line of 40 px, of 38 px in a low window and where the list stands above the rules; with the save bar under them the
    lines give up to 4 px of that before the rules scroll. The own addresses of the test mode, which can be many, show two lines and
    scroll inside their field."""
    css = view_rules.CSS
    assert rule(css, "#rules-compact")["grid-auto-rows"] == "minmax(min-content, 40px)"
    assert rule(css, "#rules-compact", LOW)["grid-auto-rows"] == rule(css, "#rules-compact", NARROW)["grid-auto-rows"] == "minmax(min-content, 38px)"
    assert rule(css, "#rules-compact .ia-rule")["min-height"] == "36px"
    own = rule(css, "#rules-compact .ia-inline.is-long textarea")
    assert (own["max-height"], own["overflow-y"]) == ("52px", "auto")
    # two lines of 20 px and 2 px of a third one, which are above its letters: no half line stands under the second
    assert (own["padding-top"], own["padding-bottom"]) == ("8px", "2px")


def test_a_supplier_takes_one_line_with_its_marks_in_the_middle_of_narrow_columns():
    """The columns keep their widths whatever a name is long, and every row is one line of 37 px in every window: a name or an address that
    is too long for its column ends in three dots and shows whole under the mouse and in the form. Rows of three to seventeen lines, which
    a window of 1024 px and a zoom of 200 percent had with long names, make a list that cannot be read. The four columns of the exceptions
    are narrow, with the mark in the middle. The table scrolls inside itself, its head of two lines in view."""
    css = view_rules.CSS
    assert rule(css, ".ia-suppliers")["table-layout"] == "fixed"
    mark = rule(css, ".ia-suppliers .ia-mark")
    assert (mark["width"], mark["text-align"]) == ("88px", "center")
    # the line of a row: its text of 20 px and twice 8 px, with its rule 37 px, and a cell with a mark no higher than that
    room = [int(rule(css, ".ia-suppliers td")[f"padding-{side}"].removesuffix("px")) for side in ("top", "bottom")]
    assert sum(room) + 20 == 36 and rule(css, ".ia-suppliers td.ia-mark") == {"height": "36px", "padding-top": "0", "padding-bottom": "0"}
    cut = rule(css, ".ia-suppliers .ia-cut")
    assert (cut["white-space"], cut["overflow"], cut["text-overflow"]) == ("nowrap", "clip", "ellipsis")
    address = rules_view.suppliers_table_html([["S01", "sales.office@s01.example.com", 5, False, False, False, False]], None, "")
    assert '<span class="ia-cut" title="sales.office@s01.example.com">sales.office@s01.example.com</span>' in address
    assert rule(css, ".ia-suppliers-scroll")["overflow"] == "auto"


def test_the_table_leaves_out_what_the_form_beside_it_shows():
    """While the form is open it shows the address and the lead time of the supplier, so the table beside it keeps its name and the marks:
    then each row is one line there too, and the names of the others stay readable."""
    beside = rule(view_rules.CSS, "#suppliers-body:has(#supplier-form) .ia-suppliers :is(th, td):is(:nth-child(2), :nth-child(3))")
    assert beside == {"display": "none"}


@pytest.mark.parametrize("look_id", LOOKS)
def test_the_mark_of_an_exception_stands_out_on_every_ground_of_its_row(look_id):
    """The check mark has the ink of the row, and is seen on a row, on the row under the mouse and on the chosen row, in each look."""
    tokens = look_tokens(look_id)
    ground = lambda selector: tokens[re.fullmatch(r"var\((--ia-[\w-]+)\)", rule(layout.LAYOUT_CSS, selector)["background"]).group(1)]
    grounds = [tokens["--ia-surface"], *(ground(f".ia-table tr{row} td") for row in (".is-press:hover", '[aria-current="true"]'))]
    assert all(contrast(tokens["--ia-ink"], under) >= 4.5 for under in grounds) and "color" not in rule(view_rules.CSS, ".ia-mark .ia-icon")


def test_a_part_of_a_sentence_that_counts_for_nothing_now_is_faint_or_gone():
    """With "altijd overnemen" ticked the days of the later date count for nothing: the words before the tick and the number stand faint,
    and the words of the tick say what holds now. With a digest after every case there is no time of day: "vanaf", the time and "uur" are
    out of sight. Neither holds while a value of the row is refused, since the field and the reason then have to be seen."""
    css, days = view_rules.CSS, "#rules-compact .ia-rule:has(.ia-tick-always-take-delivery-date input:checked):not(:has(.ia-refused))"
    assert rule(css, f"{days} :is(.ia-rule-words, .is-number textarea)") == {"color": "var(--ia-muted)"}
    assert rule(css, f"{days} .is-number textarea") == {"background": "var(--ia-surface-2)", "border-color": "var(--ia-rule)"}
    ticked = rule(css, "#rules-compact .ia-tick-always-take-delivery-date:has(input:checked) .label-text::after")["content"]
    assert ticked.startswith("var(--ia-rule-tick-always-take-delivery-date-on)")
    for selector, strings, said in ((":root", NL, "elke latere datum overnemen"), (':root[lang="en"]', EN, "take over every later date")):
        assert strings["rule_ticked:always_take_delivery_date"] == said
        assert rule(css, selector)["--ia-rule-tick-always-take-delivery-date-on"] == css_string(said)
    time = '#rules-compact .ia-rule:has(input[value="per_case"]:checked):not(:has(.ia-refused)) .ia-rule-say > :not(.ia-seg):not(:has(.ia-seg))'
    assert rule(css, time) == {"display": "none"}


def test_the_form_stands_beside_the_table_or_in_its_place():
    """From 1100 px the form stands at the right of the table with a scroll of its own; in a narrower window it takes the place of the
    table and of the search until it is closed, and the open tab scrolls."""
    css = view_rules.CSS
    form = rule(css, "#supplier-form")
    assert (form["flex"], form["overflow"], form["min-height"]) == ("0 0 330px", "auto", "0")
    assert rule(css, "#suppliers-body:has(#supplier-form) > #suppliers-list", NARROW) == {"display": "none"}
    assert rule(css, "#suppliers-head:has(~ #suppliers-body > #supplier-form) #suppliers-tools", NARROW) == {"display": "none"}
    # and the words that tell to click a supplier go with the table; the count of the suppliers stays
    assert rule(css, "#suppliers-head:has(~ #suppliers-body > #supplier-form) #suppliers-line > .block:not(#suppliers-count)", NARROW) == {"display": "none"}
    assert rule(css, "#supplier-form", NARROW)["overflow"] == rule(css, ".ia-suppliers-scroll", NARROW)["overflow"] == "visible"
    # the question before a removal stands in the place of the two buttons
    assert rule(css, "#supplier-form:has(#supplier-remove-confirm) #supplier-form-end") == {"display": "none"}


def test_the_help_of_the_exceptions_lies_over_no_tick():
    """The help of the four exceptions lay over the ticks that it explains. It stands in the form now, between the heading and the
    ticks, which move down while it is open."""
    css = view_rules.CSS
    box = rule(css, ".ia-supplier-exceptions .ia-question-text")
    assert (box["position"], box["width"], box["max-width"], box["clear"]) == ("static", "auto", "none", "both")
    assert rule(css, "#settings-sections .ia-supplier-exceptions .ia-question") == {"position": "static", "display": "block"}


def test_the_chosen_supplier_and_the_ticks_of_the_two_sections_are_seen_in_forced_colours():
    """In forced colours the system draws every ground. The outline of the chosen row and a tick drawn by the browser come from the
    shared parts, which this module does not say a second time, and it gives neither of them anything outside that theme that would win
    from them there. Its own is the room of "Sluiten", which the system draws an edge around."""
    forced = "(forced-colors: active)"
    assert rule(layout.LAYOUT_CSS, '.ia-table tr[aria-current="true"]', forced) == {"outline": "2px solid Highlight", "outline-offset": "-2px"}
    assert rule(layout.LAYOUT_CSS, '.ia-tick input[type="checkbox"]', forced) == {"appearance": "auto"}
    table = rules_view.suppliers_table_html([["S01", "s01@example.com", 10, False, False, False, False]], "S01", "")
    assert re.search(r'<table class="[^"]*\bia-table\b', table) and re.search(r'<tr [^>]*aria-current="true"', table)
    for media, listed in blocks(view_rules.CSS).items():
        for head, body in listed:
            assert not ("tr[aria-current" in head and "outline" in body), (media, head)
            assert not (".ia-tick" in head and "appearance" in body), (media, head)
    assert rule(view_rules.CSS, "#supplier-form #supplier-form-close", forced)["padding"] == "3px 8px"


def test_a_mark_that_the_forced_colours_do_not_draw_leaves_no_empty_place():
    """The contrast themes of Windows draw no gradient, and the plus of "Leverancier toevoegen" and the dot of a changed rule are drawn
    as one. There the plus is the sign of the font, which a screen reader passes over, and the words of the changed rule begin at the
    edge of its name."""
    forced, css = "(forced-colors: active)", view_rules.CSS
    changed = ".ia-rule:has(.ia-changed):not(:has(.ia-refused)) .ia-rule-name::after"
    assert "gradient" in rule(css, "#suppliers-add::before")["background"] and "gradient" in rule(css, changed)["background"]
    plus = rule(css, "#suppliers-add::before", forced)
    assert plus["content"] == '"+" / ""' and plus["line-height"] == rule(css, "#suppliers-add::before")["height"]
    assert rule(css, changed, forced) == {"padding-left": "0"}


def test_a_tick_and_a_choice_in_one_row_keep_the_room_of_the_shared_part():
    """The shared part gives a tick and a choice in one row room for the ring of the focus and lets them lie that much further out, so
    that nothing moves. A rule that takes one of the two away and leaves the other sets the tick beside the line of the fields and cuts
    its ring: none of this module does, also not the one that takes the ground of the page library from the blocks of the form."""
    for part in ("ia-tick", "ia-seg"):
        shared = rule(layout.LAYOUT_CSS, f".block.{part}")
        assert shared["margin"] == f"-{shared['padding']}", part
    css = view_rules.CSS
    for media, listed in blocks(css).items():
        for head, body in listed:
            if re.search(r"\.ia-(?:tick|seg)(?:-[\w-]+)?$", head) and "always-take-delivery-date" not in head:
                assert not {"margin", "padding"} & set(body), (media, head)
    assert rule(css, "#supplier-form .block:not(.ia-tick)")["padding"] == "0"
    assert not any(head == "#supplier-form .block" for head, _ in blocks(css)[""])
    # the tick inside the sentence of the delivery date starts 18 px after the words before it: the gap of the sentence and its own room
    outer = int(rule(css, "#rules-compact .ia-tick-always-take-delivery-date")["margin-left"].removesuffix("px"))
    room = int(rule(layout.LAYOUT_CSS, ".block.ia-tick")["padding"].removesuffix("px"))
    gap = int(rule(css, "#rules-compact .ia-rule-say")["gap"].split()[1].removesuffix("px"))
    assert outer + room + gap == 18
    # in a small window that sentence breaks before the tick, which then starts where the lines above it start
    assert rule(css, "#rules-compact .ia-tick-always-take-delivery-date", SMALL)["margin-left"] == f"-{room}px"


def test_the_mark_of_a_changed_rule_moves_no_other_rule():
    """The mark comes under the name of the rule with the first letter typed. The name with its "?" and the mark together are no
    higher than the line of a rule in a low window, so that the field typed in and the rules under it stay where they are."""
    css = view_rules.CSS
    line = int(re.fullmatch(r"minmax\(min-content, (\d+)px\)", rule(css, "#rules-compact", LOW)["grid-auto-rows"]).group(1))
    room = 2 * int(rule(css, "#rules-compact .ia-rule")["padding"].split()[0].removesuffix("px"))
    sign = int(rule(layout.LAYOUT_CSS, "#settings-sections .ia-question > summary")["height"].removesuffix("px"))
    mark = rule(css, ".ia-rule:has(.ia-changed):not(:has(.ia-refused)) .ia-rule-name::after")
    top, _, bottom = (int(size.removesuffix("px")) for size in mark["margin"].split())
    assert room + sign + top + int(mark["line-height"].removesuffix("px")) + bottom <= line


def test_in_a_narrow_window_the_mark_of_a_changed_rule_stands_beside_its_name():
    """Where a sentence stands under the name of its rule, as at a zoom of 200 percent, a mark on a line of its own would push the
    field down under the first letter typed. The name has the whole width there: the mark stands beside it, on the same line."""
    css = view_rules.CSS
    assert rule(css, "#rules-compact .ia-rule", SMALL)["grid-template-columns"] == "minmax(0, 1fr)"
    mark = {**rule(css, ".ia-rule:has(.ia-changed):not(:has(.ia-refused)) .ia-rule-name::after"),
            **rule(css, ".ia-rule:has(.ia-changed):not(:has(.ia-refused)) .ia-rule-name::after", SMALL)}
    assert mark["flex"] == "none" and mark["margin"] == "0 0 0 8px"
    assert int(mark["line-height"].removesuffix("px")) <= int(rule(css, ".ia-rule-name")["line-height"].removesuffix("px"))


def test_in_a_narrow_window_the_answer_of_a_save_stands_above_the_buttons():
    """Beside its two buttons the bar had room for 28 letters on a line, and the reason of one refused rule was cut after two lines. In
    a narrow window the count and the answer take the whole width, above the buttons, which stay where they are when an answer comes.
    The tab keeps room for that higher bar under a field that the Tab key reaches."""
    css = view_rules.CSS
    assert rule(css, "#rules-savebar", NARROW)["flex-wrap"] == "wrap" and rule(css, "#rules-savebar", SMALL)["justify-content"] == "flex-end"
    assert rule(css, "#rules-savebar > .column", SMALL)["flex-basis"] == "100%"
    bottom = int(rule(css, ".page-tabs > .tabitem:has(#rules-savebar)", SMALL)["scroll-padding"].split()[2].removesuffix("px"))
    answer = int(rule(look.RULES_CSS, ".block.ia-answer")["max-height"].removesuffix("px"))
    assert bottom > 1 + 12 + 20 + 2 + answer + 10 + 36 + 14             # edge, padding, count, gap, answer, gap, buttons, padding


def test_only_the_new_module_lays_out_the_two_sections():
    """No rule of the layout before this one is left for the two sections in the shared style rules, except those that the other
    sections use as well, and the page names no class that nothing uses."""
    left = {name: found for name in ("RULES_CSS", "COMPACT_CSS") for found in
            [[head for listed in blocks(getattr(look, name)).values() for head, _ in listed
              if re.search(r"#(rules-|supplier|look-part|settings-own|settings-buyer|settings-supplier)|\.ia-supplier", head)]] if found}
    assert left == {}


# --- the script ---

HARNESS = r"""
const vm = require('node:vm');
const { script, form, steps } = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
let focused = '';
class Element { constructor(name, within) { Object.assign(this, { name, within, offsetParent: {}, dataset: {} }); }
  closest(selector) { return selector.split(', ').some((one) => this.within.includes(one)) ? this : null; }
  matches(selector) { return this.closest(selector) !== null; }
  focus() { focused = this.name; } }
const rows = ['S01', 'S02', 'S03'].map((name) => new Element(name, ['#suppliers-table td button', '#suppliers-table tr']));
const close = new Element('Sluiten', ['#supplier-form button']), save = new Element('Opslaan', ['#rules-savebar button']);
const add = new Element('Toevoegen', ['#suppliers-add']), tick = new Element('vinkje', ['#supplier-form input']);
const note = new Element('antwoord', []), language = new Element('taal', ['.language-switch']);
const found = { '#suppliers-table tr[aria-current="true"] button': rows[1], '#supplier-form-close': form ? close : null, '#settings-supplier-note': form ? note : null };
const heard = [];
const document = { getElementById: (id) => found['#' + id] || null, querySelector: (selector) => found[selector] || null,
                   querySelectorAll: (selector) => selector === '#suppliers-table td button' ? rows : [],
                   addEventListener: (name, run, capture) => { heard.push({ name, run, capture: Boolean(capture) }); } };
class ResizeObserver { observe() {} }
vm.runInContext('(() => {' + script + '})()', vm.createContext({ document, Element, ResizeObserver, setTimeout: () => 0 }));
const parts = Object.fromEntries([...rows, close, save, add, tick, language].map((one) => [one.name, one]));
process.stdout.write(JSON.stringify(steps.map(([name, target, more]) => {
  let stopped = false, prevented = false; focused = '';
  const event = { detail: 1, ...more, target: parts[target], preventDefault: () => { prevented = true; }, stopImmediatePropagation: () => { stopped = true; } };
  for (const way of [true, false]) heard.filter((one) => one.name === name && one.capture === way).forEach((one) => { if (!stopped) one.run(event); });
  return { stopped, prevented, focused, ...(note.dataset.iaOld ? { old: true } : {}) };
})));
"""


def script_run(*steps, form: bool = True) -> list[dict]:
    """What the script of the view does with each event (name, the part it comes from, its own values) on a page with three suppliers, of
    which S02 is the one chosen, and its form open or closed: whether it stops the event, takes its own effect away and moves the focus,
    and, while the answer under the form counts for nothing any more, that it is old."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("needs node")
    done = subprocess.run([node, "-e", HARNESS], input=json.dumps({"script": view_rules.JS, "form": form, "steps": steps}), capture_output=True,
                          encoding="utf-8", timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


NOTHING = {"stopped": False, "prevented": False, "focused": ""}


def test_a_double_click_on_a_button_is_one_press():
    """Many a buyer double clicks a button. Where the first click is answered before the second comes, as on a quick PC, that second
    one is a save of its own, which finds nothing changed and says "Er is niets gewijzigd; er is niets opgeslagen" about a save that
    was made. So the second click of a double click (detail 2) stops before anything hears it, on the buttons of the save bar, on those
    of the supplier form and on "Leverancier toevoegen"; a first click, the ticks and the table keep theirs."""
    twice = {"detail": 2}
    for name in ("Opslaan", "Sluiten", "Toevoegen"):
        first, second = script_run(["click", name, {}], ["click", name, twice])
        assert first == NOTHING and second == {"stopped": True, "prevented": True, "focused": ""}, name
    assert script_run(["click", "vinkje", twice], ["click", "S01", twice]) == [NOTHING, NOTHING]
    assert re.search(r"event\.stopImmediatePropagation\(\); }\n  }, true\);", view_rules.JS)       # on the way down, before the button itself


def test_the_arrow_keys_go_from_supplier_to_supplier():
    """The arrow keys go to the next and the previous supplier and stop at the ends; with another key held down, or beside the table,
    they do what the browser does with them."""
    down, up = {"key": "ArrowDown"}, {"key": "ArrowUp"}
    moved = script_run(["keydown", "S01", down], ["keydown", "S03", up], ["keydown", "S03", down], ["keydown", "S01", up])
    assert [step["focused"] for step in moved] == ["S02", "S02", "", ""] and all(step["prevented"] for step in moved)
    assert script_run(["keydown", "S01", {**down, "shiftKey": True}], ["keydown", "Sluiten", down]) == [NOTHING, NOTHING]


def test_the_form_of_a_supplier_is_seen_once_it_holds_that_supplier():
    """The form opens at the press, its values come later: in between it stood there as the empty form of a new supplier, or with the values
    of the supplier before. A supplier whose values do not come is shown as it is after three seconds."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("needs node")
    [awaited] = re.findall(r"  const rulesAwaited = .*?\n  };\n", view_rules.JS, re.S)
    script = """
const body = { dataset: {} }; let field = null, title = null; const later = [];
const document = { getElementById: () => body, querySelector: (selector) => selector.endsWith('textarea') ? field : title };
const setTimeout = (go) => later.push(go); const pass = (n = 1) => { for (let k = 0; k < n; k++) later.splice(0).forEach((go) => go()); };
const said = [], say = () => said.push(body.dataset.iaAwaits || '');
""" + awaited + """
rulesAwaited('S05'); say(); pass(); say(); field = { value: '' }; title = { textContent: 'Nieuwe leverancier' }; pass(); say();
field.value = 'S05'; pass(); say(); title.textContent = 'S05'; pass(); say(); rulesAwaited('S05'); say();
rulesAwaited('S06'); rulesAwaited('S07'); field.value = title.textContent = 'S07'; pass(); say();
rulesAwaited('S08'); pass(59); say(); pass(); say(); process.stdout.write(JSON.stringify(said));
"""
    done = subprocess.run([node, "-e", script], capture_output=True, encoding="utf-8", timeout=60)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == ["S05", "S05", "S05", "S05", "", "", "", "S08", ""]
    assert rule(view_rules.CSS, "#suppliers-body[data-ia-awaits] > #supplier-form > *") == {"opacity": "0"}      # its place is kept, and a focus given to it


def test_the_tab_key_goes_from_the_chosen_supplier_to_its_form_and_back():
    """The form opens at the right of the table, behind every supplier that still follows: with 200 of them the Tab key would pass them
    all on its way from the supplier just opened to its form. With the form open it goes there in one step, to its first button, and
    with Shift from that button back to the supplier; from any other place, and with the form closed, it goes on as it does."""
    tab, back = {"key": "Tab"}, {"key": "Tab", "shiftKey": True}
    there, home = script_run(["keydown", "S02", tab], ["keydown", "Sluiten", back])
    assert (there["focused"], home["focused"]) == ("Sluiten", "S02") and there["prevented"] and home["prevented"]
    others = (["keydown", "S01", tab], ["keydown", "S02", back], ["keydown", "Sluiten", tab], ["keydown", "Opslaan", back], ["keydown", "S02", {**tab, "ctrlKey": True}])
    assert script_run(*others) == [NOTHING] * len(others)
    assert script_run(["keydown", "S02", tab], form=False) == [NOTHING]


def test_an_answer_under_the_supplier_form_goes_with_the_language_of_its_press():
    """No handler writes it again at a switch of the language, so that "Niet opgeslagen." stood under an English form. It is away from the
    switch until the next press that can give an answer; the mark and the reason at a refused field stay, in both languages."""
    old = {**NOTHING, "old": True}
    for name in ("Sluiten", "Toevoegen", "S01"):
        assert script_run(["change", "taal", {}], ["click", "vinkje", {}], ["click", name, {}]) == [old, old, NOTHING], name
    assert script_run(["change", "vinkje", {}], ["change", "taal", {}], form=False) == [NOTHING, NOTHING]
    assert rule(view_rules.CSS, "#settings-supplier-note[data-ia-old]") == {"display": "none"}


def test_the_words_of_every_part_of_the_library_come_at_the_press_on_the_language(tmp_path, madeup_out):
    """The script of the settings writes them (view_settings.settingsNamed) instead of waiting for the handlers of the switch: each button,
    each field with its name above it, each tick and each choice that the two sections show. The fields and the two ticks of a rule stand in
    a sentence of the page itself, which holds both languages."""
    _, page, _ = tab(tmp_path, madeup_out, **BUYER)
    gr = import_gradio()

    def shown(block) -> list:
        if "ia-hidden-carrier" in (getattr(block, "elem_classes", None) or []):
            return []
        return [block, *[found for child in getattr(block, "children", []) for found in shown(child)]]
    places = [*view_rules.WORDS, *view_rules.EMPTY, *view_texts.WORDS]                  # those of the set texts are written by its own script
    for name in ("regels", "leveranciers"):
        for block in shown(section(page, name)):
            classes = getattr(block, "elem_classes", None) or []
            at = f"#{block.elem_id}" if getattr(block, "elem_id", None) else "." + (classes or [""])[0]
            if isinstance(block, gr.Radio) and all(label in ("Nederlands", "English") for label, _ in block.choices):
                continue                                                               # each language by its own name
            if isinstance(block, gr.Radio):
                assert {place for place in places if place.startswith(f"{at} label:")} == {
                    f'{at} label:has(input[value="{value}"]) > span' for _, value in block.choices}, at
            elif isinstance(block, (gr.Button, gr.Textbox, gr.Checkbox, gr.Dropdown)) and "ia-inline" not in classes and not (
                    name == "regels" and isinstance(block, gr.Checkbox)):
                assert [place for place in places if place.split()[0] == at], (name, at)
    assert {key.split(":")[1] for place, key in view_rules.WORDS.items() if place.startswith("#look-choice label:")} == set(LOOKS)
    # the name and the help of the look are for a screen reader; no handler writes them in a section that is opened after the press
    assert {"#look-choice" + view_rules.LABEL: "look_choice", "#look-choice .info-text": "look_choice_help"}.items() <= view_rules.WORDS.items()
    [language] = [block for block in page.blocks.values() if getattr(block, "elem_id", None) == "supplier-message-language"]
    assert view_rules.CHOSEN["#supplier-message-language input"] == [f"language_choice:{code}" for _, code in language.choices]


def test_the_script_names_the_fields_and_listens_to_no_handler():
    """The script writes the words of an empty field in the language of the page, as the root says it, and names each field for a
    screen reader; the help behind a "?" comes into view in a low window; the arrow keys go from supplier to supplier, a search starts
    at the first supplier it finds, and the supplier pressed stays in view when the form beside the table makes its rows wrap anew.
    Its names start with the name of the view, since all scripts run in one function, and it sends nothing anywhere."""
    js = view_rules.JS
    assert re.findall(r"^  (?:const|let|function) (\w+)", js, re.M) == ["rulesTied", "rulesNamed", "rulesWatched", "rulesPressed", "rulesSized",
                                                                          "rulesAwaited"]
    assert js in look.PAGE_JS and "http" not in js and "fetch" not in js and "trigger(" not in js
    assert "attributeFilter: ['lang']" in js and "'data-placeholder-' + lang" in js
    assert "if (empty && first && first.placeholder !== empty) first.placeholder = empty;" in js        # written only when it differs
    for part in ("'aria-labelledby'", "'aria-describedby'", "{ ArrowDown: 1, ArrowUp: -1 }", "presses[presses.indexOf(press) + step]",
                 "if (next) next.focus();", "if (list) list.scrollTop = 0;",
                 "document.addEventListener('toggle',", "if (help) help.scrollIntoView({ block: 'nearest' });",
                 "new ResizeObserver(", "rulesPressed = row ? row.dataset.supplier : '';", "list.dataset.iaLeft = row ? row.dataset.supplier : ''",
                 "if (row && wide !== rulesWide) row.scrollIntoView({ block: 'nearest' });"):
        assert part in js, part
