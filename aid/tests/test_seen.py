"""Tests of "what is shown is what is sent" (aid/review/seen.py and its wiring in aid/review/page.py): the page keeps a digest of the
messages its preview shows, and a close that would send another text sends nothing and says so; a second press sends."""
from datetime import timedelta
from types import SimpleNamespace

from gradio.context import LocalContext

from aid.review import seen
from aid.review.app import build_app, decide
from aid.tests.test_ai_mail import asked, on, pressed
from aid.tests.test_review import asked_on_the_page, changed_on_disk, pressed_close, sending_page

CHANGED = "Het bericht is veranderd sinds u het zag. Lees het bericht nog eens en sluit de zaak dan af."


def bound(page, name):
    [found] = [f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == name]
    return found


def close_with(page, case, held, language="nl"):
    """"Zaak afsluiten" pressed in a window whose store is `held`."""
    kept = seen.Windows.here
    seen.Windows.here = lambda self: held
    try:
        return bound(page, "close")(case.case_id, language)
    finally:
        seen.Windows.here = kept


def mails(tmp_path, folder="given"):
    return list((tmp_path / folder).glob("*.eml"))


def drawn(d, c, held):
    """What the draw of the preview keeps."""
    seen.drawn(held, c.case_id, seen.messages(c, d))


def opened(tmp_path, madeup_out, **values):
    path, d, page, _ = sending_page(tmp_path, madeup_out, **values)
    d = d.model_copy(update={"mailer": None})
    c = asked_on_the_page(d, madeup_out)
    return path, d, page, c


def test_the_digest_is_of_subjects_and_bodies_and_nothing_else(tmp_path, madeup_out):
    d = on(tmp_path, madeup_out, ai_messages=False)
    c = asked(d, madeup_out)
    first, second = seen.messages(c, d), seen.messages(c, d)
    assert seen.digest(first) == seen.digest(second)
    assert seen.digest(first) == seen.digest([first[0].model_copy(update={"to": ["other@example.com"]})])
    assert seen.digest(first) != seen.digest([first[0].model_copy(update={"body": first[0].body + " "})])
    assert seen.digest(first) != seen.digest([first[0].model_copy(update={"subject": "x"})]) != seen.digest([])


def test_a_close_whose_message_is_the_one_shown_sends_and_so_does_a_page_that_was_never_drawn(tmp_path, madeup_out):
    path, d, page, c = opened(tmp_path, madeup_out, send_via="file")
    held = {}
    seen.drawn(held, c.case_id, seen.messages(c, d))
    text, _ = close_with(page, c, held)
    assert CHANGED not in text and (c.root / "messages" / "sent.jsonl").exists()
    (tmp_path / "b").mkdir()
    _, _, page_b, other = opened(tmp_path / "b", madeup_out, send_via="file")
    text, _ = close_with(page_b, other, {})
    assert CHANGED not in text and (other.root / "messages" / "sent.jsonl").exists()


def test_the_language_of_the_supplier_changed_since_the_preview_holds_the_close_once(tmp_path, madeup_out):
    path, d, page, c = opened(tmp_path, madeup_out, send_via="file")
    held = {}
    drawn(d, c, held)
    changed_on_disk(path, supplier_languages={"S07": "de"})
    text, choice = close_with(page, c, held)
    assert text == CHANGED and "value" not in choice
    assert not (c.root / "messages" / "sent.jsonl").exists() and not (c.root / "steps" / "09_close.json").exists()
    assert held["open"] == c.case_id                        # the view shown again after the close opens the preview
    text, _ = close_with(page, c, held)                                              # the preview was not drawn again: still held
    assert text == CHANGED
    drawn(d.model_copy(update={"settings": d.settings.model_copy(update={"supplier_languages": {"S07": "de"}})}), c, held)
    text, _ = close_with(page, c, held)
    assert CHANGED not in text and (c.root / "messages" / "sent.jsonl").exists()


