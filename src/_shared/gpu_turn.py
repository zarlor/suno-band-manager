#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""One heavy audio job at a time on this machine.

Separation and pitch models each take several GB of GPU memory. Started side by
side they fill the card and stall the whole desktop, so each heavy script takes
its turn behind one lock: a second one waits until the first ends. The lock is
the operating system's, so it goes with the process even when it is killed.
"""

import contextlib
import os
import sys
import tempfile
import time
from pathlib import Path

LOCK_NAME = "suno-band-manager-audio.lock"
POLL_S = 1.0


def _try_lock(handle):
    """True when this process now holds the lock on the open file."""
    try:
        if os.name == "nt":
            import msvcrt

            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def _lock_path():
    user = getattr(os, "getuid", lambda: os.environ.get("USERNAME", "user"))()
    return Path(tempfile.gettempdir()) / f"{user}-{LOCK_NAME}"


@contextlib.contextmanager
def heavy_turn(label, path=None, log=sys.stderr, poll_s=POLL_S):
    """Hold the machine's one heavy-audio slot, waiting for it with a single notice.

    A lock file that can't be opened never blocks a measurement: the job runs unguarded.
    """
    try:
        handle = open(path or _lock_path(), "a+b")
    except OSError as exc:
        print(f"  {label}: no lock file ({exc}); running without waiting for other audio jobs", file=log, flush=True)
        yield
        return
    with handle:
        waited = False
        while not _try_lock(handle):
            if not waited:
                print(f"  {label}: another audio job is running; waiting for it to finish", file=log, flush=True)
                waited = True
            time.sleep(poll_s)
        yield
