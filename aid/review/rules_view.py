"""The HTML of "Uw regels" and "Leveranciers" on the settings tab (design of 22 December 2026, sections 6.3 and 6.4), on the parts of
aid/review/layout.py: facts in, HTML out, without the page library, so that it is tested on its own (aid/tests/test_view_rules.py).

"Uw regels" shows a rule as a row: its name with a "?", which opens the full help of its fields, and one sentence with the fields in
it. RULE_ROWS says which rows stand under which heading and which settings each of them holds; the fields are the page library's, made
by aid/review/page.py, which puts them between the words of rule_sentence. "Leveranciers" is a table of one line per supplier, with
the form of the supplier chosen beside it.

Every text stands in the page in both languages (layout.both), and the style rules show the one of the page, so that the language
switch changes it at once. A supplier's name and address go through html.escape, as text and as the attribute that a press on the row
sends to the server.
"""
import re
from collections.abc import Iterable, Sequence
from html import escape

from aid.review.buyer_settings import BUYER_SWITCHES
from aid.review.i18n import STRINGS
from aid.review.layout import both, head
from aid.review.rows import ICONS

# The rows of "Uw regels" under its three headings (compact_group:<group> of aid/review/i18n.py), top to bottom: the name of the row
# (rule_name:<row>) and the settings whose fields stand in its sentence, in their order there. The page shows "test_mode" in the
# test mode only, and puts the look of the page, which is no setting, in a row of its own under the last group.
RULE_ROWS = {
    "handle": (("price", ("price_pct", "price_abs")), ("date", ("lead_time_tolerance_days", "always_take_delivery_date")),
               ("new", ("first_cases_review",))),
    "messages": (("answer", ("ask_wait_working_days",)), ("no_address", ("sender_as_supplier_address",)),
                 ("you", ("buyer_name", "buyer_email")), ("language", ("language",)), ("approver", ("approver_email",)),
                 ("test_mode", ("own_addresses",))),
    "digest": (("digest", ("digest", "digest_time")),),
}
CHOICES = ("digest", "language")                 # the two settings that are a choice of two words, side by side in the sentence
REMARKS = ("approver", "test_mode")              # the rows whose last words are a remark beside the field, in the quiet colour
UPWARDS = ("language", "approver", "test_mode", "digest")               # the rows low on the page: their help opens above the "?"
# How wide a field of text stands in its sentence (ia-inline of aid/review/layout.py): a number, an amount or a time, a name or an
# address, and the own addresses.
WIDTHS = {"price_pct": "number", "lead_time_tolerance_days": "number", "first_cases_review": "number", "ask_wait_working_days": "number",
          "price_abs": "amount", "digest_time": "amount", "buyer_name": "middle", "buyer_email": "middle", "approver_email": "middle",
          "own_addresses": "long"}
# The four exceptions of a supplier (SUPPLIER_TICKS of aid/review/buyer_settings.py), each with the text of its tick in the form, which
# is the head of its column in the table as well.
EXCEPTIONS = {"review": "settings_supplier_review", "off": "settings_supplier_messages_off", "incoterm": "settings_supplier_incoterm",
              "price": "settings_supplier_price"}


def _in_both(inner: str, kind: str = "", data: str = "") -> str:
    """An outer element that holds both languages, of which the style rules show the one of the page (ia-both)."""
    return f'<div class="ia-both{f" {kind}" if kind else ""}"{data}>{inner}</div>'


def _quiet_line(text: str) -> str:
    """The line under a title that says what the page is for: the place and the type of layout.state_line, without a tone."""
    return f'<p class="ia-state"><span>{text}</span></p>'


