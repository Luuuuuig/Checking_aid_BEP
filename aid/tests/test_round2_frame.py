"""Tests of round 2 of the page redesign (plan of 4 December 2026): first those of its foundation (Task 0), the empty constants of
aid/review/look.py into which each lane of round 2 writes its style rules, joined into PAGE_CSS after those of round 1, and the
anchors in aid/review/i18n.py under which each lane adds its words; then those of the frame (Task 1)."""
import ast
from pathlib import Path

from aid.review import look

ROUND1 = ("IA_TOKENS_CSS", "RAIL_CSS", "RULES_CSS", "SUPPLIERS_CSS", "MAILBOX_CSS", "EXACT_CSS", "STATE_CSS")
LANES = ("FRAME_CSS", "REVIEW_CSS", "COMPACT_CSS", "OTHER_CSS")
ANCHORS = ("frame", "review", "p25", "compact", "other")
REVIEW = Path(look.__file__).parent


def _names(node) -> list[str]:
    if isinstance(node, ast.BinOp):
        return _names(node.left) + _names(node.right)
    return [node.id] if isinstance(node, ast.Name) else ["?"]


def test_page_css_holds_the_round2_constants_in_order():
    """PAGE_CSS includes the constants of round 1 and then the constant of each lane of round 2, in the order of the plan, joined
    by one "PAGE_CSS +=" of their own after that of round 1; each lane's constant is a string defined in a block of its own after
    STATE_CSS, under a comment that names its lane, at least five unchanged lines from the next, so that two lanes at work at the
    same time change different lines of look.py."""
    assert all(isinstance(getattr(look, name), str) for name in LANES)
    joined = "".join(getattr(look, name) for name in ROUND1 + LANES)
    assert (joined + look.BUYER_WORKSPACE_CSS + look.OVERVIEW_CSS) in look.PAGE_CSS            # the blocks of later builds follow it
    source = (REVIEW / "look.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    lines = source.splitlines()
    where = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            where.setdefault(node.targets[0].id, (node.lineno, node.end_lineno))
    assert [name for name in where if name in LANES] == list(LANES)
    assert where["FRAME_CSS"][0] > where["STATE_CSS"][1]
    for name in LANES:
        above = lines[where[name][0] - 2]
        assert above.startswith("#") and "lane" in above.lower() and "round 2" in above.lower(), (name, above)
    for before, after in zip(LANES, LANES[1:]):
        assert where[after][0] - 1 - where[before][1] >= 5, (before, after)
    joins = [node for node in tree.body if isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name)
             and node.target.id == "PAGE_CSS"]
    assert [_names(node.value) for node in joins][:2] == [list(ROUND1), [*LANES, "BUYER_WORKSPACE_CSS", "OVERVIEW_CSS"]]
    assert joins[1].lineno > where["OTHER_CSS"][1] > joins[0].lineno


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

TIGHT, NARROW, ONE_COLUMN = "(max-width: 1365.98px)", "(max-width: 1279.98px)", "(max-width: 1099.98px)"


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


def test_frame_css_gives_the_page_the_window_height():
    """Design section 5: the page is one frame of the window's height. The page library's room above, under and beside the page and
    its width of at most 1280 px are taken off, so that the bar of 56 px stands at the top of the window and the work area runs to
    its foot; the content of a tab is the window's height less the bar's (calc(100vh - 56px)), the column of the tab fills it, and
    on Beoordelen the strip is one line of 44 px. No part of a tab is squeezed to fit that height: a part whose content would be
    cut so (a fold, a list in a block that cuts off what overflows it) keeps its height, and a tab that is still higher runs on
    under the window, as before. Below 1280 px, where the page tabs take a row of their own under the bar, the tab's
    content takes what the bar and that row leave of the window; below 1100 px the page may scroll, so the content is as high as it
    is."""
    css = look.FRAME_CSS
    assert css.strip() and css in look.PAGE_CSS
    main = _rule(css, ".gradio-container > .main.app")
    assert (main["max-width"], main["padding"]) == ("none", "0 24px")
    item = _rule(css, ".page-tabs > .tabitem")
    assert (item["box-sizing"], item["height"], item["min-height"]) == ("border-box", "calc(100vh - 56px)", "0")
    column = _rule(css, ".page-tabs > .tabitem > .column")
    assert (column["flex"], column["min-height"]) == ("1 1 auto", "0")
    assert _rule(css, ".page-tabs > .tabitem > .column > *")["flex-shrink"] == "0"      # nothing is squeezed to fit, and cut
    assert _rule(css, "#review-strip-row")["min-height"] == "44px"
    band = _rule(css, ".column:has(> #page-head)", NARROW)
    assert band["height"] == "100vh"
    tabs = _rule(css, ".page-tabs", NARROW)
    assert (tabs["display"], tabs["flex-direction"], tabs["flex"], tabs["min-height"]) == ("flex", "column", "1 1 0", "0")
    assert (_rule(css, ".page-tabs > .tabitem", NARROW)["height"], _rule(css, ".page-tabs > .tabitem", NARROW)["flex"]) == ("auto", "1 1 0")
    assert _rule(css, ".column:has(> #page-head)", ONE_COLUMN)["height"] == "auto"
    loose = _rule(css, ".page-tabs > .tabitem", ONE_COLUMN)
    assert (loose["height"], loose["flex"]) == ("auto", "none")


