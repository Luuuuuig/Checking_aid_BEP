"""The HTML of the sections "Koppeling met Exact" and "Stand van de assistent" of the settings (design of 22 December 2026, sections 6.5
and 6.6): facts in, HTML out, made of the parts of aid/review/layout.py. Nothing here imports the page library or reads a file, so
that it is tested on its own (aid/tests/test_view_exact.py, aid/tests/test_state_section.py). aid/review/page.py reads the facts and
puts the HTML in the page; aid/review/view_exact.py holds its style rules and its script.

Every text stands in the page in both languages at once, inside an element of the class ia-both (both() for a text of
aid/review/i18n.py, spoken() for a sentence made for each language), so that the language switch asks nothing and a step that is open
stays open. A button of this HTML names what it does as data (data-act, or data-ia-go for a place of the page); the script presses
the button of the page library that does the work.
"""
import html
import re
from collections.abc import Mapping, Sequence
from datetime import datetime
from itertools import zip_longest

from aid.review import attention
from aid.review import status as aid_status
from aid.review.exact_settings import Reading, StateFacts
from aid.review.i18n import STRINGS
from aid.review.layout import PROBLEMS, both, button, fact, facts, head, link, notice, problem_tone, state_line, time_of, trouble
from aid.review.look import SERVICE_NAMES
from aid.review.rail import LOUD, RailMark
from aid.review.rows import ICONS
from aid.settings import Settings

# The sections that "Stand van de assistent" links to, by the text that names each.
PLACES = {"koppelingen": "mailbox_row:mailbox", "lezen": "mailbox_row:read"}

# The section of the settings that helps with a problem of the assistant, by its kind (PROBLEMS of aid/review/layout.py, the one table);
# the problems of "Stand van de assistent" itself are helped outside the page, or by the notice above it, as their sentence says.
HELPED_AT = {kind: told.place for kind, told in PROBLEMS.items() if told.place != "assistent"}

# The answers of "Koppeling met Exact" that tell that something was done, beside those that begin with "Opgeslagen.", and the answers
# that only inform; every other answer is a refusal (answer_tone).
ANSWERS_DONE = ("exact_title_found", "exactview:found_one", "tryout_made", "tryout_given", "tryout_cart_made")
ANSWERS_INFORM = ("exact_page_more", "exact_title_saved_long", "settings_buyer_unchanged", "tryout_none_known")
# The answers of a save of a set-up that are a text of aid/review/i18n.py as a whole (each_language).
ANSWERS_OF_SAVES = ("exact_saved", "exact_export_saved", "exact_changed", "exact_export_changed", "settings_failed", "settings_file_write_route",
                    "settings_file_unreadable")
# The three steps in which a part of the connection is set up, the text of the save of each part, and the kind of element that holds the
# buttons of each step (exact_step_nav_html).
SETUP_STEPS = (1, 2, 3)
SETUP_SAVES = {"po": "exact_save", "export": "exact_export_save", "articles": "exact_articles_save"}
_NAV_KINDS = {1: "div", 2: "section", 3: "footer"}


def spoken(texts: Mapping[str, str]) -> str:
    """A text that was made for each language, by its language, in both, escaped: as both() draws a text of aid/review/i18n.py."""
    return "".join(f'<span lang="{language}">{html.escape(texts[language])}</span>' for language in STRINGS)


def lead(text: str) -> str:
    """The line under a title that says what a part is for, without the icon of a state."""
    return f'<p class="ia-state"><span>{text}</span></p>'


def question(*keys: str) -> str:
    """The "?" beside a heading or a field that opens its whole help under it: the texts `keys` of aid/review/i18n.py, a line each."""
    words = "".join(f'<span class="ia-sr" lang="{language}">{html.escape(strings["rules_more"])}</span>' for language, strings in STRINGS.items())
    helps = "".join(f'<p lang="{language}">{"".join(f"<span>{html.escape(strings[key])}</span>" for key in keys)}</p>'
                    for language, strings in STRINGS.items())
    return f'<details class="ia-more ia-question"><summary><span class="ia-q" aria-hidden="true">?</span>{words}</summary>{helps}</details>'


def answer_tone(text: str) -> str:
    """The tone of an answer of the section, in whatever language it stands: "done" for what was saved, found or made, "info" for what
    only informs, "problem" for every other answer, and "" for none."""
    text = text.strip()
    if not text:
        return ""
    if any(text.startswith(strings["tryout_saved"]) or _says(ANSWERS_DONE, text, strings) for strings in STRINGS.values()):
        return "done"
    return "info" if any(_says(ANSWERS_INFORM, text, strings) for strings in STRINGS.values()) else "problem"


