"""The layout of the list of the settings, "Documenten lezen" and "Postvak" (round 3 of the redesign, design of 22 December
2026, sections 6, 6.1 and 6.2), on the parts of aid/review/layout.py. CSS holds its style rules, on the style variables --ia-* only,
and JS its script, which runs inside the one function of PAGE_JS; aid/review/look.py joins both into the page.

The HTML of the two sections is made by aid/review/mail_ai.py from facts and drawn by the server. The script keeps what the buyer looks
at, and that alone: whether the page that links a mailbox is open, which way of reading, and which done step he changes. It writes that
as attributes on #mail-view and #read-view and on each step (data-state), by which the style rules show and hide, and reads the
facts from the marker in the head of each section, so that a drawn part or a save shows at once what it changed. A press on a button of
the page (data-act) presses the hidden button of today with the class ia-c-<name>, or makes the hidden choice of the reader.

It also writes what the server cannot: the names of the seven sections and the words of the page library's fields at the moment the
language is switched (their own handlers follow seconds later with the same words), the tone of an answer by how it begins, the red edge of a
field that an answer refuses, and the focus back to what takes the place of a pressed button that was drawn again."""
import json

from aid.review import view_exact, view_extras, view_rules, view_texts
from aid.review.i18n import STRINGS
from aid.review.mail_ai import SEND_ORDER, SERVICES, answer_starts

# The name of each section in the list, by the id of its tab (_settings_tab of aid/review/page.py).
SECTION_NAMES = {"regels": "settings_section:rules", "leveranciers": "settings_section:suppliers", "koppelingen": "settings_connections",
                 "lezen": "settings_section:reading", "exact": "exact_title", "extras": "settings_section:extras", "assistent": "settings_section:assistant"}

