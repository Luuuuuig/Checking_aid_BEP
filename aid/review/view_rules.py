"""The layout of "Uw regels" and "Leveranciers" (round 3 of the redesign, design of 22 December
2026, sections 6.3 and 6.4), on the parts of aid/review/layout.py. CSS holds its style rules, on the style variables --ia-* only,
and JS its script, which runs inside the one function of PAGE_JS; aid/review/look.py joins both into the page.

The HTML that they lay out is that of aid/review/rules_view.py and the fields that aid/review/page.py puts between it. Some words
are drawn by the style rules, in the language of the page's root, since they belong to a component of the page library, which holds
one language, or come and go with a class that a handler gives: the words beside the two ticks among the rules, whose own labels are
longer and stay for a screen reader; the mark of a changed rule; and why a value was refused, under the sentence of its rule or
under its field in the supplier form."""
from aid.review.buyer_settings import BUYER_SWITCHES
from aid.review.i18n import STRINGS
from aid.review.rail import css_string
from aid.review.rules_view import tick_class

# The kinds of a refused value (settings_problem:<kind> of aid/review/i18n.py), after which a refused field has its class.
PROBLEMS = tuple(key.split(":", 1)[1] for key in STRINGS["nl"] if key.startswith("settings_problem:"))

# The words of the buttons, fields, ticks and choices of the page library in both sections, by the place of each, and those of the empty
# field of the search. The script of aid/review/view_settings.py writes them at the press on NL or EN; the handler of the switch follows.
LABEL, TICK, CHOICE = ' [data-testid="block-info"]', " .label-text", ' label:has(input[value="{}"]) > span'
WORDS = {
    "#rules-undo": "rules_undo", "#rules-save": "settings_buyer_save", "#suppliers-add": "settings_supplier_new", "#supplier-form-close": "compact_close",
    ".ia-supplier-name" + LABEL: "settings_supplier_name", "#supplier-email" + LABEL: "settings_supplier_email",
    "#supplier-lead-time" + LABEL: "suppliers_column:lead_time", "#supplier-message-language" + LABEL: "settings_supplier_language",
    "#supplier-review" + TICK: "settings_supplier_review", "#supplier-messages-off" + TICK: "settings_supplier_messages_off",
    "#supplier-incoterm" + TICK: "settings_supplier_incoterm", "#supplier-price" + TICK: "settings_supplier_price",
    "#supplier-save": "settings_supplier_save", "#supplier-remove-ask": "settings_supplier_remove", "#supplier-remove": "suppliers_remove_yes",
    "#supplier-keep": "suppliers_keep"}
WORDS |= {"#settings-digest" + CHOICE.format(value): f"settings_digest:{value}" for value in ("daily", "per_case")}
WORDS |= {"#look-choice" + CHOICE.format(look): f"look:{look}" for look in ("standaard", "grootboek", "glas", "glas-donker")}      # LOOKS of looks.py
WORDS |= {"#look-choice" + LABEL: "look_choice", "#look-choice .info-text": "look_choice_help"}
EMPTY = {"#suppliers-search :is(input, textarea)": "suppliers_search_placeholder"}
CHOSEN = {"#supplier-message-language input": [f"language_choice:{code}" for code in ("", "nl", "en", "de")]}      # the choice as its field shows it


def _words(language: str) -> str:
    """The words that the style rules draw in "Uw regels", as strings of the root in one language."""
    words = STRINGS[language]
    refused = words["rules_refused"]
    drawn = {name: words[f"rules_{name}"] for name in ("changed", "refused", "busy", "failed")}
    drawn |= {f"problem-{kind}": f"{refused}: {words[f'settings_problem:{kind}']}" for kind in PROBLEMS}
    drawn |= {tick_class(field).removeprefix("ia-"): words[f"rule_tick:{field}"] for field in BUYER_SWITCHES}
    drawn |= {f"{tick_class(field).removeprefix('ia-')}-on": words[f"rule_ticked:{field}"] for field in BUYER_SWITCHES if f"rule_ticked:{field}" in words}
    return " ".join(f"--ia-rule-{name}: {css_string(text)};" for name, text in drawn.items())


# One line for each refused kind of a rule: its row takes the words of the kinds that its fields carry, each with a line break, and
# the line under the sentence says them one after the other (var with an empty string for the kinds that are not there).
_REASONS = "\n".join(
    [f'.ia-rule:has(.ia-problem-{kind}) {{ --ia-wrong-{kind}: var(--ia-rule-problem-{kind}) "\\A"; }}' for kind in PROBLEMS]
    + ['.ia-rule:has(.ia-refused:not([class*="ia-problem-"])) { --ia-wrong-other: var(--ia-rule-refused) "\\A"; }'])
