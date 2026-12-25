"""The repairs of round 2's gate (plan of 4 December 2026, Task 6, step 3): what the two gate readers found on the merged page,
each pinned here before its repair."""

from aid.review import look, view_case
from aid.review.i18n import STRINGS
from aid.tests.test_round2_frame import ONE_COLUMN, _rule


def test_at_200_percent_the_close_bar_is_one_low_line():
    """Gate reader 1, must-fix: at 200 percent zoom (a window of 683 x 384) the sticky foot of the decision panel was 98 px high,
    a quarter of the window, and on the first view of a case it covered the whole case list.
    In one column the close bar is one low line: the button of 36 px with 6 px of padding, and beside it the two lines of what is left
    and of what the close does, together as high as the button."""
    css = view_case.CSS
    bar = _rule(css, "#review-close", ONE_COLUMN)
    assert (bar["flex-direction"], bar["flex-wrap"], bar["align-items"]) == ("row", "wrap", "center")
    assert bar["padding"] == "6px 20px"
    buttons = _rule(css, "#review-close > .row:first-child", ONE_COLUMN)
    assert (buttons["flex"], buttons["width"]) == ("none", "auto")
    assert _rule(css, "#review-close > .row:first-child > button")["min-height"] == "36px"
    told = _rule(css, "#review-close > #review-told", ONE_COLUMN)
    assert (told["flex"], told["min-width"], told["margin"]) == ("1 1 0", "0", "0") and _rule(css, "#review-told")["height"] == "36px"
    assert _rule(css, "#review-case + #review-close > #review-answer-row", ONE_COLUMN) == told       # a short answer of a press in the same place
    longer = _rule(css, '#review-case + #review-close[data-said="long"] > #review-answer-row', ONE_COLUMN)
    assert longer["flex"] == "1 0 100%"                      # and one that is longer than two lines on lines of its own


def test_an_open_comparison_takes_the_place_of_the_documents():
    """Gate reader 1, should-fix: the comparison open under the documents kept the page at 768 px but squeezed both document frames to
    about 120 to 160 px, so that only their heads showed and neither document could be read beside it. The comparison takes the
    place of the documents once the buyer chooses it (the switch above both is the way back), and for a case that has no pages to
    show beside it (a cart), filling the column and scrolling inside itself."""
    css = view_case.CSS
    assert _rule(css, "#review-compare")["display"] == "none"
    for shown in ('#review-evidence[data-view="comparison"] #review-compare:has(.case-compare)', "#review-evidence:has(.is-only) #review-compare"):
        assert _rule(css, shown) == {"display": "flex"}
    for shown in ('#review-evidence[data-view="comparison"]:has(.case-compare)', "#review-evidence:has(.is-only)"):
        assert _rule(css, f"{shown} #review-documents") == {"display": "none"}
    table = _rule(css, ".case-scroll")
    assert (table["flex"], table["min-height"], table["overflow"]) == ("1 1 0", "0", "auto")


def test_a_case_that_left_the_list_offers_no_decision_and_no_close():
    """Gate reader 1, should-fix (Review Focus 1): a case on screen that another session closed stayed chosen with today's notice
    (#review-gone) under "Niet meer op de lijst", as it should, but its panel still offered the four choices, "Zaak afsluiten" and
    "Nog 1 punt te besluiten.", for a case that is closed. While the notice stands, the panel shows the points to read only: no
    choice, no note under it, no state word, no close and no line of what is left; and the chosen label of the list is brought
    above the list's fade again when it grows or is pushed down (a case that left the list takes a third line, and its heading
    may come in a later answer than its label), not only when it changes its place among the labels."""
    gone = "#review-panel:has(#review-gone .prose p)"
    for part in (".decision-row fieldset", ".decision-row .decision-foot", ".case-effects", ".ia-point-state", "#review-close > .row:first-child",
                 "#review-close > #review-told", "#review-case-recheck", "#review-again"):
        assert _rule(view_case.CSS, f"{gone} {part}") == {"display": "none"}, part
    script = look._REVIEW_JS
    place = script[script.index("const place ="):script.index("const moved")]
    assert "chosen.offsetTop" in place and "chosen.offsetHeight" in place
    assert "observe(document.body, { childList: true, subtree: true, characterData: true," in script


def test_a_document_frame_names_its_pages():
    """Gate reader 1, should-fix: a supplier's document of five pages looked exactly like one of one page (the frame showed only
    "Document van de leverancier"), so a buyer could not tell that four more pages follow. Design section 6 asks for the page
    count in the frame's title row. The page's script counts the pages of each document frame and writes the words of the page's
    language ("1 pagina", "5 pagina's"; "1 page", "5 pages") on the frame's label, which the style rules show after its name."""
    from aid.review.i18n import STRINGS
    assert (STRINGS["nl"]["review_pages_one"], STRINGS["nl"]["review_pages"]) == ("1 pagina", "{n} pagina's")
    assert (STRINGS["en"]["review_pages_one"], STRINGS["en"]["review_pages"]) == ("1 page", "{n} pages")
    script = look._REVIEW_JS
    for needed in ("#review-documents .doc-view", ".gallery-item", "dataset.pages", "\"{n} pagina's\"", '"{n} pages"'):
        assert needed in script, needed
    named = _rule(view_case.CSS, "#review-documents .doc-view > label[data-pages]::after")
    assert named["content"] == "attr(data-pages)" and named["color"] == "var(--ia-muted)"


