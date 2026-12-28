"""
j4/cognition.py — Context Awareness · Self-Correction · Task Planning · Memory
==============================================================================

Features 4 and 5.

4a **Context Awareness** — JMAK5 keeps a live picture of what the user is doing:
   the frontmost application and window, the clipboard head, the active project,
   the agents in play, the recent journal trail and the time of day.  That
   picture is condensed into a short block that is appended to the system prompt
   (``context_prompt()``) so the agent answers in the context of the real work
   instead of in a vacuum.

4b **Self-Correction** — when a command, tool or module fails, the failure text
   is matched against a library of repair rules.  Each rule knows the concrete
   recovery action (install the missing package, create the missing folder,
   retry with backoff, repair a corrupt JSON store, re-run the compile check…).
   ``attempt_fix()`` applies the fix and reports whether it worked; every
   attempt is logged to ``j4_selfheal.jsonl`` so the user can see JMAK5 fixing
   itself.  ``guarded(fn)`` runs a callable and auto-corrects one failure.

5a **Task Planning** — a complex instruction is decomposed into ordered,
   verifiable subtasks with dependencies.  The planner understands the common
   English joiners ("then", "after that", "and also"), numbered lists, commas
   with a shared verb, and it knows which subtask kinds need verification.

5b **Long-Term Memory** — durable facts, preferences and lessons with a
   importance score.  Recall ranks by importance x recency x keyword overlap, so
   memories fade when they stop mattering instead of growing forever.

Storage: j4_context.json · j4_plans.json · j4_memory.json · j4_selfheal.jsonl
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import time

from . import store

CONTEXT_FILE = "j4_context.json"
PLANS_FILE = "j4_plans.json"
MEMORY_FILE = "j4_memory.json"
HEAL_LOG = "j4_selfheal.jsonl"

MAX_MEMORIES = 4000


# ===========================================================================
# 4a — CONTEXT AWARENESS
# ===========================================================================
def _osascript(script: str) -> str:
    try:
        r = subprocess.run(["osascript", "-e", script], capture_output=True,
                           timeout=4, text=True)
        return (r.stdout or "").strip()
    except Exception:
        return ""


def frontmost_app() -> dict:
    """The app + window the user is looking at right now (macOS)."""
    app = _osascript('tell application "System Events" to get name of first '
                     'application process whose frontmost is true')
    title = ""
    if app:
        title = _osascript('tell application "System Events" to tell process "%s" '
                           'to try\n get name of front window\nend try' % app.replace('"', ""))
    return {"app": app or "", "window": title or ""}


def clipboard_head(n: int = 200) -> str:
    try:
        r = subprocess.run(["pbpaste"], capture_output=True, timeout=3, text=True)
        return (r.stdout or "")[:n]
    except Exception:
        return ""


def _recent_journal(n: int = 6) -> list:
    try:
        import journal as _j
        return [e.get("line", "") for e in _j.read_journal(n)]
    except Exception:
        return []


def active_project() -> dict:
    try:
        from . import workspaces
        return workspaces.active_project() or {}
    except Exception:
        return {}


def active_agents() -> list:
    try:
        from . import agents
        return [f"{a.get('emoji', '')} {a.get('name')}" for a in agents.list_agents()
                if a.get("enabled", True)]
    except Exception:
        return []


def snapshot(refresh_window: bool = True) -> dict:
    """Everything JMAK5 currently knows about the user's context."""
    saved = store.read_json(CONTEXT_FILE, {}) or {}
    win = frontmost_app() if refresh_window else {
        "app": saved.get("app", ""), "window": saved.get("window", "")}
    proj = active_project()
    snap = {
        "app": win.get("app", ""),
        "window": win.get("window", ""),
        "focus": saved.get("focus", ""),
        "project": proj.get("name", ""),
        "project_root": proj.get("root", ""),
        "clipboard": clipboard_head(),
        "recent": _recent_journal(6),
        "agents": active_agents(),
        "time": store.stamp(),
        "hour": time.localtime().tm_hour,
        "part_of_day": ("morning" if time.localtime().tm_hour < 12 else
                        "afternoon" if time.localtime().tm_hour < 18 else "evening"),
        "ts": store.now(),
    }
    store.write_json(CONTEXT_FILE, snap)
    return snap