def test_frame_css_defines_ia_scroll_and_ia_fade():
    """Two classes that a later lane gives to a frame: ia-scroll, a frame that scrolls inside itself (overflow: auto, and the head
    of a table in it stays at its top on a ground of its own), and ia-fade, a frame that runs on and fades out over its last 28 px
    (a CSS mask, in both spellings Chromium reads), with as much room under its last line, so that the last line reads whole once
    the frame is scrolled to its end."""
    css = look.FRAME_CSS
    scroll = _rule(css, ".ia-scroll")
    assert (scroll["overflow"], scroll["min-height"]) == ("auto", "0")
    head = _rule(css, ".ia-scroll thead th")
    assert (head["position"], head["top"], head["z-index"]) == ("sticky", "0", "1") and head["background"].startswith("var(--ia-")
    fade = _rule(css, ".ia-fade")
    mask = "linear-gradient(to bottom, var(--ia-ink) calc(100% - 28px), transparent)"
    assert (fade["mask-image"], fade["-webkit-mask-image"], fade["padding-bottom"]) == (mask, mask, "28px")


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
    """Design sections 5 and 6: the strip's counts are status words, each the icon of its tone (status_row's icons of
    aid/review/rows.py) and its words, with no filled pill around it; a problem of the assistant is a status word too and keeps its
    tint. The words are those of today in both languages, escaped, and no chip of today is left on the strip."""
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
    css = look.FRAME_CSS
    word = _rule(css, "#review-strip .ia-strip-word")
    assert (word["background"], word["color"], word["white-space"]) == ("none", "var(--ia-ink)", "nowrap")
    for tone in ("attention", "problem", "waiting", "done"):
        assert _rule(css, f"#review-strip .ia-strip-word.tone-{tone} .ia-icon")["color"] == f"var(--ia-{tone})"
    problem = _rule(css, "#review-strip .ia-strip-word.ia-strip-problem")
    assert (problem["color"], problem["background"]) == ("var(--ia-problem)", "var(--ia-problem-tint)")
    action = _rule(css, "#review-strip-action")                 # a quiet button in the colour of a link of each look
    assert (action["background"], action["border-color"], action["color"]) == ("none", "transparent", "var(--ia-ring)")
    assert _rule(css, "#review-strip-action:hover")["color"] == "var(--ia-ring)"


