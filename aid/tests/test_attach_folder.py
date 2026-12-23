"""Tests of the folder of confirmations ready to attach (aid/execution/attach_folder.py)."""
import threading
from pathlib import Path

from aid.execution import attach_folder
from aid.execution.attach_folder import Want, copies, folder_of, safe_name, sync


def source(cases: Path, case: str, name: str, content: bytes) -> Path:
    path = cases / case / "input" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def test_names_are_made_safe_for_windows():
    assert safe_name("250108", "S08", "MU08_conf.pdf") == "250108 S08 MU08_conf.pdf"
    assert safe_name("250108", "", "a.pdf") == "250108 a.pdf"
    assert safe_name("250108", 'S/08: "x"', "..\\..\\evil?.pdf") == "250108 S_08_ _x_ evil_.pdf"
    assert safe_name("1", "CON", "x") == "1 CON x"
    assert safe_name("CON", "", "") == "_CON"
    assert safe_name("1", "s", "name. ") == "1 s name"
    long = safe_name("1", "s" * 400, "file.pdf")
    assert len(long) <= attach_folder.LONGEST and long.endswith(".pdf")


def test_a_copy_is_made_kept_and_taken_away_when_unchanged(tmp_path):
    cases = tmp_path / "cases"
    one = source(cases, "250108_a", "MU08_conf.pdf", b"one")
    two = source(cases, "250101_a", "MU01_conf.pdf", b"two")
    wants = [Want("e1", one, "250108", "S08", "MU08_conf.pdf"), Want("e2", two, "250101", "S01", "MU01_conf.pdf")]
    assert sync(cases, wants) == (2, 0, 0, 0)
    folder = folder_of(cases)
    assert sorted(path.name for path in folder.iterdir()) == ["250101 S01 MU01_conf.pdf", "250108 S08 MU08_conf.pdf"]
    assert sync(cases, wants) == (0, 0, 0, 0)                                           # idempotent
    assert sync(cases, wants[:1]) == (0, 1, 0, 0) and [path.name for path in folder.iterdir()] == ["250108 S08 MU08_conf.pdf"]
    assert sync(cases, wants) == (1, 0, 0, 0) and len(list(folder.iterdir())) == 2      # the tick taken back: the copy returns
    assert one.read_bytes() == b"one"                                                # the original is never touched
    assert not any(path.name.endswith(".part") for path in folder.iterdir())


def test_a_copy_somebody_changed_and_a_foreign_file_are_never_removed(tmp_path):
    cases = tmp_path / "cases"
    one = source(cases, "250108_a", "c.pdf", b"one")
    wants = [Want("e1", one, "250108", "S08", "c.pdf")]
    sync(cases, wants)
    folder = folder_of(cases)
    (folder / "250108 S08 c.pdf").write_bytes(b"changed by the buyer")
    (folder / "mine.txt").write_text("not the aid's", encoding="utf-8")
    assert sync(cases, []) == (0, 0, 0, 0)
    assert (folder / "250108 S08 c.pdf").read_bytes() == b"changed by the buyer" and (folder / "mine.txt").exists()
    (folder / "250108 S08 c.pdf").unlink()
    (folder / "250108 S08 c.pdf").write_bytes(b"a foreign file under the name")
    assert sync(cases, wants) == (1, 0, 0, 0)                                           # a new copy takes another name
    assert sorted(path.name for path in folder.iterdir()) == ["250108 S08 c (2).pdf", "250108 S08 c.pdf", "mine.txt"]
    assert (folder / "250108 S08 c.pdf").read_bytes() == b"a foreign file under the name"


def test_two_files_with_one_name_get_two_copies(tmp_path):
    cases = tmp_path / "cases"
    one, two = source(cases, "250108_a", "c.pdf", b"one"), source(cases, "250108_b", "c.pdf", b"two")
    assert sync(cases, [Want("e1", one, "250108", "S08", "c.pdf"), Want("e2", two, "250108", "S08", "c.pdf")]) == (2, 0, 0, 0)
    assert sorted(path.name for path in folder_of(cases).iterdir()) == ["250108 S08 c (2).pdf", "250108 S08 c.pdf"]


def test_a_failure_is_counted_and_stops_nothing(tmp_path):
    cases = tmp_path / "cases"
    good = source(cases, "250108_a", "c.pdf", b"one")
    outside = tmp_path / "outside.pdf"
    outside.write_bytes(b"x")
    wants = [Want("e0", cases / "gone" / "input" / "x.pdf", "250101", "S", "x.pdf"), Want("e9", outside, "250109", "S", "outside.pdf"),
             Want("e1", good, "250108", "S08", "c.pdf")]
    assert sync(cases, wants) == (1, 0, 2, 0)                                           # a missing file, a file outside the cases folder
    assert [path.name for path in folder_of(cases).iterdir()] == ["250108 S08 c.pdf"]
    assert not (cases / "outside.pdf").exists() and outside.read_bytes() == b"x"
    (cases / "prepared" / "bijvoegen.json").write_text("{not json", encoding="utf-8")   # a damaged record: nothing raised
    assert sync(cases, wants[2:])[2] == 0


