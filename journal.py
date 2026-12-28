"""
journal.py — the append-only journal for JMAK5 Termux
==============================================

Extracted from the old ``strategy.py`` module when the trading sections were
removed.  The journal itself was never trading-specific: it is the app's
activity log — every finished task, every note the agent (or the user) writes.

Nothing here touches the agent loop's logic: ``note_run_outcome`` is called at
the end of a run and only appends one line of JSON.

Storage (under ``~/.jmak5`` — ``JMAK5_HOME`` overrides it, for tests):
    journal.jsonl     one JSON object per line, newest last (file order)
"""
from __future__ import annotations

import json
import os
import threading
import time

MAX_TASK = 200
MAX_DETAIL = 400

# events the UI filter chips map to
KIND_EVENTS = {
    "runs": ("run_started", "run_completed", "run_incomplete",
             "task_completed", "task_incomplete"),
    "steps": ("step_done", "step_failed"),
    "notes": ("note",),
    "workflow": ("workflow_run", "workflow_error", "workflow_retry"),
    "security": ("permission_denied", "command_blocked", "emergency_stop",
                 "sensitive_detected", "file_blocked"),
    "agents": ("agent_created", "agent_updated", "agent_deleted",
               "agent_spawned", "collab_started", "collab_finished"),
    "system": ("monitor_alert", "crash_detected", "cleanup_suggested",
               "maintenance"),
}

_LOCK = threading.RLock()


# ---------------------------------------------------------------------------
# paths
# ---------------------------------------------------------------------------
def home() -> str:
    """Data directory.  ``JMAK5_HOME`` (env) wins so tests can sandbox it."""
    return (os.environ.get("JMAKTERMUX_HOME")
            or os.path.expanduser("~/.jmaktermux"))


def journal_path() -> str:
    return os.path.join(home(), "journal.jsonl")


# ---------------------------------------------------------------------------
# journal — append-only JSONL, never raises
# ---------------------------------------------------------------------------
def _one_line(v, n=MAX_DETAIL) -> str:
    return " ".join(str(v if v is not None else "").split())[:n]


def journal(event: str, **fields):
    """Append one entry to the journal.  Never raises.  Returns the entry."""
    try:
        entry = {"event": str(event)}
        entry.update(fields)
        entry.setdefault("ts", time.time())
        entry.setdefault("time", time.strftime("%Y-%m-%d %H:%M:%S"))
        with _LOCK:
            d = home()
            if d and not os.path.isdir(d):
                os.makedirs(d, exist_ok=True)
            with open(journal_path(), "a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, default=str) + "\n")
        return entry
    except Exception:
        return None


def describe_entry(e: dict) -> str:
    """One-line human summary of a journal entry (the UI shows this)."""
    ev = str(e.get("event") or "")
    if ev in ("step_done", "step_failed"):
        verb = "done" if ev == "step_done" else "FAILED"
        return (f"step {e.get('step')}/{e.get('steps_total', '?')} "
                f"“{_one_line(e.get('step_name'), 90)}” {verb} — {_one_line(e.get('detail'), 200)}")
    if ev == "run_started":
        return f"run started · {e.get('agent', '')} · {_one_line(e.get('task'), 120)}"
    if ev == "run_completed":
        return f"run COMPLETED · {e.get('agent', '')} · {_one_line(e.get('task'), 120)}"
    if ev == "run_incomplete":
        return (f"run INCOMPLETE · {e.get('agent', '')} · "
                f"{_one_line(e.get('detail'), 160)}")
    if ev == "note":
        return _one_line(e.get("text"), 300)
    if ev == "task_completed":
        return f"task completed · {_one_line(e.get('task'), 120)}"
    if ev == "task_incomplete":
        return f"task incomplete · {_one_line(e.get('task'), 120)}"
    return _one_line(e.get("detail") or e.get("text") or "", 300)


def read_journal(limit: int = 200, kind: str = "") -> list:
    """Last ``limit`` journal entries, NEWEST FIRST.  ``kind`` filters by chip."""
    try:
        limit = max(1, min(2000, int(limit)))
    except Exception:
        limit = 200
    want = KIND_EVENTS.get(str(kind or "").lower())
    out = []
    try:
        with open(journal_path(), "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    e = json.loads(line)
                except Exception:
                    continue
                if not isinstance(e, dict):
                    continue
                if want and e.get("event") not in want:
                    continue
                e["line"] = describe_entry(e)
                out.append(e)
    except Exception:
        return []
    return out[-limit:][::-1]


def clear_journal() -> int:
    """Truncate the journal.  Returns how many entries were removed."""
    with _LOCK:
        n = len(read_journal(2000))
        try:
            os.makedirs(home(), exist_ok=True)
            with open(journal_path(), "w", encoding="utf-8") as fh:
                fh.write("")
        except Exception:
            return 0
        return n


def note_run_outcome(agent_name: str, user_input, out, ok: bool):
    """Called once when a run finishes — journals the outcome.  Never raises."""
    try:
        task = _one_line(user_input, MAX_TASK)
        text = _one_line(out, MAX_DETAIL)
        journal("run_completed" if ok else "run_incomplete",
                agent=agent_name, task=task, ok=bool(ok), detail=text)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# tools — the journal is always available to the agent
# ---------------------------------------------------------------------------
JOURNAL_TOOL_NAMES = ("journal_note", "journal_read")
TOOL_NAMES = JOURNAL_TOOL_NAMES


def base_tool_schemas() -> list:
    """The journal tools — always available."""
    return [
        {"name": "journal_note",
         "description": ("Write a note into JMAK5's journal. The user reads the journal "
                         "in the 📓 Journal panel."),
         "parameters": {"type": "object",
                        "properties": {"text": {"type": "string", "description": "The note"}},
                        "required": ["text"]}},
        {"name": "journal_read",
         "description": "Read the most recent journal entries.",
         "parameters": {"type": "object",
                        "properties": {"limit": {"type": "integer",
                                                 "description": "How many entries (default 20)"}},
                        "required": []}},
    ]


def handle_tool(name: str, args: dict, ctx: dict = None, agent=None):
    """Dispatch the journal tools.  Returns ``(ok, text)``."""
    args = dict(args or {})
    if name == "journal_note":
        text = _one_line(args.get("text"), 600)
        if not text:
            return False, "text is required"
        journal("note", text=text, source="agent")
        return True, f"Journal note saved: {text[:200]}"
    if name == "journal_read":
        try:
            lim = max(1, min(200, int(args.get("limit") or 20)))
        except Exception:
            lim = 20
        entries = read_journal(lim)
        if not entries:
            return True, "The journal is empty."
        return True, "\n".join(f"{e.get('time', '')} · {e.get('event', '')} · {e.get('line', '')}"
                               for e in entries)
    return False, f"unknown journal tool '{name}'"