def test_strip_meta_has_its_own_element():
    """The strip's last line (the runner's last pass, the mailbox, the reader and the time it was read) stands in an element of its
    own, #review-strip-meta, after the status words, which the lane of Beoordelen places at the foot of the case list; without the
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
    meta = _rule(look.FRAME_CSS, "#review-strip #review-strip-meta")
    assert meta["color"] == "var(--ia-muted)" and meta["flex-basis"] == "100%"


def test_narrow_rules_put_beoordelen_in_one_column_under_1100px():
    """Design section 9. Below 1366 px, and so in a window of 1280 x 720 ("as at 1366, a little tighter"), the decision panel is
    360 px and the settings' rail 240 px (round 1's rule, in a block of the same width, which the frame leaves as it is); the plan's
    "max-width: 1279px" for the panel would leave a window of 1280 px out, and the design wins. The block of the one column comes
    after it, so that its rule for the panel wins below 1100 px.
    Below 1100 px, and so at 200 percent zoom, Beoordelen is one column in reading order (the case list, the documents, the
    decisions, as they stand in the page): the work row a column, each part the full width, the case list one row that scrolls
    sideways, the decision panel no frame of its own (the page scrolls), and "Zaak afsluiten" (#review-close) sticky at the window's
    foot on the panel's ground. A rule inside @media names no root, as the page library keeps only its own prefixed copy there."""
    css = look.FRAME_CSS
    panel = _rule(css, "#review-panel", TIGHT)
    assert (panel["flex"], panel["width"], panel["max-width"]) == ("0 0 360px", "360px", "360px")
    assert all("#review-panel" not in head for head, _ in _blocks(css).get(NARROW, []))
    assert css.index(f"@media {TIGHT}") < css.index(f"@media {ONE_COLUMN}")
    # the settings' rail is round 1's, 240 px under 1366 px and one row under 1100 px (RAIL_CSS); the frame leaves it, since a rule
    # of its own here, after round 1's, would undo the row under 1100 px
    assert _rule(look.RAIL_CSS, "#settings-sections", "(max-width: 1365.98px)")["grid-template-columns"] == "240px minmax(0, 1fr)"
    assert _rule(look.RAIL_CSS, "#settings-sections", ONE_COLUMN)["grid-template-columns"] == "minmax(0, 1fr)"
    assert "#settings-sections" not in css
    work = _rule(css, "#review-work", ONE_COLUMN)
    assert (work["flex-direction"], work["flex-wrap"]) == ("column", "nowrap")
    for part in ("#review-cases", "#review-docs", "#review-panel"):
        whole = _rule(css, part, ONE_COLUMN)
        assert (whole["flex"], whole["width"], whole["max-width"]) == ("none", "100%", "none"), part
        assert "order" not in whole, part                    # the reading order is the order of the page
    cases = _rule(css, "#review-case-list .wrap", ONE_COLUMN)
    assert (cases["flex-direction"], cases["flex-wrap"], cases["overflow-x"]) == ("row", "nowrap", "auto")
    assert _rule(css, "#review-case-list .wrap > label", ONE_COLUMN)["flex"] == "none"
    unframed = _rule(css, "#review-panel", ONE_COLUMN)
    assert (unframed["overflow"], unframed["height"], unframed["max-height"]) == ("visible", "auto", "none")
    close = _rule(css, "#review-close", ONE_COLUMN)
    assert (close["position"], close["bottom"], close["background"]) == ("sticky", "0", "var(--ia-surface)")
    assert close["z-index"] == "var(--layer-5)" and close["box-shadow"] == "0 -1px 0 var(--ia-line)"      # over the labels, as the save bars
    for media in (TIGHT, NARROW, ONE_COLUMN):
        for head, _ in _blocks(css)[media]:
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


def test_strip_row_is_a_band_with_a_hairline_in_every_look():
    """Design sections 5 and 6 and the pictures of Beoordelen: the strip is a plain band with one hairline under it, no card (no
    edge all round, no corner, no shadow, no ground of its own), in every look. Round 1 drew the strip's row as a card (today's rule
    of the cards, in aid/review/look.py) and each new look repaints that card (or, in Grootboek, flattens it) under its root
    (:root[data-look=...], one pseudo-class and one attribute before the id); the frame's rule names the row by two ids (the row and
    the strip in it), so that it outranks those in each look without naming a root."""
    from aid.review import looks
    css = look.FRAME_CSS
    band = _rule(css, "#review-strip-row:has(#review-strip)")
    assert (band["background"], band["border"], band["border-radius"]) == ("none", "0", "0")
    assert band["box-shadow"] == "inset 0 -1px 0 var(--ia-line)"
    assert "#" not in looks._scope(looks.LOOKS)                 # a look's root adds no id, so two ids outrank it
    assert "#review-strip-row" in looks.LOOK_CSS                # the card the looks repaint, which this rule takes off


def test_focus_stays_clear_of_the_close_bar_under_1100px():
    """Under 1100 px, and so at 200 percent zoom, "Zaak afsluiten" (#review-close) is sticky at the window's foot, about 60 px high.
    A control that takes the keyboard's focus is scrolled into view with 80 px of room under it, so that the bar never covers it
    (WCAG 2.2, 2.4.11, focus not obscured); only on the tab that holds the bar, and by a rule that names no root. The page library
    copies a rule inside @media with its selector list split at every comma, also one inside brackets (prefix_css of its
    frontend), so no selector there holds a comma inside brackets, as in :is(input, button): the copy would be dropped."""
    css = look.FRAME_CSS
    for control in ("input", "button", "textarea", "select", "a", "[tabindex]"):
        assert _rule(css, f".tabitem:has(#review-close) {control}", ONE_COLUMN) == {"scroll-margin-bottom": "80px"}, control
    for media, rules in _blocks(css).items():
        for head, _ in rules:
            assert all("," not in piece for piece in re.findall(r"\(([^()]*)\)", head)), (media, head)