def _says(keys: Sequence[str], text: str, strings: Mapping[str, str]) -> bool:
    """Whether a text is one of these texts of aid/review/i18n.py as a whole, whatever values stand in it."""
    return any(re.fullmatch(re.sub(r"\\{\w+\\}", ".+", re.escape(strings[key])), text, re.S) for key in keys)


def each_language(answer: str) -> dict[str, str]:
    """An answer of a save by each language. A handler gives it in the language of that moment; it is known in the other language when it
    is one of ANSWERS_OF_SAVES, and stands as it was given when it is none of them or names fields by their labels."""
    for strings in STRINGS.values():
        for key in ANSWERS_OF_SAVES:
            found = re.fullmatch(re.sub(r"\\{(\w+)\\}", r"(?P<\1>.*)", re.escape(strings[key])), answer, re.S)
            if found and not found.groupdict().get("fields"):
                return {language: texts[key].format(**found.groupdict()) for language, texts in STRINGS.items()}
    return dict.fromkeys(STRINGS, answer)


def _day_time(moment: datetime | None) -> str:
    return moment.strftime("%d-%m-%Y %H:%M") if moment is not None else "?"


def left_text(left: int) -> str:
    """How many of the parts of the connection to Exact are still to set up, in a sentence."""
    return both(f"exactview:left:{left}") if left < 2 else both("exactview:left:many", n=left)


# --- the overview of Koppeling met Exact ---

def exact_head_html(left: int) -> str:
    """The head of "Koppeling met Exact": its name, how many of its parts are still to set up, and "Vernieuwen"."""
    state = state_line("attention" if left else "done", left_text(left))
    return f'<div class="ia-both">{head(both("exact_title"), state, button(ICONS["refresh"] + both("exact_refresh"), act="exact-refresh"))}</div>'


def exact_parts_html(found: StateFacts, *, po: bool, export: bool, articles: bool, numbers: str | None) -> str:
    """What the assistant reads from Exact: a row for each part with its state and a link that opens it, one quiet line that says how many
    purchase orders are known and which was filed last, with the cases that wait for their order and the files that were not read only while
    there are any, and the heading of the test mode, whose switch stands right under it in the page. How many changes are still to enter
    stands at the bar at the left, on every tab.

    `found` is what state_facts of aid/review/exact_settings.py read; po, export and articles say whether that part is set, and
    `numbers` are the words by which a purchase order number is known, or None for a pattern of another form."""
    filed = both("exactview:about:export_none") if found.export is None else both("exactview:about:export", time=_local(found.export))
    rows = [_part_row("po", po, both("exactview:about:po" if po else "exactview:about:po_unset")), _part_row("export", export, filed),
            _part_row("articles", articles, both("exactview:about:articles")),
            _part_row("numbers", True, both("exact_po_number_own") if numbers is None else html.escape(numbers))]
    known = both("exactview:known_one" if found.known == 1 else "exactview:known", n=found.known)
    if found.last is not None:
        number, _, moment = found.last
        known += both("exactview:known_last", number=number, time=_local(moment))
    left = _count("waiting", found.waiting, "beoordelen") + _count("unread", found.unread, "bestanden")
    reads = f'{both("exactview:reads")} <small>{both("exactview:reads_never")}</small>'
    return (f'<div class="ia-both">{_sub(reads, "exact_intro")}{facts(rows)}<ul class="exact-counts"><li>{known}</li>{left}</ul>'
            f'{_sub(both("tryout_switch"), "tryout_switch_help")}</div>')


def exact_mode_html() -> str:
    """What stands beside the switch of the test mode: what is so while it is on and while it is off, of which the style rules show the
    one of the switch, "Proefdraaien", and the question that the script shows before the switch goes off. It is never drawn again."""
    told = "".join(f'<p class="exact-mode-{mode}"><b>{both(f"exactview:mode_{mode}")}</b><span>{both(f"exactview:mode_{mode}_text")}</span></p>'
                   for mode in ("on", "off"))
    answers = button(both("exactview:mode_ask_yes"), act="exact-mode-off") + button(both("exactview:mode_ask_no"), act="exact-mode-keep", kind="quiet")
    ask = notice("attention", both("exactview:mode_ask"), both("exactview:mode_ask_text"), f'<span class="exact-answers">{answers}</span>')
    return (f'<div class="ia-both exact-mode">{told}{link(both("exactview:open:tryout"), act="exact-open-tryout")}'
            f'<div class="exact-mode-ask" hidden>{ask}</div></div>')


