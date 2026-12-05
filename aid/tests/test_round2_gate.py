"""The repairs of round 2's gate (plan of 4 December 2026, Task 6, step 3): what the two gate readers found on the merged page,
each pinned here before its repair."""

from aid.review import look
from aid.review.i18n import STRINGS
from aid.tests.test_round2_frame import ONE_COLUMN, _rule


def test_at_200_percent_the_close_bar_is_one_low_line_and_the_strip_one_row():
    """Gate reader 1, must-fix: at 200 percent zoom (a window of 683 x 384) the sticky foot of the decision panel was 98 px high,
    a quarter of the window, and on the first view of a case it covered the whole case list; the strip above took three lines.
    Below 1100 px the close bar is one low line: the button beside the line of what is left, which wraps under it only when it
    must, with 6 px of padding and a button of 36 px; and the strip is one row that scrolls sideways, its words and its problem
    on one line, the button "Stand van de assistent openen" beside them. The rules name the panel and the bar by two ids, so that
    they outrank the bar's own rule of the wide window."""
    css = look.REVIEW_CSS
    bar = _rule(css, "#review-panel #review-close", ONE_COLUMN)
    assert (bar["flex-direction"], bar["flex-wrap"], bar["align-items"]) == ("row", "wrap", "center")
    assert bar["padding"] == "6px 12px"
    buttons = _rule(css, "#review-panel #review-close > .row:first-child", ONE_COLUMN)
    assert (buttons["flex"], buttons["width"]) == ("none", "auto")
    assert _rule(css, "#review-panel #review-close > .row > button", ONE_COLUMN)["min-height"] == "36px"
    left = _rule(css, "#review-panel #review-left", ONE_COLUMN)
    assert (left["flex"], left["min-width"]) == ("1 1 160px", "0")
    answer = _rule(css, "#review-panel #review-answer-row", ONE_COLUMN)
    assert answer["flex-basis"] == "100%"                    # the answer of a close takes its own line
    frame = look.FRAME_CSS
    row = _rule(frame, "#review-strip-row", ONE_COLUMN)
    assert (row["flex-wrap"], row["min-height"]) == ("nowrap", "0")
    strip = _rule(frame, "#review-strip", ONE_COLUMN)
    assert (strip["flex"], strip["min-width"]) == ("1 1 0", "0")
    # the page library keeps a block from scrolling by a style of its own, so the strip's inner box scrolls
    assert _rule(frame, "#review-strip > .html-container", ONE_COLUMN)["overflow-x"] == "auto"
    for part in ("#review-strip .strip", "#review-strip .ia-strip-words"):
        assert _rule(frame, part, ONE_COLUMN)["flex-wrap"] == "nowrap", part
    assert _rule(frame, "#review-strip .ia-strip-word.ia-strip-problem", ONE_COLUMN)["white-space"] == "nowrap"


TIGHT = "(max-width: 1365.98px)"
SECTIONS = "#settings-sections#settings-sections"


def test_at_1280_x_720_the_rules_and_the_overview_of_exact_end_in_the_window():
    """Gate reader 1, should-fix: at 1280 x 720 the overview of "Koppeling met Exact" was 744 to 748 px high, and "Uw regels" in
    English 728 to 730 px, while design section 9 asks for a window of 1280 x 720 "as at 1366, a little tighter". The rule rows
    that ran on were those whose help wrapped to three lines (the name under the messages, the time of the digest): below 1366 px
    the column of the unit gives 56 px to the help (236 px label, 84 px field, 156 px unit), so that the help, not the label,
    keeps its lines; and the rows of the overview of Exact stand 2 px apart, its subheads 8 px above."""
    css = look.COMPACT_CSS
    assert _rule(css, f"{SECTIONS} #rules-compact", TIGHT)["--ia-cols"] == "236px 84px 156px minmax(0, 1fr)"
    # after the rules of the wide window, which they must outrank at the same weight, and above 1200 px, where a rule row is drawn
    # as round 1 drew it; the digest's own row takes the label column of the other rows (its rule with :has outweighed the old one)
    late = "(min-width: 1200px) and (max-width: 1365.98px)"
    assert css.rindex(f"@media {late}") > css.rindex("#exact-block .ia-status-row { padding: 4px 0;")
    digest = _rule(css, f"{SECTIONS} #rules-digest-row > .form:has(fieldset) > fieldset.block.ia-row", late)
    assert digest["grid-template-columns"] == "236px max-content max-content"
    assert _rule(css, f"{SECTIONS} #exact-block .ia-status-row", late)["padding"] == "2px 0"
    assert _rule(css, f"{SECTIONS} #exact-block .ia-exact-subhead", late)["margin"] == "8px 0 2px"