CSS = """
/* --- the settings: "Postvak" and "Documenten lezen" --- */
#mail-view, #read-view, #mail-overview, #mail-connect, #read-pane { flex-wrap: nowrap; gap: 0; min-width: 0; }
#mail-view:not([data-view="connect"]) > #mail-connect, #mail-view[data-view="connect"] > #mail-overview { display: none; }
#mail-view .ia-only, #read-view .ia-only { display: none; }
#mail-view[data-lapsed="1"] .ia-only.is-lapsed, #mail-view[data-changing="1"] .ia-only.is-changing, #read-view[data-changing="1"] .ia-only.is-changing, #read-view[data-broken="1"] .ia-only.is-broken, #read-view[data-keyed="1"] .ia-only.is-keyed, #read-view[data-used="1"] .ia-only.is-used, #read-view[data-used="0"] .ia-only.is-unused { display: contents; }
#read-view:not([data-way="parser"]) [data-for="parser"], #read-view:not([data-way="llm"]) [data-for="llm"], #read-view:not([data-way="azure_openai"]) [data-for="azure_openai"], #read-view:not([data-way="foundry"]) [data-for="foundry"] { display: none; }

/* a sentence of help with a press and a "?" on its line, a small line, and the busy state of a press */
.ia-say { max-width: 64ch; font-size: 14px; line-height: 20px; color: var(--ia-muted); }
.ia-say > .ia-text { display: inline; max-width: none; }
.ia-say > .ia-go { display: inline; margin: -2px 0; padding: 2px 0; }
.ia-say:has(> .ia-btn) { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 12px; max-width: none; }
/* the "?" opens its text under the sentence, or under the field, from the edge that stays inside the page */
:is(#mail-view#mail-view, #read-view#read-view) .ia-say { position: relative; }
:is(#mail-view#mail-view, #read-view#read-view) .ia-say > .ia-question { position: static; margin: 0 0 0 4px; vertical-align: middle; }
:is(#mail-view#mail-view, #read-view#read-view) .ia-say > .ia-question[open] > p { right: auto; left: 0; max-width: 100%; }
.ia-small { margin: 8px 0 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
.ia-testing { display: none; }
#read-view:is([data-busy="use:llm"], [data-busy="use:azure_openai"], [data-busy="use:foundry"], [data-busy="press:copilot_test"]) .ia-testing { display: block; color: var(--ia-ink); }
#read-view:is([data-busy="use:llm"], [data-busy="use:azure_openai"], [data-busy="use:foundry"], [data-busy="press:copilot_test"]) .ia-rest { display: none; }
#mail-view [aria-busy="true"], #read-view [aria-busy="true"] { opacity: .65; cursor: progress; }

/* the four ways of reading, side by side: one tab list */
.ia-ways { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 16px; margin: 4px 0 28px; }
.ia-way { display: flex; flex-direction: column; align-items: flex-start; gap: 0; box-sizing: border-box; min-width: 0; padding: 7px 0 11px; font-family: inherit; font-size: 13px; line-height: 20px; font-weight: 400; text-align: left; color: var(--ia-muted); background: none; border: 0; border-bottom: 2px solid var(--ia-rule); border-radius: 0; cursor: pointer; }
.ia-way > b { margin-bottom: 1px; font-size: 15px; font-weight: 600; color: var(--ia-ink); }
.ia-way .ia-word { font-size: 13px; line-height: 20px; }
.ia-way .ia-word:not([class*="tone-"]) { font-weight: 400; color: var(--ia-muted); }
.ia-way small { font-size: 13px; font-weight: 400; color: var(--ia-muted); }
.ia-way:hover > b { text-decoration: underline; }
.ia-way[aria-selected="true"] { padding-bottom: 10px; border-bottom: 3px solid var(--ia-list-mark); }
.ia-way[aria-selected="true"] > b { color: var(--ia-ring); }
.ia-way:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 4px; }
.ia-stair-body .ia-both > .ia-end { margin-top: 16px; }
.ia-stair-body .ia-both > .ia-end:first-child { margin-top: 2px; }
.ia-about h3 { margin: 0 0 4px; font-size: 18px; line-height: 24px; font-weight: 600; color: var(--ia-ink); }
.ia-about { margin-bottom: 18px; max-width: 740px; }
.ia-about .ia-end { margin-top: 18px; }
.ia-points { margin: 14px 0 0; padding-left: 18px; font-size: 14px; line-height: 20px; color: var(--ia-ink); list-style: disc; }
.ia-points > li + li { margin-top: 8px; }

/* the steps: the last one of a way in use shows its choices under its line, and an answer stands under the step that was pressed */
#read-view[data-open=""][data-used="1"] #read-stair-swap > .ia-stair-body { display: flex; padding-top: 14px; }
#read-stair-swap .ia-hint { margin: 6px 0 0 40px; }
/* the folder of the settings file can be taken out while nobody is signed in */
#mail-view[data-linked="1"] #mail-stair-box[data-state="later"] .ia-stair-back { display: inline-flex; }
#mail-stair-box[data-state="later"] [data-act="edit:box"] { display: none; }
#mail-connect .ia-stair, #read-view .ia-stair { overflow: visible; }
#read-view .ia-stair > .block.answer { order: 1; }
#read-view:not([data-asked="copilot_test"]) .ia-stair > .ia-copilot-note { order: 0; margin-top: -12px; margin-bottom: 18px; }
#mail-connect .ia-stair-step, #read-view .ia-stair-step { overflow: visible; }
#mail-view .block.answer, #read-view .block.answer { box-sizing: border-box; width: auto; max-height: none; margin: 6px 0 0; padding: 0; overflow: visible; }
#mail-view .block.answer .prose, #mail-view .block.answer .prose p, #read-view .block.answer .prose, #read-view .block.answer .prose p { max-width: 700px; font-size: 14px; line-height: 20px; }
/* the mark stands beside the words, so that an address among them (the sign-in with a code) stays in its sentence */
#mail-view .block.ia-answer .prose p, #read-view .block.ia-answer .prose p { display: block; position: relative; padding-left: 26px; }
#mail-view .block.ia-answer .prose p::before, #read-view .block.ia-answer .prose p::before { position: absolute; top: 1px; left: 0; margin: 0; }
#mail-connect .block.answer, #read-view .ia-stair .block.answer { margin-left: 40px; }
#read-view .ia-stair > #settings-reader-note, #read-view[data-asked="copilot_test"] .ia-stair > .ia-copilot-note { margin-top: -8px; }
#read-view[data-way="parser"] .ia-stair > #settings-reader-note { margin: 0; }
#mail-view .block.answer[data-old], #read-view .block.answer[data-old], #mail-view .block.answer[data-empty], #read-view .block.answer[data-empty] { display: none; }
/* the page library's own sign that an answer is still coming, a line over its first words: the answer itself says what the page waits for */
#mail-view .block.answer > .generating, #read-view .block.answer > .generating { display: none; }
/* the sign-in fetches the folders after it: the step that opens then says so itself, right under it */
#mail-view[data-open="box"] #settings-sign-note.tone-done { display: none; }
/* a field shows the focus and a refused value by its own edge, 2 px inside it, since its box cuts off what stands around it */
:is(#mail-view, #read-view) :is(textarea, input[type="password"], [role="combobox"]):focus-visible { outline: none; }
:is(#mail-view, #read-view) :is(textarea, input[type="password"]):focus, #mail-connect .wrap:has(> .wrap-inner):focus-within { border-color: var(--ia-ring); box-shadow: inset 0 0 0 1px var(--ia-ring); }
:is(#mail-view, #read-view) :is(textarea, input[type="password"])[aria-invalid="true"][aria-invalid="true"], #mail-connect .wrap.wrap:has(> .wrap-inner [aria-invalid="true"]) { border-color: var(--ia-problem); box-shadow: inset 0 0 0 1px var(--ia-problem); }

/* the fields: two side by side in the 740 px of the steps; the "?" of a field stands at the right end of its label */
#mail-connect .ia-stair-body > .row, #read-view .ia-stair-body > .row { gap: 16px; }
#mail-connect .ia-f-mailbox { max-width: 360px; margin: 0; }
#mail-connect .ia-f-folder > .container, #mail-connect .ia-f-orders > .container { display: flex; flex-direction: column; }
#mail-view[data-first="1"] #mail-stair-box .row, #mail-view[data-first="1"] #mail-box-say { display: none; }
/* a choice is as high as a field to type in, a long name ends before its arrow, and its list closes when the Tab key left it, which the page library forgets */
#mail-connect .wrap-inner { min-height: 34px; padding: 0 4px 0 0; }
#mail-connect [role="combobox"] { min-height: 34px; margin: 0; padding: 6px 32px 6px 11px; text-overflow: ellipsis; }
#mail-connect .option-list .item { font-size: 14px; line-height: 20px; }
#mail-connect .block:not(:focus-within) > .container .options { display: none; }
.ia-field-help { position: relative; gap: 0; }
.ia-field-help > .block { position: absolute; top: 0; left: 0; z-index: 3; width: 100%; height: 0; min-height: 0; margin: 0; padding: 0; }
#mail-view#mail-view .ia-field-help .ia-question { position: static; }
#mail-view#mail-view .ia-field-help .ia-question > summary { position: absolute; top: -2px; right: 0; }
#mail-view#mail-view .ia-field-help .ia-question[open] > p { top: 24px; max-width: 100%; }
.ia-tick-row { position: relative; display: grid; grid-template-columns: minmax(0, auto) 20px; justify-content: start; align-items: end; }
#read-view#read-view .ia-tick-row { gap: 8px; }
.ia-tick-row > .form, .ia-tick-row > .block { position: static; width: auto; min-width: 0; }
#read-view#read-view .ia-tick-row .ia-question { position: static; margin: 0 0 -1px; }
#read-view#read-view .ia-tick-row .ia-question[open] > p { right: auto; left: 28px; max-width: calc(100% - 28px); }
#read-view [id^="read-key-"] { margin-top: -9px; }
#read-view [id^="read-key-"] .ia-small, #read-view [id^="read-key-"] .ia-state { margin: 0; }
#read-view [id^="read-key-"] .ia-state:not(:first-child) { margin-top: 6px; }
#read-view [id^="read-key-"] .ia-word { font-size: 13px; line-height: 18px; vertical-align: top; }
#read-stair-app .ia-say { max-width: none; }
/* the permissions for IT: a press in words that ends its sentence and opens the list under it, one row for each kind of consent */
.ia-say > .ia-scopes { display: inline; }
.ia-scopes > summary { display: inline-flex; align-items: center; gap: 4px; vertical-align: top; font-weight: 600; color: var(--ia-ring); border-radius: var(--ia-radius-s); list-style: none; cursor: pointer; }
.ia-scopes > summary::-webkit-details-marker { display: none; }
.ia-scopes > summary:hover { text-decoration: underline; }
.ia-scopes > summary:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 2px; }
.ia-scopes[open] > summary > .ia-icon { rotate: 90deg; }
.ia-scopes dl { display: grid; grid-template-columns: max-content minmax(0, 1fr); gap: 2px 16px; margin: 6px 0 0; font-size: 13px; line-height: 20px; }
.ia-scopes dt { margin: 0; font-weight: 400; color: var(--ia-muted); }
.ia-scopes dd { display: flex; flex-wrap: wrap; gap: 0 14px; margin: 0; }
.ia-scopes code { padding: 0; font-size: 13px; line-height: 20px; color: var(--ia-ink); background: none; border: 0; }

/* how messages go out, and the code of the browser extension */
#mail-overview .ia-f-send { align-self: flex-start; margin: -1px; padding: 1px; }
#mail-send-say { margin-top: 8px; }
#mail-send-say .ia-say { max-width: 600px; }
#mail-code-part { margin-top: 26px; }
#mail-send-say .ia-both > [data-say] { display: none; }
#mail-view[data-send="auto"] [data-say="auto"], #mail-view[data-send="microsoft"] [data-say="microsoft"], #mail-view[data-send="smtp"] [data-say="smtp"], #mail-view[data-send="file"] [data-say="file"] { display: block; }
#mail-send-say .ia-end { margin-top: 12px; }
#mail-view:not([data-unsaved="1"]) #mail-send-say .ia-end { display: none; }
.ia-code-row { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-top: 8px; }
.ia-code { padding: 8px 12px; font-family: ui-monospace, "Cascadia Mono", Consolas, "Liberation Mono", monospace; font-size: 13px; line-height: 18px; color: var(--ia-ink); background: var(--ia-surface-2); border: 0; border-radius: var(--ia-radius-s); overflow-wrap: break-word; user-select: all; }
.ia-copy-done, .ia-copy-not { display: none; }
#mail-view[data-copy="done"] .ia-copy-rest { display: none; }
#mail-view[data-copy="done"] .ia-copy-done { display: inline; }
#mail-view[data-copy="not"] .ia-copy-not { display: block; margin-top: 6px; color: var(--ia-problem); }
/* the two ways mail comes in: their states stand under each other, and leave the room that the longest press needs */
#mail-view .ia-fact-how { display: flex; }
@media (min-width: 760px) {
  #mail-view .ia-facts { display: grid; grid-template-columns: 24px minmax(0, 1fr) minmax(168px, max-content) minmax(104px, max-content); column-gap: 12px; }
  #mail-view .ia-fact { grid-column: 1 / -1; grid-template-columns: subgrid; }
}
@media (max-width: 759.98px) {
  .ia-ways { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px 16px; margin-bottom: 18px; }
  /* a number of IT, the address of a service or the name of a folder is wider than half of what is left: each field gets a line of its own */
  #mail-connect .ia-stair-body > .row > *, #mail-connect .ia-stair-body > .row > .form > .block { flex-basis: 100%; }
  #read-view .ia-stair-body > .row > *, #read-view .ia-stair-body > .row > .form > .block { flex-basis: 100%; }
  .ia-scopes dl { grid-template-columns: minmax(0, 1fr); gap: 0; }
  .ia-scopes dt:not(:first-child) { margin-top: 6px; }
}
@media (max-width: 559.98px) {
  #mail-view .ia-fact { grid-template-columns: 24px minmax(0, 1fr) auto; }
  #mail-view .ia-fact-how { grid-column: 2; grid-row: 2; }
}
/* a contrast theme of Windows draws no shadow and gives every edge one colour: the chosen way, a refused value and the focus are told by an
   edge of 2 px there (of the border, since the page library lets no field have an outline) */
@media (forced-colors: active) {
  .ia-way[aria-selected="true"] { border-bottom-color: Highlight; }
  #mail-view .ia-fields textarea[aria-invalid="true"], #read-view .ia-fields textarea[aria-invalid="true"], #read-view .ia-fields input[aria-invalid="true"] { padding: 6px 10px; border: 2px solid CanvasText; }
  #mail-connect .wrap.wrap:has(> .wrap-inner [aria-invalid="true"]) { outline: 2px solid CanvasText; outline-offset: -2px; }
  #mail-view#mail-view .ia-fields textarea:focus-visible, #read-view#read-view .ia-fields textarea:focus-visible, #read-view#read-view .ia-fields input[type="password"]:focus-visible { padding: 6px 10px; border: 2px solid Highlight; }
  #mail-connect#mail-connect .wrap.wrap:has(> .wrap-inner):focus-within { outline: 2px solid Highlight; outline-offset: -2px; }
}
"""