def _sub(name: str, *helps: str) -> str:
    """A heading inside the page with the "?" of its help beside it; no "?" for one without a help."""
    return f'<div class="exact-sub"><h3 class="ia-sub">{name}</h3>{question(*helps) if helps else ""}</div>'


def _part_row(part: str, done: bool, about: str) -> str:
    """The row of a part, whose link opens it (exact_view_opened of aid/review/page.py) and names it for a screen reader."""
    name = both(f"exactview:row:{part}")
    opens = link(f'{both("exactview:open:change" if done else "exactview:open:set")}<span class="ia-sr"> {name}</span>', act=f"exact-open-{part}")
    return fact("done" if done else "attention", name, about, both("rail_state:set" if done else "rail_state:not_set"), opens)


def _count(what: str, n: int, place: str) -> str:
    """What is left over in the connection, as a link to the place that has it; nothing while there is none."""
    return f'<li>{link(both(f"exactview:count:{what}_one" if n == 1 else f"exactview:count:{what}", n=n), go=place)}</li>' if n else ""


def _local(moment: datetime) -> str:
    """A time with a zone, in the local time of this PC."""
    return _day_time(moment.astimezone())


# --- the three set-ups ---

def exact_stepper_html(part: str, step: int) -> str:
    """The head of a set-up: its title, the line that says what the step asks, and the three steps in one row. A step before the open one
    is done, but for the first one while there is no sample, which the style rules draw with its number (aid/review/view_exact.py); each is a button that opens it, and the last one asks for the reading that it shows ("Testen")."""
    items = []
    for n in SETUP_STEPS:
        state = "on" if n == step else "ok" if n < step else "later"
        act = f"exact-test-{part}" if n == SETUP_STEPS[-1] and n != step else f"exact-step-{part}-{n}"
        items.append(f'<li class="ia-stair-step" data-state="{state}"><button type="button" data-act="{act}"{_mark("aria-current", "step", n == step)}>'
                     f'<i class="ia-stair-no" aria-hidden="true"><b>{n}</b>{ICONS["check"]}</i>'
                     f'<span class="ia-stair-name">{both(f"exactview:step:{n}")}</span></button></li>')
    return (f'<div class="ia-both">{head(both(f"exact_part_{part}"), lead(both(f"exactview:lead:{part}:{step}")))}'
            f'<ol class="ia-steps" aria-labelledby="exact-steps-{part}">{"".join(items)}</ol>'
            f'<span class="ia-sr" id="exact-steps-{part}">{both("exactview:steps")}</span></div>')


def exact_step_nav_html(part: str, step: int) -> str:
    """The buttons of a step, the one to press next first and filled: to the second step; "Testen", which opens the last step once there is
    a reading; and there the save, with "Opnieuw testen". Then "Vorige", and the line that shows while the sample is read. The first step
    also holds, out of sight, the sentence that asks for a sample: the script shows it in place of the second step while there is none
    and the part is not set yet (aid/review/view_exact.py).

    The page library changes HTML in place where an element stays of the same kind, so that the button of one step would turn into that
    of the next one under a press or with the focus on it. So the buttons of each step stand in an element of their own kind."""
    last = SETUP_STEPS[-1]
    if step == last:
        buttons = [button(both(SETUP_SAVES[part]), act=f"exact-save-{part}", kind="primary"), button(both("exact_test"), act=f"exact-test-{part}")]
    else:
        named = {language: strings[f"exactview:step:{step + 1}"] for language, strings in STRINGS.items()}
        to = both("exactview:next", step={language: name[:1].lower() + name[1:] for language, name in named.items()})
        buttons = [button(to, act=f"exact-test-{part}" if step + 1 == last else f"exact-step-{part}-{step + 1}", kind="primary")]
    if step > 1:
        buttons.append(button(both("exactview:previous"), act=f"exact-step-{part}-{step - 1}", kind="quiet"))
    kind = _NAV_KINDS[step]
    first = (f'<span class="exact-first" role="status"><span hidden>{ICONS["problem"]}<span>{both("exactview:sample_first")}</span></span></span>'
             if step == SETUP_STEPS[0] else "")
    return f'<{kind} class="ia-both exact-nav">{"".join(buttons)}{first}<span class="exact-busy">{both("exactview:busy")}</span></{kind}>'