def test_the_compact_short_lines_keep_to_twelve_words():
    """Design section 10: a short help line stays twelve words or fewer. Gate reader 2 counted 14 and 17 words in the one-line
    intros of "Postvak en AI" and "Koppeling met Exact"; and the time's line of the digest said "Bij de eerste ronde vanaf deze
    tijd.", which did not say whose round. Both languages."""
    from aid.review.i18n import STRINGS
    for code in ("nl", "en"):
        for key in ("compact_mail_intro", "compact_exact_intro", "compact_look", "compact_time"):
            assert len(STRINGS[code][key].split()) <= 12, (code, key)
    assert STRINGS["nl"]["compact_time"] == "Komt met de eerste ronde van de assistent daarna."
    assert STRINGS["en"]["compact_time"] == "Comes with the assistant's first round after it."


def test_an_open_comparison_takes_the_place_of_the_documents():
    """Gate reader 1, should-fix: opening the fold "Vergelijking" kept the page at 768 px but squeezed both document frames to
    about 120 to 160 px, so that only their heads showed and neither document could be read beside the lists; and the tool row of
    the page library's table stood as an empty band of about 30 px between a list's heading and its table. While the fold is open it takes the place of the
    documents (its head, which closes it, is the way back), filling the column and scrolling inside itself; and a table's tool row
    stands over the table's top right corner, taking no room of its own."""
    css = look.REVIEW_CSS
    open_fold = "#review-docs:has(#review-comparison > button.open) #review-documents"
    assert _rule(css, open_fold) == {"display": "none"}
    fold = _rule(css, "#review-docs #review-comparison:has(> button.open)")
    assert (fold["flex"], fold["max-height"], fold["min-height"]) == ("1 1 0", "none", "0")
    assert _rule(css, "#review-comparison .table-container")["position"] == "relative"
    tools = _rule(css, "#review-comparison .table-container > .header-row")
    assert (tools["position"], tools["top"], tools["right"]) == ("absolute", "0", "0")


def test_a_case_that_left_the_list_offers_no_decision_and_no_close():
    """Gate reader 1, should-fix (Review Focus 1): a case on screen that another session closed stayed chosen with today's notice
    (#review-gone) under "Niet meer op de lijst", as it should, but its panel still offered the four choices, "Zaak afsluiten" and
    "Nog 1 punt te besluiten.", for a case that is closed. While the notice stands, the panel shows the points to read only: no
    choice, no note under it, no state word, no close and no line of what is left; and the chosen label of the list is brought
    above the list's fade again when it grows or is pushed down (a case that left the list takes a third line, and its heading
    may come in a later answer than its label), not only when it changes its place among the labels."""
    css = look.REVIEW_CSS
    gone = "#review-panel:has(#review-gone .prose p)"
    for part in (".decision-row fieldset", ".decision-row .decision-foot", ".ia-point-state", "#review-close > .row:first-child",
                 "#review-left"):
        assert _rule(css, f"{gone} {part}") == {"display": "none"}, part
    script = look._REVIEW_JS
    place = script[script.index("const place ="):script.index("const moved")]
    assert "chosen.offsetTop" in place and "chosen.offsetHeight" in place
    assert "observe(document.body, { childList: true, subtree: true, characterData: true," in script