_REASON = " ".join(f'var(--ia-wrong-{kind}, "")' for kind in (*PROBLEMS, "other"))
_TICKS = "\n".join(f'#rules-compact .{tick_class(field)} .label-text::after {{ content: var(--ia-rule-{tick_class(field).removeprefix("ia-")}) / ""; }}'
                   for field in BUYER_SWITCHES)

# A handler that fills a form anew from the settings file (a save, a removal, the tab opened again, the language switch) would throw away
# a letter typed before its answer. Meanwhile no press lands in a field; after a moment the fields stand faint, and one line says that the
# assistant is at work: in the save bar over the count of the changes, and in the form where the answer comes. One that gave no answer
# says so in the same place. The page library marks what a handler at work writes. All of these write the line of a settings file that
# cannot be read, and no other handler does; at the fields the quiet handler of a letter typed just before the press would take the
# mark away. Another supplier reads no line, so its mark is that of the ticks. The library's own signs over the fields are left out.
# The line of an answer is a live region: it stays in the page, also while it is empty, so that a screen reader reads what comes in it.
_WORKS = "#settings-file-line:has(.progress-text) ~ #settings-sections"
_FORM_WORKS = f":is({_WORKS} #supplier-form, #supplier-form:has(.ia-tick .progress-text))"
_SAVE_FAILED = '#settings-buyer-note:has(> [data-testid="status-tracker"] > .error)'
_FORM_FAILED = "#supplier-form:has(.ia-tick .error) > #settings-supplier-note"
_WORK = f"""
#rules-compact [data-testid="status-tracker"], #rules-savebar [data-testid="status-tracker"], #supplier-form [data-testid="status-tracker"] {{ display: none; }}
{_WORKS} #rules-compact, {_FORM_WORKS} {{ cursor: progress; }}
{_WORKS} .ia-rule-say, {_FORM_WORKS} > :is(.form, #supplier-lead) {{ pointer-events: none; opacity: 0.55; transition: opacity 0.1s 0.4s; }}
{_WORKS} #rules-savebar > .column > *, {_FORM_WORKS} > #settings-supplier-note > [data-testid="markdown-wrapper"] {{ opacity: 0; transition: opacity 0s 0.4s; }}
{_FORM_WORKS} > #settings-supplier-note {{ height: auto; min-height: 20px; margin-top: 12px; }}
{_WORKS} #rules-savebar > .column::before, {_FORM_WORKS} > #settings-supplier-note::before {{ content: var(--ia-rule-busy); position: absolute; top: 0; left: 0; font-size: 14px; line-height: 20px; color: var(--ia-ink); animation: ia-late 0s 0.4s backwards; }}
@keyframes ia-late {{ from {{ visibility: hidden; }} }}
{_SAVE_FAILED} {{ height: auto; margin-top: 0; }}
{_FORM_FAILED} {{ height: auto; margin-top: 12px; }}
{_SAVE_FAILED} > [data-testid="markdown-wrapper"], {_FORM_FAILED} > [data-testid="markdown-wrapper"] {{ display: none; }}
{_SAVE_FAILED}::before, {_FORM_FAILED}::before {{ content: var(--ia-rule-failed); display: block; font-size: 14px; line-height: 20px; color: var(--ia-problem); }}
"""