def exact_already_html(done: bool) -> str:
    """The line above the sample of a part that is set already; nothing for one that is not."""
    return f'<div class="ia-both">{state_line("done", both("exactview:already"))}</div>' if done else ""


def exact_no_supplier_html() -> str:
    """Under the column of the supplier in the set-up of the articles: what to do when the export has none."""
    return f'<p class="ia-both ia-text">{both("exactview:no_supplier")}</p>'


def exact_drop_html(part: str) -> str:
    """The words over the drop zone of a part's sample: what to drop there and the kind of file. The script names the zone by them."""
    kind = both("exactview:drop:pdf" if part == "po" else "exactview:drop:sheet")
    return f'<div class="ia-both" id="exact-drop-{part}">{ICONS["upload"]}<b>{both(f"exactview:drop:{part}")}</b><small>{kind}</small></div>'


def exact_sub_html(name: str, about: str = "", *helps: str) -> str:
    """A heading of a set-up, by the key of its name, with a few words on what it asks (the key `about`) and the "?" of its helps."""
    beside = f" <small>{both(about)}</small>" if about else ""
    return f'<div class="ia-both">{_sub(f"{both(name)}{beside}", *helps)}</div>'


def exact_place_html(title: str, about: str) -> str:
    """The head of a page without steps: its name and what it is for, by the keys of their texts."""
    return f'<div class="ia-both">{head(both(title), lead(both(about)))}</div>'


def exact_refused_html(refused: Sequence[str] = ()) -> str:
    """The fields that a save refused, as data by which the style rules give each its red edge. It shows nothing."""
    return f'<span hidden data-refused="{html.escape(" ".join(refused))}"></span>'


def exact_label_html(name: str, *helps: str) -> str:
    """The label above a field with the "?" of its helps beside it. The field has its own label for a screen reader."""
    return f'<div class="ia-both exact-label"><span>{both(name)}</span>{question(*helps)}</div>'


def exact_page_html(lines: Sequence[Sequence[str]], told: Mapping[str, str] | None = None, title: Sequence[str] = ()) -> str:
    """The first page of the sample of a purchase order, line by line, each a pair of its number and its text; the first one that is the
    title row, whose words are `title`, is marked. `told`, by each language, stands under them: what is not shown, or why there is no
    line; without lines and without it no sample is chosen yet."""
    wanted, items = " ".join(title), []
    for number, text in lines:
        found = bool(wanted) and " ".join(text.split()) == wanted
        wanted = "" if found else wanted
        items.append(f'<li{_mark("aria-current", "true", found)}><span>{html.escape(number)}</span><span>{html.escape(text)}</span></li>')
    body = f'<ol class="exact-lines" tabindex="0" aria-labelledby="exact-lines-name">{"".join(items)}</ol>' if items else ""
    under = spoken(told) if told and any(told.values()) else "" if items else both("exactview:sample_none")
    under = f'<p class="ia-text">{under}</p>' if under else ""
    return f'<div class="ia-both{"" if items else " is-empty"}"><h3 class="ia-sub" id="exact-lines-name">{both("exactview:sample")}</h3>{body}{under}</div>'


def exact_rows_html(part: str, columns: Sequence[str], rows: Sequence[Sequence[str]], title: int | None = None, told: Mapping[str, str] | None = None) -> str:
    """The first rows of the sample of an export, as a spreadsheet shows them: the columns by their letters, and each row with its number,
    which stands first in it; the row `title`, that of the column names, is marked. Without rows: `told`, why the sample cannot be read, by
    each language, or that no sample is chosen yet."""
    name = f'<h3 class="ia-sub" id="exact-rows-{part}">{both("exact_export_head")}</h3>'
    if not rows:
        why = spoken(told) if told and any(told.values()) else both("exactview:sample_none")
        return f'<div class="ia-both exact-rows is-empty">{name}<p class="ia-text">{why}</p></div>'
    letters = "".join(f"<th>{html.escape(letter)}</th>" for letter in columns)
    body = ""
    for row in rows:
        found = title is not None and row[0] == str(title)
        cells = "".join(f"<td>{html.escape(cell)}</td>" for cell in row)
        body += f'<tr{_mark("class", "is-group", found)}{_mark("aria-current", "true", found)}>{cells}</tr>'
    return (f'<div class="ia-both exact-rows">{name}<div class="exact-scroll" tabindex="0" role="group" aria-labelledby="exact-rows-{part}">'
            f'<table class="ia-table"><thead><tr><th>{both("exact_export_row")}</th>{letters}</tr></thead><tbody>{body}</tbody></table></div></div>')