def test_the_points_on_one_line_stand_in_one_disc_beside_it():
    """Gate reader 1, should-fix: where several points sit on one line of a document (a price and a date on one line are common), only the
    first point's disc was drawn, so points 2 and on could not be found on the documents. Discs side by side were the first answer; but the
    page shows its document from just before its ink on, so that of four points on one line only the last disc was in sight. One disc holds
    the numbers of all points of the line ("1-4", "1, 3-5"), as wide as they need, and ends where a disc of one number ends; a margin too
    narrow for that has the disc of the first number alone."""
    import math

    from PIL import Image, ImageChops, ImageColor

    from aid.review.app import LineMark
    from aid.review.page import MARK_PAD, NUMBER_DISC, NUMBER_ROOM, _marked, _numbered

    assert [_numbered(points) for points in ([1], [1, 2], [1, 2, 3, 4], [1, 3, 4, 5], [2, 9])] == ["1", "1-2", "1-4", "1, 3-5", "2, 9"]
    edge, white = ImageColor.getrgb(look.TONES["attention"].mark), (255, 255, 255)
    blank = Image.new("RGB", (400, 200), white)
    box = (100.0, 100.0, 300.0, 112.0)
    middle, half = round((box[1] + box[3]) / 2), NUMBER_DISC // 2
    right = math.floor(box[0]) - MARK_PAD - NUMBER_ROOM + NUMBER_DISC            # where the disc of one number ends (test_p25_review)
    marks = [LineMark(page=1, box=box, item_id=f"RI{n}", number=n) for n in (1, 2, 3)]
    [one], [three], [again] = _marked([blank], marks[:1]), _marked([blank], marks), _marked([blank], [marks[2], marks[0], marks[1], marks[0]])
    assert three.tobytes() == again.tobytes()                                    # each number once, in its order, whatever the order of the rows
    row = [three.getpixel((x, middle - half + 2)) == edge for x in range(right + 2)]            # a line of pixels above the digits
    assert row.count(True) > NUMBER_DISC // 2 + 5 and True not in row[right + 1:]
    assert all(row[row.index(True):len(row) - row[::-1].index(True)])                          # one shape without a gap
    changed = ImageChops.difference(three, one).getbbox()
    assert changed is not None and changed[0] < right - NUMBER_DISC and changed[2] <= right + 1 and middle - half <= changed[1] and changed[3] <= middle + half + 1
    tight = (float(MARK_PAD + NUMBER_ROOM + 2), 100.0, 300.0, 112.0)             # room for the disc of one number
    [narrow], [first] = (_marked([blank], [mark.model_copy(update={"box": tight}) for mark in some]) for some in (marks, marks[:1]))
    assert narrow.tobytes() == first.tobytes()


def test_the_confirmations_to_attach_stand_as_a_table(tmp_path, madeup_out):
    """Gate reader 1, should-fix: "Bevestigingen om bij te voegen" was still today's list of sentences ("04-12-2026: inkooporder
    250114 (S14), bestand MU14_conf.pdf"), while the design asks for a table. The section's Markdown stays with its handlers, out of
    sight, and a table drawn from the same data (hand_list.confirmation_table_rows, enter.attach_table) shows the confirmations with the
    columns Inkooporder, Leverancier, Bestand, Datum and a note ("alleen bijvoegen: er staat nog iets open", or the try-out's mark),
    every text escaped, "" when there is none. The handler confirmations_drawn draws it whenever the section's Markdown changes,
    without the queue."""
    from aid.review import enter, hand_list
    from aid.tests.test_round2_other_tabs import bound, heads_of
    from aid.tests.test_hand_tab import tab_page

    found = [{"date": "2026-12-04", "po_number": "250114", "file": "MU14<conf>.pdf", "set_status": True, "case_id": "none-1"},
             {"date": "2026-12-03", "po_number": "250107", "file": "MU07_conf.pdf", "set_status": False, "case_id": "none-2"},
             {"date": "2026-12-03", "po_number": "250999", "file": "TRY_conf.pdf", "set_status": True, "case_id": "none-3",
              "tryout": True}]
    table = enter.attach_table({code: hand_list.confirmation_table_rows(found, tmp_path, code) for code in STRINGS})
    assert heads_of(table) == ["Inkooporder", "Leverancier", "Bestand", "Datum", "Opmerking"]
    assert heads_of(table, "en") == ["Purchase order", "Supplier", "File", "Date", "Note"]
    assert table.count("<tr>") == 1 + 3                                                             # its head and a row each
    assert "MU14&lt;conf&gt;.pdf" in table and "MU14<conf>" not in table and "04-12-2026" in table
    for words in STRINGS.values():
        assert words["hand_attach_only"] in table and words["hand_confirmation_tryout"] in table
    assert enter.attach_table({code: hand_list.confirmation_table_rows([], tmp_path, code) for code in STRINGS}) == ""

    page, prepared, d = tab_page(tmp_path, madeup_out)
    [listener] = bound(page, "confirmations_drawn")
    [markdown] = [b for b in page.blocks.values() if getattr(b, "elem_id", None) == "hand-confirmations"]
    [drawn] = [b for b in page.blocks.values() if getattr(b, "elem_id", None) == "hand-confirmations-table"]
    assert [(page.blocks[block], event) for block, event in listener.targets] == [(markdown, "change")]
    assert listener.outputs == [drawn] and listener.queue is False and markdown.elem_classes == ["ia-hidden-carrier"]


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
    shown = _rule(view_case.CSS, "#review-case .decision-row fieldset[data-full]:has(input:focus-visible)::after")
    assert (shown["content"], shown["display"], shown["color"]) == ("attr(data-full)", "block", "var(--ia-ink)")