def test_a_document_frame_names_its_pages_and_fades_when_it_runs_on():
    """Gate reader 1, should-fix: a supplier's document of five pages looked exactly like one of one page (the frame showed only
    "Document van de leverancier"), so a buyer could not tell that four more pages follow. Design section 6 asks for the page
    count in the frame's title row. The page's script counts the pages of each document frame and writes the words of the page's
    language ("1 pagina", "5 pagina's"; "1 page", "5 pages") on the frame's label, which the style rules show after its name, and
    marks a frame whose pages run on under it, which then fades out over its last 28 px as ia-fade does."""
    from aid.review.i18n import STRINGS
    assert (STRINGS["nl"]["review_pages_one"], STRINGS["nl"]["review_pages"]) == ("1 pagina", "{n} pagina's")
    assert (STRINGS["en"]["review_pages_one"], STRINGS["en"]["review_pages"]) == ("1 page", "{n} pages")
    script = look._REVIEW_JS
    for needed in ("#review-documents .doc-view", ".gallery-item", "dataset.pages", "dataset.runsOn", "\"{n} pagina's\"",
                   '"{n} pages"'):
        assert needed in script, needed
    css = look.REVIEW_CSS
    named = _rule(css, "#review-documents .doc-view > label[data-pages]::after")
    assert named["content"] == '" · " attr(data-pages)' and named["color"] == "var(--ia-muted)"
    faded = _rule(css, '#review-documents .doc-view .grid-wrap[data-runs-on="1"]')
    assert faded["mask-image"] == "linear-gradient(to bottom, var(--ia-ink) calc(100% - 28px), transparent)"


def test_points_on_one_line_each_get_their_disc_side_by_side():
    """Gate reader 1, should-fix: where several points sit on one line of a document (a price and a date on one line are common),
    only the first point's disc was drawn, so points 2 and on could not be found on the documents. Each point of a line gets its
    own disc in the page's left margin, side by side from the left in the order of their numbers, 2 pixels apart, the last one
    where a single disc stands; as many as the margin holds, the first numbers first."""
    import math

    from PIL import Image, ImageChops, ImageColor

    from aid.review.app import LineMark
    from aid.review.page import NUMBER_DISC, _marked

    edge, white = ImageColor.getrgb(look.TONES["attention"].mark), (255, 255, 255)
    blank = Image.new("RGB", (400, 200), white)
    box = (100.0, 100.0, 300.0, 112.0)
    middle = round((box[1] + box[3]) / 2)
    single_centre = math.floor(box[0]) - 3 - 12                 # where one disc stands (test_p25_review)
    marks = [LineMark(page=1, box=box, item_id=f"RI{n}", number=n) for n in (1, 2, 3)]
    [three] = _marked([blank], marks)
    [one] = _marked([blank], marks[:1])
    step = NUMBER_DISC + 2
    for at in range(3):                                         # discs at the single place and two steps to its left
        assert three.getpixel((single_centre - at * step - 6, middle)) == edge, at
    changed = ImageChops.difference(three, one).getbbox()
    assert changed is not None and changed[0] >= single_centre - 2 * step - 8 and changed[2] <= single_centre + 8 + 1
    # in the order of their numbers, the last where a single disc stands: another last number changes only that disc
    [last_other] = _marked([blank], marks[:2] + [marks[2].model_copy(update={"number": 7})])
    differs = ImageChops.difference(three, last_other).getbbox()
    assert differs is not None and single_centre - 9 <= differs[0] and differs[2] <= single_centre + 9
    tight = (45.0, 100.0, 300.0, 112.0)                         # room for two discs only: 1 and 2 are drawn, at their places
    [two_room] = _marked([blank], [mark.model_copy(update={"box": tight}) for mark in marks])
    two_centre = math.floor(tight[0]) - 3 - 12
    assert two_room.getpixel((two_centre - 6, middle)) == edge and two_room.getpixel((two_centre - step - 6, middle)) == edge
    assert two_room.getpixel((two_centre - 2 * step - 6, middle)) == white