def exact_reading_html(read: Mapping[str, Reading] | None = None, reasons: Mapping[str, Sequence[str]] | None = None, *,
                       saved: Mapping[str, str] | None = None, refused: bool = False) -> str:
    """The last step of a set-up: one verdict, what the reader passed over, the values above the table and the table.

    `read` is the reading in each language, or None when there is none; `reasons` is what stands in the way beside the problems of the
    reading itself, by each language: the form, the sample, a sender, or the answer of the settings file. `saved` is the answer of a save
    that was written, by each language, and `refused` says that a save was refused. Only a good reading without a reason, and a save that
    was written, have the mark of a success. A good verdict is made of the sentence that says what was read; under a reading with problems
    that sentence stands on its own.

    The verdict is read out by a screen reader when it is that of a reading. The reasons of the form and the answer of a save stand in the
    note of the set-up as well, which is out of sight and read out (aid/review/view_exact.py), so that each is heard once."""
    reasons = reasons or dict.fromkeys(STRINGS, ())
    whys = {language: [*(read[language].problems if read else ()), *reasons[language]] for language in STRINGS}
    line, counted = {language: read[language].line for language in STRINGS} if read else {}, ""
    if saved is not None:
        tone, title, told = "done", both("exactview:saved"), _rest(saved)
    elif refused:
        begins = {language: strings["exact_not_saved"].format(problems="") for language, strings in STRINGS.items()}
        whys = {language: [_capital(why.removeprefix(begins[language])) for why in whys[language]] for language in STRINGS}
        tone, title, told = "problem", both("exactview:not_saved"), ""
    elif read is None:
        some = any(whys.values())
        tone, title, told = "attention" if some else "info", both("exactview:untested"), "" if some else both("exactview:untested_text")
    elif any(read[language].problems for language in STRINGS):
        tone, title, told = "attention", both("exactview:not_right"), both("exactview:not_right_text")
        counted = f'<p class="ia-text exact-line">{spoken(line)}</p>' if any(line.values()) else ""
    elif any(whys.values()):
        tone, title, told = "attention", both("exactview:not_ready"), both("exactview:not_ready_text")
    else:
        tone, title, told = "done", spoken({language: text.partition(". ")[0].rstrip(".") for language, text in line.items()}), _rest(line)
    verdict = notice(tone, title, told if tone == "done" else f"{told}{_whys(whys)}", large=True)
    shown = f"{counted}{_remarks(read)}{_values(read)}{_table(read)}" if read else ""
    noted = saved is not None or refused or any(reasons.values())
    return f'<div class="ia-both"><div{_mark("role", "status", not noted)}>{verdict}</div>{shown}</div>'


def exact_answer_html(reasons: Mapping[str, Sequence[str]] | None = None, refused: Sequence[str] = ()) -> str:
    """Why "Testen" gave no reading, beside the button that asked for it, by each language; empty without a reason. `refused` names the
    fields at fault as data, by which the style rules give each its red edge. A screen reader hears the reasons from the note of the
    set-up (exact_reading_html)."""
    told = f'<p>{ICONS["problem"]}<span>{_whys(reasons)}</span></p>' if reasons and any(reasons.values()) else ""
    return f'<div class="ia-both exact-answer" data-refused="{html.escape(" ".join(refused))}">{told}</div>'


def _whys(reasons: Mapping[str, Sequence[str]]) -> str:
    """Reasons under each other, each in both languages."""
    return "".join(f'<span class="exact-why">{spoken(dict(zip(STRINGS, texts)))}</span>'
                   for texts in zip_longest(*(reasons[language] for language in STRINGS), fillvalue=""))


def _rest(texts: Mapping[str, str]) -> str:
    """A text without its first sentence, in both languages; "" for one sentence."""
    rest = {language: text.partition(". ")[2] for language, text in texts.items()}
    return spoken(rest) if any(rest.values()) else ""


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


_LONG_TEXT = 12      # characters: more than a unit in both its names, "pc (st)", and than most codes
_MANY_COLUMNS = 9    # as many leave no room for a number in both its forms on one line in a window of 1280 x 720