def set_focus(text: str) -> dict:
    text = " ".join(str(text or "").split())[:400]
    d = store.read_json(CONTEXT_FILE, {}) or {}
    d["focus"] = text
    d["focus_ts"] = store.now()
    store.write_json(CONTEXT_FILE, d)
    return {"ok": True, "focus": text}


def context_prompt() -> str:
    """The block appended to the system prompt so the agent knows the context."""
    try:
        s = snapshot()
    except Exception:
        return ""
    lines = ["# Context — what the user is working on right now"]
    if s.get("focus"):
        lines.append(f"- The user says they are working on: {s['focus']}")
    if s.get("project"):
        lines.append(f"- Active project: {s['project']}"
                     + (f" (root: {s['project_root']})" if s.get("project_root") else ""))
    if s.get("app"):
        lines.append(f"- Frontmost app: {s['app']}"
                     + (f" — window “{s['window']}”" if s.get("window") else ""))
    if s.get("clipboard"):
        one = " ".join(s["clipboard"].split())[:120]
        if one:
            lines.append(f"- Clipboard currently holds: “{one}”")
    if s.get("recent"):
        lines.append("- Recent activity: " + " | ".join(s["recent"][:3])[:300])
    if s.get("agents"):
        lines.append("- Available agents: " + ", ".join(s["agents"]))
    lines.append(f"- Local time: {s.get('time')} ({s.get('part_of_day')})")
    lines.append("Use this context to resolve vague requests. If the user says "
                 "“this file” or “that page”, it is probably what is on screen now.")
    return "\n".join(lines)


# ===========================================================================
# 4b — SELF-CORRECTION
# ===========================================================================
# Each rule: (id, regex on the failure text, description, fix callable, needs_confirm)
def _fix_pip_install(match):
    mod = match.group("mod")
    alias = {"PIL": "Pillow", "cv2": "opencv-python", "yaml": "pyyaml",
             "sklearn": "scikit-learn", "Cocoa": "pyobjc-framework-Cocoa",
             "Quartz": "pyobjc-framework-Quartz", "Vision": "pyobjc-framework-Vision",
             "ApplicationServices": "pyobjc-framework-ApplicationServices",
             "AppKit": "pyobjc-framework-Cocoa", "objc": "pyobjc-core"}
    pkg = alias.get(mod, mod)
    try:
        r = subprocess.run(["python3", "-m", "pip", "install", "--quiet", pkg],
                           capture_output=True, timeout=180, text=True)
        return {"ok": r.returncode == 0, "detail": f"pip install {pkg}",
                "stdout": (r.stdout or "")[-300:], "stderr": (r.stderr or "")[-300:]}
    except Exception as e:
        return {"ok": False, "detail": f"pip install {pkg} failed: {e}"}


def _fix_make_dir(match):
    p = match.group("path")
    try:
        os.makedirs(p, exist_ok=True)
        return {"ok": os.path.isdir(p), "detail": f"created folder {p}"}
    except Exception as e:
        return {"ok": False, "detail": f"could not create {p}: {e}"}


def _fix_repair_json(match):
    name = match.group("file")
    try:
        from . import store as _s
        p = _s.path(name)
        if not os.path.exists(p):
            return {"ok": False, "detail": f"{name} does not exist"}
        with open(p, "r", encoding="utf-8") as fh:
            raw = fh.read()
        try:
            json.loads(raw)
            return {"ok": True, "detail": f"{name} is valid JSON after all"}
        except Exception:
            pass
        backup = p + ".broken"
        try:
            with open(backup, "w", encoding="utf-8") as fh:
                fh.write(raw)
        except Exception:
            pass
        with open(p, "w", encoding="utf-8") as fh:
            fh.write("{}")
        return {"ok": True, "detail": f"reset {name} to {{}} and kept {os.path.basename(backup)}"}
    except Exception as e:
        return {"ok": False, "detail": f"repair failed: {e}"}


