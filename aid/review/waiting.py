"""What the buyer typed or ticked on the settings tab and did not save, kept while the page fills the tab again.

The page fills the forms of the settings tab from the settings file when it loads and each time the buyer comes back to the tab from
another one of the bar, so that a form never shows an older file. That fill also wrote over what was typed and not saved. So the page
notes here which fields of which form wait for a save and what they hold: the handlers of a typed letter and of a tick write it, the fill
leaves the fields that wait as they are and gives every other field what the file says, and a save, "Ongedaan maken", "Sluiten" and
"Verwijderen" take it away.

The notes are of one open page, by the name that the page library gives each page it serves (its session), so that two windows never see
each other's fields and a page loaded anew starts from the file. They stand in the memory of the server only: nothing here writes a
file. A handler called without a page, as a test calls it, has no notes and keeps none."""
from collections import OrderedDict
from collections.abc import Mapping
from threading import Lock

PAGES = 50                                       # the open pages of which notes are kept; the page unused longest goes first


def page_now() -> str | None:
    """The open page whose event a handler answers now, by the name of its session; None outside an event of a page."""
    from gradio.context import LocalContext
    return getattr(LocalContext.request.get(None), "session_hash", None)


def _same(one, other) -> bool:
    """Whether two values of a field say the same: a space around a text is no difference, and nothing is an empty text."""
    one, other = ("" if value is None else value.strip() if isinstance(value, str) else value for value in (one, other))
    return one == other


class Waiting:
    """The notes of every open page: of each form by its name what waits for a save, {field: what it holds}, and of a form whose fill does
    not stand in a state of the page also what it was filled with."""

    def __init__(self) -> None:
        self._pages: OrderedDict[str, dict[str, dict]] = OrderedDict()
        self._lock = Lock()

    def keep(self, form: str, fields: Mapping) -> dict:
        """These fields of the form wait, with what they hold, and no other; none for an empty mapping. Returns them."""
        page, fields = page_now(), dict(fields)
        with self._lock:
            if page is None:
                return fields
            notes = self._pages.setdefault(page, {})
            self._pages.move_to_end(page)
            while len(self._pages) > PAGES:
                self._pages.popitem(last=False)
            notes[form] = fields
        return fields

    def of(self, form: str) -> dict:
        """The fields of the form that wait on this page, with what they hold."""
        with self._lock:
            return dict(self._pages.get(page_now() or "", {}).get(form, {}))

    def filled(self, form: str, fields: Mapping) -> None:
        """The form was filled from the settings file: what the file says of each of its fields, by which `typed` tells what waits."""
        self.keep(f"{form}, filled", fields)

    def typed(self, form: str, fields: Mapping) -> dict:
        """The form as it stands after a letter or a choice: the fields wait that differ from what the form was filled with. A form of
        which the page knows no fill has none. Returns the fields that wait."""
        file = self.of(f"{form}, filled")
        return self.keep(form, {field: value for field, value in fields.items() if field in file and not _same(value, file[field])})


WAITING = Waiting()                              # the notes of the page that this process serves
