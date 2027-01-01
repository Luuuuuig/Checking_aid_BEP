"""The page "Teksten van de vragen" of the settings tab (round of 1 January 2027): the set texts of the e-mails to a supplier, which the
buyer reads and changes for each language. It is opened from a row of "Uw regels" and stands in the place of the rules, with a way back
(the script of aid/review/view_texts.py); like the other sections it does not import the page library: build is given `gr`.

The fields are those of aid/message_texts.py, in its order: the opening and the closing of a question, the question behind a point, by what
it is about, and the opening and the closing of a reminder. A field holds the text that goes now: the buyer's, or the standard one of
aid/messaging/sentences.py. It is saved when it is left, alone, as the fields of "Extra functies" are; a field that is emptied, or that
says what the standard says, goes back to the standard, and so does the press "Standaardtekst", which stands at a field while the buyer's own
text is in it. A text that cannot be used (a word between braces that the aid does not fill in, a text that is too long) is refused with the
reason, and stays in its field. A field that was left as it was filled writes nothing, so that a page that stood open does not put an older text
back. The handlers of the page come one after the other: the press after a field that was left wins, and the texts of another language are
shown after the field that was left for them was saved.

Beside the fields stands an example: a made-up question with a price and a quantity, and under it a reminder, with the texts as they are
saved for the chosen language, made by the code that makes the real ones."""
from collections.abc import Callable
from html import escape

from aid.message_texts import ASKS, KEYS, LANGUAGES, PLACEHOLDERS, QUESTION, REMINDER, cleaned, fault
from aid.messaging import sentences
from aid.review.i18n import STRINGS
from aid.review.layout import back, both, head, link
from aid.review.rules_view import question_html
from aid.settings import Settings

LINES = {"opening": 5, "closing": 10, "ask_delivery_date": 2, "ask_line_extra": 2, "reminder_opening": 6, "reminder_closing": 9}     # the lines a field shows, else one
GROUPS = (("question", QUESTION), ("asks", ASKS), ("reminder", REMINDER))
# The example: the points of a made-up order, as the routing and the facts give them to the sentences.
_ORDER, _DAYS = "250108", {"nl": "05-01-2027", "en": "5 January 2027", "de": "05.01.2027"}
_ITEMS = [{"kind": "quantity_different", "line_id": "1", "item_code": "KM-0801", "description": "Kogellager 6204", "po_qty": "10", "po_unit": "st",
           "doc_qty": "12", "doc_unit": "st"},
          {"kind": "price", "line_id": "2", "item_code": "KM-0802", "description": "Filterpatroon", "po_price": "12.50", "doc_price": "13.20",
           "currency": "EUR", "per": "st"}]


def _in_both(inner: str, kind: str = "") -> str:
    return f'<div class="ia-both{f" {kind}" if kind else ""}">{inner}</div>'


def row_html() -> tuple[str, str]:
    """The row of "Uw regels" that opens the page: its name with the help behind the "?", and its sentence, whose last words are the press."""
    question = question_html("rule_name:texts", [(None, "texts_help")], up=True)
    return (_in_both(f'<span>{both("rule_name:texts")}</span>{question}', "ia-rule-name"),
            f'<span class="ia-both">{both("rule_say:texts")} {link(both("texts_open"), act="texts-open")}</span>')


def head_html() -> str:
    """The way back, the title and what the page is for."""
    return _in_both(back(both("settings_section:rules"), act="texts-close")
                    + head(both("rule_name:texts"), f'<p class="ia-state"><span>{both("texts_line")}</span></p>'))


def text_of(settings: Settings, language: str, key: str) -> str:
    """The text that goes now: the buyer's, or the standard one."""
    return settings.message_texts.get(language, {}).get(key) or sentences.standard_texts(language)[key]


def with_text(settings: Settings, language: str, key: str, text: str) -> dict[str, dict[str, str]]:
    """The setting message_texts with this text for the key; an empty text and the standard one take it out."""
    held = {code: dict(texts) for code, texts in settings.message_texts.items()}
    texts = held.setdefault(language, {})
    texts.pop(key, None)
    if text and text != sentences.standard_texts(language)[key]:
        texts[key] = text
    return {code: texts for code, texts in held.items() if texts}


def fault_words(key: str, wrong: tuple[str, str], strings: dict[str, str]) -> str:
    """Why a text is refused, in the language of the page, with the words between braces that it may hold."""
    kind, piece = wrong
    if kind == "long":
        return strings["texts_fault:long"].format(n=piece)
    if kind in ("word", "brace"):
        known = PLACEHOLDERS.get(key, ())
        return strings["texts_fault:word" if known else "texts_fault:none"].format(word=piece, words=", ".join("{" + word + "}" for word in known))
    return strings["texts_fault:lines"]


def example_html(settings: Settings, language: str) -> str:
    """The made-up question and the reminder with the texts of the settings for the language, each with its subject."""
    own, name = settings.message_texts.get(language), settings.buyer_name
    asked = sentences.question(_ITEMS, _ORDER, language, settings.ask_wait_working_days, name, plain=True, own=own)
    again = sentences.reminder(_ITEMS, _ORDER, language, [_DAYS[language]], name, own=own)
    parts = [f'<article class="ia-outgoing"><p class="ia-outgoing-to ia-both">{both(key)}</p><p class="ia-outgoing-subject">{escape(made[0])}</p>'
             f'<div class="ia-reply-text">{escape(made[1])}</div></article>' for key, made in (("texts_example", asked), ("texts_example_reminder", again))]
    return "".join(parts)


