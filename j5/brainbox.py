"""
j4/brainbox.py — the Brain Box and Continuous Mode
==================================================

Feature 12.  A small pop-up in the compose area of JMAK5:

  * **Brain Box** — the user writes a standing prompt / set of instructions
    once, and it is attached to *every* command or task they send from then on.
    It can be global or scoped to the active project, and it can be switched
    off with one click without losing the text.
  * **Continuous mode** — keep the agent working until the user stops it.  Each
    time a run finishes, a continuation prompt is sent again (with the Brain Box
    attached), up to a configurable number of rounds, until Stop is pressed.

The prefix is built by ``build_prefix()`` and is prepended to the user message
in app.py's /api/run — additive: with an empty Brain Box it returns "" and the
message is byte-for-byte what it was before.

Storage: j4_brainbox.json
"""
from __future__ import annotations

import threading
import time

from . import store

BB_FILE = "j4_brainbox.json"
# JMAK5: the old hard cap was 6000 characters and it silently clipped the
# user's standing instructions mid-word.  24k holds a full spec.
BRAINBOX_MAX = 24000

_LOCK = threading.RLock()
_STOP = threading.Event()
_CONT = {"on": False, "round": 0, "thread": None, "last": "", "started": 0.0,
         "limit": 0, "session": ""}
_CONTEXT = {}


# ---------------------------------------------------------------------------
# storage
# ---------------------------------------------------------------------------
def _doc() -> dict:
    d = store.read_json(BB_FILE, None)
    if not isinstance(d, dict):
        d = {}
    d.setdefault("text", "")
    d.setdefault("enabled", False)
    d.setdefault("scope", "global")          # global | project
    d.setdefault("continuous", {"rounds": 10, "prompt": "Keep going and finish the "
                                "whole job. Verify each step before moving on."})
    if not isinstance(d.get("projects"), dict):
        d["projects"] = {}
    return d


def _save(d: dict) -> bool:
    return store.write_json(BB_FILE, d)


def state() -> dict:
    d = _doc()
    return {"ok": True, "text": d.get("text", ""), "enabled": bool(d.get("enabled")),
            "max": BRAINBOX_MAX, "chars": len(d.get("text", "") or ""),
            "scope": d.get("scope", "global"), "projects": d.get("projects", {}),
            "continuous": {"on": _CONT["on"], "round": _CONT["round"],
                           "limit": d["continuous"].get("rounds", 10),
                           "last": _CONT["last"],
                           "started": _CONT["started"]},
            "continuous_prompt": d["continuous"].get("prompt", "")}


def set_text(text: str, enabled: bool = None, scope: str = "") -> dict:
    with _LOCK:
        d = _doc()
        d["text"] = str(text or "")[:BRAINBOX_MAX]
        if enabled is not None:
            d["enabled"] = bool(enabled)
        elif d["text"].strip():
            d["enabled"] = True
        if scope in ("global", "project"):
            d["scope"] = scope
        _save(d)
    return {"ok": True, **{k: v for k, v in state().items() if k != "ok"}}


def set_project_text(pid: str, text: str) -> dict:
    with _LOCK:
        d = _doc()
        d["projects"][str(pid or "")] = str(text or "")[:BRAINBOX_MAX]
        _save(d)
    return {"ok": True, "projects": d["projects"]}


def set_continuous_settings(rounds: int = 10, prompt: str = "") -> dict:
    with _LOCK:
        d = _doc()
        try:
            d["continuous"]["rounds"] = max(1, min(200, int(rounds or 10)))
        except Exception:
            d["continuous"]["rounds"] = 10
        if prompt is not None and str(prompt).strip():
            d["continuous"]["prompt"] = str(prompt)[:1000]
        _save(d)
    return {"ok": True, "continuous": d["continuous"]}


# ---------------------------------------------------------------------------
# the prefix that rides along with every message
# ---------------------------------------------------------------------------
def build_prefix(project_id: str = "") -> str:
    """The Brain Box text to prepend to a user message. Empty when switched off."""
    d = _doc()
    if not d.get("enabled"):
        return ""
    parts = []
    text = str(d.get("text") or "").strip()
    if text:
        parts.append(text)
    if project_id and d["projects"].get(project_id):
        parts.append(str(d["projects"][project_id]).strip())
    if not parts:
        return ""
    return ("\n\n[BRAIN BOX — standing instructions from the user. They apply to THIS "
            "request and every request until the user turns them off. Follow them "
            "exactly.]\n" + "\n\n".join(parts))