def _fix_retry(match):
    return {"ok": True, "detail": "transient failure — retry with a short backoff",
            "retry": True}


def _fix_compile(match):
    path = match.group("path")
    try:
        r = subprocess.run(["python3", "-m", "py_compile", path],
                           capture_output=True, timeout=60, text=True)
        return {"ok": r.returncode == 0, "detail": f"py_compile {path}",
                "stderr": (r.stderr or "")[-400:]}
    except Exception as e:
        return {"ok": False, "detail": f"compile check failed: {e}"}


def _fix_free_port(match):
    port = match.group("port")
    hint = ("the port is busy — pick another one (app.py --port N) or find and close "
            "the process listening on it")
    found = ""
    try:
        r = subprocess.run(["lsof", "-nP", f"-iTCP:{port}", "-sTCP:LISTEN"],
                           capture_output=True, timeout=10, text=True)
        found = (r.stdout or "").strip().splitlines()[-1] if (r.stdout or "").strip() else ""
    except Exception:
        pass
    return {"ok": False, "detail": hint, "listener": found, "needs_user": True}


RULES = [
    ("pip_install", re.compile(r"ModuleNotFoundError: No module named ['\"](?P<mod>[\w\.]+)['\"]"),
     "A python module is missing", _fix_pip_install, False),
    ("make_dir", re.compile(r"(?:FileNotFoundError|No such file or directory).*?"
                            r"(?:No such file or directory: )?['\"](?P<path>/[^'\"]+)['\"]"),
     "A folder on the path is missing", _fix_make_dir, False),
    ("repair_json", re.compile(r"(?:JSONDecodeError|Expecting value).*?(?P<file>[\w\-]+\.json)?"),
     "A JSON store is corrupt", _fix_repair_json, False),
    ("retry", re.compile(r"TimeoutError|ConnectionError|Temporary failure|"
                         r"Connection reset|timed out|HTTP 50\d"),
     "A transient network/IO failure", _fix_retry, False),
    ("compile", re.compile(r"SyntaxError.*?(?:File \"(?P<path>[^\"]+)\")?"),
     "A python file has a syntax error", _fix_compile, False),
    ("port", re.compile(r"Address already in use|port (?P<port>\d+) is already in use"),
     "The HTTP port is busy", _fix_free_port, False),
    ("permission", re.compile(r"PermissionError|Operation not permitted|Permission denied"),
     "macOS denied a permission — grant it in System Settings ▸ Privacy & Security",
     None, True),
]


def _log_heal(entry: dict):
    store.append_jsonl(HEAL_LOG, entry, cap=1000)


def match_rule(error_text: str):
    text = str(error_text or "")
    for rid, rx, desc, fn, needs_user in RULES:
        m = rx.search(text)
        if m:
            return {"id": rid, "description": desc, "match": m,
                    "fixable": fn is not None, "needs_user": needs_user,
                    "matched": m.group(0)[:200]}
    return None


def diagnose_error(error_text: str, auto_apply: bool = False) -> dict:
    """Look at a failure and say what JMAK5 would do about it."""
    hit = match_rule(error_text)
    if not hit:
        return {"ok": True, "matched": False,
                "diagnosis": "No known repair rule matches this failure.",
                "suggestion": ("Verify the real state with a read-only tool, then "
                               "retry the smallest possible step."),
                "applied": False}
    out = {"ok": True, "matched": True, "rule": hit["id"],
           "diagnosis": hit["description"], "fixable": hit["fixable"],
           "needs_user": hit["needs_user"], "matched_text": hit["matched"],
           "applied": False}
    if auto_apply and hit["fixable"]:
        res = apply_rule(hit, error_text)
        out["applied"] = True
        out["result"] = res
        out["ok"] = bool(res.get("ok", True))
    return out


