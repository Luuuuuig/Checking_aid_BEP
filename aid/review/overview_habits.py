"""The suggestions for a fixed rule on the tab "Overzicht" of the review page, a view of their own (aid/review/overview_tab.py builds it):
what the buyer kept deciding the same way (aid/review/habits.py), each as a sentence with "Ja" and "Nee, blijf het vragen" beside it, at
most MOST at once. It takes `gr` as a parameter, as the other tabs of the page do, and imports no page library itself.

What is drawn. Nothing while habits.habits gives no suggestion, and the list at the left then has no row for them (it shows the number that
the part gives as data-count). Otherwise the title, under it one line on what they are, or the answer of the last press in its place, and
the sentences; the next ones come once the ones shown are answered. After the last answer the view stays until the tab is read again. The
suggestions are read after the two lists of the tab, in an event of their own, so that the lists do not wait for them; never when the page
is built or loaded. A read that fails is one line under the title.

The presses. "Ja" writes the supplier into the one setting of the rule (habits.accept, which writes nothing else) and the page uses it at
once; "Nee" notes the refusal (habits.decline, one line under the cases root) and the suggestion stays away for six months. A press sends
the key of the suggestion, which is checked against the ones shown: any other does nothing. The answer is one sentence under the title,
which takes the focus, so that a second Enter answers no other suggestion. The language switch draws what is shown again, the answer
included.
"""
from html import escape
from pathlib import Path

from aid.review import habits, layout, overview
from aid.review.i18n import STRINGS

MOST = 3                                         # the suggestions shown at once
_SAID = {"saved": "settings_buyer_saved", "unchanged": "settings_buyer_unchanged", "failed": "help_unavailable"}     # the answer of "Ja"


def unread() -> dict:
    """The state before the suggestions were read: nothing shown, no answer, no read that failed."""
    return {"read": False, "shown": [], "said": None, "failed": None}


def batch(found: list, shown: list[str]) -> list:
    """The suggestions to show: the ones shown already that still stand, else the first MOST (see the module docstring)."""
    kept = [habit for habit in found if habit.key in shown]
    return kept or found[:MOST]


def part_html(language: str, found: list, said: list | None = None, failed: str | None = None) -> str:
    """The part as the page draws it: the title, the answer of the last press (`said`: the key of its words, the class of an error,
    whether it was refused) or what the suggestions are, and each suggestion with its two buttons, or the line of a read that failed; ""
    when there is nothing to say."""
    if not found and said is None and failed is None:
        return ""
    strings = STRINGS[language]
    state = f'<p class="ia-state"><span>{escape(strings["overview_habits_state"])}</span></p>' if found else ""
    if said is not None:
        key, code, refused = said
        tone = "problem" if refused else "done"
        state = f'<p class="ia-state tone-{tone}" role="status"><span>{escape(strings[key].format(code=code))}</span></p>'      # its sign: the style
    inside = layout.head(f'<span tabindex="-1" data-focus="title">{escape(strings["figures_habits_title"])}</span>', state)
    if failed is not None:
        inside += overview.failed_line(language, failed)
    items = "".join(_item(habit, strings) for habit in found)
    if items:
        inside += f'<ul class="ia-fig-habit-list">{items}</ul>'
    count = len(found) if found else "?" if failed is not None else ""
    return f'<div class="ia-ov ia-ov-habits" data-part="habits" data-count="{count}">{inside}</div>'


def _item(habit, strings: dict) -> str:
    key = escape(habit.key, quote=True)
    buttons = "".join(f'<button type="button" class="ia-btn{kind} ia-ov-button" data-act="{act}" data-key="{key}" '
                      f'data-focus-after="title">{escape(words)}</button>'
                      for act, kind, words in (("yes", "", habits.yes_label(habit, strings)), ("no", " is-quiet", habits.no_label(strings))))
    return (f'<li class="ia-fig-habit" data-habit="{key}"><p>{habits._days(escape(habits.sentence(habit, strings)))}</p>'
            f'<div class="ia-end">{buttons}</div></li>')