def test_the_confirmations_to_attach_stand_as_a_table(tmp_path, madeup_out):
    """Gate reader 1, should-fix: "Bevestigingen om bij te voegen" was still today's list of sentences ("04-12-2026: inkooporder
    250114 (S14), bestand MU14_conf.pdf"), while design section 8 and the picture invoeren ask for a compact table. The section
    keeps its heading and the line that counts them (today's Markdown, its handlers unchanged); under it a table drawn from the same
    data (hand_list.confirmations_table) with the columns Datum, Inkooporder, Leverancier, Bestand and a note ("alleen bijvoegen:
    er staat nog iets open", or the try-out's mark), every text escaped, "" when there is none. The new handler confirmations_drawn
    draws it whenever the section's Markdown changes, without the queue, and the style rules leave the list of sentences out while
    the table stands."""
    from aid.review import hand_list
    from aid.tests.test_round2_other_tabs import bound, heads_of
    from aid.tests.test_hand_tab import tab_page

    found = [{"date": "2026-12-04", "po_number": "250114", "file": "MU14<conf>.pdf", "set_status": True, "case_id": "none-1"},
             {"date": "2026-12-03", "po_number": "250107", "file": "MU07_conf.pdf", "set_status": False, "case_id": "none-2"},
             {"date": "2026-12-03", "po_number": "250999", "file": "TRY_conf.pdf", "set_status": True, "case_id": "none-3",
              "tryout": True}]
    for code, heads in (("nl", ["Datum", "Inkooporder", "Leverancier", "Bestand", "Opmerking"]),
                        ("en", ["Date", "Purchase order", "Supplier", "File", "Note"])):
        table = hand_list.confirmations_table(found, tmp_path, code)
        assert heads_of(table) == heads
        words = STRINGS[code]
        assert table.count('<tr class="ia-conf-row">') == 3
        assert "MU14&lt;conf&gt;.pdf" in table and "MU14<conf>" not in table
        assert words["hand_attach_only"] in table and words["hand_confirmation_tryout"] in table
        assert "04-12-2026" in table
    assert hand_list.confirmations_table([], tmp_path, "nl") == ""

    page, prepared, d = tab_page(tmp_path, madeup_out)
    [listener] = bound(page, "confirmations_drawn")
    [markdown] = [b for b in page.blocks.values() if getattr(b, "elem_id", None) == "hand-confirmations"]
    [drawn] = [b for b in page.blocks.values() if getattr(b, "elem_id", None) == "hand-confirmations-table"]
    assert [(page.blocks[block], event) for block, event in listener.targets] == [(markdown, "change")]
    assert listener.outputs == [drawn] and listener.queue is False
    css = look.OTHER_CSS
    assert _rule(css, "#hand-confirm-part:has(#hand-confirmations-table table) #hand-confirmations ul") == {"display": "none"}


def test_a_short_word_shows_its_full_sentence_to_the_keyboard_and_a_screen_reader():
    """Gate reader 2, should-fix: design section 6 gives each short decision word its full sentence "as its title and behind the
    ?"; the build gave a title only, which shows on a mouse's hover, so a keyboard or a screen reader never met the sentence
    (anti-goal A2). The page's script now also gives each choice the sentence as its description for a screen reader
    (aria-description), and while a choice has the keyboard's focus its sentence stands as a line under the control: the script
    writes it on the control (data-full) at each move of the focus, and the style rules show it while the focus is visible. A
    floating label would be cut, as the page library lets a control's block scroll by a style of its own."""
    script = look._REVIEW_JS
    titles = script[script.index("const reviewLaidOut"):script.index("const box = document.getElementById('review-case-list')")]
    assert "setAttribute('aria-description', title)" in titles and "control.dataset.full = full" in titles
    assert "addEventListener('focusin', reviewLaidOut, true)" in script
    css = look.REVIEW_CSS
    shown = _rule(css, "#review-panel .decision-row fieldset[data-full]:has(input:focus-visible)::after")
    assert (shown["content"], shown["display"], shown["color"]) == ("attr(data-full)", "block", "var(--ia-ink)")