def apply_rule(hit: dict, error_text: str = "") -> dict:
    rid = hit.get("id")
    fn = next((f for r, _, _, f, _ in RULES if r == rid), None)
    if fn is None:
        return {"ok": False, "detail": "this failure needs the user (permissions)"}
    try:
        res = fn(hit.get("match"))
    except Exception as e:
        res = {"ok": False, "detail": f"{type(e).__name__}: {e}"}
    _log_heal({"ts": store.stamp(), "rule": rid, "error": str(error_text)[:400],
               "result": res.get("detail", "")[:300], "ok": bool(res.get("ok"))})
    store.to_journal("self_correction", rule=rid,
                     detail=str(res.get("detail", ""))[:200],
                     ok=bool(res.get("ok")))
    return res


def auto_correct(error_text: str) -> dict:
    """Diagnose + apply a fix when the rule allows it. Returns the full report."""
    return diagnose_error(error_text, auto_apply=True)


def heal_history(limit: int = 100) -> list:
    return store.read_jsonl(HEAL_LOG, limit)


def guarded(fn, *a, **kw):
    """Run ``fn``; on failure try to self-correct once and retry."""
    try:
        return True, fn(*a, **kw)
    except Exception as e:
        first = f"{type(e).__name__}: {e}"
        rep = diagnose_error(first, auto_apply=True)
        if rep.get("applied") and (rep.get("result") or {}).get("retry"):
            time.sleep(1.0)
            try:
                return True, fn(*a, **kw)
            except Exception as e2:
                return False, f"{type(e2).__name__}: {e2}"
        if rep.get("applied") and (rep.get("result") or {}).get("ok"):
            try:
                return True, fn(*a, **kw)
            except Exception as e3:
                return False, f"{type(e3).__name__}: {e3}"
        return False, first


# ===========================================================================
# 5a — TASK PLANNING
# ===========================================================================
_SPLITTERS = [
    r"\s*(?:,?\s+(?:and\s+)?then\s+|;\s*|\.\s+then\s+)",
    r"\s+(?:after that|afterwards|next|finally|lastly)\s+",
    r"\s+and\s+also\s+",
    r",\s+(?=(?:verify|check|download|email|send|install|write|read|create|delete|"
    r"run|open|save|confirm|list|show|find|search|edit|move|copy|rename|build|test|"
    r"call|get|make|add|remove|update|close|start|stop|upload|post|print|wait|click|"
    r"type|screenshot|tell|ask|summarise|summarize)\b)",
]
_NUMBERED = re.compile(r"(?:^|\s)(?:\d{1,2}[\.\)]|[-*\u2022])\s+")


def _split_once(text: str):
    """Split on the first sequencing marker that actually splits ``text``."""
    for rx in _SPLITTERS:
        parts = [p.strip(" ,.;") for p in re.split(rx, text) if p and p.strip(" ,.;")]
        if len(parts) > 1:
            return parts
    return None