# The fields that a service without anything stored asks for first (settings_service_first:<service>); Foundry takes its full address in
# place of the name of the resource as well.
SERVICE_FIRST = {"azure_openai": ["#settings-azure_openai_endpoint", "#settings-azure_openai_deployment", "#settings-azure_openai-key"],
                 "foundry": ["#settings-foundry_resource", "#settings-foundry_deployment", "#settings-foundry-key"]}


def _both(key: str) -> dict[str, str]:
    return {language: strings[key] for language, strings in STRINGS.items()}


def _words() -> dict:
    """What the script writes or reads by: the names of the sections, the words of the page library's fields by the place of each
    (label, help, choice, tick, or the text of an empty field), the starts of the answers by their tone, and the fields that an answer is
    about."""
    label, help_text = '[data-testid="block-info"]', ".info-text"
    fields = {".ia-f-tenant": "settings_tenant", ".ia-f-client": "settings_client", ".ia-f-read-tenant": "settings_tenant",
              ".ia-f-read-client": "settings_client", ".ia-f-mailbox": "settings_mailbox", ".ia-f-folder": "settings_folder",
              ".ia-f-orders": "settings_order_folder", ".ia-f-send": "settings_send_via"} | {
              f"#settings-{field}": f"settings_ai_field:{field}" for field in (
                  "azure_openai_endpoint", "azure_openai_deployment", "foundry_resource", "foundry_base_url", "foundry_deployment")} | {
              f"#settings-{way}-key": "settings_ai_field:key" for way in SERVICES}
    parts = [[f"{field} {label}", _both(key)] for field, key in fields.items()]
    parts += [[f".ia-f-orders {help_text}", _both("stair:order_short")], [f"#settings-foundry_resource {help_text}", _both("stair:resource_say")],
              [f"#settings-template-first {help_text}", _both("stair:first_say")],
              ["#settings-template-first label .label-text", _both("settings_template_first")], ["#settings-restore", _both("settings_restore")]]
    parts += [[f'.ia-f-send label:has(input[value="{value}"]) > span', _both(f"mailbox_send:{value}")] for value in SEND_ORDER]
    parts += [[place, _both(key)] for place, key in (view_rules.WORDS | view_exact.WORDS | view_extras.WORDS | view_texts.WORDS).items()]
    return {
        "names": {section: _both(key) for section, key in SECTION_NAMES.items()}, "parts": parts,
        "empty": [[".ia-f-folder input", _both("stair:choose")], *([place, _both(key)] for place, key in (view_rules.EMPTY | view_exact.EMPTY).items())], "none": list(_both("settings_order_folder_none").values()),
        "chosen": [[place, [_both(key) for key in keys]] for place, keys in (view_rules.CHOSEN | view_exact.CHOSEN).items()],
        "counted": [[place, *(_both(key) for key in keys)] for place, keys in view_extras.COUNTED.items()],
        "keys": {way: f"#settings-{way}-key input" for way in SERVICES}, "key": [_both("stair:key_no"), _both("stair:key_yes")],
        "tones": answer_starts(), "fields": [[field, _both(key)] for field, key in fields.items()],
        "about": [[starts, places] for key, places in (
            ("settings_ids_needed", ["ids"]), ("settings_ids_first", ["ids"]), ("settings_ai_ids_needed", ["ids"]),
            *[(f"settings_service_first:{way}", places) for way, places in SERVICE_FIRST.items()], ("settings_folder_needed", [".ia-f-folder"]),
            ("settings_order_same", [".ia-f-orders"]), ("settings_order_alone", [".ia-f-folder"])) for starts in [list(_both(key).values())]]}