def _mark(name: str, value: str, found: bool) -> str:
    """An attribute that an element has only when it is the one that was found."""
    return f' {name}="{value}"' if found else ""


def _remarks(read: Mapping[str, Reading]) -> str:
    told = "".join(f"<li>{spoken(dict(zip(STRINGS, texts)))}</li>" for texts in zip_longest(*(read[language].remarks for language in STRINGS), fillvalue=""))
    return f'<div class="exact-remarks"><b>{both("exactview:remarks")}</b><ul>{told}</ul></div>' if told else ""


def _values(read: Mapping[str, Reading]) -> str:
    """The values above the table of a pdf: each value over its name."""
    pairs = zip(*(read[language].values for language in STRINGS))
    shown = "".join(f"<div><dt>{spoken({language: name for language, (name, _) in zip(STRINGS, named)})}</dt><dd>{html.escape(named[0][1])}</dd></div>"
                    for named in pairs)
    return f'<dl class="exact-values">{shown}</dl>' if shown else ""


def _table(read: Mapping[str, Reading]) -> str:
    """The table of what was read, its columns of numbers at the right; only a column in which a text is long breaks its lines, one of
    numbers only in a table of many columns, and never at a hyphen."""
    first = read[next(iter(STRINGS))]
    if not first.rows:
        return ""
    whole_numbers = first.numbers if len(first.columns) < _MANY_COLUMNS else ()
    long = {n for row in first.rows for n, cell in enumerate(row) if len(cell) > _LONG_TEXT and n not in whole_numbers}

    def cell_of(n: int, text: str) -> str:
        kind = " ".join(name for name, found in (("ia-end-num", n in first.numbers), ("exact-long", n in long)) if found)
        whole = re.sub(r"\S*-\S*", r"<span>\g<0></span>", html.escape(text))
        return f"<td{_mark('class', kind, bool(kind))}>{whole}</td>"

    names = "".join(f'<th{_mark("class", "ia-end-num", n in first.numbers)}>{spoken(dict(zip(STRINGS, texts)))}</th>'
                    for n, texts in enumerate(zip(*(read[language].columns for language in STRINGS))))
    rows = "".join("<tr>" + "".join(cell_of(n, cell) for n, cell in enumerate(row)) + "</tr>" for row in first.rows)
    return f'<div class="exact-wide"><table class="ia-table"><thead><tr>{names}</tr></thead><tbody>{rows}</tbody></table></div>'


# --- Stand van de assistent ---

def assistant_head_html() -> str:
    """The head of "Stand van de assistent": its name, what it is for, and "Vernieuwen"."""
    return head(both("settings_section:assistant"), lead(both("assistant_lead")),
                button(ICONS["refresh"] + both("assistant_refresh"), act="assistant-refresh"))


def log_fold_html() -> str:
    """The line that opens and closes the log, which stands right after it in the page and is hidden while the line is closed."""
    return f'<details class="ia-both exact-fold"><summary>{ICONS["chevron"]}{both("assistant_log_fold")}</summary></details>'