def decompose(goal: str, _depth: int = 0) -> list:
    """Break a complex instruction into ordered subtasks (no LLM needed)."""
    goal = " ".join(str(goal or "").split())
    if not goal:
        return []
    # 1. an explicit numbered / bulleted list wins
    if _NUMBERED.search(goal):
        parts = [p.strip(" ,.;") for p in _NUMBERED.split(goal) if p and p.strip(" ,.;")]
        if len(parts) > 1:
            out = []
            for p in parts:
                out.extend(decompose(p, _depth + 1) if _depth < 3 else
                           [{"text": p, "kind": _kind(p)}])
            return out
    # 2. sequencing words — and recurse so "A then B, C and also D" fully splits
    parts = _split_once(goal)
    if parts and _depth < 3:
        out = []
        for p in parts:
            out.extend(decompose(p, _depth + 1))
        return out
    # 3. a shared verb over a comma list: "open X, Y and Z"
    m = re.match(r"^([a-z]+)\s+(.+)$", goal, re.I)
    if m and "," in m.group(2) and len(goal) < 160:
        verb = m.group(1).lower()
        items = [i.strip() for i in re.split(r",|\band\b", m.group(2)) if i.strip()]
        # only when every item is a short noun phrase with NO verb of its own
        _v = re.compile(r"\b(verify|check|download|email|send|install|write|read|"
                        r"create|delete|run|open|save|then|also|confirm|list|"
                        r"show|find|search|edit|move|copy|rename|build|test)\b", re.I)
        if (len(items) > 1 and all(len(i) < 40 and len(i.split()) <= 3
                                   and not _v.search(i) for i in items)):
            return [{"text": f"{verb} {i}", "kind": _kind(f"{verb} {i}")} for i in items]
    return [{"text": goal, "kind": _kind(goal)}]


def _kind(text: str) -> str:
    t = text.lower()
    if re.search(r"\b(install|download|create|write|edit|save|delete|remove|move|rename|copy)\b", t):
        return "mutate"
    if re.search(r"\b(check|verify|confirm|assert|read|list|show|inspect|find|search|open)\b", t):
        return "verify"
    if re.search(r"\b(plan|design|decide|choose|think)\b", t):
        return "plan"
    if re.search(r"\b(run|execute|test|build|compile|deploy)\b", t):
        return "execute"
    return "do"


def _plans() -> list:
    d = store.read_json(PLANS_FILE, None)
    return d.get("plans", []) if isinstance(d, dict) else []


def _save_plans(items: list):
    return store.write_json(PLANS_FILE, {"plans": items[-200:]})


def create_plan(goal: str, steps: list = None) -> dict:
    goal = " ".join(str(goal or "").split())
    if not goal:
        return {"ok": False, "error": "goal is required"}
    if steps:
        subs = [{"text": " ".join(str(s).split()), "kind": _kind(str(s))} for s in steps if str(s).strip()]
    else:
        subs = decompose(goal)
    plan = {
        "id": store.new_id("pl"),
        "goal": goal,
        "steps": [{"n": i + 1, "text": s["text"], "kind": s["kind"],
                   "status": "pending", "evidence": "", "depends_on": [i] if i else []}
                  for i, s in enumerate(subs)],
        "status": "pending", "created": store.stamp(), "updated": store.stamp(),
        "done_count": 0, "total": len(subs),
    }
    items = _plans()
    items.append(plan)
    _save_plans(items)
    return {"ok": True, "plan": plan}


def update_plan(plan_id: str, n: int, status: str, evidence: str = "") -> dict:
    """Mark a subtask. 'done' requires evidence — the app's proof rule."""
    items = _plans()
    for p in items:
        if p.get("id") != plan_id:
            continue
        for s in p["steps"]:
            if s["n"] == int(n):
                if status == "done" and not str(evidence or "").strip():
                    return {"ok": False, "error": "evidence is required to mark a step done"}
                s["status"] = status
                s["evidence"] = str(evidence or "")[:400]
                p["updated"] = store.stamp()
                p["done_count"] = sum(1 for x in p["steps"] if x["status"] == "done")
                p["status"] = ("completed" if p["done_count"] == len(p["steps"]) else
                               "failed" if any(x["status"] == "failed" for x in p["steps"])
                               else "in_progress")
                _save_plans(items)
                return {"ok": True, "plan": p}
        return {"ok": False, "error": "step not found"}
    return {"ok": False, "error": "plan not found"}


def list_plans() -> list:
    return _plans()[::-1]