def test_the_view_shown_after_a_held_close_differs_so_that_the_preview_is_drawn_again(tmp_path, madeup_out):
    path, d, page, c = opened(tmp_path, madeup_out, send_via="file")
    held = {"open": c.case_id}
    kept = seen.Windows.here
    seen.Windows.here = lambda self: held
    try:
        [again] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "shown_again"]
        [at] = [index for index, block in enumerate(again.outputs) if type(block).__name__ == "State"]
        first, second = again.fn(c.case_id, "nl")[at], again.fn(c.case_id, "nl")[at]
        assert first["held"] != second["held"]
        held.pop("open")
        assert "held" not in again.fn(c.case_id, "nl")[at]
    finally:
        seen.Windows.here = kept


def test_another_window_that_changes_the_days_or_a_decision_holds_the_close_and_no_message_left_does_not(tmp_path, madeup_out):
    path, d, page, c = opened(tmp_path, madeup_out, send_via="file")
    held = {}
    drawn(d, c, held)
    changed_on_disk(path, ask_wait_working_days=9)
    assert close_with(page, c, held)[0] == CHANGED
    decide(c, "RI1", "keep")                      # now the close sends no message: it closes as before
    assert CHANGED not in close_with(page, c, held)[0]


def test_a_text_written_by_the_service_in_another_window_holds_the_close_and_the_message_says_so_in_english_too(tmp_path, madeup_out):
    d = on(tmp_path, madeup_out)
    c = asked(d, madeup_out)
    page = build_app(d)
    held = {}
    drawn(d, c, held)
    pressed(c, d)
    assert close_with(page, c, held, "en")[0] == "The message changed since you saw it. Read the message once more and then close the case."
    assert seen.differs(held, c.case_id, seen.messages(c, d))
    drawn(d, c, held)
    assert not seen.differs(held, c.case_id, seen.messages(c, d)) and not seen.differs(held, "another", seen.messages(c, d))


def test_a_case_without_a_question_closes_as_before(tmp_path, madeup_out):
    path, d, page, c = opened(tmp_path, madeup_out, send_via="file")
    decide(c, "RI1", "keep")
    held = {}
    drawn(d, c, held)
    assert CHANGED not in close_with(page, c, held)[0]
    assert pressed_close(page, c)[0]                                                 # and outside a window nothing is held


def test_each_window_has_its_own_store_and_outside_a_request_there_is_none():
    windows = seen.Windows()
    assert windows.here() is None
    for name in ("a", "b"):
        token = LocalContext.request.set(SimpleNamespace(session_hash=name))
        try:
            windows.here()[name] = "x"
        finally:
            LocalContext.request.reset(token)
    assert windows.stores == {"a": {"a": "x"}, "b": {"b": "x"}}


def test_another_day_alone_does_not_change_what_is_sent(tmp_path, madeup_out):
    """The texts hold no date of today and no token, so a close on a later day than the preview is not held up."""
    d = on(tmp_path, madeup_out, ai_messages=False)
    c = asked(d, madeup_out)
    held = {}
    drawn(d, c, held)
    later = d.model_copy(update={"clock": lambda: d.clock() + timedelta(days=40)})
    assert not seen.differs(held, c.case_id, seen.messages(c, later))


def test_coming_back_to_the_tab_draws_the_case_again_only_when_the_message_differs(tmp_path, madeup_out):
    path, d, page, c = opened(tmp_path, madeup_out, send_via="file")
    held = {}
    drawn(d, c, held)
    kept = seen.Windows.here
    seen.Windows.here = lambda self: held
    try:
        again = bound(page, "looked_again")
        assert set(map(str, again({"case_id": c.case_id}, "nl"))) == {str({"__type__": "update"})} and "open" not in held
        changed_on_disk(path, ask_wait_working_days=9)
        assert len(set(map(str, again({"case_id": c.case_id}, "nl")))) > 1 and held["open"] == c.case_id
        assert set(map(str, again(None, "nl"))) == {str({"__type__": "update"})}
    finally:
        seen.Windows.here = kept