def assistant_html(state: aid_status.Assistant, lines: Sequence[aid_status.CaseLine], *, now: datetime, marks: Mapping[str, RailMark],
                   reads: Mapping[str, str], cause: Mapping[str, str], unable: bool = False, settings: Settings | None = None,
                   restorable: bool = False) -> str:
    """The section "Stand van de assistent": its head, one verdict, and a row for each fact of the assistant itself with how it stands.

    `state` and `lines` are what aid/review/status.py read at `now`. The verdict tells the first of status.problems, the most urgent, with
    a link to the place that helps; each further one is a row right under it, in the order of status.PROBLEMS, so that no problem is told
    twice and none is left out. "Postvak", "Documenten lezen" and "Koppeling met Exact" have no row here while they work: the list at the
    left says beside this section how each of them stands. `marks` are the signs of that list (rail_marks of aid/review/rail.py), and
    `unable` says that the service that reads the documents cannot (nobody signed in, no key), which the assistant itself notes only once
    it tried a document: the verdict says that the buyer has nothing to do only while none of the signs asks for him. `reads` is the
    sentence of what reads the documents and `cause` why Copilot fails, each by its language. The rows of the last pass and the launcher
    are always there, after the problems, and that of the orders that wait stands after them. A daily digest that does not come means that
    the assistant stands still: with the `settings` the last pass says from what time. `restorable` says that a working copy of the
    settings file is kept, which the notice above the settings puts back."""
    problems = aid_status.problems(state, lines)
    waiting = list(dict.fromkeys(line.po_number for line in sorted((line for line in lines if line.state == "copilot_wait"),
                                                                   key=lambda line: (line.opened_at, line.case_id))))
    rows = [_problem_row(problem, state, reads, cause, now) for problem in problems[1:] if problem.kind in _PROBLEM_ROWS]
    passed = both("assistant_word:no_pass") if state.last_pass is None else time_of(state.last_pass, now, day=True)
    about = both("assistant_about:pass")
    if settings is not None and settings.digest == "daily":
        about += " " + both("assistant_digest_note", time=settings.digest_time)
    rows += [fact("problem" if state.late else "done", both("assistant_row:pass"), about, passed), _launcher_row(state.launcher, now)]
    if waiting:
        named = {language: ", ".join(number or strings["unknown_po"] for number in waiting) for language, strings in STRINGS.items()}
        count = both("assistant_word:orders_one") if len(waiting) == 1 else both("assistant_word:orders_many", n=len(waiting))
        rows.append(fact("waiting", both("assistant_row:waiting", service=SERVICE_NAMES.get(state.reader, "Copilot")),
                         both("assistant_detail:orders", orders=named), count))

    if problems:
        verdict = _problem_verdict(problems[0], state, reads, cause, now, restorable)
    else:
        # the row "Klaar voor gebruik" stands in a part of its own: while it asks for something, the style rules hide this sentence
        nothing = ("" if unable or any(mark.tone in LOUD for mark in marks.values())
                   else f' <span class="ia-nothing">{both("assistant_verdict:nothing")}</span>')
        verdict = notice("done", both("assistant_verdict:running"),
                         both("assistant_verdict:running_text", time=state.last_pass.strftime("%H:%M")) + nothing, large=True)
    return f'<div class="ia-both">{assistant_head_html()}{verdict}{facts(rows)}</div>'


# The row of a problem that is not the verdict: its name and its word. The kinds that make the assistant itself stand still are always
# the most urgent one, and so the verdict (status.problems).
_PROBLEM_ROWS = {"disk_low": ("assistant_row:disk", "assistant_word:disk_low"), "store": ("assistant_row:store", "assistant_word:store"),
                 "lapsed": ("mailbox_row:mailbox", "rail_state:lapsed"), "mailbox_error": ("mailbox_row:mailbox", "assistant_word:mailbox_error"),
                 "orders_error": ("mailbox_row:orders", "assistant_word:mailbox_error"),
                 "settings_unreadable": ("assistant_row:settings_file", "assistant_word:slip"),
                 "copilot_down": ("mailbox_row:read", "rail_state:reading_down"), "copilot_refused": ("mailbox_row:read", "bar_state:refused"),
                 "service_wait": ("mailbox_row:read", "rail_state:reading_down"), "damaged": ("assistant_row:damaged", "assistant_word:damaged")}


def _free(megabytes: int) -> dict[str, str]:
    """The free space of the disk in gigabytes, in the form of each language."""
    return {language: attention.gigabytes(megabytes, language) for language in STRINGS}


def _damaged_ids(problem: aid_status.Problem) -> str:
    """The cases that cannot be read by their names, at most five."""
    return ", ".join(problem.ids[:5]) + (" ..." if len(problem.ids) > 5 else "")


def _slip_place(state: aid_status.Assistant) -> str:
    """Where the wrong character of the settings file stands, when it is no JSON; "" for any other fault."""
    found = state.slip
    return both("assistant_detail:slip", line=found.line, char=found.char) + " " if found is not None and found.kind == "json" and found.line else ""


def _opens(place: str) -> str:
    """The link to a place of the settings, with the name of the place behind its words for a screen reader."""
    return link(f'{both("assistant_open")}<span class="ia-sr"> ({both(PLACES[place])})</span>', go=place)


def _why(kind: str, state: aid_status.Assistant) -> str:
    """The cause of a mailbox, or of a folder of orders, that cannot be read, one of CAUSES of aid/review/attention.py."""
    return (state.mailbox.error if kind == "mailbox_error" else state.mailbox.orders).cause


def _problem_link(kind: str) -> str:
    return _opens(HELPED_AT[kind]) if kind in HELPED_AT else ""