def plan_prompt(goal: str = "") -> str:
    """The planning discipline block for the system prompt."""
    subs = decompose(goal) if goal else []
    lines = ["# Task planning discipline",
             "For anything that needs more than one action, break it into ordered "
             "subtasks FIRST, then execute them one at a time. A subtask is only "
             "done when a tool result proves it. Sequence is a hard rule — never "
             "skip ahead."]
    if subs:
        lines.append("Suggested decomposition of the current request:")
        for i, s in enumerate(subs):
            lines.append(f"  {i + 1}. [{s['kind']}] {s['text']}")
    return "\n".join(lines)


# ===========================================================================
# 5b — LONG-TERM MEMORY
# ===========================================================================
def _mem() -> dict:
    d = store.read_json(MEMORY_FILE, None)
    if not isinstance(d, dict):
        d = {}
    if not isinstance(d.get("items"), list):
        d["items"] = []
    return d


def _save_mem(d: dict):
    if len(d["items"]) > MAX_MEMORIES:
        # keep the most important / most recent
        d["items"].sort(key=lambda m: (m.get("importance", 3) * 0.6
                                       + (m.get("uses", 0) * 0.1)
                                       + (m.get("ts", 0) / 1e10)), reverse=True)
        d["items"] = d["items"][:MAX_MEMORIES]
    return store.write_json(MEMORY_FILE, d)


def remember(text: str, kind: str = "fact", importance: int = 3,
             tags: list = None, source: str = "user") -> dict:
    text = " ".join(str(text or "").split())
    if not text:
        return {"ok": False, "error": "text is required"}
    d = _mem()
    for m in d["items"]:
        if m.get("text", "").lower() == text.lower():
            m["importance"] = max(int(m.get("importance", 3)), int(importance))
            m["uses"] = int(m.get("uses", 0)) + 1
            m["ts"] = store.now()
            _save_mem(d)
            return {"ok": True, "memory": m, "duplicate": True}
    item = {"id": store.new_id("mm"), "text": text[:2000], "kind": kind or "fact",
            "importance": max(1, min(5, int(importance))),
            "tags": tags if isinstance(tags, list) else
                    [t.strip() for t in str(tags or "").split(",") if t.strip()],
            "source": source, "created": store.stamp(), "ts": store.now(), "uses": 0}
    d["items"].append(item)
    _save_mem(d)
    return {"ok": True, "memory": item}


def recall(query: str = "", limit: int = 10, kind: str = "") -> list:
    """Rank memories by keyword overlap x importance x recency."""
    d = _mem()
    q = (query or "").lower().strip()
    words = [w for w in re.split(r"\W+", q) if len(w) > 2]
    now = store.now()
    scored = []
    for m in d["items"]:
        if kind and m.get("kind") != kind:
            continue
        text = (m.get("text") or "").lower()
        tags = " ".join(m.get("tags") or []).lower()
        score = 0.0
        if q:
            for w in words:
                if w in text:
                    score += 2.0
                if w in tags:
                    score += 1.5
            if not score:
                continue
        age_days = max(0.0, (now - float(m.get("ts", now))) / 86400.0)
        recency = 1.0 / (1.0 + age_days / 30.0)          # half-life ~30 days
        score += float(m.get("importance", 3)) * 0.5 * recency
        score += min(2.0, float(m.get("uses", 0)) * 0.15)
        scored.append((score, m))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [m for _, m in scored[:max(1, int(limit))]]


def forget(mid: str) -> dict:
    d = _mem()
    n = len(d["items"])
    d["items"] = [m for m in d["items"] if m.get("id") != mid]
    if len(d["items"]) == n:
        return {"ok": False, "error": "memory not found"}
    _save_mem(d)
    return {"ok": True, "deleted": mid}


