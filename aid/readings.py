"""Documents read at the same time (the setting parallel_readings of aid/settings.py, a whole number from 1 to 4).

A reading by an AI service takes 40 to 190 seconds, and the runner reads the cases of a pass one after the other. With parallel_readings
at 2 or more the runner (aid/runner.py, _run_cases) starts the readings of the cases of the pass side by side, at most that many at a
time, and each case takes its reading when its turn comes, in the order of the cases. Everything that is written, sent and decided
stays in the main thread and in the order of today, so that the records are those of a pass that read one by one, apart from times.

What is read ahead is only what the run of the case calls first (planned_reading of aid/pipeline.py): the check with the order in hand
(Deps.checker) when it applies, else the reader (Deps.reader) when no layout template may read the document instead. A reading that is
asked for again (the lines a reading left out, a second reading of an incomplete one) is made when it is asked for, as before.

A service that refuses or fails keeps the rules of today. The first reading that raises stops the readings that have not started: they
are taken back, and their cases read when their turn comes, one by one. A reading that was in flight finishes, and every outcome, a
reading or an error, is handed to its case at its turn, so that the failure of case 3 comes to case 3 and no earlier, as if the readings
had come one after the other; a reading made for a case that never gets its turn is lost.

Nothing here writes a file. close() waits for the readings in flight and drops the others.
"""
import hashlib
import threading
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

from aid.pipeline import Deps
from aid.schema import Document

_NOT_STARTED = object()                          # a job that was taken back after a refusal: its case reads when its turn comes


def reading_key(kind: str, path: Path, what) -> tuple:
    """The key of a call of the reader ("read", the path, the kind of the case) or of the checker ("check", the path, a digest of the
    order it is given), under which a reading made ahead waits for the case that asks for it."""
    if isinstance(what, Document):
        what = hashlib.sha256(what.model_dump_json().encode("utf-8")).hexdigest()
    return kind, str(path), what


class Readings:
    """The readings made ahead for a pass: `jobs` are (kind, path, what) as planned_reading gives them, in the order of the cases."""

    def __init__(self, deps: Deps, jobs: list[tuple], workers: int):
        self.deps, self.tripped, self.lock = deps, threading.Event(), threading.Lock()
        self.pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="aid-reading")
        self.futures: dict[tuple, Future] = {}
        for kind, path, what in jobs:
            key = reading_key(kind, path, what)
            if key in self.futures:
                continue
            call = (lambda path=path, what=what: deps.checker(path, what)) if kind == "check" else (lambda path=path, what=what: deps.reader(path, what))
            self.futures[key] = self.pool.submit(self._work, call)

    def _work(self, call: Callable):
        """One reading, in a thread of the pool: its value or its error, kept for the case; None-started when a reading before it failed."""
        if self.tripped.is_set():
            return _NOT_STARTED
        try:
            return "ok", call()
        except Exception as error:               # a refusal or a failure of the service: the readings not started are taken back
            self.tripped.set()
            return "error", error

    def _taken(self, key: tuple, direct: Callable):
        """The reading made ahead under the key, once; else the call made now, as without readings ahead."""
        with self.lock:
            future = self.futures.pop(key, None)
        outcome = future.result() if future is not None else _NOT_STARTED
        if outcome is _NOT_STARTED:
            return direct()
        tag, value = outcome
        if tag == "error":
            raise value
        return value

    def with_readings(self) -> Deps:
        """The Deps of the pass: the reader and the checker take what was read ahead for their call, and read when nothing was."""
        reader, checker = self.deps.reader, self.deps.checker

        def read(path: Path, kind: str):
            return self._taken(reading_key("read", path, kind), lambda: reader(path, kind))

        update = {"reader": read}
        if checker is not None:
            def check(path: Path, ordered: Document):
                return self._taken(reading_key("check", path, ordered), lambda: checker(path, ordered))
            update["checker"] = check
        return self.deps.model_copy(update=update)

    def close(self) -> None:
        """Wait for the readings in flight and drop the others."""
        self.pool.shutdown(wait=True, cancel_futures=True)
