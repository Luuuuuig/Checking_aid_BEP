"""A message on the screen when the aid stands still (the setting desktop_alerts of aid/settings.py, off by default).

When the Microsoft sign-in lapses, the runner is given up, no pass ran for long or the AI service is down, only somebody who opens the
review page sees it. With the setting on, the launcher (aid/start.py, _Supervisor) calls tick() at each look at its parts, and tick asks
the status of the review page (aid/review/status.py, as the page does) every ten minutes, from the runner's state file and never from the
case folders. When two ticks lie further apart than three times their interval (the PC slept), the time without a pass counts from the second
tick. When a problem that stops the work stands
(ALERT_KINDS), it shows one message box of Windows (BOX of aid/portable.py) with a fixed sentence of aid/review/i18n.py ("alert:<kind>"):
no document text and no address stands in it, only what is wrong and where to put it right (and, for the folder for orders, its name).

The rules. At most one box for each kind in a day (the times are kept in <settings folder>/desktop_alerts.json, so that a restart of the
launcher does not show them again); never two boxes at once (a kind that has to wait is shown at a later look, when no box stands any
more); and the box is shown in a thread of its own, since MessageBoxW returns only when the box is closed and the launcher must go on
watching its parts. The box names who helps (help_contact) behind its sentence while that is set. A settings file with a slip
is judged by the last working copy beside it, and then only the slip itself is told. Off Windows nothing is shown: the line "desktop alert <kind> (not shown: no Windows)" goes to start.log. Every look
that fails (not a settings file that cannot be read, which the runner names) is one line in start.log and never stops the launcher. With the setting off, tick asks for nothing but the settings file.
"""
import json
import threading
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

ASK_EVERY = 600.0                                # seconds between two looks at the status: ten minutes, as the page
ALERT_EVERY = 86400.0                            # a kind is shown at most once in this time
TICK_EVERY = 1.0                                 # seconds between two ticks of the launcher (TICK of aid/start.py); a longer gap is a PC that slept
PASS_LATE = 600.0                                # seconds without a pass that make a problem (PASS_LATE of aid/review/status.py)
STATE = "desktop_alerts.json"                    # in the settings folder: when each kind was last shown (wall time)
# The problems of aid/review/status.py that stop the work: the runner given up, no pass for long, the sign-in of the mailbox lapsed, the AI
# service down (Copilot, or the service that reads, with documents waiting for it), the store of the sign-in refused, a disk that is nearly
# full, a mailbox that cannot be read and a settings file with a slip. A STOP file is the buyer's own switch, and a refused document or a
# damaged case is no stand-still, so they are no alert.
ALERT_KINDS = ("given_up", "no_pass", "lapsed", "copilot_down", "service_wait", "store", "disk_low", "mailbox_error", "orders_error", "settings_unreadable")