def memory_prompt(query: str = "") -> str:
    """The block injected into the system prompt with what JMAK5 remembers."""
    items = recall(query, 8) if query else recall("", 8)
    if not items:
        return ""
    lines = ["# Long-term memory (things you learned about this user before)"]
    for m in items:
        lines.append(f"- [{m.get('kind')}] {m.get('text')}"
                     + (f"  (importance {m.get('importance')}/5)" if m.get('importance', 3) >= 4 else ""))
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# boot
# ---------------------------------------------------------------------------
def boot(context: dict):
    try:
        snapshot(refresh_window=False)
    except Exception:
        pass
    return "context snapshot ready"


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
def _qs1(qs, k, d=""):
    v = (qs or {}).get(k)
    if isinstance(v, list):
        return v[0] if v else d
    return v if v is not None else d


# -- context
def get_context(qs):
    return {"ok": True, "context": snapshot(refresh_window=_qs1(qs, "window", "1") != "0")}


def get_context_prompt(qs):
    return {"ok": True, "prompt": context_prompt()}


def post_context_focus(body):
    return set_focus((body or {}).get("text", ""))


# -- self-correction
def get_selfcheck(qs):
    return {"ok": True, "history": heal_history(int(_qs1(qs, "limit", 60) or 60)),
            "rules": [{"id": r[0], "description": r[2], "fixable": r[3] is not None,
                       "needs_user": r[4]} for r in RULES]}


def post_selfcheck_diagnose(body):
    body = body or {}
    return diagnose_error(body.get("error", ""), auto_apply=bool(body.get("apply")))


def post_selfcheck_apply(body):
    body = body or {}
    return diagnose_error(body.get("error", ""), auto_apply=True)


# -- planning
def get_plans(qs):
    return {"ok": True, "plans": list_plans()}


def post_plan_create(body):
    body = body or {}
    return create_plan(body.get("goal", ""), body.get("steps"))


def post_plan_update(body):
    body = body or {}
    return update_plan(body.get("id", ""), body.get("n", 0),
                       body.get("status", "pending"), body.get("evidence", ""))


def post_plan_delete(body):
    items = [p for p in _plans() if p.get("id") != (body or {}).get("id")]
    _save_plans(items)
    return {"ok": True}


def post_decompose(body):
    goal = (body or {}).get("goal", "")
    return {"ok": True, "subtasks": decompose(goal),
            "prompt": plan_prompt(goal)}


# -- memory
def get_memory(qs):
    q = _qs1(qs, "q", "")
    kind = _qs1(qs, "kind", "")
    lim = int(_qs1(qs, "limit", 40) or 40)
    return {"ok": True, "memories": recall(q, lim, kind),
            "total": len(_mem()["items"]),
            "prompt": memory_prompt(q)}


def post_memory_add(body):
    body = body or {}
    return remember(body.get("text", ""), body.get("kind", "fact"),
                    int(body.get("importance", 3) or 3), body.get("tags"),
                    source=body.get("source", "user"))


def post_memory_forget(body):
    return forget((body or {}).get("id", ""))


def post_memory_clear(body):
    d = _mem(); n = len(d["items"]); d["items"] = []; _save_mem(d)
    return {"ok": True, "removed": n}


GET = {
    "cognition/context": get_context,
    "cognition/context/prompt": get_context_prompt,
    "cognition/selfcheck": get_selfcheck,
    "cognition/plans": get_plans,
    "cognition/memory": get_memory,
}
POST = {
    "cognition/context/focus": post_context_focus,
    "cognition/selfcheck/diagnose": post_selfcheck_diagnose,
    "cognition/selfcheck/apply": post_selfcheck_apply,
    "cognition/plan/create": post_plan_create,
    "cognition/plan/update": post_plan_update,
    "cognition/plan/delete": post_plan_delete,
    "cognition/decompose": post_decompose,
    "cognition/memory/add": post_memory_add,
    "cognition/memory/forget": post_memory_forget,
    "cognition/memory/clear": post_memory_clear,
}
