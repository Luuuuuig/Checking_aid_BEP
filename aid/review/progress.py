"""Which parts of the review page show that a press is at work (package P32).

The page library (Gradio) keeps a loading status for every component that a listener names as an output. At each step of a press it writes
that status again to every one of them, and finds each by a search through the whole page, also for a listener that hides its animation
(show_progress="hidden"). This page has some four hundred listeners with up to forty outputs each. On a practice page with 22 cases,
opening a case therefore cost the browser 3.2 seconds of computing and closing one 5.3 seconds, where 0.7 and 1.0 are left when the
statuses are followed only where they show.

A listener that names its parts (show_progress_on) is followed on those alone, and on none for an empty list. where_waited names them for
every listener of the built page that names none itself:

- none for a listener that hides its animation: it showed nothing before either;
- for a press of the buyer (a button, a field that is confirmed, a choice, a file or a name that is chosen) at most two: the first text
  among its outputs, where the answer stands, and the first part with content (a table, a list, a field);
- none for what the page reads by itself: the load, a tab that is opened, the timer, the language switch and a step after another.

An error is told as before: the page library shows it in a message of its own, whatever a listener names.

The listeners of the points of a case are made each time a case is drawn, after the page was built: quiet does the same for a draw."""
import functools
from collections.abc import Callable

PRESSES = {"click", "submit", "upload", "input"}             # what a buyer does on a component of any kind
CHOICES = ("File", "Dropdown")                               # the components whose change is a choice of the buyer
FRAMES = ("State", "Tab", "Tabs", "Row", "Column", "Accordion", "Group", "Button", "Timer")      # parts that cannot show an animation
PARTS = 2                                                    # the most parts that show one press


def _kind(block) -> str:
    return type(block).__name__


def _pressed(blocks: dict, targets) -> bool:
    """Whether the listener answers a press of the buyer, by the (component id, event) pairs it is bound to."""
    return any(event in PRESSES or (event == "change" and _kind(blocks.get(source)) in CHOICES) or (
        event == "select" and source in blocks and _kind(blocks[source]) not in ("Tab", "Tabs")) for source, event in targets)


def _parts(outputs) -> list:
    """The parts that show the press: the first text of the outputs and the first other part with content."""
    text = next((block for block in outputs if _kind(block) == "Markdown"), None)
    content = next((block for block in outputs if _kind(block) != "Markdown" and _kind(block) not in FRAMES), None)
    return [block for block in (text, content) if block is not None][:PARTS]


def where_waited(app) -> None:
    """Name the parts that show progress for every listener of the built page `app` that names none (see the module docstring)."""
    for fn in app.fns.values():
        if fn.show_progress_on is None:
            fn.show_progress_on = _parts(fn.outputs) if fn.show_progress != "hidden" and _pressed(app.blocks, fn.targets) else []


def quiet(draw: Callable) -> Callable:
    """The function of a gr.render whose listeners name no part that shows progress when they hide their animation. A listener that names
    its own parts, or that shows its animation, stays as it was bound. Outside a render (a test that calls it) it is the draw itself."""
    @functools.wraps(draw)
    def drawn(*args, **kwargs):
        from gradio.context import LocalContext
        result = draw(*args, **kwargs)
        config, renderable = LocalContext.blocks_config.get(None), LocalContext.renderable.get(None)
        if config is not None and renderable is not None:
            for fn in config.fns.values():
                if fn.rendered_in is renderable and fn.show_progress == "hidden" and fn.show_progress_on is None:
                    fn.show_progress_on = []
        return result
    return drawn
