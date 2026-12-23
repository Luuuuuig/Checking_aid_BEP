"""Files that survive a power cut: the flush and the fsync that a write needs before it counts as written.

A file that is written and renamed without a flush can be empty after a power cut on Windows (NTFS keeps the name and loses the data).
sync(f) flushes a file that is open for writing and asks the system to put its data on the disk (os.fsync of the same handle: Windows
refuses fsync on a file opened only for reading, so every caller syncs the handle it wrote with). sync_folder(path) does the same for
the folder of a renamed file where the system allows it (not on Windows, where a folder cannot be opened); a system that cannot do
either is no failure, as the write itself has happened. This module imports nothing of the aid, so that every module can import it.
"""
import os


def sync(f) -> None:
    """Flush the open file `f` and ask the system to write its data to the disk. An error that says the file or the system cannot
    sync (a pipe, a file system without fsync) is passed over; any other OSError (a full disk) is raised."""
    f.flush()
    try:
        os.fsync(f.fileno())
    except OSError as error:
        if error.errno not in (22, 95, 25):      # EINVAL, ENOTSUP, ENOTTY: nothing to sync here
            raise


def sync_folder(path) -> None:
    """Ask the system to write the folder of `path` (the new name of a renamed file) to the disk, where a folder can be opened;
    nowhere else is it an error."""
    if os.name == "nt":
        return
    try:
        fd = os.open(os.path.dirname(os.path.abspath(path)), os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def write_bytes(path, data: bytes) -> None:
    """Write the bytes to the file and sync it before the caller renames it over another file or counts it as written."""
    with open(path, "wb") as f:
        f.write(data)
        sync(f)


def sync_path(path) -> None:
    """Sync a file that was written by another call (a copy), through a handle opened for appending, which Windows lets fsync."""
    with open(path, "ab") as f:
        sync(f)
