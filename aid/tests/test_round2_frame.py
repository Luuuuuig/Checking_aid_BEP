"""Tests of round 2 of the page redesign (plan of 4 December 2026): the anchors in aid/review/i18n.py under which each lane added its
words, and what is left of its frame (Task 1) after round 3, whose skeleton (aid/review/layout.py) took over the window, the bar and
the page tabs."""
import ast
from pathlib import Path

from aid.review import look, view_case

ANCHORS = ("frame", "review", "p25", "compact", "other")
REVIEW = Path(look.__file__).parent


def test_i18n_holds_a_round2_anchor_for_each_lane_in_each_language():
    """Under the comment "# round 2: <lane>" in each language block each lane of round 2 adds its words, after the words of round 1,
    so that lanes at work at the same time change different lines of i18n.py; five blank lines stand before each next anchor."""
    from aid.review import i18n
    lines = (REVIEW / "i18n.py").read_text(encoding="utf-8").splitlines()
    tree = ast.parse("\n".join(lines))
    [strings] = [node for node in tree.body if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", "") == "STRINGS"]
    blocks = {key.value: (value.lineno, value.end_lineno) for key, value in zip(strings.value.keys, strings.value.values)}
    assert set(blocks) == set(i18n.STRINGS) == {"nl", "en"}
    for language, (first, last) in blocks.items():
        found = [at for at in range(first, last) if lines[at - 1].strip().startswith("# round 2:")]
        assert [lines[at - 1].strip() for at in found] == [f"# round 2: {anchor}" for anchor in ANCHORS], language
        state = [at for at in range(first, last) if lines[at - 1].strip() == "# settings redesign: state"]
        assert len(state) == 1 and found[0] > state[0], language
        for one, two in zip(found, found[1:]):
            assert two - one >= 6 and all(not lines[at - 1].strip() for at in range(two - 5, two)), (language, one, two)


# --- Task 1: the frame and the narrow window ---

import re
from datetime import datetime

TIGHT, ONE_COLUMN = "(max-width: 1365.98px)", "(max-width: 859.98px)"


def _blocks(css: str) -> dict[str, list[tuple[str, dict[str, str]]]]:
    """The style rules of css without its comments, by the condition of the @media rule they stand in ("" for none), each as
    (its selector, its declarations by name), in their order."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    found: dict[str, list] = {}
    media, depth, head, start, last = "", 0, "", 0, 0
    for at, char in enumerate(css):
        if char == "{":
            head = " ".join(css[last:at].split())
            if head.startswith("@media"):
                media = head[len("@media"):].strip()
                last = at + 1
            else:
                start = at + 1
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0 and media and not css[last:at].strip():
                media = ""
            elif (depth == 1 and media) or (depth == 0 and not media):
                body = {}
                for part in filter(None, (piece.strip() for piece in css[start:at].split(";"))):
                    name, value = (piece.strip() for piece in part.split(":", 1))
                    body[name] = value
                found.setdefault(media, []).append((head, body))
            else:
                media = ""
            last = at + 1
    return found


def _selectors(head: str) -> list[str]:
    """The selectors of a selector list, split at its commas outside brackets (those of :is() and :has() stay in their selector)."""
    parts, depth, last = [], 0, 0
    for at, char in enumerate(head):
        depth += {"(": 1, ")": -1}.get(char, 0)
        if char == "," and not depth:
            parts.append(head[last:at].strip())
            last = at + 1
    return parts + [head[last:].strip()]


def _rule(css: str, selector: str, media: str = "") -> dict[str, str]:
    """The declarations of the rules whose selector list holds `selector`, in `media`, merged in their order."""
    merged: dict[str, str] = {}
    for head, body in _blocks(css).get(media, []):
        if selector in _selectors(head):
            merged |= body
    assert merged, (selector, media)
    return merged


def test_nothing_in_a_tab_is_squeezed_to_fit_the_window():
    """The page is one frame of the window's height (the skeleton of aid/review/layout.py): the page library's room round the page and
    its width of at most 1280 px are taken off, and the column of the open tab fills it. No part of a tab is squeezed to fit that
    height: a part whose content would be cut so (a fold, a list in a block that cuts off what overflows it) keeps its height, and the
    tab scrolls."""
    css = look.FRAME_CSS
    assert css.strip() and css in look.PAGE_CSS
    main = _rule(css, ".gradio-container > .main.app")
    assert (main["max-width"], main["padding"]) == ("none", "0")
    column = _rule(css, ".page-tabs > .tabitem > .column")
    assert (column["flex"], column["min-height"]) == ("1 1 auto", "0")
    assert _rule(css, ".page-tabs > .tabitem > .column > *")["flex-shrink"] == "0"      # nothing is squeezed to fit, and cut


def test_frame_css_defines_ia_scroll():
    """A class for a frame that scrolls inside itself (overflow: auto), where the head of a table stays at its top on a ground of its own."""
    css = look.FRAME_CSS
    scroll = _rule(css, ".ia-scroll")
    assert (scroll["overflow"], scroll["min-height"]) == ("auto", "0")
    head = _rule(css, ".ia-scroll thead th")
    assert (head["position"], head["top"], head["z-index"]) == ("sticky", "0", "1") and head["background"].startswith("var(--ia-")


def _assistant(**changes):
    from aid.review import status as aid_status
    mailbox = aid_status.Mailbox(state="off", connected_at=None, last_sync=None, saved=0, lapsed=None)
    launcher = aid_status.Launcher(running=False, since=None, starts=0, given_up=False)
    return aid_status.Assistant(last_pass=None, late=True, launcher=launcher, stopped=False, mailbox=mailbox, reader="parser",
                                copilot=None, refused=0, store_refused=False)._replace(**changes)


def _lines():
    from aid.review import status as aid_status
    at = datetime(2026, 12, 4, 9, 0)
    return [aid_status.CaseLine(f"case{n}", f"25010{n}", "S01", at, state, None)
            for n, state in enumerate(("review", "review", "failed", "waiting", "closed_itself"))]


def test_strip_counts_are_status_words_without_a_pill():
    """The strip, a carrier behind the start page of round 3: its counts are status words, each the icon of its tone (status_row's icons
    of aid/review/rows.py) and its words, and a problem of the assistant is a status word too. The words are those of today in both
    languages, escaped."""
    from aid.review import page, rows
    from aid.review import status as aid_status
    from aid.review.i18n import STRINGS
    for language in ("nl", "en"):
        words = STRINGS[language]
        strip = page._strip_html(_lines(), _assistant(), [aid_status.Problem("no_pass_ever")], datetime(2026, 12, 4, 9, 5), language)
        assert 'class="chip' not in strip and 'class="chips' not in strip
        for key, n, tone in (("chip:review", 2, "attention"), ("chip:failed", 1, "problem"), ("chip:waiting", 1, "waiting"),
                             ("chip:closed_itself", 1, "done")):
            assert (f'<span class="ia-strip-word tone-{tone}">{rows.ICONS[tone]}<span>{words[key].format(n=n)}</span></span>'
                    in strip), (language, key)
        problem = words["problem:no_pass_ever"]
        assert f'<span class="ia-strip-word ia-strip-problem tone-problem">{rows.ICONS["problem"]}<span>{problem}</span></span>' in strip
        assert strip.index(words["chip:closed_itself"].format(n=1)) < strip.index(problem)
    tricky = page._strip_html([], None, [], datetime(2026, 12, 4, 9, 5), "nl", service="<b>&")
    assert "<b>" not in tricky


def test_strip_meta_has_its_own_element():
    """The strip's last line (the runner's last pass, the mailbox, the reader and the time it was read) stands in an element of its
    own, #review-strip-meta, after the status words, from which the foot of the case list reads it (cases_foot_shown); without the
    assistant (a public share link) there is none."""
    from aid.review import page
    from aid.review.i18n import STRINGS
    for language in ("nl", "en"):
        words = STRINGS[language]
        strip = page._strip_html(_lines(), _assistant(), [], datetime(2026, 12, 4, 9, 5), language)
        meta = re.findall(r'<div class="meta" id="review-strip-meta">([^<]*)</div>', strip)
        assert meta == [" · ".join((words["strip_mailbox:off"], words["strip_reader:parser"], words["strip_updated"].format(time="09:05")))]
        assert strip.count('id="review-strip-meta"') == 1 and strip.index("ia-strip-word") < strip.index("review-strip-meta")
    assert "review-strip-meta" not in page._strip_html(_lines(), None, [], datetime(2026, 12, 4, 9, 5), "nl")


def test_narrow_rules_put_beoordelen_in_one_column_under_860px():
    """Design section 9, with the frame of a case as the last look at the page chose it: from 860 px the documents and the points stand beside
    each other (test_view_case.py), below it, and so at 200 percent zoom, Beoordelen is one column: the case list, laid out by
    aid/review/view_start.py, the decisions, which the buyer comes for, and the documents after them: the work row a column, each part the
    full width, the decision panel no frame of its own (the page scrolls), and "Zaak afsluiten" (#review-close) sticky at the
    window's foot on the panel's ground. The list of the settings, and the width of the decision panel beside the documents, are laid
    out by the skeleton of round 3 (aid/review/layout.py, held by test_layout.py), and by no rule of the frame or of the list's own
    rows. A rule inside @media names no root, as the page library keeps only its own prefixed copy there."""
    css, case = look.FRAME_CSS, view_case.CSS
    assert "#settings-sections" not in css and "grid-template-columns" not in look.RAIL_CSS
    work = _rule(case, "#review-work:has(#review-case)", ONE_COLUMN)
    assert (work["flex-direction"], work["flex-wrap"]) == ("column", "nowrap")
    assert {_rule(case, part, ONE_COLUMN)["flex"] for part in ("#review-docs", "#review-case")} == {"none"}
    orders = {part: _rule(case, part, ONE_COLUMN).get("order", "0") for part in ("#review-case", "#review-work:has(#review-case) > #review-docs", "#review-close")}
    assert list(orders.values()) == ["0", "1", "2"]                                  # the points, the documents, the foot under both
    assert _rule(case, "#review-panel:has(#review-case)", ONE_COLUMN) == {"display": "contents"}
    assert _rule(case, "#review-case", ONE_COLUMN)["overflow"] == "visible"
    close = _rule(case, "#review-close", ONE_COLUMN)
    assert (close["position"], close["bottom"], close["z-index"]) == ("sticky", "0", "var(--layer-5)")      # over the labels, as the save bars
    ground = _rule(case, "#review-close")
    assert (ground["background"], ground["border-top"]) == ("var(--ia-surface)", "1px solid var(--ia-hair)")
    for head, _ in _blocks(case)[ONE_COLUMN]:
        assert not head.startswith((".gradio-container", ":root", "html", "body")), head


def test_frame_css_keeps_the_bans():
    """The bans of PAGE_CSS (round 1) hold for the frame: no hex colour, no !important, no overflow: hidden, no clip-path, no
    prefers-color-scheme and nothing fetched; every colour, ground, edge colour and shadow is a style variable (or none or
    transparent), so that each look restyles it; and the only rules that name the page library's container are the one that takes
    its room and width off and the container's own, which keeps cutting off only what overflows sideways."""
    css = look.FRAME_CSS
    assert css.strip() and css in look.PAGE_CSS
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", re.sub(r"#[a-z][\w-]*", "", css))
    for banned in ("!important", "overflow: hidden", "clip-path", "prefers-color-scheme", "http", "url(", "rgb(", "rgba(", "@import",
                   "hsl("):
        assert banned not in css, banned
    for media, rules in _blocks(css).items():
        for head, body in rules:
            for name, value in body.items():
                if name in ("color", "background", "background-color", "border-color", "outline-color"):
                    assert value.startswith("var(--ia-") or value in ("none", "transparent", "inherit"), (head, name, value)
                if name == "box-shadow":                     # lengths, inset and the colour as a variable
                    assert not re.sub(r"var\(--ia-[\w-]+\)|-?\d+(px)?|inset|,|\s", "", value) or value == "none", (head, value)
                if name == "border-radius":
                    assert value.startswith("var(--ia-radius") or value == "0", (head, value)
            if head.startswith(".gradio-container"):
                assert (media, head) in (("", ".gradio-container > .main.app"), ("", ".gradio-container")), head
                assert head != ".gradio-container" or body == {"overflow-x": "clip", "overflow-y": "visible"}


def test_focus_stays_clear_of_the_close_bar_under_860px():
    """Under 860 px, and so at 200 percent zoom, "Zaak afsluiten" (#review-close) is sticky at the window's foot, 49 px high.
    A control that takes the keyboard's focus is scrolled into view with 60 px of room under it, so that the bar never covers it
    (WCAG 2.2, 2.4.11, focus not obscured); only on the tab that holds the bar, and by a rule that names no root. The page library
    copies a rule inside @media with its selector list split at every comma, also one inside brackets (prefix_css of its
    frontend), so no selector there holds a comma inside brackets, as in :is(input, button): the copy would be dropped."""
    for control in ("input", "button", "textarea", "select", "a", "[tabindex]"):
        assert _rule(view_case.CSS, f".tabitem:has(#review-close) {control}", ONE_COLUMN) == {"scroll-margin-bottom": "60px"}, control
    for media, rules in [*_blocks(look.FRAME_CSS).items(), *_blocks(view_case.CSS).items()]:
        for head, _ in rules:
            assert all("," not in piece for piece in re.findall(r"\(([^()]*)\)", head)), (media, head)