CSS = f"""
:root {{ {_words("nl")} }}
:root[lang="en"] {{ {_words("en")} }}
{_REASONS}
{_TICKS}
""" + """
/* the help that the "?" beside a name opens over the page */
#settings-sections .ia-question > summary:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: -2px; }
#settings-sections .ia-question > summary::-webkit-details-marker { display: none; }
#settings-sections .ia-question[open] > summary { color: var(--ia-ink); background: var(--ia-surface-2); }
.ia-question-text { position: absolute; top: calc(100% + 4px); left: 0; z-index: var(--layer-5); box-sizing: border-box; width: 440px; max-width: calc(100vw - 180px); padding: 12px 16px; background: var(--ia-surface); border: 1px solid var(--ia-line-strong); border-radius: var(--ia-radius-m); box-shadow: var(--ia-shadow); }
.ia-question.is-up > .ia-question-text { top: auto; bottom: calc(100% + 4px); }
.ia-question-text p { max-width: none; margin: 0; font-size: 14px; line-height: 20px; font-weight: 400; letter-spacing: 0; color: var(--ia-ink); }
.ia-question-text p + p { margin-top: 10px; }
.ia-question-text b { display: block; font-weight: 600; }

/* "Uw regels": the title, the rules, and the save bar under them. A rule is a line of 40 px; the lines move up to 4 px closer together
   when the window is too low for that, and only then do the rules scroll, inside themselves */
#settings-sections > .tabitem:has(#rules-compact) { padding-bottom: 0; }
#settings-sections > .tabitem:has(#rules-compact) > .column { flex-wrap: nowrap; gap: 0; height: 100%; min-height: 0; max-width: 960px; }
#settings-sections > .tabitem:has(#rules-compact) .ia-head { margin-bottom: 14px; }
#rules-compact { display: grid; grid-template: max-content / minmax(0, 1fr); grid-auto-rows: minmax(min-content, 40px); align-content: start; flex: 0 1 auto; gap: 0; box-sizing: border-box; width: auto; min-width: 0; min-height: 0; margin: 0 -40px; padding: 11px 40px 26px; overflow: auto; scroll-padding: 36px 0 12px; scrollbar-width: thin; }
#rules-compact:has(~ #rules-savebar) { padding-bottom: 14px; }
#rules-compact .form { display: contents; }
.ia-rule-group { padding: 18px 0 6px; }
#rules-compact > :first-child .ia-rule-group { padding-top: 0; }
.ia-rule-group h3 { margin: 0; font-size: 15px; line-height: 20px; font-weight: 600; color: var(--ia-ink); }
#settings-own-addresses, #look-part { gap: 0; width: auto; }
#settings-own-addresses > .ia-rule, #look-part > .ia-rule { flex: 1 0 auto; }
#rules-compact .ia-rule { display: grid; grid-template-columns: 190px minmax(0, 1fr); align-items: center; gap: 0 12px; box-sizing: border-box; min-height: 36px; padding: 2px 0; }
#rules-compact .ia-rule > * { width: auto; min-width: 0; overflow: visible; }
.ia-rule-name { display: flex; flex-wrap: wrap; align-items: center; gap: 0 4px; font-size: 14px; line-height: 20px; color: var(--ia-ink); }
.ia-rule:has(.ia-changed):not(:has(.ia-refused)) .ia-rule-name::after { content: var(--ia-rule-changed); flex: 1 0 100%; box-sizing: border-box; margin: -4px 0 -2px; padding-left: 12px; font-size: 12px; line-height: 16px; white-space: nowrap; color: var(--ia-attention); background: radial-gradient(circle at 4px 50%, currentColor 0 3.5px, transparent 4px); }
#rules-compact .ia-rule-say { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; }
#rules-compact .ia-rule-words { flex: 0 1 auto; width: auto; min-width: 0; font-size: 14px; line-height: 20px; color: var(--ia-ink); }
.ia-rule-words .is-quiet { color: var(--ia-muted); }
/* the approver's rule ends with what the hidden sentence of its row says: there is a limit above which he is asked, or none yet */
.ia-rule:has(.ia-limit-unset) .ia-limit-is-set, .ia-rule:not(:has(.ia-limit-unset)) .ia-limit-is-not { display: none; }
.ia-rule:has(.ia-limit-unset) .ia-rule-words .ia-limit-is-not { display: inline-flex; align-items: center; gap: 6px; color: var(--ia-attention); }
.ia-limit-is-not > .ia-icon { flex: none; }
#rules-compact .ia-seg, #rules-compact .ia-tick { position: relative; flex: 0 1 auto; width: auto; }
#rules-compact .ia-seg > .info-text, #rules-compact .ia-tick > .info-text { position: absolute; width: 1px; height: 1px; margin: 0; font-size: 0; line-height: 0; color: transparent; pointer-events: none; }
#rules-compact .ia-tick .label-text { font-size: 0; line-height: 0; }
#rules-compact .ia-tick .label-text::after { font-size: 14px; line-height: 20px; }
#rules-compact .ia-tick-always-take-delivery-date { margin-left: 6px; }
/* a part of a sentence that counts for nothing now: the days before "elke latere datum overnemen" stand faint in their place, locked by
   their handler, and the time of the digest is out of sight while there is one after every case; what was refused stays as it is */
#rules-compact .ia-tick-always-take-delivery-date:has(input:checked) .label-text::after { content: var(--ia-rule-tick-always-take-delivery-date-on) / ""; }
#rules-compact .ia-rule:has(.ia-tick-always-take-delivery-date input:checked):not(:has(.ia-refused)) :is(.ia-rule-words, .is-number textarea) { color: var(--ia-muted); }
#rules-compact .ia-rule:has(.ia-tick-always-take-delivery-date input:checked):not(:has(.ia-refused)) .is-number textarea { background: var(--ia-surface-2); border-color: var(--ia-rule); }
#rules-compact .ia-rule:has(input[value="per_case"]:checked):not(:has(.ia-refused)) .ia-rule-say > :not(.ia-seg):not(:has(.ia-seg)) { display: none; }
#rules-compact .is-number textarea, #rules-compact .is-amount textarea { padding-left: 8px; padding-right: 8px; white-space: pre; scrollbar-width: none; }
#rules-compact .is-middle textarea { white-space: pre; scrollbar-width: none; }
#rules-compact .ia-inline.is-long { max-width: calc(100% - 216px); }
#rules-compact .ia-inline.is-long textarea { max-height: 52px; padding-top: 8px; padding-bottom: 2px; overflow-y: auto; scrollbar-width: thin; }
#rules-compact .ia-changed textarea:not(:focus) { border-color: var(--ia-attention); box-shadow: 0 0 0 1px var(--ia-attention); }
#rules-compact .ia-refused textarea:not(:focus), #supplier-form .ia-refused textarea:not(:focus) { border-color: var(--ia-problem); box-shadow: 0 0 0 1px var(--ia-problem); }
#rules-compact .ia-refused textarea:focus, #supplier-form .ia-refused textarea:focus { border-color: var(--ia-problem); }
#rules-compact .ia-seg.ia-refused > .wrap { box-shadow: 0 0 0 1px var(--ia-problem); }
.ia-rule:has(.ia-refused) .ia-rule-say::after { content: """ + _REASON + """; flex: 1 0 100%; font-size: 13px; line-height: 18px; white-space: pre-line; color: var(--ia-problem); }
#rules-compact .ia-rule:has(.ia-refused) { align-items: start; }
.ia-rule:has(.ia-refused) .ia-rule-name { padding-top: 4px; }
#rules-savebar { flex: none; position: static; margin: 0; }
#rules-savebar > .column { position: relative; flex: 1 1 0; width: auto; min-width: 0; gap: 2px; }
#rules-savebar .html-container { padding: 0; }
#rules-savebar:not(:has(#rules-undo)) > button.primary { color: var(--ia-muted); background: var(--ia-surface-2); border-color: var(--ia-rule); box-shadow: none; cursor: default; }
.ia-changes { display: flex; flex-wrap: wrap; align-items: baseline; gap: 0 10px; font-size: 14px; line-height: 20px; }
.ia-changes-count { font-weight: 600; color: var(--ia-ink); }
.ia-changes-detail { min-width: 0; overflow-wrap: break-word; color: var(--ia-muted); }
#settings-buyer-note:not(:has(p)) { height: 0; min-height: 0; margin-top: -2px; }
#settings-buyer-note .prose p { font-size: 14px; line-height: 20px; }

/* "Leveranciers": the title with the search at its right, and under it the table and the form beside it, each with a scroll of its own */
#settings-sections > .tabitem:has(#suppliers-body) > .column { flex-wrap: nowrap; gap: 0; height: 100%; min-height: 0; max-width: var(--ia-day-w); }
#suppliers-head { flex: none; }
#suppliers-head > .ia-head-text { flex: 1 1 0; width: auto; min-width: 0; gap: 0; }
#suppliers-head .html-container, #supplier-form .html-container { padding: 0; }
.ia-suppliers-title { display: flex; align-items: center; gap: 4px; }
#suppliers-line { flex-wrap: wrap; gap: 0 4px; margin: 4px 0 0; font-size: 14px; line-height: 20px; color: var(--ia-muted); }
#suppliers-line > .block { flex: 0 0 auto; width: auto; min-width: 0; max-width: 100%; }
#suppliers-line:not(:has(#suppliers-count span)):not(:has(#suppliers-removed span)) { display: none; }
#suppliers-removed:not(:has(span)) { width: 0; margin-right: -4px; }
#suppliers-line:has(#suppliers-removed span) > .block:not(#suppliers-removed, #suppliers-count) { display: none; }
#suppliers-removed { color: var(--ia-ink); }
#suppliers-tools { flex: none; width: 220px; }
#suppliers-search { width: 100%; min-width: 0; padding: 0; background: none; border: 0; box-shadow: none; }
#suppliers-search textarea, #suppliers-search input { box-sizing: border-box; height: 36px; padding: 7px 11px 7px 33px; font-size: 14px; line-height: 20px; }
#suppliers-search::before { content: ""; position: absolute; z-index: 2; top: 10px; left: 10px; width: 16px; height: 16px; background: var(--ia-muted); mask: var(--ia-sign-search) 50% 50% / contain no-repeat; pointer-events: none; }
#suppliers-add::before { content: ""; flex: none; width: 16px; height: 16px; margin-right: 6px; background: linear-gradient(currentColor, currentColor) 50% / 12px 1.6px no-repeat, linear-gradient(currentColor, currentColor) 50% / 1.6px 12px no-repeat; }
#suppliers-body { flex: 1 1 0; flex-wrap: nowrap; align-items: stretch; gap: 18px; width: auto; min-height: 0; margin: 0 -10px; }
#suppliers-list { flex: 1 1 0; flex-wrap: nowrap; gap: 0; min-width: 0; min-height: 0; }
#suppliers-table { flex: 1 1 0; min-height: 0; }
#suppliers-table > .html-container, #suppliers-table > .html-container > div { height: 100%; padding: 0; }
.ia-suppliers-scroll { box-sizing: border-box; height: 100%; overflow: auto; scrollbar-width: thin; scroll-padding-top: 54px; }
/* a row is one line of 37 px in every window: a name or an address that is too long ends in three dots. Where the window has no room for
   every column, the language goes first, under 1200 px, with the marks beside an open form, which shows them; then the lead time, then
   the address: the name stays readable */
.ia-suppliers { table-layout: fixed; margin: 0; }
.ia-suppliers th { vertical-align: bottom; }
.ia-suppliers td { padding-top: 8px; padding-bottom: 8px; }
.ia-suppliers .ia-cut, .ia-suppliers .ia-supplier-none > span { display: block; white-space: nowrap; overflow: clip; text-overflow: ellipsis; }
.ia-suppliers th:nth-child(2) { width: 28%; }
.ia-suppliers th:nth-child(3) { width: 108px; }
.ia-suppliers th:nth-child(3), .ia-suppliers td:nth-child(3) { padding-left: 0; padding-right: 14px; }
.ia-suppliers .ia-mark { width: 88px; padding-left: 4px; padding-right: 4px; text-align: center; }
.ia-suppliers td.ia-mark { height: 36px; padding-top: 0; padding-bottom: 0; }
.ia-mark .ia-icon { display: inline-block; vertical-align: middle; }
#suppliers-body:has(#supplier-form) .ia-suppliers :is(th, td):is(:nth-child(2), :nth-child(3)) { display: none; }
.ia-suppliers td button { max-width: 100%; margin: 0; padding: 0; font: inherit; font-weight: 600; text-align: left; color: inherit; background: none; border: 0; border-radius: var(--ia-radius-s); cursor: pointer; }
.ia-suppliers td button:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 2px; }
.ia-suppliers tr[aria-current="true"]:hover td { background: var(--ia-accent-tint); }
.ia-supplier-none { display: inline-flex; align-items: center; gap: 6px; vertical-align: top; color: var(--ia-muted); }
.ia-supplier-none .ia-icon { flex: none; }
#suppliers-table .ia-text, #settings-suppliers-empty { margin: 0; padding: 8px 10px; }
#settings-suppliers-empty .prose p { font-size: 14px; line-height: 20px; }
#supplier-form { flex: 0 0 330px; flex-wrap: nowrap; gap: 0; box-sizing: border-box; width: 330px; min-width: 0; min-height: 0; padding: 0 10px 4px 28px; overflow: auto; scrollbar-width: thin; border-left-color: var(--ia-hair); }
#supplier-form > * { flex: none; }
#suppliers-body[data-ia-awaits] > #supplier-form > * { opacity: 0; }
#supplier-form .block:not(.ia-tick) { padding: 0; background: none; border: 0; box-shadow: none; }
#supplier-form-head { flex-wrap: nowrap; align-items: center; justify-content: space-between; gap: 8px; min-height: 32px; margin-bottom: 12px; }
#supplier-form-head > .block { flex: 1 1 0; min-width: 0; }
.ia-supplier-title { margin: 0; font-size: 18px; line-height: 24px; font-weight: 600; overflow-wrap: break-word; color: var(--ia-ink); }
#supplier-form #supplier-form-close { min-height: 28px; padding: 3px 0; align-self: center; }
#supplier-lead { flex-wrap: wrap; align-items: flex-end; gap: 5px 8px; margin: 14px 0 0; }
#supplier-lead > *, #supplier-lead .form > .block { flex: none; width: auto; min-width: 0; }
#supplier-lead .ia-both { font-size: 14px; line-height: 32px; color: var(--ia-ink); }
#supplier-lead > .form:has(#supplier-message-language) { margin-left: auto; }
#supplier-lead #supplier-message-language { width: 141px; }
#supplier-message-language .wrap-inner { min-height: 30px; }
#supplier-message-language .wrap-inner input:not([type="checkbox"]):not([type="radio"]) { min-height: 30px; padding: 4px 9px; }
#supplier-message-language .info-text { position: absolute; width: 1px; height: 1px; margin: 0; font-size: 0; line-height: 0; color: transparent; pointer-events: none; }
#supplier-lead textarea { flex: none; box-sizing: border-box; width: 58px; min-height: 32px; padding: 5px 9px; text-align: right; font-variant-numeric: tabular-nums; }
/* a refused value says why under its own field, in the words that its kind has in "Uw regels"; that of the lead time under its row */
#supplier-form .ia-problem-supplier_name::after { content: var(--ia-rule-problem-supplier_name); }
#supplier-form .ia-problem-address::after { content: var(--ia-rule-problem-address); }
#supplier-lead:has(.ia-problem-days)::after { content: var(--ia-rule-problem-days); flex: 1 0 100%; }
#supplier-form .ia-problem-supplier_name::after, #supplier-form .ia-problem-address::after { display: block; margin-top: 5px; }
#supplier-form .ia-problem-supplier_name::after, #supplier-form .ia-problem-address::after, #supplier-lead:has(.ia-problem-days)::after { font-size: 13px; line-height: 18px; color: var(--ia-problem); }
/* the help of the four ticks stands in the form between its heading and the ticks, which move down, and lies over nothing */
.ia-supplier-exceptions { margin: 16px 0 6px; }
#supplier-form .ia-supplier-exceptions h4 { float: left; margin: 0 4px 0 0; line-height: 24px; }
#settings-sections .ia-supplier-exceptions .ia-question { position: static; display: block; }
.ia-supplier-exceptions .ia-question-text { position: static; clear: both; width: auto; max-width: none; margin: 4px 0 10px; padding: 10px 12px; box-shadow: none; }
.ia-supplier-exceptions .ia-question-text p { font-size: 13px; line-height: 18px; }
.ia-supplier-exceptions .ia-question-text p + p { margin-top: 6px; }
#supplier-form .form:has(> .ia-tick) { gap: 10px; }
#supplier-form-end { margin-top: 20px; }
#supplier-form:has(#supplier-remove-confirm) #supplier-form-end { display: none; }
#supplier-remove-confirm { flex-wrap: wrap; align-items: center; gap: 10px; margin-top: 20px; padding: 12px; background: var(--ia-problem-tint); border: 1px solid var(--ia-problem); border-radius: var(--ia-radius-m); }
#supplier-remove-question { flex: 1 1 100%; font-size: 14px; line-height: 20px; color: var(--ia-ink); }
#supplier-remove-question p { margin: 0; overflow-wrap: break-word; }
#settings-supplier-note { max-height: none; margin-top: 12px; }
#settings-supplier-note:not(:has(p)) { height: 0; min-height: 0; margin-top: 0; }
#settings-supplier-note[data-ia-old] { display: none; }
#settings-supplier-note .prose p { margin: 0; font-size: 14px; line-height: 20px; scroll-margin: 14px 0; }
""" + _WORK + """
@media (min-width: 1100px) {
  #supplier-form { border-left-width: 1px; }
}
@media (max-height: 740px) {
  #rules-compact { grid-auto-rows: minmax(min-content, 38px); }
  #rules-compact:has(~ #rules-savebar) { padding-bottom: 8px; }
  .ia-rule-group { padding-top: 14px; }
  #settings-sections > .tabitem:has(#rules-compact) .ia-head { margin-bottom: 8px; }
}
@media (max-width: 1319.98px) {
  #rules-compact { margin: 0 -32px; padding-left: 32px; padding-right: 32px; }
}
@media (max-width: 1099.98px) {
  #settings-sections > .tabitem:has(#rules-compact) > .column { height: auto; }
  #settings-sections > .tabitem:has(#suppliers-body) > .column { height: auto; }
  #rules-compact { grid-auto-rows: minmax(min-content, 38px); margin: 0; padding-left: 0; padding-right: 0; overflow: visible; }
  #rules-savebar { position: sticky; bottom: 0; flex-wrap: wrap; }
  .page-tabs > .tabitem:has(#rules-savebar) { scroll-padding: 36px 0 128px; }
  #suppliers-body { flex: none; margin: 0; }
  #suppliers-body:has(#supplier-form) > #suppliers-list { display: none; }
  #suppliers-table { flex: none; }
  .ia-suppliers-scroll { height: auto; overflow: visible; }
  #supplier-form { flex: 0 1 480px; width: auto; padding: 0; overflow: visible; }
  #suppliers-head:has(~ #suppliers-body > #supplier-form) #suppliers-tools, #suppliers-head:has(~ #suppliers-body > #supplier-form) #suppliers-line > .block:not(#suppliers-count) { display: none; }
}
@media (min-width: 1280px) {
  .ia-suppliers:has(.ia-mark-word) .ia-mark { width: 80px; padding-left: 2px; padding-right: 2px; }
}
@media (max-width: 1279.98px) {
  .ia-suppliers th { font-size: 12px; }
  .ia-suppliers th:nth-child(3) { width: 104px; }
  .ia-suppliers th:nth-child(3), .ia-suppliers td:nth-child(3) { padding-right: 10px; }
  .ia-suppliers .ia-mark { width: 74px; padding-left: 2px; padding-right: 2px; }
  #suppliers-body:has(#supplier-form) .ia-suppliers .ia-mark-word { display: none; }
}
@media (max-width: 1199.98px) {
  #suppliers-body:has(#supplier-form) .ia-suppliers .ia-mark, .ia-suppliers .ia-mark-word { display: none; }
}
@media (max-width: 899.98px) {
  .ia-suppliers th:nth-child(3), .ia-suppliers td:nth-child(3) { display: none; }
}
@media (max-width: 760px) {
  #rules-compact .ia-rule { grid-template-columns: minmax(0, 1fr); padding: 6px 0; }
  #rules-compact .ia-tick-always-take-delivery-date { margin-left: -4px; }
  .ia-rule:has(.ia-changed):not(:has(.ia-refused)) .ia-rule-name::after { flex: none; margin: 0 0 0 8px; }
  #rules-savebar { justify-content: flex-end; }
  #rules-savebar > .column { flex-basis: 100%; }
  .page-tabs > .tabitem:has(#rules-savebar) { scroll-padding: 36px 0 176px; }
  #suppliers-head > .ia-head-text { flex-basis: 100%; }
  .ia-suppliers th:nth-child(2), .ia-suppliers td:nth-child(2) { display: none; }
}
@media (forced-colors: active) {
  #supplier-form #supplier-form-close { padding: 3px 8px; }
  #suppliers-add::before { content: "+" / ""; font-size: 20px; line-height: 16px; text-align: center; }
  .ia-rule:has(.ia-changed):not(:has(.ia-refused)) .ia-rule-name::after { padding-left: 0; }
}
"""
JS = """
  // "Uw regels": the sentence around a field says for the eye what the field is. For a screen reader the field is named by its label
  // alone and described by its short help line, which both stand in the page and take no room; and the first field of a rule shows,
  // while it is empty, the words of the page's language that the name of the rule carries (rule_name_html). Done again when the page
  // library draws a field anew and when the language of the page changes; it asks the server nothing.
  let rulesTied = 0;
  const rulesNamed = () => {
    const lang = document.documentElement.lang === 'en' ? 'en' : 'nl';
    document.querySelectorAll('#rules-compact .ia-rule').forEach((rule) => {
      const name = rule.querySelector('.ia-rule-name'), first = rule.querySelector('textarea');
      const empty = name && name.getAttribute('data-placeholder-' + lang);
      if (empty && first && first.placeholder !== empty) first.placeholder = empty;
      rule.querySelectorAll('.ia-inline, .ia-seg, .ia-tick').forEach((block) => {
        const field = block.matches('fieldset') ? block : block.querySelector('textarea, input');
        const tied = (attribute, text) => {
          if (!field || !text) return;
          if (!text.id) text.id = 'ia-rule-text-' + (rulesTied += 1);
          if (field.getAttribute(attribute) !== text.id) field.setAttribute(attribute, text.id);
        };
        if (!block.matches('.ia-tick')) tied('aria-labelledby', block.querySelector('[data-testid="block-info"]'));
        tied('aria-describedby', block.querySelector('.info-text'));
      });
    });
  };
  const rulesWatched = () => {
    const rules = document.getElementById('rules-compact');
    if (!rules) { setTimeout(rulesWatched, 100); return; }
    let waiting = false;
    const again = new MutationObserver(() => {
      if (waiting) return;
      waiting = true;
      requestAnimationFrame(() => { waiting = false; rulesNamed(); });
    });
    rulesNamed();
    again.observe(rules, { childList: true, subtree: true });
    again.observe(document.documentElement, { attributes: true, attributeFilter: ['lang'] });
  };
  rulesWatched();
  // The help behind a "?" comes into view as it opens, where the window is too low to show it under its sign.
  document.addEventListener('toggle', (event) => {
    const help = event.target instanceof Element && event.target.matches('#settings-sections .ia-question[open]') ? event.target.querySelector('.ia-question-text') : null;
    if (help) help.scrollIntoView({ block: 'nearest' });
  }, true);
  // A double click on a button of the two sections is one press: where the first click is answered before the second comes, the second
  // would save again and say that nothing was saved.
  document.addEventListener('click', (event) => {
    const press = event.detail > 1 && event.target instanceof Element && event.target.closest('#rules-savebar button, #supplier-form button, #suppliers-add');
    if (press) { event.preventDefault(); event.stopImmediatePropagation(); }
  }, true);
  // The answer under the supplier form is in the language that the page had at its press, and no handler writes it again: a switch of the
  // language takes it away until the next press. A field that was refused keeps its mark and its reason, which stand in both languages.
  document.addEventListener('change', (event) => {
    const note = event.target instanceof Element && event.target.closest('.language-switch') ? document.getElementById('settings-supplier-note') : null;
    if (note) note.dataset.iaOld = '1';
  }, true);
  document.addEventListener('click', (event) => {
    const note = event.target instanceof Element && event.target.closest('#supplier-form button, #suppliers-table tr, #suppliers-add') ? document.getElementById('settings-supplier-note') : null;
    if (note) delete note.dataset.iaOld;
  }, true);
  // "Leveranciers": the arrow keys go from one supplier to the next, beside the Tab key, which stops at each of them too.
  document.addEventListener('keydown', (event) => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    const press = event.target instanceof Element ? event.target.closest('#suppliers-table td button') : null;
    if (!step || !press || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    const presses = [...document.querySelectorAll('#suppliers-table td button')], next = presses[presses.indexOf(press) + step];
    event.preventDefault();
    if (next) next.focus();
  });
  // With the form open beside the table, the Tab key goes from the supplier chosen to the top of its form, past the suppliers after
  // it, and with Shift from there back to that supplier.
  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Tab' || event.altKey || event.ctrlKey || event.metaKey) return;
    const chosen = document.querySelector('#suppliers-table tr[aria-current="true"] button'), top = document.getElementById('supplier-form-close');
    const [from, to] = event.shiftKey ? [top, chosen] : [chosen, top];
    if (event.target !== from || !to || to.offsetParent === null) return;
    event.preventDefault();
    to.focus();
  });
  // A press on a supplier opens the form beside the table: the table gets narrower, its rows wrap anew and the supplier pressed
  // moves, so its row is brought back into view. A press elsewhere, as on "Leverancier toevoegen", leaves the table where it is.
  let rulesPressed = '', rulesWide = 0;
  const rulesSized = new ResizeObserver(([list]) => {
    const wide = list.contentRect.width, row = [...list.target.querySelectorAll('tr')].find((one) => one.dataset.supplier === rulesPressed);
    if (row && wide !== rulesWide) row.scrollIntoView({ block: 'nearest' });
    rulesWide = wide;
  });
  // "Sluiten" of the form: the name of its supplier, whose row gets the focus once the form is gone and no row is the chosen one.
  document.addEventListener('click', (event) => {
    const list = event.target instanceof Element && event.target.closest('#supplier-form-close') ? document.getElementById('suppliers-list') : null;
    const row = list && list.querySelector('tr[aria-current="true"]');
    if (list) list.dataset.iaLeft = row ? row.dataset.supplier : '';
  }, true);
  // The form opens before the values of its supplier have come from the server: until then it is not seen, or it would stand there as the
  // empty form of a new supplier, or with the values of the one before. After three seconds it is seen as it is.
  const rulesAwaited = (name) => {
    const body = document.getElementById('suppliers-body');
    let tries = 0;
    const go = () => {
      if (body.dataset.iaAwaits !== name) return;                                          // another supplier was pressed meanwhile
      const field = document.querySelector('#supplier-form .ia-supplier-name textarea'), title = document.querySelector('#supplier-form .ia-supplier-title');
      if (tries++ < 60 && !(field && title && field.value === name && title.textContent === name)) setTimeout(go, 50);
      else delete body.dataset.iaAwaits;
    };
    body.dataset.iaAwaits = name;
    go();
  };
  document.addEventListener('click', (event) => {
    const row = event.target instanceof Element ? event.target.closest('#suppliers-table tr[data-supplier]') : null;
    rulesPressed = row ? row.dataset.supplier : '';
    if (!row) return;
    rulesSized.observe(document.getElementById('suppliers-list'));
    rulesAwaited(rulesPressed);
  });
  // A search starts at the first supplier that it finds, also when the table was scrolled down before.
  document.addEventListener('input', (event) => {
    const list = event.target instanceof Element && event.target.closest('#suppliers-search') ? document.querySelector('.ia-suppliers-scroll') : null;
    if (list) list.scrollTop = 0;
  });
"""