def build(gr, app, language, section, settings_tab, read: Callable, write: Callable) -> list:
    """Make the page inside the section "Uw regels" (see the module docstring); `read(strings)` and `write(build, strings)` are those of the
    settings tab. Returns the events of its saves."""
    first = STRINGS["nl"]
    fields: dict[str, object] = {}
    resets: dict[str, object] = {}

    def drawn(value: str, **more):
        return gr.HTML(value, apply_default_css=False, container=False, padding=False, js_on_load=None, **more)

    with gr.Column(elem_id="texts-page", min_width=0):
        as_filled = gr.State({})                     # what each field was filled with, by its key
        drawn(head_html())
        with gr.Row(elem_id="texts-top"):
            chosen = gr.Radio(choices=[(first[f"texts_language:{code}"], code) for code in LANGUAGES], value="nl", label=first["texts_language"],
                              elem_id="texts-language", elem_classes=["ia-seg"], min_width=0)
            note = gr.Markdown("", elem_id="texts-note", elem_classes=["answer"])
        with gr.Row(elem_id="texts-body"):
            with gr.Column(elem_id="texts-fields", elem_classes=["ia-fields"], min_width=0):
                for group, keys in GROUPS:
                    drawn(_in_both(f'<h3>{both(f"texts_group:{group}")}</h3><p class="ia-text">{both(f"texts_group_line:{group}")}</p>', "ia-texts-group"))
                    for key in keys:
                        with gr.Column(elem_classes=["ia-texts-field"], min_width=0):
                            fields[key] = gr.Textbox(label=first[f"texts_field:{key}"], lines=LINES.get(key, 1), max_lines=LINES.get(key, 1) + 3,
                                                     interactive=True, min_width=0, elem_id=f"texts-{key}")
                            resets[key] = gr.Button(first["ai_standard"], size="sm", visible=False, elem_id=f"texts-{key}-standard",
                                                    elem_classes=["ia-texts-standard"])
            with gr.Column(elem_id="texts-example", min_width=0):
                example = drawn("", elem_id="texts-example-shown")

    def toned(text: str, tone: str):
        return gr.update(value=text, elem_classes=["answer", "ia-answer", f"tone-{tone}"])

    def texts_shown(code: str | None, language_now: str) -> tuple:
        """The page opened, or another language of the messages chosen: every field as the settings have it, the presses at those with a text
        of the buyer, and the example."""
        code = code if code in LANGUAGES else "nl"
        settings, line = read(STRINGS[language_now])
        own, texts = settings.message_texts.get(code, {}), {key: text_of(settings, code, key) for key in KEYS}
        return (*texts.values(), *[gr.update(visible=key in own) for key in KEYS], example_html(settings, code),
                toned(line, "problem") if line is not None else gr.update(value=""), texts)

    def make_save(key: str, standard: bool):
        def text_saved(text: str | None, code: str, language_now: str, was: dict | None) -> tuple:
            """A field left, or its press "Standaardtekst": saved alone. Gives the field, its press, the example, the answer and what the
            fields are filled with now."""
            strings, was = STRINGS[language_now], was or {}
            code, wanted = code if code in LANGUAGES else "nl", "" if standard else cleaned(text)
            stays = (gr.update(),) * 3
            if not standard and wanted == was.get(key):
                return *stays, gr.update(), was
            before, line = read(strings)
            if line is not None:
                return *stays, toned(line, "problem"), was
            if wanted and (wrong := fault(key, wanted)) is not None:
                return *stays, toned(f"{strings[f'texts_field:{key}']}: {fault_words(key, wrong, strings)}", "problem"), was
            if with_text(before, code, key, wanted) == before.message_texts:              # the file says this already: an emptied field is filled again
                return text_of(before, code, key), *stays[1:], gr.update(), was | {key: text_of(before, code, key)}
            saved, refused, _ = write(lambda held: {"message_texts": with_text(held, code, key, wanted)}, strings)
            if saved is None:
                return *stays, toned(refused or strings["extra_refused_unreadable"], "problem"), was
            own, now = key in saved.message_texts.get(code, {}), text_of(saved, code, key)
            said = strings["texts_saved" if own else "texts_standard"].format(field=strings[f"texts_field:{key}"])
            return now, gr.update(visible=own), example_html(saved, code), toned(said, "done"), was | {key: now}
        return text_saved

    def language_opened(code: str | None, language_now: str) -> str:
        """The section opened for the first time: the language of the messages that the settings have."""
        return read(STRINGS[language_now])[0].language

    one = dict(concurrency_id="texts", concurrency_limit=1, show_progress="hidden")
    shown = dict(fn=texts_shown, inputs=[chosen, language], outputs=[*fields.values(), *resets.values(), example, note, as_filled], **one)
    app.load(language_opened, inputs=[chosen, language], outputs=chosen, show_progress="hidden").then(**shown)
    gr.on(triggers=[section.select, settings_tab.select], **shown)
    chosen.input(**shown)
    saves = []
    for key in KEYS:
        outputs = [fields[key], resets[key], example, note, as_filled]
        saves.append(fields[key].blur(make_save(key, False), inputs=[fields[key], chosen, language, as_filled], outputs=outputs, **one))
        saves.append(resets[key].click(make_save(key, True), inputs=[fields[key], chosen, language, as_filled], outputs=outputs, **one))
    return saves

