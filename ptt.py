"""
ptt.py — global hold-to-talk key: the Termux adapter
====================================================

JMAK5 registers a system-wide hotkey through this module (``ptt.GlobalHotkey``)
so the agent can be summoned without switching windows.  On a desktop that is a
Quartz / Win32 / X11 key listener.

On Termux there is no desktop session and no global key listener: a system-wide
key would need an Android accessibility service, which the app does not install.
This adapter exists so the feature reports the truth instead of failing with a
ModuleNotFoundError, and so the parts of the overlay that do work on Android —
the header button, the in-page Alt+Space shortcut and the floating panel — keep
working.

Nothing here pretends to be a hotkey: ``start()`` returns False and ``reason``
says why.
"""
from __future__ import annotations

REASON = ("a system-wide hotkey needs a desktop session; on Termux use the "
          "Overlay button in the header, or Alt+Space inside the page")


class GlobalHotkey:
    """API-compatible stand-in for the desktop GlobalHotkey listener."""

    def __init__(self, spec: str = "", on_down=None, on_up=None):
        self.spec = str(spec or "")
        self._on_down = on_down
        self._on_up = on_up
        self._backend = "termux"
        self._trusted = False
        self._thread = None
        self.reason = REASON

    # the desktop API the overlay drives ────────────────────────────────────
    def start(self) -> bool:
        return False

    def stop(self) -> None:
        return None

    def set_spec(self, spec: str) -> bool:
        self.spec = str(spec or "")
        return False


def available() -> bool:
    """True when this platform can register a system-wide key."""
    return False


def state() -> dict:
    return {"available": False, "reason": REASON, "backend": "termux"}