def _launcher_row(launcher: aid_status.Launcher, now: datetime) -> str:
    """The launcher: since when it runs and how often it started the assistant. That it does not run is a fact and no problem, as the
    assistant may have been started by hand; that it gave up starting the assistant is one, of which the verdict says what to do."""
    name = both("assistant_row:launcher")
    if not launcher.running:
        return fact("info", name, both("assistant_detail:launcher_off"), both("assistant_word:launcher_off"))
    detail = both("assistant_detail:launcher_one" if launcher.starts == 1 else "assistant_detail:launcher_many",
                  since=time_of(launcher.since, now), n=launcher.starts)
    return fact("problem" if launcher.given_up else "done", name, detail,
                both("assistant_word:given_up" if launcher.given_up else "assistant_word:launcher_on"))


def _problem_row(problem: aid_status.Problem, state: aid_status.Assistant, reads: Mapping[str, str], cause: Mapping[str, str],
                 now: datetime) -> str:
    """The row of a problem that is not the most urgent one: what it is, since when and why, its word, and the link of its verdict."""
    kind, since = problem.kind, time_of(problem.since, now)
    if kind == "disk_low":
        detail = both("assistant_detail:disk_low", gb=_free(problem.n))
    elif kind == "store":
        detail = both("assistant_verdict:store_text")
    elif kind == "lapsed":
        detail = both("assistant_verdict:lapsed_text", since=since)
    elif kind in ("mailbox_error", "orders_error"):
        detail = trouble(kind, since, _why(kind, state), state.mailbox.folder)
    elif kind == "settings_unreadable":
        detail = _slip_place(state) + both("assistant_verdict:settings_unreadable_text")
    elif kind == "copilot_down":
        detail = both("assistant_detail:copilot_down", since=since, cause=dict(cause))
    elif kind == "copilot_refused":
        detail = spoken(reads)
    elif kind == "damaged":
        detail = both(f'assistant_detail:damaged_{"one" if problem.n == 1 else "many"}', ids=_damaged_ids(problem))
    else:
        detail = both(f"assistant_detail:{kind}")
    name, how = _PROBLEM_ROWS[kind]
    return fact(problem_tone(kind), both(name), detail, both(how, n=problem.n, service=SERVICE_NAMES.get(state.reader, "Copilot")),
                _problem_link(kind))


def _problem_verdict(problem: aid_status.Problem, state: aid_status.Assistant, reads: Mapping[str, str], cause: Mapping[str, str],
                     now: datetime, restorable: bool = False) -> str:
    """The verdict that tells a problem of the assistant and what to do about it, in its tone of every other place (problem_tone), with a
    link to the place that helps, if the page has one. The cases that wait for Copilot are counted only while there are any."""
    kind, since = problem.kind, time_of(problem.since, now)
    title = both(f"assistant_verdict:{kind}", since=since, service=SERVICE_NAMES.get(state.reader, "Copilot")) if kind != "damaged" else ""
    if kind == "copilot_down":
        many = "none" if not problem.n else "one" if problem.n == 1 else "many"
        text = both(f"assistant_verdict:copilot_down_{many}", n=problem.n, cause=dict(cause))
    elif kind in ("copilot_refused", "service_wait"):
        text = spoken(reads)
    elif kind == "disk_low":
        text = both("assistant_verdict:disk_low_text", gb=_free(problem.n))
    elif kind in ("mailbox_error", "orders_error"):
        text = trouble(kind, since, _why(kind, state), state.mailbox.folder, whole=True)
    elif kind == "settings_unreadable":          # a file that is missing or held by another program has no fault in it
        if state.slip is not None and state.slip.kind in ("json", "fields"):
            title = both("assistant_verdict:settings_slip")
        text = (_slip_place(state) + both("assistant_verdict:settings_unreadable_text") + " "
                + both("assistant_verdict:settings_restore" if restorable else "assistant_verdict:settings_ask"))
    elif kind == "damaged":                      # which cases, and what to do with their documents
        many = "one" if problem.n == 1 else "many"
        title = both(f"assistant_verdict:damaged_{many}", n=problem.n)
        text = both(f"assistant_detail:damaged_{many}", ids=_damaged_ids(problem)) + " " + both(f"assistant_verdict:damaged_{many}_text")
    else:
        text = both(f"assistant_verdict:{kind}_text", since=since)
    return notice(problem_tone(kind), title, text, _problem_link(kind), large=True)