JS = """
  // --- the settings: the names of the sections, "Postvak" and "Documenten lezen" (aid/review/view_settings.py) ---
  const settingsWords = __WORDS__;
  const settingsRoot = { mail: '#mail-view', read: '#read-view' };
  const settingsAt = { view: 'overview', way: null, edit: {}, shut: {}, after: {}, busy: {}, asked: {}, facts: {}, kept: null, filling: false };
  const settingsSaid = new WeakMap();                       // the text of each answer as the script saw it last
  const settingsChosen = new WeakMap();                     // what each choice of a folder held when it got the focus
  // the answer of each press, by the name of its hidden button, and that of the choice of the reader
  const settingsAnswer = { mail_ids: '#mail-ids-note', sign_in: '#settings-sign-note', sign_code: '#settings-sign-note', sign_out: '#settings-sign-note',
    folders: '#settings-folder-note', mail_test: '#settings-folder-note', mail_save: '#mail-stair-box > .answer:not(#settings-folder-note)',
    unlink: '#mail-stair-box > .answer:not(#settings-folder-note)', send_save: '#mail-send-note', read_ids: '#read-ids-note', copilot: '.ia-copilot-note',
    copilot_code: '.ia-copilot-note', copilot_test: '.ia-copilot-note', read_sign_out: '.ia-copilot-note', azure_openai_save: '#settings-azure_openai-note',
    azure_openai_remove: '#settings-azure_openai-note', foundry_save: '#settings-foundry-note', foundry_remove: '#settings-foundry-note',
    use: '#settings-reader-note' };
  const settingsLang = () => document.documentElement.lang === 'en' ? 'en' : 'nl';
  const settingsPut = (element, name, value) => { if (element && element.getAttribute(name) !== value) element.setAttribute(name, value); };
  const settingsSection = (element) => element instanceof Element ? Object.keys(settingsRoot).find((name) => element.closest(settingsRoot[name])) : undefined;
  const settingsField = (selector) => {
    const found = document.querySelector(selector);
    return found && (found.matches('input, textarea') ? found : found.querySelector('input:not([type="checkbox"]):not([type="radio"]), textarea'));
  };
  const settingsFacts = (section) => {
    const found = document.querySelector(settingsRoot[section] + ' .ia-marker');
    const text = found && found.dataset.facts;
    if (!text) return null;
    const held = settingsAt.facts[section];
    if (!held || held.text !== text) settingsAt.facts[section] = { text, facts: JSON.parse(text) };
    return settingsAt.facts[section].facts;
  };
  const settingsText = (element, words) => {                // the words of a part of the page library, in the text nodes it made: one for each line
    const nodes = Array.from(element.childNodes).filter((one) => one.nodeType === Node.TEXT_NODE && one.nodeValue.trim());
    const lines = nodes.length > 1 ? words.split('\\n') : [words];
    lines.forEach((line, k) => { if (nodes[k] && nodes[k].nodeValue.trim() !== line) nodes[k].nodeValue = line; });
  };
  const settingsNamed = () => {
    const lang = settingsLang();
    document.querySelectorAll('#settings-sections > .tab-wrapper > [role="tablist"] > [data-tab-id]').forEach((tab) => {
      const words = settingsWords.names[tab.dataset.tabId];
      if (words) settingsText(tab, words[lang]);
    });
    settingsWords.parts.forEach(([place, words]) => document.querySelectorAll(place).forEach((found) => settingsText(found, words[lang])));
    settingsWords.counted.forEach(([place, one, many]) => document.querySelectorAll(place).forEach((found) => {
      const [n] = found.textContent.match(/[0-9]+/) || [''];
      settingsText(found, (n ? many : one)[lang].replace('{n}', n));
    }));
    settingsWords.empty.forEach(([place, words]) => document.querySelectorAll(place).forEach((found) => settingsPut(found, 'placeholder', words[lang])));
    settingsWords.chosen.forEach(([place, choices]) => document.querySelectorAll(place).forEach((field) => {
      const words = choices.find((choice) => Object.values(choice).includes(field.value));
      if (words && field.value !== words[lang]) field.value = words[lang];
    }));
  };

  // the steps: the first one that is not done, or that the buyer changes, is open
  const settingsDiffers = (held) => Object.entries(held || {}).some(([place, value]) => {
    const field = settingsField(place);
    return field && field.value.trim() !== value.trim();
  });
  const settingsSteps = (section, root, steps, facts) => {
    const shut = settingsAt.shut[section];
    if (shut && shut.text !== settingsAt.facts[section].text) delete settingsAt.shut[section];
    const list = steps.map(([step, ok]) => [step, ok || Boolean(settingsAt.shut[section] && settingsAt.shut[section].step === step)]);
    const at = list.findIndex(([step, ok]) => !ok || settingsAt.edit[section] === step || (step !== 'signed' && settingsDiffers(facts.held[step])));
    root.querySelectorAll('.ia-stair-step').forEach((element) => {
      const k = list.findIndex(([step]) => element.id === section + '-stair-' + step);
      const undone = at >= 0 && k > at && !list[at][1];     // what follows a step that is not done waits for it
      settingsPut(element, 'data-state', k < 0 ? '' : k === at ? 'on' : list[k][1] && !undone ? 'ok' : 'later');
      if (k === at) settingsPut(element, 'aria-current', 'step'); else element.removeAttribute('aria-current');
    });
    const open = at < 0 ? '' : list[at][0];
    settingsPut(root, 'data-open', open);
    // a done step can be closed again as it was, and so can the choice of a folder while the settings file holds one
    settingsPut(root, 'data-changing', at >= 0 && (list[at][1] || (open === 'box' && Boolean(facts.folders.folder[1]))) ? '1' : '0');
    if (section !== 'mail') return;
    settingsPut(root, 'data-first', open === 'box' && !facts.listed && !facts.folders.folder[1] ? '1' : '0');
    settingsPut(root, 'data-linked', facts.folders.folder[1] ? '1' : '0');
    settingsPut(root, 'data-lapsed', facts.lapsed ? '1' : '0');
  };
  const settingsMail = () => {
    const root = document.querySelector(settingsRoot.mail), facts = settingsFacts('mail');
    if (!root || !facts) return;
    settingsPut(root, 'data-view', settingsAt.view);
    settingsSteps('mail', root, facts.steps.connect, facts);
    const send = root.querySelector('.ia-f-send input:checked');
    const chosen = send ? send.value : facts.send;
    settingsPut(root, 'data-send', chosen);
    settingsPut(root, 'data-unsaved', chosen === facts.send ? '0' : '1');
  };
  const settingsRead = () => {
    const root = document.querySelector(settingsRoot.read), facts = settingsFacts('read');
    if (!root || !facts) return;
    const way = settingsAt.way || facts.use, used = way === facts.use;
    settingsPut(root, 'data-way', way);
    settingsPut(root, 'data-used', used ? '1' : '0');
    settingsPut(root, 'data-broken', used && facts.broken ? '1' : '0');
    settingsPut(root, 'data-keyed', facts.keys[way] ? '1' : '0');
    root.querySelectorAll('.ia-way').forEach((tab) => {
      const on = tab.id === 'read-way-' + way;
      settingsPut(tab, 'aria-selected', on ? 'true' : 'false');
      settingsPut(tab, 'tabindex', on ? '0' : '-1');
    });
    const pane = document.getElementById('read-pane');
    settingsPut(pane, 'role', 'tabpanel');
    settingsPut(pane, 'aria-labelledby', 'read-way-' + way);
    settingsSteps('read', root, facts.steps[way], facts);
    Object.entries(settingsWords.keys).forEach(([service, place]) => root.querySelectorAll(place).forEach(
      (box) => settingsPut(box, 'placeholder', settingsWords.key[facts.keys[service]][settingsLang()])));
  };

  // the answers of the presses: the tone of each by how it begins, and the fields that a refusal is about
  const settingsTone = (answer) => {
    const one = (text) => Object.keys(settingsWords.tones).find((tone) => settingsWords.tones[tone].some((start) => text.startsWith(start))) || 'problem';
    const found = Array.from(answer.querySelectorAll('.prose p'), (part) => part.textContent.trim()).filter(Boolean).map(one);
    return !found.length ? '' : found.includes('problem') ? 'problem' : found[0];
  };
  const settingsSays = (answer) => {                       // its words, without those the page library lays over it while it waits
    const said = answer.querySelector('.prose');
    return said ? said.textContent.trim() : '';
  };
  const settingsRight = {                                   // the form of the two numbers: a directory by its number or its domain
    tenant: /^([0-9a-f]{8}-([0-9a-f]{4}-){3}[0-9a-f]{12}|[a-z0-9-]+([.][a-z0-9-]+)+)$/i, client: /^[0-9a-f]{8}-([0-9a-f]{4}-){3}[0-9a-f]{12}$/i };
  const settingsRefused = (answer) => {
    const part = answer.closest('.ia-stair-step') || answer.closest('#mail-view, #read-view'), text = settingsSays(answer);
    const found = settingsWords.about.filter(([starts]) => starts.some((start) => text.startsWith(start))).flatMap(([, places]) => places);
    let places = found.length ? found : settingsWords.fields.filter(([, words]) => Object.values(words).some((name) => text.includes(name))).map(([place]) => place);
    if (places.includes('ids')) {
      const both = ['tenant', 'client'].map((name) => [name, ['.ia-f-' + name, '.ia-f-read-' + name].filter((place) => part.querySelector(place))[0]]);
      const wrong = both.filter(([name, place]) => place && !settingsRight[name].test(settingsField(place).value.trim()));
      places = (wrong.length ? wrong : both).map(([, place]) => place);
    }
    places.forEach((place) => {
      const field = place && settingsField(place);
      if (field && part.contains(field)) field.setAttribute('aria-invalid', 'true');
    });
  };
  const settingsShown = (answer, tone) => {
    delete answer.dataset.old;
    if (tone === 'problem') settingsRefused(answer);
  };
  const settingsAnswers = () => document.querySelectorAll('#mail-view .block.answer, #read-view .block.answer').forEach((answer) => {
    const text = settingsSays(answer), tone = settingsTone(answer);
    if (text) delete answer.dataset.empty; else settingsPut(answer, 'data-empty', '1');
    ['done', 'info', 'problem'].forEach((name) => { if (answer.classList.contains('tone-' + name) !== (tone === name)) answer.classList.toggle('tone-' + name, tone === name); });
    if (answer.classList.contains('ia-answer') !== Boolean(tone)) answer.classList.toggle('ia-answer', Boolean(tone));
    if (settingsSaid.get(answer) === text) return;
    settingsSaid.set(answer, text);
    if (text) settingsShown(answer, tone);
  });
  const settingsArrived = (section) => {                    // a press was answered: its answer shows, also when it says the same as before
    const root = document.querySelector(settingsRoot[section]), facts = settingsFacts(section);
    const [at, step, press, place] = facts && facts.after ? facts.after : [];      // place: the press under which the answer stands, when it is another
    if (!root || !at || at <= (settingsAt.after[section] || 0)) return;
    settingsAt.after[section] = at;
    if (press === settingsAt.asked[section]) settingsAt.busy[section] = '';      // else an earlier press, while the last one still runs
    if (step && settingsAt.edit[section] === step) delete settingsAt.edit[section];
    const own = press && settingsAnswer[place || press] && root.querySelector(settingsAnswer[place || press]);
    if (own && own.dataset.old) settingsShown(own, settingsTone(own));
  };
  const settingsBusy = (section) => {
    const root = document.querySelector(settingsRoot[section]), busy = settingsAt.busy[section] || '';
    if (!root) return;
    settingsPut(root, 'data-busy', busy);
    settingsPut(root, 'data-asked', settingsAt.asked[section] || '');
    root.querySelectorAll('[aria-busy="true"], [data-act="' + (busy || 'none') + '"]').forEach((press) => {
      if (busy && press.dataset.act === busy) settingsPut(press, 'aria-busy', 'true');
      else if (press.dataset.act) press.removeAttribute('aria-busy');
    });
  };

  // the focus of a press that was drawn again, or whose step closed, goes to what takes its place
  const settingsControl = (part) => {                       // its first field to type in, or its filled button; not a choice, whose list would open by itself
    const all = part ? Array.from(part.querySelectorAll('input:not([type="hidden"]), textarea, button, summary')).filter(
      (one) => !one.disabled && one.tabIndex >= 0 && shownNow(one)) : [];
    const first = all.find((one) => one.matches('input:not([type="checkbox"]), textarea, .is-primary')) || all[0];
    return first && first.matches('[role="combobox"]') ? all.find((one) => !one.matches('[role="combobox"]')) : first;
  };
  const settingsNext = (section) => {
    const root = document.querySelector(settingsRoot[section]);
    const open = root && root.dataset.open && document.getElementById(section + '-stair-' + root.dataset.open);
    const part = settingsAt.view === 'connect' ? '#mail-connect-head' : settingsAt.kept && settingsAt.kept.act === 'press:send_save' ? '.ia-f-send' : '#mail-head';
    return (open && shownNow(open) && settingsControl(open.querySelector('.ia-stair-body')))
      || (section === 'read' ? root.querySelector('.ia-way[aria-selected="true"]') : root.querySelector(part + ' input:checked') || settingsControl(root.querySelector(part)));
  };
  const settingsFocused = (element) => { if (element) element.focus({ preventScroll: true }); };
  const settingsKept = () => {
    const kept = settingsAt.kept, now = document.activeElement;
    if (!kept || (now && now !== document.body && shownNow(now))) return;
    if (!kept.act && kept.at && kept.at.isConnected && shownNow(kept.at)) return;      // a field that let go of the focus itself, such as a choice made
    const root = document.querySelector(settingsRoot[kept.section]);
    if (!shownNow(root)) return;
    const same = kept.act && Array.from(root.querySelectorAll('[data-act="' + kept.act + '"]')).find(shownNow);
    settingsFocused(same || settingsNext(kept.section));
  };
  const settingsDrawn = () => {
    settingsArrived('mail');
    settingsArrived('read');
    settingsMail();
    settingsRead();
    settingsAnswers();
    settingsBusy('mail');
    settingsBusy('read');
    settingsNamed();
    settingsKept();
  };

  // what the buyer presses
  const settingsOld = (section) => {                        // the answers of earlier presses go; the reason why no sign-in can be made stays
    const root = document.querySelector(settingsRoot[section]), facts = settingsFacts(section);
    root.querySelectorAll('.block.answer').forEach((answer) => { if (!(facts && facts.store && answer.id === 'settings-sign-note')) settingsPut(answer, 'data-old', '1'); });
    root.querySelectorAll('[aria-invalid]').forEach((field) => field.removeAttribute('aria-invalid'));
  };
  const settingsBack = (section) => {                       // a step that is being changed closes with the values of the settings file
    const root = document.querySelector(settingsRoot[section]), facts = settingsFacts(section), open = root && root.dataset.open;
    delete settingsAt.edit[section];
    if (!facts || !open || root.dataset.changing !== '1') return '';
    settingsAt.filling = true;
    Object.entries(facts.held[open] || {}).forEach(([place, value]) => {
      const field = settingsField(place);
      if (field && field.value !== value) carrierFilled(place, value);
    });
    settingsAt.filling = false;
    if (open === 'box') {
      settingsAt.shut[section] = { step: open, text: settingsAt.facts[section].text };
      carrierPressed('#mail-view .ia-c-folders_back');      // the two lists of folders, which the server holds
    }
    return open;
  };
  const settingsWay = (way) => {
    settingsBack('read');
    settingsAt.way = way;
    settingsOld('read');
    settingsAt.asked.read = '';
    settingsDrawn();
    const tab = document.getElementById('read-way-' + way);
    if (tab) tab.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  };
  const settingsView = (view) => {
    settingsBack('mail');
    settingsAt.view = view;
    settingsOld('mail');
    settingsDrawn();
    const work = document.querySelector('#mail-view') && document.querySelector('#mail-view').closest('.tabitem');
    if (work) work.scrollTop = 0;
    settingsFocused(document.querySelector('#mail-view [data-act="view:' + (view === 'connect' ? 'overview' : 'connect') + '"]'));
  };
  const settingsCopied = () => {
    const root = document.querySelector(settingsRoot.mail), code = document.getElementById('mail-code'), said = document.getElementById('mail-code-said');
    if (!code) return;
    const tell = (done) => {
      settingsPut(root, 'data-copy', done ? 'done' : 'not');
      if (done) {
        said.textContent = root.querySelector('.ia-copy-done [lang="' + settingsLang() + '"]').textContent;
        setTimeout(() => { if (root.dataset.copy === 'done') { delete root.dataset.copy; said.textContent = ''; } }, 4000);
      }
    };
    const byHand = () => {                                  // the code selected, so that Ctrl+C copies it when this browser does not
      const range = document.createRange(), chosen = getSelection();
      range.selectNodeContents(code);
      chosen.removeAllRanges();
      chosen.addRange(range);
      try { return document.execCommand('copy'); } catch (error) { return false; }
    };
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(code.textContent).then(() => tell(true), () => tell(byHand()));
    else tell(byHand());
  };
  const settingsPressed = (press) => {
    const section = settingsSection(press), act = press.dataset.act, [what, name] = act.split(':');
    settingsAt.kept = { section, act };
    if (what === 'view') return settingsView(name);
    if (what === 'way') return settingsWay(name);
    if (what === 'copy') return settingsCopied();
    if (what === 'edit' || what === 'cancel') {
      settingsBack(section);
      settingsOld(section);
      if (what === 'edit') settingsAt.edit[section] = name;
      settingsDrawn();
      const step = document.getElementById(section + '-stair-' + name);
      settingsFocused(what === 'edit' ? settingsControl(step.querySelector('.ia-stair-body')) : step.querySelector('[data-act="edit:' + name + '"]'));
      return;
    }
    if (settingsAt.busy[section] === act) return;           // asked already, and not answered yet
    if (section === 'read') settingsAt.way = document.querySelector(settingsRoot.read).dataset.way;       // the way he looks at stays in view
    // "Postvak opslaan" before a folder is chosen would save that there is none, which "Loskoppelen" does: the test says to choose one first
    const none = name === 'mail_save' && !settingsField('.ia-f-folder').value && settingsWords.none.includes(settingsField('.ia-f-orders').value);
    const asked = none ? 'mail_test' : name;
    // a sign-in on "Documenten lezen" is made with the numbers of "Postvak": the saved ones, not those that are being changed there
    const mail = document.querySelector(settingsRoot.mail);
    if (settingsAnswer[name] === '.ia-copilot-note' && mail && mail.dataset.open === 'app') settingsBack('mail');
    const pressed = what === 'use' ? '.ia-reader-choice input[value="' + name + '"]' : settingsRoot[section] + ' .ia-c-' + asked;
    settingsOld(section);
    settingsAt.asked[section] = what === 'use' ? 'use' : asked;
    settingsAt.busy[section] = act;
    settingsDrawn();
    if (what === 'press') { carrierPressed(pressed); return; }
    const choice = document.querySelector(pressed);
    if (choice) choice.click();
  };
  document.addEventListener('click', (event) => {
    const press = event.target instanceof Element ? event.target.closest('#mail-view [data-act], #read-view [data-act]') : null;
    if (press) settingsPressed(press);
  });
  document.addEventListener('keydown', (event) => {         // the four ways are one tab list: the arrow keys go along it
    const tab = event.target instanceof Element ? event.target.closest('.ia-way') : null;
    if (!tab) return;
    const all = Array.from(tab.parentNode.querySelectorAll('.ia-way')), at = all.indexOf(tab);
    const to = { ArrowLeft: at - 1, ArrowUp: at - 1, ArrowRight: at + 1, ArrowDown: at + 1, Home: 0, End: all.length - 1 }[event.key];
    if (to === undefined || event.ctrlKey || event.altKey || event.metaKey) return;
    event.preventDefault();
    const next = all[(to + all.length) % all.length];
    settingsWay(next.dataset.act.split(':')[1]);
    settingsFocused(next);
  });
  document.addEventListener('input', (event) => {           // what is typed keeps its step open, and takes the red edge off its field
    const section = settingsSection(event.target);
    if (!section || settingsAt.filling) return;
    event.target.removeAttribute('aria-invalid');
    const step = event.target.closest('.ia-stair-step'), open = document.querySelector(settingsRoot[section]).dataset.open;
    if (step && open && step.id === section + '-stair-' + open && !event.target.matches('[type="checkbox"]')) settingsAt.edit[section] = open;
    settingsDrawn();
  }, true);
  document.addEventListener('pointerdown', () => { settingsAt.kept = null; }, true);
  document.addEventListener('focusin', (event) => {
    const section = settingsSection(event.target), press = section && event.target.closest('[data-act]');
    settingsAt.kept = section ? { section, act: press ? press.dataset.act : '', at: event.target } : null;
    if (section && event.target.matches('[role="combobox"]')) settingsChosen.set(event.target, event.target.value);
  }, true);
  document.addEventListener('focusout', (event) => {        // another folder was chosen: the answers of earlier presses go, and the red edge
    const field = event.target, section = settingsChosen.has(field) && settingsSection(field);
    if (section) setTimeout(() => { if (field.value !== settingsChosen.get(field)) { settingsOld(section); settingsDrawn(); } }, 0);
  }, true);
  document.addEventListener('click', (event) => {           // a press on "Postvak" in the list, while it is open, goes back to its first page
    const tab = event.target instanceof Element ? event.target.closest('#settings-sections > .tab-wrapper [data-tab-id="koppelingen"]') : null;
    if (tab && tab.getAttribute('aria-selected') === 'true' && settingsAt.view === 'connect') { settingsView('overview'); settingsFocused(tab); }
  }, true);
  document.addEventListener('change', (event) => {
    if (!(event.target instanceof HTMLInputElement) || !event.target.closest('.language-switch')) return;
    ['mail', 'read'].forEach((section) => { if (document.querySelector(settingsRoot[section])) settingsOld(section); });
    settingsDrawn();
  }, true);
  const settingsWatched = (sections) => {
    const own = '#mail-view, #read-view', list = '#settings-sections > .tab-wrapper';
    const ours = (change) => {
      const place = change.target instanceof Element ? change.target : change.target.parentElement;
      return place && (place.closest(own) || place.closest(list) || Array.from(change.addedNodes).some(
        (node) => node instanceof Element && (node.matches(own) || node.querySelector(own))));
    };
    settingsDrawn();
    // a part of another section comes in the language that the page started in, also after a press on the language: it is named again
    const made = (change) => Array.from(change.addedNodes).some((node) => node instanceof Element);
    new MutationObserver((changes) => { if (changes.some(ours)) settingsDrawn(); else if (changes.some(made)) settingsNamed(); }).observe(
      sections, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ['class', 'data-facts', 'placeholder'] });
  };
  // the page library makes the sections when "Instellingen" is first opened: they are drawn then, before they are seen
  const settingsMade = (changes, waiting) => {
    const sections = document.getElementById('settings-sections');
    if (sections) { if (waiting) waiting.disconnect(); settingsWatched(sections); }
    return Boolean(sections);
  };
  if (!settingsMade()) new MutationObserver(settingsMade).observe(document.body, { childList: true, subtree: true });
""".replace("__WORDS__", json.dumps(_words(), ensure_ascii=False))