class DesktopAlerts:
    """The looks of the launcher at the status of the aid, and the boxes that follow (see the module docstring). `settings_file` is the
    file the parts were started with, `log` the launcher's log, `wall` the time of the clock in seconds and `clock` a monotonic one;
    `box` shows a box and returns when it is closed (BOX of aid/portable.py); `windows` says whether boxes can be shown; `problems`
    gives the kinds of the problems that stand, for the settings it is given (the status of the page, unless a test gives another)."""

    def __init__(self, settings_file: Path, log: Callable[[str], None], wall: Callable[[], float] = time.time,
                 clock: Callable[[], float] = time.monotonic, box: Callable[[str, bool], None] | None = None, windows: bool | None = None,
                 problems: Callable[[object], list] | None = None, interval: float = TICK_EVERY):
        self.settings_file, self.log, self.wall, self.clock = Path(settings_file), log, wall, clock
        self.box, self.windows, self.problems = box, windows, problems or _status_problems(self.settings_file)
        self.asked = clock()                     # the first look comes ten minutes after the start, when the runner has made a pass
        self.interval, self.ticked, self.resumed = interval, wall(), None     # the wall time of the last tick, and of the tick after a sleep
        self.thread: threading.Thread | None = None
        self.failed = False

    def tick(self) -> None:
        """Look at the status when ten minutes have passed since the last look, and show a box for a problem that stops the work. Never
        raises: a look that fails is one line in the log, once."""
        moment = self.wall()
        if moment - self.ticked > 3 * self.interval:     # two ticks further apart than three times their interval: the PC slept
            self.resumed = moment                        # the time without a pass is counted from this tick, not from before the sleep
        self.ticked = moment
        if self.clock() - self.asked < ASK_EVERY:
            return
        self.asked = self.clock()
        try:
            self._look()
            self.failed = False
        except Exception as error:
            if not self.failed:
                self.log(f"the look at the status for a desktop alert failed ({type(error).__name__})")
            self.failed = True

    def _look(self) -> None:
        from aid.settings import LAST_WORKING, load_settings, slip
        broken = False
        try:
            settings = load_settings(self.settings_file)
        except (OSError, ValueError):            # a settings file with a slip: the last working copy says whether alerts were asked for
            if slip(self.settings_file) is None:
                return
            try:
                settings, broken = load_settings(self.settings_file.resolve().with_name(LAST_WORKING)), True
            except (OSError, ValueError):
                return
        if not getattr(settings, "desktop_alerts", False):
            return
        if self.thread is not None and self.thread.is_alive():
            return                               # a box stands: never two at once; the problem is looked at again in ten minutes
        shown = self._shown()
        now = self.wall()
        for item in ["settings_unreadable"] if broken else self.problems(settings):
            kind, since = item if isinstance(item, tuple) else (item, None)
            if kind == "no_pass" and self.resumed is not None and now - self.resumed < PASS_LATE and (
                    since is not None and since.timestamp() < self.resumed):
                continue                         # the last pass lies before the sleep, and no ten minutes have passed since it
            if kind in ALERT_KINDS and now - shown.get(kind, -ALERT_EVERY) >= ALERT_EVERY:
                self._show(kind, settings, shown, now)
                return                           # one box; a second kind waits for the next look

    def _show(self, kind: str, settings, shown: dict, now: float) -> None:
        """Note the kind as shown now, and show its box in a thread of its own; off Windows only the line in the log."""
        from aid.review import contact
        from aid.review.i18n import STRINGS
        strings = STRINGS[settings.language if settings.language in STRINGS else "nl"]
        contact.use(settings.help_contact)
        text = strings[f"alert:{kind}"]
        if kind == "orders_error":
            text = text.format(folder=settings.order_folder_name or settings.order_folder or "")
        if settings.help_contact:
            text = f"{text} {strings['help_chip'].format(contact=settings.help_contact.rstrip('.'))}."
        shown[kind] = now
        self._keep(shown)
        windows = self.windows if self.windows is not None else _windows()
        if not windows:
            self.log(f"desktop alert {kind} (not shown: no Windows)")
            return
        box = self.box if self.box is not None else _box()
        self.log(f"desktop alert {kind} shown")
        self.thread = threading.Thread(target=box, args=(text, True), name=f"aid-alert-{kind}", daemon=True)
        self.thread.start()

    def _shown(self) -> dict[str, float]:
        """When each kind was shown last, from the file; none for a file that is missing or cannot be read."""
        try:
            found = json.loads((self.settings_file.parent / STATE).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return dict(getattr(self, "_memory", {}))
        return {kind: when for kind, when in found.items() if isinstance(when, (int, float))} if isinstance(found, dict) else {}

    def _keep(self, shown: dict) -> None:
        """Write the times; a file that cannot be written is kept in memory for this run."""
        self._memory = dict(shown)
        try:
            (self.settings_file.parent / STATE).write_text(json.dumps(shown), encoding="utf-8")
        except OSError:
            pass


def _windows() -> bool:
    import os
    return os.name == "nt"


def _box() -> Callable[[str, bool], None]:
    from aid.portable import BOX
    return BOX


def _status_problems(settings_file: Path) -> Callable[[object], list]:
    """The problems of the status of the review page for the settings as (kind, since): the status as the page reads it
    (aid/review/status.py), from the runner's state file and the launcher's own files only, never from the case folders: the number of
    cases that wait for the AI service is the one the runner noted (waiting_for_service)."""
    def problems(settings) -> list:
        from aid.review import status
        now = datetime.now()
        root = Path(settings.cases_root)
        found = status.problems(status.assistant(settings_file, root, settings, now), [], waiting=status.waiting_for_service(root))
        return [(problem.kind, problem.since) for problem in found]
    return problems
