"""A rename over a file that waits a moment when the system refuses it.

On Windows another program on the PC, such as a virus scanner or the search indexer, may open a file just after it was written.
While it holds the file, Windows refuses a rename over it with PermissionError ("Access is denied"), and the hold ends by itself
within a moment. patient_replace renames as os.replace does and, when the system refuses with PermissionError, tries again after
each of the short waits in WAITS (2 seconds in all), then raises the last refusal unchanged. Any other error is raised at once.
A rename that succeeds at the first try is exactly os.replace, with no wait.

Use it only for a file that the aid writes to a temporary file and renames over a file it rewrites again and again while it runs.
A rename that relies on a refusal (a file moved aside so that another program cannot take it, a folder in use) keeps os.replace.
This module imports nothing of the aid, so that every module can import it.
"""
import os
import time

WAITS = (0.05, 0.1, 0.2, 0.4, 0.6, 0.65)        # seconds between the tries: 2 seconds in all
TRIES = len(WAITS) + 1
sleep = time.sleep                               # a test puts its own here, so that it never really waits


def patient_replace(source, target) -> None:
    """Rename source over target as os.replace does. When the system refuses with PermissionError, try again after each wait of
    WAITS, TRIES times in all, and raise the last PermissionError unchanged; the source is then left where it was. Every other
    error is raised at once, with no second try."""
    for wait in WAITS:
        try:
            os.replace(source, target)
            return
        except PermissionError:
            sleep(wait)
    os.replace(source, target)