def test_a_lost_record_adopts_the_copies_that_stand_there(tmp_path):
    """The record is damaged or gone (a power cut, a sync client): a file of the wished name with the content of the source is taken into
    the record as the aid's copy and no second copy is made; a file of that name with other content keeps the rule of another name."""
    cases = tmp_path / "cases"
    one, two = source(cases, "250108_a", "c.pdf", b"one"), source(cases, "250101_a", "d.pdf", b"two")
    wants = [Want("e1", one, "250108", "S08", "c.pdf"), Want("e2", two, "250101", "S01", "d.pdf")]
    assert sync(cases, wants) == (2, 0, 0, 0)
    record = cases / "prepared" / "bijvoegen.json"
    for damage in (lambda: record.write_text("{not json", encoding="utf-8"), record.unlink):
        damage()
        assert sync(cases, wants) == (0, 0, 0, 0)                                          # adopted, not copied again
        assert sorted(path.name for path in folder_of(cases).iterdir()) == ["250101 S01 d.pdf", "250108 S08 c.pdf"]
        assert sync(cases, wants[:1]) == (0, 1, 0, 0)                                       # and the adopted copy leaves with its step
        assert [path.name for path in folder_of(cases).iterdir()] == ["250108 S08 c.pdf"]
        assert sync(cases, wants) == (1, 0, 0, 0)
    (folder_of(cases) / "250101 S01 d.pdf").write_bytes(b"other content")
    record.unlink()
    assert sync(cases, wants) == (1, 0, 0, 0)                                               # a file of that name with other content: another name
    assert (folder_of(cases) / "250101 S01 d (2).pdf").read_bytes() == b"two" and (folder_of(cases) / "250101 S01 d.pdf").read_bytes() == b"other content"


def test_a_source_held_by_another_program_is_copied_at_the_next_pass(tmp_path, monkeypatch):
    """A copy that fails half way (a source locked by another program) is counted as failed, leaves no half file, and is made at the next
    pass."""
    import shutil

    cases = tmp_path / "cases"
    one = source(cases, "250108_a", "c.pdf", b"one" * 1000)
    wants = [Want("e1", one, "250108", "S08", "c.pdf")]
    real = shutil.copyfile

    def locked(src, dst, **kwargs):
        Path(dst).write_bytes(b"half")
        raise PermissionError("the file is held by another program")

    monkeypatch.setattr(shutil, "copyfile", locked)
    assert sync(cases, wants) == (0, 0, 1, 0)
    assert list(folder_of(cases).iterdir()) == [] and not (cases / "prepared" / "bijvoegen.json").read_text(encoding="utf-8").strip("{}\n ")
    monkeypatch.setattr(shutil, "copyfile", real)
    assert sync(cases, wants) == (1, 0, 0, 0) and (folder_of(cases) / "250108 S08 c.pdf").read_bytes() == b"one" * 1000


def test_a_moved_case_folder_and_a_long_path_are_handled(tmp_path):
    """The path a row holds may be gone (the data folder was moved): order_blocks copies from the case's input folder as it is now. A path of
    240 characters or more is given to Windows in its long form, any other path as it is."""
    from aid.review.order_blocks import _source_of

    cases = tmp_path / "cases"
    real = source(cases, "250108_a", "c.pdf", b"one")
    item = {"case_id": "250108_a", "file": "c.pdf", "path": "C:\\old\\place\\cases\\250108_a\\input\\c.pdf"}
    assert _source_of(item, cases) == real
    assert attach_folder.long_path(Path("C:/short/x.pdf"), windows=True) == Path("C:/short/x.pdf")
    deep = "C:/" + "/".join(["d" * 40] * 7) + "/x.pdf"
    assert str(attach_folder.long_path(Path(deep), windows=True)).startswith("\\\\?\\") and attach_folder.long_path(Path(deep), windows=False) == Path(deep)


def test_a_copy_that_is_open_stays_recorded_and_goes_at_a_later_pass(tmp_path, monkeypatch):
    """A PDF still open in a viewer cannot be removed on Windows: its record entry stays, so the next pass tries again."""
    cases = tmp_path / "cases"
    one = source(cases, "250108_a", "MU08_conf.pdf", b"one")
    assert sync(cases, [Want("e1", one, "250108", "S08", "MU08_conf.pdf")]) == (1, 0, 0, 0)
    real = Path.unlink

    def held(self, *args, **kwargs):
        if self.parent == folder_of(cases):
            raise PermissionError(32, "being used by another process")
        return real(self, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", held)
    assert sync(cases, []) == (0, 0, 0, 1) and list(copies(cases)) == ["e1"]
    assert sync(cases, []) == (0, 0, 0, 1)
    monkeypatch.undo()
    assert sync(cases, []) == (0, 1, 0, 0) and copies(cases) == {} and list(folder_of(cases).iterdir()) == []


def test_two_passes_at_one_moment_take_turns(tmp_path, monkeypatch):
    """The page and the runner bring the folder in line at the same moment: the second waits for the first, and gives up without a
    failure when the first holds the folder too long."""
    cases = tmp_path / "cases"
    wants = [Want("e1", source(cases, "250108_a", "MU08_conf.pdf", b"one"), "250108", "S08", "MU08_conf.pdf")]
    inside, go = threading.Event(), threading.Event()
    real = attach_folder._copy

    def slow(*args):
        inside.set()
        assert go.wait(10)
        return real(*args)

    monkeypatch.setattr(attach_folder, "_copy", slow)
    results = []
    first = threading.Thread(target=lambda: results.append(sync(cases, wants)))
    first.start()
    assert inside.wait(10)
    monkeypatch.setattr(attach_folder, "WAIT", 0.3)
    assert sync(cases, wants) == (0, 0, 0, 0)                     # held: nothing done, nothing failed
    go.set()
    first.join(10)
    assert results == [(1, 0, 0, 0)] and sync(cases, wants) == (0, 0, 0, 0)
    assert [path.name for path in folder_of(cases).iterdir()] == ["250108 S08 MU08_conf.pdf"]