def build(gr, language, live, tab, cases_root: Path, after) -> None:
    """The suggestions, with their events. `live` gives the Deps as they are now, `tab.file` is the settings file that "Ja" writes,
    `cases_root` holds the cases and the refusals, and `after` is the event of the two lists after which the suggestions are read."""
    cases = Path(cases_root)

    def read_now() -> tuple:
        """The Deps as they are now and the suggestions they give."""
        deps = live.now()
        return deps, habits.habits(cases, deps.settings, deps.clock())

    def drawn(language_now: str, st: dict, found: list) -> tuple:
        """The part with these suggestions, shown while there is something to say, and the state with their keys."""
        markup = part_html(language_now, found, st["said"], st["failed"])
        return gr.update(value=markup, visible=bool(markup)), {**st, "shown": [habit.key for habit in found]}

    def standing(st: dict) -> tuple[list, str | None]:
        """The suggestions to show now, and the class of the error when they cannot be read."""
        try:
            return batch(read_now()[1], st["shown"]), None
        except Exception as error:
            return [], type(error).__name__

    def overview_habits_read(language_now: str, st: dict | None) -> tuple:
        """The tab selected or "Lijst vernieuwen" pressed, after the lists: the suggestions as they stand, without an answer."""
        st = {**unread(), **(st or {}), "read": True, "said": None}
        found, st["failed"] = standing(st)
        return drawn(language_now, st, found)

    def overview_habits_pressed(language_now: str, st: dict | None, evt: gr.EventData) -> tuple:
        """"Ja" or "Nee" of a suggestion (see "The presses" in the module docstring): the part drawn again with the answer."""
        st = {**unread(), **(st or {})}
        data = getattr(evt, "_data", None)
        data = data if isinstance(data, dict) else {}
        act, key = data.get("act"), data.get("key")
        if act not in ("yes", "no") or not isinstance(key, str) or key not in st["shown"]:
            return gr.update(), st
        try:
            deps, found = read_now()
            habit = habits.find(found, key)
            if habit is None:                                                 # answered meanwhile, on this PC
                st["said"] = ["overview_habits_gone", "", True]
            elif act == "yes":
                saved = habits.accept(tab.file, habit)
                if saved.settings is not None:
                    live.take(saved.settings)                                 # the page's own actions use the rule at once
                st["said"] = [_SAID.get(saved.status, _SAID["failed"]), "", saved.status == "failed"]
            else:
                habits.decline(cases, habit, deps.clock())
                st["said"] = ["figures_habit_declined", "", False]
        except Exception as error:
            st["said"] = ["settings_failed", type(error).__name__, True]
        found, st["failed"] = standing(st)
        return drawn(language_now, st, found)

    def overview_habits_relabel(language_now: str, st: dict | None):
        """The language switched: what is shown drawn again in it; a part not read yet, or with nothing to say, stays as it is."""
        st = {**unread(), **(st or {})}
        if not st["read"]:
            return gr.update()
        found, failed = standing(st) if st["shown"] and st["failed"] is None else ([], st["failed"])
        markup = part_html(language_now, [habit for habit in found if habit.key in st["shown"]], st["said"], failed)       # no new ones
        return gr.update(value=markup) if markup else gr.update()

    box = gr.HTML("", elem_id="overview-habits-list", elem_classes=["ia-ov-through"], apply_default_css=False, container=False, padding=False,
                  js_on_load=overview.SCRIPT, visible=False)
    state = gr.State(unread())
    after.then(overview_habits_read, inputs=[language, state], outputs=[box, state], show_progress="hidden")
    box.click(overview_habits_pressed, inputs=[language, state], outputs=[box, state], show_progress="hidden")
    language.change(overview_habits_relabel, inputs=[language, state], outputs=box, show_progress="hidden", queue=False)