def question_html(name: str, helps: Iterable[tuple[str | None, str] | tuple[str | None, str, str]], up: bool = False) -> str:
    """The "?" beside a name and the help it opens over the page, below it or above it (`up`), a <details> of the browser, which asks
    the server nothing. helps are the keys of the texts: of what a help is about, which stands above it in bold, or None, and of the
    help itself, with a class behind them for a help that shows in one state only. One help is open at a time (they share a name), and a
    screen reader hears "Meer uitleg" with the name instead of the mark."""
    lines = ""
    for about, key, *shows in helps:
        kind = f' class="{shows[0]}"' if shows else ""
        lines += f'<p{kind}>{f"<b>{both(about)}</b>" if about else ""}{both(key)}</p>'
    return (f'<details class="ia-question{" is-up" if up else ""}" name="ia-settings-help"><summary><span aria-hidden="true">?</span>'
            f'<span class="ia-sr">{both("rules_more")}: {both(name)}</span></summary><div class="ia-question-text">{lines}</div></details>')


# --- "Uw regels" ---

def rules_head_html() -> str:
    """The title of "Uw regels" and the line under it."""
    return _in_both(head(both("settings_section:rules"), _quiet_line(both("section_line:rules"))))


def group_head_html(group: str) -> str:
    """The heading of a group of rules."""
    return _in_both(f'<h3>{both(f"compact_group:{group}")}</h3>', "ia-rule-group")


def rule_name_html(row: str, fields: Sequence[str]) -> str:
    """The name of a rule with its "?": the full help of each of its fields under the field's own label. A row whose first field shows
    words while it is empty carries them as data in both languages, since the page library takes them in one: the script of the section
    writes those of the page (aid/review/view_rules.py)."""
    helps = [(f"settings_field:{field}", f"settings_help:{field}") for field in fields]
    if row == "approver":
        helps += [(None, "settings_limit_set", "ia-limit-is-set"), (None, "settings_limit_unset", "ia-limit-is-not")]
    key = f"rule_placeholder:{fields[0]}"
    data = "".join(f' data-placeholder-{language}="{escape(strings[key])}"' for language, strings in STRINGS.items() if key in strings)
    question = question_html(f"rule_name:{row}", helps, up=row in UPWARDS)
    return _in_both(f'<span>{both(f"rule_name:{row}")}</span>{question}', "ia-rule-name", data)


def look_name_html() -> str:
    """The name of the row in which the look of the page is chosen, with its help behind the "?"."""
    question = question_html("look_choice", [(None, "look_choice_help")], up=True)
    return _in_both(f'<span>{both("look_choice")}</span>{question}', "ia-rule-name")


def rule_sentence(row: str, fields: Sequence[str]) -> list[tuple[str, str]]:
    """The sentence of a rule in the order it is read: ("words", their HTML) and ("field", the setting whose field stands there). The
    words are rule_say:<field> before a field and rule_end:<row> after the last one, where aid/review/i18n.py has them."""
    def words(key: str, quiet: bool = False) -> list[tuple[str, str]]:
        return [("words", f'<span class="ia-both{" is-quiet" if quiet else ""}">{both(key)}</span>')] if key in STRINGS["nl"] else []

    parts = []
    for field in fields:
        parts += [*words(f"rule_say:{field}"), ("field", field)]
    return parts + ([("words", limit_words_html())] if row == "approver" else words(f"rule_end:{row}", quiet=row in REMARKS))


def limit_words_html() -> str:
    """The last words of the approver's rule: above what he is asked, or, while no authorization limit is set, that there is none, with the
    sign of attention, since he is then never asked. The style rules show one of the two by the class of the row's hidden sentence
    (limit_shown of aid/review/page.py); the amount stands nowhere."""
    return (f'<span class="ia-both is-quiet"><span class="ia-limit-is-set">{both("rule_end:approver")}</span>'
            f'<span class="ia-limit-is-not">{ICONS["attention"]}<span>{both("settings_limit_none")}</span></span></span>')


def rule_classes(field: str, *marks: str) -> list[str]:
    """The classes of a field in its sentence: ia-seg for a choice, ia-tick for a switch with a class of its own (ia-tick-<setting>),
    by which the style rules give it its words, and else ia-inline with its width; then the marks given (ia-changed, ia-refused,
    ia-problem-<kind>)."""
    if field in CHOICES:
        kind = ["ia-seg"]
    elif field in BUYER_SWITCHES:
        kind = ["ia-tick", tick_class(field)]
    else:
        kind = ["ia-inline", f"is-{WIDTHS[field]}"]
    return [*kind, *marks]