# ---------------------------------------------------------------------------
# continuous mode
# ---------------------------------------------------------------------------
def continuous_start(rounds: int = 0, first_message: str = "", agent: str = "") -> dict:
    runner = _CONTEXT.get("run_agent")
    if not callable(runner):
        return {"ok": False, "error": "no AI runner is configured — start JMAK5 with a model"}
    if _CONT["on"]:
        return {"ok": True, "already": True, **{k: v for k, v in state().items() if k != "ok"}}
    d = _doc()
    limit = int(rounds or d["continuous"].get("rounds", 10) or 10)
    if not first_message:
        return {"ok": False, "error": "say what the agent should keep working on"}
    _STOP.clear()
    _CONT.update({"on": True, "round": 0, "last": "", "started": time.time(),
                  "limit": max(1, min(500, limit)), "agent": agent})
    _publish({"type": "continuous", "on": True, "round": 0, "limit": _CONT["limit"]})

    def loop():
        msg = first_message
        prefix = build_prefix()
        while not _STOP.is_set() and _CONT["round"] < _CONT["limit"]:
            _CONT["round"] += 1
            ok = False
            try:
                ok, out = runner(msg + (prefix or ""), agent)
                _CONT["last"] = str(out or "")[:2000]
            except Exception as e:
                _CONT["last"] = f"{type(e).__name__}: {e}"
            _publish({"type": "continuous", "on": True, "round": _CONT["round"],
                      "limit": _CONT["limit"], "last": _CONT["last"][:400],
                      "done": bool(ok)})
            if _STOP.is_set():
                break
            if _STOP.wait(0.4):
                break
            # the continuation prompt for the next round
            msg = (d["continuous"].get("prompt")
                   or "Keep going and finish the whole job.") + \
                  "\n\nOriginal request: " + first_message
        _CONT["on"] = False
        _publish({"type": "continuous", "on": False, "round": _CONT["round"],
                  "limit": _CONT["limit"]})
        store.to_journal("continuous_finished", detail=f"{_CONT['round']} round(s)")

    t = threading.Thread(target=loop, daemon=True, name="j4-continuous")
    _CONT["thread"] = t
    t.start()
    store.to_journal("continuous_started", detail=first_message[:200],
                     rounds=_CONT["limit"])
    return {"ok": True, **{k: v for k, v in state().items() if k != "ok"}}


def continuous_stop() -> dict:
    _STOP.set()
    _CONT["on"] = False
    try:
        fn = _CONTEXT.get("cancel_run")
        if callable(fn):
            fn()
    except Exception:
        pass
    _publish({"type": "continuous", "on": False, "round": _CONT["round"],
              "limit": _CONT["limit"], "stopped": True})
    store.to_journal("continuous_stopped", detail=f"stopped after {_CONT['round']} round(s)")
    return {"ok": True, "on": False, "round": _CONT["round"]}


def _publish(event: dict):
    try:
        bus = _CONTEXT.get("bus")
        if bus is not None:
            bus.publish(event)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# JMAK5 migration — the old "type the security key 2323" rule is gone
# ---------------------------------------------------------------------------
# JMAK5 gated destructive actions with a sentence in this text box that asked
# the agent to demand the literal string "2323".  That is a prompt instruction,
# not a lock: anyone who could edit the Brain Box could delete it, and one
# shared string protected every profile.  JMAK5 replaces it with a real
# per-profile access code hashed in j4/security.py.
_REPLACEMENT = ("Irreversible actions (deleting files, destructive shell "
                "commands, financial steps) are gated by the active profile's "
                "access code: stop and ask the user to enter it in "
                "Security \u25b8 Access code.")
_LEGACY_KEY = "2323"


def strip_legacy_key(text: str) -> tuple:
    """Remove the 2323 rule.  Returns (new_text, changed)."""
    t = str(text or "")
    if _LEGACY_KEY not in t:
        return t, False
    out = []
    for sentence in _split_sentences(t):
        if _LEGACY_KEY in sentence:
            # keep the surrounding rule, drop only the "provide the key" clause
            if sentence.strip().lower().startswith("unless"):
                continue
            head = sentence.split("unless")[0].strip()
            if head:
                out.append(head if head.endswith(".") else head + ".")
            continue
        out.append(sentence)
    new = "\n".join(x.strip() for x in out if x.strip())
    if _REPLACEMENT not in new:
        new = (new.rstrip() + (" " if new.strip() else "") + _REPLACEMENT)
    return new, True


def _split_sentences(text: str) -> list:
    """Split on line breaks first (the Brain Box is a bullet list)."""
    parts = []
    for line in str(text or "").splitlines():
        if not line.strip():
            continue
        parts.append(line)
    return parts


def _migrate_legacy_key() -> str:
    d = _doc()
    new, changed = strip_legacy_key(d.get("text", ""))
    if changed:
        d["text"] = new[:BRAINBOX_MAX]
        _save(d)
        return "removed the legacy 2323 rule from the Brain Box"
    return ""


def boot(context: dict):
    _CONTEXT.update(context or {})
    note = ""
    try:
        note = _migrate_legacy_key()
    except Exception as e:
        note = f"legacy-key migration failed: {e}"
    return ("brain box ready" + (f" · {note}" if note else ""))


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
def get_state(qs):
    return state()


def post_text(body):
    b = body or {}
    return set_text(b.get("text", ""), b.get("enabled"), b.get("scope", ""))


def post_project(body):
    b = body or {}
    return set_project_text(b.get("project", ""), b.get("text", ""))


def post_continuous_settings(body):
    b = body or {}
    return set_continuous_settings(b.get("rounds", 10), b.get("prompt", ""))


def post_continuous_start(body):
    b = body or {}
    return continuous_start(int(b.get("rounds", 0) or 0), b.get("message", ""),
                            b.get("agent", ""))


def post_continuous_stop(body):
    return continuous_stop()


GET = {
    "brainbox": get_state,
}
POST = {
    "brainbox/text": post_text,
    "brainbox/project": post_project,
    "brainbox/continuous/settings": post_continuous_settings,
    "brainbox/continuous/start": post_continuous_start,
    "brainbox/continuous/stop": post_continuous_stop,
}
