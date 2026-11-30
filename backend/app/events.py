"""Change counter for live updates.

Every committed write bumps `version`. The SSE endpoint watches it and tells
browsers "something changed", and they re-fetch /api/state. Simple and robust.
"""
import threading

_lock = threading.Lock()
version = 0


def bump() -> None:
    global version
    with _lock:
        version += 1


def current() -> int:
    return version