def tick_class(field: str) -> str:
    """The class of a switch among the rules, which names its setting."""
    return f"ia-tick-{field.replace('_', '-')}"


# --- "Leveranciers" ---

def suppliers_title_html() -> str:
    """The title of "Leveranciers" with the help of the section behind its "?", that of the language of the messages with it: the form has no
    room for a line under that field."""
    name, language = "settings_section:suppliers", ("settings_supplier_language", "settings_supplier_language_info")
    return _in_both(f'<h2>{both(name)}</h2>{question_html(name, [(None, "settings_suppliers_help"), language])}', "ia-suppliers-title")


def suppliers_line_html() -> str:
    """The words after the count of the suppliers, under the title: what a press on one of them does."""
    return f'<span class="ia-both">{both("section_line:suppliers")}</span>'


def lead_unit_html() -> str:
    """The unit after the field of the lead time in the supplier form."""
    return f'<span class="ia-both">{both("suppliers_days")}</span>'


def exceptions_head_html() -> str:
    """The heading of the four ticks of the supplier form; its "?" says of each what it does and what still comes to the buyer. The help
    opens between the heading and the ticks, which move down, so that it never lies over what it explains."""
    helps = [(key, f"suppliers_tick_help:{part}") for part, key in EXCEPTIONS.items()]
    return _in_both(f'<h4 class="ia-sub">{both("suppliers_exceptions")}</h4>{question_html("suppliers_exceptions", helps)}', "ia-supplier-exceptions")


def _found(rows: Iterable[Sequence], query: str | None) -> list[Sequence]:
    """The suppliers whose name or address holds what is typed, without regard to case and to spaces around it; all for nothing."""
    wanted = (query or "").strip().casefold()
    return [row for row in rows if wanted in str(row[0]).casefold() or wanted in str(row[1] or "").casefold()]


def _two_lines(key: str) -> str:
    """A text of a few words in two lines, broken where the longer of the two is shortest, in both languages: the head of a narrow column."""
    out = []
    for language, strings in STRINGS.items():
        words = strings[key].split()
        cuts = [(" ".join(words[:at]), " ".join(words[at:])) for at in range(1, len(words))] or [(strings[key], "")]
        out.append(f'<span lang="{language}">{"<br>".join(escape(line) for line in min(cuts, key=lambda lines: max(map(len, lines))) if line)}</span>')
    return "".join(out)


def suppliers_table_html(rows: Sequence[Sequence], chosen: str | None, query: str | None) -> str:
    """The table of the suppliers for the rows of buyer_settings.supplier_rows (name, address or "", lead time in days or "", the
    four ticks and the language of the messages, "" for the usual one): those that the search finds, one line each. Each exception has a narrow column of its own, which only shows a check
    mark where the supplier has it (a screen reader hears "ja"); its head is the word of the tick in the form. The language has a column
    of its own only while some supplier has one. A row carries its name in
    data-supplier and has one button, its name; the row of the supplier chosen is the current one. What is missing is said in words:
    without an address with an icon, since the assistant then asks this supplier nothing. A name or an address that is too long for its
    column ends in three dots there, and the whole of it shows under the mouse and in the form. No suppliers give "", as the page then says that none is set; a search that finds none gives the line that says so."""
    if not rows:
        return ""
    found = _found(rows, query)
    if not found:
        return f'<p class="ia-both ia-text">{both("suppliers_none_found", query=(query or "").strip())}</p>'

    def missing(key: str, icon: str = "") -> str:
        return f'<span class="ia-supplier-none">{icon}<span>{both(key)}</span></span>'

    lines, mark = [], f'{ICONS["check"]}<span class="ia-sr">{both("suppliers_marked")}</span>'
    spoken = any(len(row) > 7 and row[7] for row in rows)
    for name, email, days, *ticks in found:
        address = (f'<span class="ia-cut" title="{escape(str(email))}">{escape(str(email))}</span>'
                   if email else missing("suppliers_no_email", ICONS["info"]))
        lead = (missing("suppliers_no_lead_time") if days in (None, "") else
                f'{escape(str(days))} {both("suppliers_day" if str(days) == "1" else "suppliers_days")}')
        marks = "".join(f'<td class="ia-mark">{mark if on else ""}</td>' for _, on in zip(EXCEPTIONS, ticks))
        if spoken:
            language = ticks[len(EXCEPTIONS)] if len(ticks) > len(EXCEPTIONS) else ""
            marks += f'<td class="ia-mark ia-mark-word">{both(f"language_choice:{language}") if language else ""}</td>'
        current = ' aria-current="true"' if name == chosen else ""
        lines.append(f'<tr class="is-press" data-supplier="{escape(str(name))}"{current}><td><button type="button" class="ia-cut" '
                     f'title="{escape(str(name))}"{current}>{escape(str(name))}</button></td><td>{address}</td>'
                     f'<td class="ia-end-num">{lead}</td>{marks}</tr>')
    heads = "".join(f'<th scope="col"{kind}>{both(key)}</th>' for key, kind in (
        ("settings_supplier_column:name", ""), ("settings_supplier_column:email", ""), ("suppliers_column:lead_time", ' class="ia-end-num"')))
    heads += "".join(f'<th scope="col" class="ia-mark">{_two_lines(key)}</th>' for key in EXCEPTIONS.values())
    heads += f'<th scope="col" class="ia-mark ia-mark-word">{both("suppliers_column:language")}</th>' if spoken else ""
    return _in_both(f'<table class="ia-table ia-suppliers"><caption class="ia-sr">{both("settings_suppliers")}</caption>'
                    f'<thead><tr>{heads}</tr></thead><tbody>{"".join(lines)}</tbody></table>', "ia-suppliers-scroll")


def suppliers_count_html(rows: Sequence[Sequence], query: str | None) -> str:
    """How many suppliers there are and how many of them have no address ("22 leveranciers, 1 zonder e-mailadres."), or, while a
    search is typed, how many it finds ("3 van 22 leveranciers."); "" without suppliers."""
    if not rows:
        return ""
    total, without = len(rows), sum(1 for row in rows if not row[1])
    if (query or "").strip():
        text = both("suppliers_found", shown=len(_found(rows, query)), total=total)
    else:
        text = both("suppliers_count_one") if total == 1 else both("suppliers_count", n=total)
        if without:
            text += f', {both("suppliers_without_email", n=without)}'
    return f'<span class="ia-both">{text}.</span>'


def supplier_removed_html(name: str) -> str:
    """Before the count under the title, once a supplier is removed and its form is gone: that it is."""
    return f'<span class="ia-both">{both("suppliers_removed", name=name)}</span>'


_MARKDOWN_SIGN = re.compile(r"[\\`*_~\[\]$|]")          # what the page library's Markdown would take for its own in a name


def supplier_unsaved_html(name: str) -> str:
    """Under the buttons of the form while another supplier waits for its save: whose it is and how to go on, by the name chosen or typed; ""
    for a new supplier without a name. It stands there until the buyer saves, closes or takes his change back, and so in both languages. Its place on the page
    draws Markdown, so each sign of the name that has a meaning there is written as its number."""
    new = {language: strings["suppliers_unsaved_new"] for language, strings in STRINGS.items()}
    said = both("suppliers_unsaved", name="\0" if name else new)
    return f'<span class="ia-both">{said.replace(chr(0), _MARKDOWN_SIGN.sub(lambda sign: f"&#{ord(sign[0])};", escape(name)))}</span>'


def supplier_title_html(name: str | None) -> str:
    """The title of the supplier form: the supplier's name, or that it is a new one."""
    return f'<h3 class="ia-both ia-supplier-title">{both("suppliers_new_title") if name is None else escape(name)}</h3>'


def remove_question_html(name: str) -> str:
    """The question before a supplier is removed; its id names the row of the question for a screen reader."""
    return f'<p id="supplier-remove-sentence" class="ia-both">{both("suppliers_remove_question", name=name)}</p>'
