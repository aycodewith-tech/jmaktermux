"""
j4/workflow.py — Workflow Automation Engine (no coding required)
================================================================

Feature 8.  A workflow is a small directed graph of **nodes** joined by
**edges**.  The user builds it by dragging nodes on a canvas (the UI in app.py
talks to the routes here); JMAK5 can also generate one from a sentence.

Everything the brief asked for lives here:

  drag-and-drop builder      → node/edge model + NODE_TYPES catalogue
  AI-generated workflows     → generate() turns a sentence into nodes + edges
  conditional logic IF/ELSE  → logic.if with true/false branches
  scheduled automation       → trigger.timer / trigger.schedule
  event-based triggers       → trigger.event (journal events)
  file & folder monitoring   → trigger.file_watch
  website monitoring         → trigger.website (status / content / keyword)
  repeating tasks            → logic.repeat
  workflow templates         → TEMPLATES + install_template()
  workflow history           → j4_workflow_history.jsonl + /workflows/history
  error detection and retry  → per-node retry with attempts + backoff
  webhook support            → trigger.webhook (inbound) + action.webhook (out)
  API integrations           → action.integration (uses j4/integration.py)
  background execution       → start_background() daemon ticker + worker threads

Storage: j4_workflows.json · j4_workflow_history.jsonl · j4_watch_state.json
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import threading
import time
import urllib.parse
import urllib.request

from . import store

WF_FILE = "j4_workflows.json"
HISTORY_FILE = "j4_workflow_history.jsonl"
WATCH_FILE = "j4_watch_state.json"

_LOCK = threading.RLock()
_STOP = threading.Event()
_THREAD = None
_RUNNING = {}          # workflow id -> True while a run is in flight
_CONTEXT = {}
MAX_STEPS = 200
DEFAULT_RETRY = {"attempts": 2, "delay": 1.5}


# ===========================================================================
# node catalogue (the UI builds its palette + property editor from this)
# ===========================================================================
def _f(name, label, kind="text", default="", hint="", options=None):
    d = {"name": name, "label": label, "kind": kind, "default": default, "hint": hint}
    if options:
        d["options"] = options
    return d


NODE_TYPES = [
    # ── triggers ────────────────────────────────────────────────────────────
    {"type": "trigger.manual", "cat": "Trigger", "label": "Manual start",
     "desc": "Run when you press Run.", "emoji": "▶", "fields": []},
    {"type": "trigger.timer", "cat": "Trigger", "label": "On a schedule",
     "desc": "Run every N minutes/hours or once a day at a time.",
     "emoji": "⏰",
     "fields": [_f("mode", "Mode", "select", "every", "", ["every", "daily"]),
                _f("every", "Every", "number", 30),
                _f("unit", "Unit", "select", "minutes", "", ["seconds", "minutes", "hours"]),
                _f("at", "At (HH:MM, daily mode)", "text", "09:00")]},
    {"type": "trigger.file_watch", "cat": "Trigger", "label": "File / folder watch",
     "desc": "Fire when a file or folder changes.",
     "emoji": "📁",
     "fields": [_f("path", "Path", "text", "~/Downloads"),
                _f("events", "Watch for", "select", "any", "",
                   ["any", "created", "modified", "deleted"]),
                _f("pattern", "Name contains", "text", "")]},
    {"type": "trigger.website", "cat": "Trigger", "label": "Website monitor",
     "desc": "Fire when a page changes, goes down or shows a keyword.",
     "emoji": "🌐",
     "fields": [_f("url", "URL", "text", "https://example.com"),
                _f("check", "Check", "select", "content", "",
                   ["content", "status", "keyword"]),
                _f("keyword", "Keyword (keyword check)", "text", ""),
                _f("every", "Check every (minutes)", "number", 15)]},
    {"type": "trigger.event", "cat": "Trigger", "label": "App event",
     "desc": "Fire when something happens inside JMAK5 (e.g. run_completed).",
     "emoji": "⚡",
     "fields": [_f("event", "Event name", "text", "run_completed",
                   "any journal event, or * for all")]},
    {"type": "trigger.webhook", "cat": "Trigger", "label": "Webhook (inbound)",
     "desc": "Fire when an external service POSTs to this workflow's URL.",
     "emoji": "🔗",
     "fields": [_f("token", "Shared secret (optional)", "text", "")]},
    # ── logic ───────────────────────────────────────────────────────────────
    {"type": "logic.if", "cat": "Logic", "label": "IF / ELSE",
     "desc": "Branch on a condition.",
     "emoji": "⑂",
     "fields": [_f("left", "Value", "text", "{{trigger.status}}"),
                _f("op", "Operator", "select", "equals", "",
                   ["equals", "not equals", "contains", "not contains",
                    "greater than", "less than", "is empty", "is not empty",
                    "exists", "matches regex"]),
                _f("right", "Compare with", "text", "")]},
    {"type": "logic.delay", "cat": "Logic", "label": "Wait",
     "desc": "Pause this branch for a while.",
     "emoji": "⏳", "fields": [_f("seconds", "Seconds", "number", 5)]},
    {"type": "logic.repeat", "cat": "Logic", "label": "Repeat",
     "desc": "Run everything after this node N times.",
     "emoji": "🔁",
     "fields": [_f("count", "How many times", "number", 3),
                _f("delay", "Pause between runs (seconds)", "number", 0)]},
    {"type": "logic.set", "cat": "Logic", "label": "Set variable",
     "desc": "Store a value for later nodes ({{vars.name}}).",
     "emoji": "📌",
     "fields": [_f("name", "Variable name", "text", "result"),
                _f("value", "Value", "text", "")]},
    # ── actions ─────────────────────────────────────────────────────────────
    {"type": "action.agent", "cat": "Action", "label": "Ask the AI agent",
     "desc": "Send an instruction to JMAK5 and use its answer downstream.",
     "emoji": "🤖", "fields": [_f("prompt", "Instruction", "textarea", "")]},
    {"type": "action.http", "cat": "Action", "label": "HTTP / API call",
     "desc": "Call any web API.",
     "emoji": "🌍",
     "fields": [_f("url", "URL", "text", ""),
                _f("method", "Method", "select", "GET", "", ["GET", "POST", "PUT", "PATCH", "DELETE"]),
                _f("headers", "Headers (JSON)", "textarea", "{}"),
                _f("body", "Body (JSON)", "textarea", "")]},
    {"type": "action.integration", "cat": "Action", "label": "Call a web app",
     "desc": "Use a saved integration's URL and credentials.",
     "emoji": "🧩",
     "fields": [_f("integration", "Integration id", "text", ""),
                _f("path", "Path", "text", "/"),
                _f("method", "Method", "select", "POST", "", ["GET", "POST", "PUT", "DELETE"]),
                _f("body", "Body (JSON)", "textarea", "")]},
    {"type": "action.notify", "cat": "Action", "label": "Notify me",
     "desc": "Show a notification / toast inside JMAK5.",
     "emoji": "🔔",
     "fields": [_f("title", "Title", "text", "JMAK5 workflow"),
                _f("text", "Message", "textarea", "Done.")]},
    {"type": "action.write_file", "cat": "Action", "label": "Write a file",
     "desc": "Create or overwrite a file.",
     "emoji": "📝",
     "fields": [_f("path", "Path", "text", ""),
                _f("content", "Content", "textarea", ""),
                _f("append", "Append instead of overwrite", "select", "no", "", ["no", "yes"])]},
    {"type": "action.read_file", "cat": "Action", "label": "Read a file",
     "desc": "Read a file's contents into the workflow.",
     "emoji": "📖", "fields": [_f("path", "Path", "text", "")]},
    {"type": "action.move_file", "cat": "Action", "label": "Move / copy files",
     "desc": "Move or copy a file or a folder.",
     "emoji": "📦",
     "fields": [_f("source", "Source", "text", ""),
                _f("target", "Destination", "text", ""),
                _f("mode", "Mode", "select", "move", "", ["move", "copy"])]},
    {"type": "action.delete_file", "cat": "Action", "label": "Delete a file",
     "desc": "Delete a file or folder (asks first unless allowed).",
     "emoji": "🗑", "fields": [_f("path", "Path", "text", "")]},
    {"type": "action.shell", "cat": "Action", "label": "Run a command",
     "desc": "Run a shell command (subject to the security policy).",
     "emoji": "⌨",
     "fields": [_f("command", "Command", "textarea", ""),
                _f("timeout", "Timeout (seconds)", "number", 60)]},
    {"type": "action.webhook", "cat": "Action", "label": "Call a webhook",
     "desc": "POST a JSON payload to a URL.",
     "emoji": "📡",
     "fields": [_f("url", "URL", "text", ""),
                _f("body", "Payload (JSON)", "textarea", "{}")]},
]

NODE_BY_TYPE = {n["type"]: n for n in NODE_TYPES}


# ===========================================================================
# storage
# ===========================================================================
def _all() -> dict:
    d = store.read_json(WF_FILE, None)
    if not isinstance(d, dict):
        d = {}
    if not isinstance(d.get("workflows"), list):
        d["workflows"] = []
    if not isinstance(d.get("templates_installed"), list):
        d["templates_installed"] = []
    return d


def _save(d: dict) -> bool:
    return store.write_json(WF_FILE, d)


def list_workflows() -> list:
    out = _all()["workflows"]
    for w in out:
        w["node_count"] = len(w.get("nodes") or [])
    return out


def get_workflow(wid: str):
    for w in _all()["workflows"]:
        if w.get("id") == wid:
            return w
    return None


def _clean_wf(raw: dict, existing: dict = None) -> dict:
    existing = existing or {}
    w = dict(existing)
    w["name"] = " ".join(str(raw.get("name") or w.get("name") or "Untitled workflow").split())[:120]
    w["description"] = str(raw.get("description") or w.get("description") or "")[:600]
    w["enabled"] = bool(raw.get("enabled", w.get("enabled", True)))
    nodes = raw.get("nodes", w.get("nodes", []))
    clean_nodes = []
    seen = set()
    for n in (nodes if isinstance(nodes, list) else []):
        if not isinstance(n, dict):
            continue
        nid = str(n.get("id") or store.new_id("n"))
        if nid in seen:
            nid = store.new_id("n")
        seen.add(nid)
        ntype = str(n.get("type") or "trigger.manual")
        cfg = n.get("config") if isinstance(n.get("config"), dict) else {}
        clean_nodes.append({
            "id": nid, "type": ntype,
            "label": str(n.get("label") or NODE_BY_TYPE.get(ntype, {}).get("label", ntype))[:120],
            "x": float(n.get("x", 60) or 60), "y": float(n.get("y", 60) or 60),
            "config": cfg,
            "retry": n.get("retry") if isinstance(n.get("retry"), dict) else None,
            "disabled": bool(n.get("disabled", False)),
        })
    w["nodes"] = clean_nodes
    edges = raw.get("edges", w.get("edges", []))
    clean_edges = []
    for e in (edges if isinstance(edges, list) else []):
        if not isinstance(e, dict):
            continue
        a, b = str(e.get("from") or ""), str(e.get("to") or "")
        if a and b and a in seen and b in seen:
            clean_edges.append({"from": a, "to": b,
                                "branch": str(e.get("branch") or "always")})
    w["edges"] = clean_edges
    w["retry"] = raw.get("retry") if isinstance(raw.get("retry"), dict) else \
        (w.get("retry") or dict(DEFAULT_RETRY))
    if not w.get("id"):
        w["id"] = store.new_id("wf")
        w["created"] = store.stamp()
        w["created_ts"] = store.now()
    w.setdefault("created", store.stamp())
    w["updated"] = store.stamp()
    w["updated_ts"] = store.now()
    w.setdefault("runs", 0)
    return w


def save_workflow(payload: dict, wid: str = "") -> dict:
    raw = payload or {}
    with _LOCK:
        d = _all()
        if wid:
            for i, w in enumerate(d["workflows"]):
                if w.get("id") == wid:
                    new = _clean_wf(raw, existing=w)
                    new["id"] = wid
                    d["workflows"][i] = new
                    _save(d)
                    return {"ok": True, "workflow": new}
            return {"ok": False, "error": "workflow not found"}
        new = _clean_wf(raw)
        d["workflows"].append(new)
        _save(d)
        return {"ok": True, "workflow": new}


def delete_workflow(wid: str) -> dict:
    with _LOCK:
        d = _all()
        n = len(d["workflows"])
        d["workflows"] = [w for w in d["workflows"] if w.get("id") != wid]
        if len(d["workflows"]) == n:
            return {"ok": False, "error": "workflow not found"}
        _save(d)
        return {"ok": True, "deleted": wid}


def toggle_workflow(wid: str, enabled: bool = None) -> dict:
    with _LOCK:
        d = _all()
        for w in d["workflows"]:
            if w.get("id") == wid:
                w["enabled"] = (not bool(w.get("enabled", True))) if enabled is None \
                    else bool(enabled)
                w["updated"] = store.stamp()
                _save(d)
                return {"ok": True, "workflow": w}
        return {"ok": False, "error": "workflow not found"}


# ===========================================================================
# templating:  {{trigger.payload.x}}  {{vars.name}}  {{n1.output}}  {{now}}
# ===========================================================================
_VAR = re.compile(r"\{\{\s*([\w\.\[\]]+)\s*\}\}")


def _dig(obj, path):
    cur = obj
    for part in str(path).split("."):
        if cur is None:
            return None
        if isinstance(cur, dict):
            cur = cur.get(part)
        elif isinstance(cur, list):
            try:
                cur = cur[int(part)]
            except Exception:
                return None
        else:
            return None
    return cur


def render(value, ctx: dict):
    """Substitute {{...}} in a string (leaves the type alone for whole strings)."""
    if not isinstance(value, str):
        return value
    whole = _VAR.fullmatch(value.strip())
    if whole:
        got = _lookup(whole.group(1), ctx)
        return got if got is not None else ""
    def sub(m):
        got = _lookup(m.group(1), ctx)
        if got is None:
            return ""
        if isinstance(got, (dict, list)):
            return json.dumps(got, default=str)
        return str(got)
    return _VAR.sub(sub, value)


def _lookup(key: str, ctx: dict):
    if key in ("now", "date", "time"):
        return {"now": store.stamp(),
                "date": time.strftime("%Y-%m-%d"),
                "time": time.strftime("%H:%M:%S")}[key]
    return _dig(ctx, key)


# ===========================================================================
# node execution
# ===========================================================================
def _notify(title: str, text: str):
    """In-app notification + macOS notification (best effort)."""
    try:
        from . import dashboard
        dashboard.push_notification(text=text, title=title, kind="workflow")
    except Exception:
        pass
    try:
        import subprocess
        t = str(title).replace('"', "'")[:80]
        m = str(text).replace('"', "'")[:200]
        subprocess.run(["osascript", "-e",
                        f'display notification "{m}" with title "{t}"'],
                       capture_output=True, timeout=5)
    except Exception:
        pass


def _http(url: str, method: str = "GET", headers=None, body=None, timeout: int = 25):
    hdrs = {"User-Agent": "JMAK5-Workflow/4.0"}
    if isinstance(headers, dict):
        hdrs.update({str(k): str(v) for k, v in headers.items()})
    data = None
    if body not in (None, ""):
        if isinstance(body, (dict, list)):
            body = json.dumps(body)
        data = str(body).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=hdrs,
                                 method=(method or "GET").upper())
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read(200000)
        txt = raw.decode("utf-8", errors="replace")
        return {"status": r.status, "headers": dict(r.headers), "body": txt[:200000]}


def _exec_node(node: dict, ctx: dict) -> dict:
    t = node.get("type")
    cfg = node.get("config") or {}
    out = {"ok": True, "output": None}

    if t in ("trigger.manual", "trigger.timer", "trigger.file_watch",
             "trigger.website", "trigger.event", "trigger.webhook"):
        out["output"] = {"triggered": t, "at": store.stamp()}
        if t == "trigger.webhook":
            out["output"]["payload"] = ctx.get("trigger", {}).get("payload", {})
        return out

    if t == "logic.if":
        left = render(cfg.get("left", ""), ctx)
        right = render(cfg.get("right", ""), ctx)
        op = str(cfg.get("op") or "equals")
        res = _compare(left, op, right)
        out["output"] = {"result": res, "left": _s(left), "op": op, "right": _s(right)}
        out["branch"] = "true" if res else "false"
        return out

    if t == "logic.delay":
        secs = float(render(cfg.get("seconds", 1), ctx) or 1)
        secs = max(0.0, min(secs, 3600.0))
        time.sleep(secs)
        out["output"] = {"waited": secs}
        return out

    if t == "logic.set":
        name = str(cfg.get("name") or "result")
        val = render(cfg.get("value", ""), ctx)
        ctx.setdefault("vars", {})[name] = val
        out["output"] = {name: val}
        return out

    if t == "logic.repeat":
        n = int(float(render(cfg.get("count", 1), ctx) or 1))
        out["output"] = {"repeat": max(1, min(n, 100)),
                         "delay": float(render(cfg.get("delay", 0), ctx) or 0)}
        return out

    if t == "action.agent":
        prompt = render(cfg.get("prompt", ""), ctx)
        if not prompt:
            return {"ok": False, "error": "no prompt set"}
        runner = _CONTEXT.get("run_agent")
        if not callable(runner):
            return {"ok": False, "error": "no AI runner available (configure a model)",
                    "output": {"prompt": prompt}}
        try:
            ok, text = runner(prompt)
            return {"ok": bool(ok), "output": {"text": str(text or "")[:8000]},
                    "error": "" if ok else str(text or "")[:400]}
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    if t == "action.http":
        url = render(cfg.get("url", ""), ctx)
        if not url:
            return {"ok": False, "error": "no url set"}
        headers = _json_or(cfg.get("headers"), {})
        body = cfg.get("body", "")
        b = render(body, ctx) if isinstance(body, str) else body
        try:
            res = _http(url, render(cfg.get("method", "GET"), ctx), headers, b)
            return {"ok": res["status"] < 400, "output": res,
                    "error": "" if res["status"] < 400 else f"HTTP {res['status']}"}
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    if t == "action.integration":
        try:
            from . import integration
            iid = render(cfg.get("integration", ""), ctx)
            it = integration.get_integration(iid)
            if not it:
                return {"ok": False, "error": f"integration '{iid}' not found"}
            url = it.get("base_url", "").rstrip("/") + "/" + str(
                render(cfg.get("path", "/"), ctx)).lstrip("/")
            headers = integration.auth_headers(it)
            body = render(cfg.get("body", ""), ctx)
            res = _http(url, cfg.get("method", "POST"), headers, body or None)
            return {"ok": res["status"] < 400, "output": res,
                    "error": "" if res["status"] < 400 else f"HTTP {res['status']}"}
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    if t == "action.notify":
        title = str(render(cfg.get("title", "JMAK5 workflow"), ctx))
        text = str(render(cfg.get("text", ""), ctx))
        _notify(title, text)
        return {"ok": True, "output": {"title": title, "text": text}}

    if t == "action.write_file":
        path = os.path.expanduser(str(render(cfg.get("path", ""), ctx) or ""))
        if not path:
            return {"ok": False, "error": "no path set"}
        content = render(cfg.get("content", ""), ctx)
        if not isinstance(content, str):
            content = json.dumps(content, indent=2, default=str)
        try:
            from . import security
            v = security.check_file_write(path)
            if not v.get("ok", True):
                return {"ok": False, "error": v.get("reason", "blocked by security policy")}
        except Exception:
            pass
        try:
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            mode = "a" if str(cfg.get("append", "no")).lower() in ("yes", "true", "1") else "w"
            with open(path, mode, encoding="utf-8") as fh:
                fh.write(content)
            return {"ok": True, "output": {"path": path, "bytes": len(content), "mode": mode}}
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    if t == "action.read_file":
        path = os.path.expanduser(str(render(cfg.get("path", ""), ctx) or ""))
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                txt = fh.read(200000)
            return {"ok": True, "output": {"path": path, "content": txt[:200000],
                                           "bytes": len(txt)}}
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    if t == "action.move_file":
        src = os.path.expanduser(str(render(cfg.get("source", ""), ctx) or ""))
        dst = os.path.expanduser(str(render(cfg.get("target", ""), ctx) or ""))
        if not src or not dst:
            return {"ok": False, "error": "source and destination are required"}
        try:
            from . import security
            security.snapshot_for_undo(src)
        except Exception:
            pass
        try:
            mode = str(cfg.get("mode", "move")).lower()
            if os.path.isdir(src) and not os.path.exists(dst):
                (shutil.copytree if mode == "copy" else shutil.move)(src, dst)
            else:
                os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
                (shutil.copy2 if mode == "copy" else shutil.move)(src, dst)
            return {"ok": True, "output": {"from": src, "to": dst, "mode": mode}}
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    if t == "action.delete_file":
        path = os.path.expanduser(str(render(cfg.get("path", ""), ctx) or ""))
        if not path:
            return {"ok": False, "error": "no path set"}
        try:
            from . import security
            v = security.check_file_delete(path)
            if not v.get("ok", True):
                return {"ok": False, "error": v.get("reason", "blocked by security policy")}
            security.snapshot_for_undo(path)
        except Exception:
            pass
        try:
            if os.path.isdir(path):
                shutil.rmtree(path)
            else:
                os.remove(path)
            return {"ok": True, "output": {"deleted": path}}
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    if t == "action.shell":
        cmd = str(render(cfg.get("command", ""), ctx) or "")
        if not cmd.strip():
            return {"ok": False, "error": "no command set"}
        try:
            from . import security
            v = security.check_command(cmd)
            if not v.get("ok", True):
                return {"ok": False, "error": v.get("reason", "blocked by security policy")}
        except Exception:
            pass
        try:
            import subprocess
            r = subprocess.run(["/bin/zsh", "-lc", cmd], capture_output=True,
                               timeout=float(cfg.get("timeout", 60) or 60), text=True)
            return {"ok": r.returncode == 0,
                    "output": {"code": r.returncode,
                               "stdout": (r.stdout or "")[-4000:],
                               "stderr": (r.stderr or "")[-2000:]},
                    "error": "" if r.returncode == 0 else f"exit {r.returncode}: {(r.stderr or '')[:200]}"}
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    if t == "action.webhook":
        url = render(cfg.get("url", ""), ctx)
        if not url:
            return {"ok": False, "error": "no url set"}
        payload = cfg.get("body", "{}")
        try:
            p = _json_or(render(payload, ctx) if isinstance(payload, str) else payload, {})
            res = _http(url, "POST", {}, p)
            return {"ok": res["status"] < 400, "output": res}
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    return {"ok": False, "error": f"unknown node type '{t}'"}


def _s(v):
    return v if isinstance(v, (str, int, float, bool)) or v is None else json.dumps(v, default=str)


def _json_or(v, default):
    if isinstance(v, (dict, list)):
        return v
    try:
        return json.loads(v) if str(v).strip() else default
    except Exception:
        return default


def _compare(left, op, right) -> bool:
    ls, rs = _s(left), _s(right)
    if op == "equals":
        return str(ls) == str(rs)
    if op == "not equals":
        return str(ls) != str(rs)
    if op == "contains":
        return str(rs) in str(ls)
    if op == "not contains":
        return str(rs) not in str(ls)
    if op == "is empty":
        return not str(ls or "").strip()
    if op == "is not empty":
        return bool(str(ls or "").strip())
    if op == "exists":
        return left not in (None, "", False)
    if op == "matches regex":
        try:
            return re.search(str(rs), str(ls or "")) is not None
        except Exception:
            return False
    if op in ("greater than", "less than"):
        try:
            a, b = float(str(ls)), float(str(rs))
        except Exception:
            a, b = str(ls), str(rs)
            try:
                a, b = len(a), len(b)
            except Exception:
                return False
        return a > b if op == "greater than" else a < b
    return False


# ===========================================================================
# the runner
# ===========================================================================
def _adjacency(wf: dict) -> dict:
    adj = {}
    for e in wf.get("edges") or []:
        adj.setdefault(e["from"], []).append(e)
    return adj


def _entry_nodes(wf: dict) -> list:
    """Trigger nodes (or nodes with no incoming edge) — where a run starts."""
    targets = {e["to"] for e in (wf.get("edges") or [])}
    nodes = wf.get("nodes") or []
    trig = [n for n in nodes if str(n.get("type", "")).startswith("trigger.") and n["id"] not in targets]
    if trig:
        return trig
    roots = [n for n in nodes if n["id"] not in targets]
    return roots or (nodes[:1])


def run_workflow(wid: str, trigger: str = "manual", payload: dict = None,
                 wait: bool = True, _depth: int = 0) -> dict:
    wf = get_workflow(wid)
    if not wf:
        return {"ok": False, "error": "workflow not found"}
    if _depth > 4:
        return {"ok": False, "error": "workflow nesting too deep"}
    if _RUNNING.get(wid):
        return {"ok": False, "error": "this workflow is already running"}

    run = {"id": store.new_id("run"), "workflow_id": wid,
           "workflow": wf.get("name", ""), "trigger": trigger,
           "started": store.stamp(), "started_ts": store.now(),
           "status": "running", "nodes": [], "errors": [], "ctx": {}}

    def _go():
        _RUNNING[wid] = True
        try:
            _execute(wf, run, payload or {}, _depth)
        finally:
            _RUNNING.pop(wid, None)

    if wait:
        _go()
        return {"ok": run["status"] in ("completed", "completed_with_errors"), "run": run}
    th = threading.Thread(target=_go, daemon=True, name="j4-workflow")
    th.start()
    return {"ok": True, "run": run, "background": True}


def _execute(wf: dict, run: dict, payload: dict, depth: int = 0):
    nodes = {n["id"]: n for n in (wf.get("nodes") or [])}
    adj = _adjacency(wf)
    ctx = {"trigger": {"payload": payload or {}, "type": run["trigger"],
                       "at": store.stamp()},
           "vars": {}, "workflow": {"id": wf.get("id"), "name": wf.get("name")}}
    run["ctx"] = ctx
    default_retry = wf.get("retry") or DEFAULT_RETRY
    steps = 0
    log = run["nodes"]

    def exec_with_retry(node, retries):
        attempts = 0
        while True:
            attempts += 1
            t0 = time.time()
            try:
                res = _exec_node(node, ctx)
            except Exception as e:
                res = {"ok": False, "error": f"{type(e).__name__}: {e}"}
            rec = {"id": node["id"], "label": node.get("label"),
                   "type": node.get("type"), "ok": bool(res.get("ok")),
                   "attempts": attempts, "ms": int((time.time() - t0) * 1000),
                   "output": _shrink(res.get("output")),
                   "error": res.get("error", ""), "at": store.stamp()}
            log.append(rec)
            if res.get("ok") or attempts > retries:
                return res, rec
            store.to_journal("workflow_retry", workflow=wf.get("name"),
                             node=node.get("label"), attempt=attempts,
                             error=str(res.get("error"))[:200])
            time.sleep(min(10.0, float((node.get("retry") or default_retry).get("delay", 1.5))))

    def walk(node_ids, repeat_left=1):
        nonlocal steps
        for nid in node_ids:
            if steps >= MAX_STEPS:
                run["errors"].append("step limit reached (possible loop)")
                return
            node = nodes.get(nid)
            if node is None or node.get("disabled"):
                continue
            steps += 1
            rcfg = {**(default_retry or {}), **((node.get("retry") or {}) if isinstance(node.get("retry"), dict) else {})}
            retries = max(0, int(rcfg.get("attempts", 2)))
            res, rec = exec_with_retry(node, retries)
            ctx[nid] = {"output": res.get("output"), "ok": res.get("ok")}
            ctx["last"] = ctx[nid]
            rec["branch"] = res.get("branch", "")

            if node.get("type") == "logic.repeat":
                n = int((res.get("output") or {}).get("repeat", 1))
                pause = float((res.get("output") or {}).get("delay", 0) or 0)
                outs = [e["to"] for e in adj.get(nid, [])]
                for i in range(max(1, n)):
                    walk(outs)
                    if pause and i < n - 1:
                        time.sleep(min(pause, 10.0))
                continue

            if not res.get("ok"):
                run["errors"].append(f"{node.get('label') or node.get('id')}: {res.get('error', 'failed')}")
                # a failed node stops its own branch — the rest of the graph still runs
                continue

            outs = adj.get(nid, [])
            if node.get("type") == "logic.if":
                branch = res.get("branch", "true")
                picked = [e["to"] for e in outs if e.get("branch") in (branch, "always", "")]
                if not picked:
                    picked = [e["to"] for e in outs if e.get("branch", "always") == "always"]
                walk(picked)
            else:
                walk([e["to"] for e in outs if e.get("branch", "always") in ("always", "", "true")])

    try:
        walk([n["id"] for n in _entry_nodes(wf)])
    except Exception as e:
        run["errors"].append(f"{type(e).__name__}: {e}")

    run["finished"] = store.stamp()
    run["ms"] = int((store.now() - run["started_ts"]) * 1000)
    run["status"] = "completed" if not run["errors"] else "completed_with_errors"
    run.pop("ctx", None)          # keep the history entry small
    run["ok_nodes"] = sum(1 for n in run["nodes"] if n["ok"])
    run["failed_nodes"] = sum(1 for n in run["nodes"] if not n["ok"])
    store.append_jsonl(HISTORY_FILE, run, cap=2000)

    with _LOCK:
        d = _all()
        for w in d["workflows"]:
            if w.get("id") == wf.get("id"):
                w["runs"] = int(w.get("runs", 0)) + 1
                w["last_run"] = run["finished"]
                w["last_status"] = run["status"]
                _save(d)
                break

    store.to_journal("workflow_run", workflow=wf.get("name"), run_id=run["id"],
                     status=run["status"], nodes=len(run["nodes"]),
                     errors=len(run["errors"]))
    if run["errors"]:
        store.to_journal("workflow_error", workflow=wf.get("name"),
                         detail="; ".join(run["errors"])[:300])


def _shrink(v, limit: int = 3000):
    if v is None:
        return None
    if isinstance(v, (dict, list)):
        s = json.dumps(v, default=str)
        return v if len(s) <= limit else {"_truncated": s[:limit]}
    s = str(v)
    return s if len(s) <= limit else s[:limit] + "…"


def history(limit: int = 60, wid: str = "") -> list:
    items = store.read_jsonl(HISTORY_FILE, 500 if wid else limit)
    if wid:
        items = [h for h in items if h.get("workflow_id") == wid][:limit]
    return items


# ===========================================================================
# templates
# ===========================================================================
def _n(nid, ntype, label=None, x=0, y=0, **cfg):
    return {"id": nid, "type": ntype,
            "label": label or NODE_BY_TYPE.get(ntype, {}).get("label", ntype),
            "x": x, "y": y, "config": cfg}


def _tpl(name, desc, emoji, nodes, edges):
    return {"id": "tpl_" + re.sub(r"\W+", "_", name.lower())[:40], "name": name,
            "description": desc, "emoji": emoji, "nodes": nodes, "edges": edges}


def templates() -> list:
    return [
        _tpl("Daily morning briefing",
             "Every morning at 08:00 ask the agent for today's plan and notify you.",
             "🌅",
             [_n("t1", "trigger.timer", "Every day at 08:00", 40, 40,
                 mode="daily", at="08:00"),
              _n("a1", "action.agent", "Write today's briefing", 300, 40,
                 prompt="Give me a short briefing for today: date, anything on my "
                        "calendar, pending reminders and the three most important things to do."),
              _n("a2", "action.notify", "Show the briefing", 560, 40,
                 title="Morning briefing", text="{{a1.output.text}}")],
             [{"from": "t1", "to": "a1"}, {"from": "a1", "to": "a2"}]),
        _tpl("Folder watcher → notify",
             "Watch a folder and tell me the moment a new file lands in it.",
             "📁",
             [_n("t1", "trigger.file_watch", "Watch ~/Downloads", 40, 40,
                 path="~/Downloads", events="created", pattern=""),
              _n("a1", "action.notify", "Tell me", 300, 40,
                 title="New file", text="A new file arrived: {{trigger.payload.file}}")],
             [{"from": "t1", "to": "a1"}]),
        _tpl("Website down alert",
             "Check a site every 15 minutes and alert me when it is not 200.",
             "🚨",
             [_n("t1", "trigger.website", "Check example.com", 40, 60,
                 url="https://example.com", check="status", keyword="", every=15),
              _n("i1", "logic.if", "Is it down?", 280, 60,
                 left="{{t1.output.status}}", op="not equals", right="200"),
              _n("a1", "action.notify", "Alert me", 520, 20,
                 title="Website down", text="{{t1.output.url}} returned {{t1.output.status}}"),
              _n("a2", "action.write_file", "Log the outage", 520, 120,
                 path="~/jmaktermux-website-log.txt", append="yes",
                 content="{{now}} — {{t1.output.url}} returned {{t1.output.status}}\n")],
             [{"from": "t1", "to": "i1"},
              {"from": "i1", "to": "a1", "branch": "true"},
              {"from": "i1", "to": "a2", "branch": "true"}]),
        _tpl("Website change watcher",
             "Every hour, hash a page, and only tell me when its text changes.",
             "🌐",
             [_n("t1", "trigger.website", "Watch the page hourly", 40, 40,
                 url="https://example.com", check="content", keyword="", every=60),
              _n("i1", "logic.if", "Did it change?", 280, 40,
                 left="{{t1.output.changed}}", op="equals", right="true"),
              _n("a1", "action.agent", "Summarise the change", 520, 40,
                 prompt="A watched page changed. Summarise what is different in one "
                        "short paragraph:\n\n{{t1.output.preview}}"),
              _n("a2", "action.notify", "Tell me", 760, 40,
                 title="Page changed", text="{{a1.output.text}}")],
             [{"from": "t1", "to": "i1"}, {"from": "i1", "to": "a1", "branch": "true"},
              {"from": "a1", "to": "a2"}]),
        _tpl("3-step weekly reminder",
             "Repeat a 3-step routine, with a pause between each pass.",
             "🔁",
             [_n("t1", "trigger.manual", "Start", 40, 40),
              _n("r1", "logic.repeat", "Do it 3 times", 260, 40, count=3, delay=2),
              _n("a1", "action.notify", "Remind me", 500, 40,
                 title="Reminder", text="Pass {{now}} of the routine")],
             [{"from": "t1", "to": "r1"}, {"from": "r1", "to": "a1"}]),
        _tpl("Webhook → agent → reply",
             "Expose a URL; every call becomes an agent task and the answer is logged.",
             "🔗",
             [_n("t1", "trigger.webhook", "Inbound webhook", 40, 40, token=""),
              _n("a1", "action.agent", "Handle the request", 280, 40,
                 prompt="An external service sent this payload:\n"
                        "{{trigger.payload}}\nDo what it asks, briefly."),
              _n("a2", "action.write_file", "Log the answer", 520, 40,
                 path="~/jmaktermux-webhook-log.txt", append="yes",
                 content="{{now}} :: {{a1.output.text}}\n")],
             [{"from": "t1", "to": "a1"}, {"from": "a1", "to": "a2"}]),
        _tpl("API poller → conditional notify",
             "Call an API on a schedule and only notify when a field crosses a limit.",
             "📊",
             [_n("t1", "trigger.timer", "Every 30 minutes", 40, 40,
                 mode="every", every=30, unit="minutes", at="09:00"),
              _n("a1", "action.http", "Fetch the metric", 280, 40,
                 url="https://api.example.com/metric", method="GET",
                 headers="{}", body=""),
              _n("i1", "logic.if", "Over the limit?", 520, 40,
                 left="{{a1.output.body}}", op="contains", right="ERROR"),
              _n("a2", "action.webhook", "Post to my webhook", 760, 40,
                 url="https://hooks.example.com/notify",
                 body='{"alert": "metric crossed the limit"}')],
             [{"from": "t1", "to": "a1"}, {"from": "a1", "to": "i1"},
              {"from": "i1", "to": "a2", "branch": "true"}]),
        _tpl("Downloads organiser",
             "When a new file appears in ~/Downloads, copy it into a folder by name.",
             "📦",
             [_n("t1", "trigger.file_watch", "Watch ~/Downloads", 40, 40,
                 path="~/Downloads", events="created", pattern="invoice"),
              _n("a1", "action.move_file", "Copy to my folder", 300, 40,
                 source="{{trigger.payload.file}}", target="~/Documents/invoices",
                 mode="copy"),
              _n("a2", "action.notify", "Confirm", 560, 40,
                 title="Invoice filed", text="{{trigger.payload.file}} copied.")],
             [{"from": "t1", "to": "a1"}, {"from": "a1", "to": "a2"}]),
    ]


def install_template(tid: str, name: str = "") -> dict:
    tpl = next((t for t in templates() if t["id"] == tid), None)
    if not tpl:
        return {"ok": False, "error": "template not found"}
    nodes = json.loads(json.dumps(tpl["nodes"]))
    edges = json.loads(json.dumps(tpl["edges"]))
    # give each node a fresh id so several copies of a template can coexist
    mapping = {n["id"]: store.new_id("n") for n in nodes}
    for n in nodes:
        n["id"] = mapping[n["id"]]
    for e in edges:
        e["from"] = mapping.get(e["from"], e["from"])
        e["to"] = mapping.get(e["to"], e["to"])
    wf = save_workflow({"name": name or tpl["name"], "description": tpl["description"],
                        "nodes": nodes, "edges": edges, "enabled": True})
    if wf.get("ok"):
        wf["workflow"]["from_template"] = tpl["id"]
    return wf


# ===========================================================================
# AI-generated workflows  (sentence -> nodes + edges)
# ===========================================================================
_VERBS = [
    ("notify", r"\b(notify|tell me|alert me|alert|let me know|ping me|email me|message me)\b"),
    ("agent", r"\b(ask the (ai|agent)|use the ai|have the agent|summari[sz]e|analyse|analyze|draft|write a report|ai)\b"),
    ("http", r"\b(call|fetch|request|get|post to)\b.{0,20}\b(api|url|endpoint|https?://)"),
    ("write", r"\b(save|write|log|append|record)\b"),
    ("shell", r"\b(run|execute)\b.{0,15}\b(command|script)\b"),
    ("move", r"\b(move|copy|file|organi[sz]e)\b"),
    ("webhook", r"\b(webhook)\b"),
]


def generate(description: str) -> dict:
    """Turn a plain-English sentence into a runnable workflow."""
    text = " ".join(str(description or "").split())
    if not text:
        return {"ok": False, "error": "describe the workflow first"}
    low = text.lower()
    nodes, edges = [], []

    def add(ntype, label=None, **cfg):
        nid = f"n{len(nodes) + 1}"
        nodes.append(_n(nid, ntype, label, 40 + 240 * len(nodes), 60, **cfg))
        if len(nodes) > 1:
            edges.append({"from": f"n{len(nodes) - 1}", "to": nid})
        return nid

    # ── the trigger ────────────────────────────────────────────────────────
    trig = "trigger.manual"
    m = re.search(r"every\s+(\d+)\s*(second|minute|hour|day)s?", low)
    m2 = re.search(r"(?:at|@)\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", low)
    if m:
        unit = m.group(2) + "s"
        add("trigger.timer", f"Every {m.group(1)} {unit}", mode="every",
            every=int(m.group(1)), unit=unit, at="09:00")
    elif re.search(r"\b(daily|every day|each day|every morning|every evening)\b", low):
        hh = "08:00"
        if m2:
            h = int(m2.group(1)) % 24
            mm = m2.group(2) or "00"
            if m2.group(3) == "pm" and h < 12:
                h += 12
            hh = f"{h:02d}:{mm}"
        add("trigger.timer", f"Every day at {hh}", mode="daily", at=hh)
    elif re.search(r"\b(webhook|http post to me|external service)\b", low):
        add("trigger.webhook", "Inbound webhook", token="")
    elif re.search(r"\b(watch|monitor)\b.{0,30}\b(folder|folder|directory|file|downloads|desktop)\b", low):
        p = "~/Downloads"
        pm = re.search(r"(~/[\w\-/\.]+|/[\w\-/\.]+)", text)
        if pm:
            p = pm.group(1)
        ev = "created" if re.search(r"\b(new file|appears?\b|created|added)\b", low) else "any"
        add("trigger.file_watch", f"Watch {p}", path=p, events=ev, pattern="")
    elif re.search(r"\b(website|web ?page|site|url|https?://)\b", low):
        um = re.search(r"(https?://[^\s\"']+)", text)
        url = um.group(1) if um else "https://example.com"
        check = ("status" if re.search(r"\b(down|offline|unreachable|status|200)\b", low)
                 else "content")
        every = 15
        em = re.search(r"every\s+(\d+)\s*min", low)
        if em:
            every = int(em.group(1))
        add("trigger.website", f"Check {url}", url=url, check=check, keyword="", every=every)
    elif re.search(r"\b(when|if)\b.{0,30}\b(event|task finishes|run completes)\b", low):
        add("trigger.event", "On an app event", event="run_completed")
    else:
        add("trigger.manual", "Run manually")

    # ── conditional logic ──────────────────────────────────────────────────
    if re.search(r"\b(if|when)\b", low) and re.search(r"\b(contains|equals|greater|less|not|empty)\b", low):
        op = ("contains" if "contain" in low else
              "greater than" if "greater" in low else
              "less than" if "less" in low else
              "is not empty" if "empty" in low else "equals")
        add("logic.if", "IF / ELSE", left="{{last.output}}", op=op, right="")

    # ── the actions, in the order they are mentioned ───────────────────────
    found = []
    for kind, rx in _VERBS:
        mm = re.search(rx, low)
        if mm:
            found.append((mm.start(), kind))
    found.sort()
    if not found:
        found = [(0, "notify")]
    for _, kind in found:
        if kind == "notify":
            add("action.notify", "Notify me", title="JMAK5 workflow",
                text="Workflow finished: " + text[:120])
        elif kind == "agent":
            add("action.agent", "Ask the AI agent", prompt=text)
        elif kind == "http":
            um = re.search(r"(https?://[^\s\"']+)", text)
            add("action.http", "Call the API", url=um.group(1) if um else "",
                method="POST" if "post" in low else "GET", headers="{}", body="")
        elif kind == "write":
            pm = re.search(r"(~/[\w\-/\.]+|/[\w\-/\.]+)", text)
            add("action.write_file", "Write the file",
                path=pm.group(1) if pm else "~/jmaktermux-workflow-output.txt",
                content="{{last.output}}", append="no")
        elif kind == "shell":
            cm = re.search(r"`([^`]+)`|\"([^\"]+)\"", text)
            cmd = (cm.group(1) or cm.group(2)) if cm else "echo JMAK5"
            add("action.shell", "Run the command", command=cmd, timeout=60)
        elif kind == "move":
            pm = re.search(r"(~/[\w\-/\.]+|/[\w\-/\.]+)", text)
            add("action.move_file", "Move the files",
                source="{{trigger.payload.file}}",
                target=pm.group(1) if pm else "~/jmaktermux-sorted",
                mode="copy" if "copy" in low else "move")
        elif kind == "webhook":
            # only an OUTBOUND webhook when the sentence names a URL — otherwise the
            # word "webhook" was describing the inbound trigger itself
            um = re.search(r"(https?://[^\s\"']+)", text)
            if um:
                add("action.webhook", "Call the webhook", url=um.group(1), body="{}")

    name = text[:60].rstrip(" .") or "Generated workflow"
    wf = {"name": name, "description": "Generated from: " + text[:400],
          "nodes": nodes, "edges": edges, "enabled": True}
    if re.search(r"\b(if|only when)\b", low) and any(n["type"] == "logic.if" for n in nodes):
        # branch: the IF sends its "true" edge onwards and stops the chain
        iff = next(n for n in nodes if n["type"] == "logic.if")
        for e in edges:
            if e["from"] == iff["id"]:
                e["branch"] = "true"
    return {"ok": True, "workflow": wf, "nodes": len(nodes), "edges": len(edges)}


# ===========================================================================
# triggering / monitoring
# ===========================================================================
def webhook_fire(wid: str, token: str, payload: dict) -> dict:
    wf = get_workflow(wid)
    if not wf or not wf.get("enabled", True):
        return {"ok": False, "error": "workflow not found or disabled"}
    trg = next((n for n in (wf.get("nodes") or [])
                if n.get("type") == "trigger.webhook"), None)
    if trg is None:
        return {"ok": False, "error": "this workflow has no inbound webhook trigger"}
    want = str((trg.get("config") or {}).get("token") or "")
    if want and want != str(token or ""):
        return {"ok": False, "error": "bad webhook token"}
    res = run_workflow(wid, trigger="webhook", payload=payload or {}, wait=False)
    return {"ok": bool(res.get("ok")), "run_id": (res.get("run") or {}).get("id", ""),
            "error": res.get("error", "")}


def _watch_state() -> dict:
    d = store.read_json(WATCH_FILE, None)
    return d if isinstance(d, dict) else {}


def _save_watch_state(d: dict):
    store.write_json(WATCH_FILE, d)


def _file_fingerprint(path: str) -> dict:
    """Cheap snapshot of a file or folder (names + mtimes + sizes)."""
    out = {"files": {}, "ts": store.now()}
    try:
        p = os.path.expanduser(path)
        if os.path.isfile(p):
            st = os.stat(p)
            out["files"][p] = [int(st.st_mtime), st.st_size]
        elif os.path.isdir(p):
            for root, dirs, files in os.walk(p):
                dirs[:] = [d for d in dirs if not d.startswith(".")]
                if root.count(os.sep) - p.count(os.sep) > 3:
                    dirs[:] = []
                for f in files:
                    if f.startswith("."):
                        continue
                    fp = os.path.join(root, f)
                    try:
                        st = os.stat(fp)
                    except Exception:
                        continue
                    out["files"][fp] = [int(st.st_mtime), st.st_size]
                    if len(out["files"]) > 4000:
                        return out
    except Exception:
        pass
    return out


def check_watchers(now: float = None) -> list:
    """One monitoring pass: schedules, files, websites, events.  Runs in the
    background thread; also callable directly (used by the tests)."""
    now = now or time.time()
    state = _watch_state()
    fired = []
    d = _all()
    for wf in d["workflows"]:
        if not wf.get("enabled", True):
            continue
        for node in (wf.get("nodes") or []):
            t = node.get("type")
            cfg = node.get("config") or {}
            key = f"{wf['id']}:{node['id']}"
            st = state.get(key, {})

            if t == "trigger.timer":
                mode = str(cfg.get("mode") or "every")
                if mode == "daily":
                    want = str(cfg.get("at") or "09:00")
                    today = time.strftime("%Y-%m-%d")
                    if time.strftime("%H:%M") == want[:5] and st.get("day") != today:
                        state[key] = {"day": today, "at": now}
                        fired.append((wf, node, {"scheduled": want}))
                else:
                    every = float(cfg.get("every", 30) or 30)
                    unit = str(cfg.get("unit") or "minutes")
                    period = every * {"seconds": 1, "minutes": 60, "hours": 3600}.get(unit, 60)
                    period = max(5.0, period)
                    last = float(st.get("at", 0) or 0)
                    if not last or now - last >= period:
                        state[key] = {"at": now}
                        fired.append((wf, node, {"every": f"{int(every)} {unit}"}))

            elif t == "trigger.file_watch":
                path = str(cfg.get("path") or "")
                if not path:
                    continue
                fp = _file_fingerprint(path)
                prev = st.get("files") or {}
                cur = fp["files"]
                initialized = bool(st.get("init"))
                events = str(cfg.get("events") or "any")
                pattern = str(cfg.get("pattern") or "").lower()
                created = [f for f in cur if f not in prev
                           and (not pattern or pattern in os.path.basename(f).lower())]
                modified = [f for f in cur if f in prev and cur[f][0] != prev[f][0]
                            and (not pattern or pattern in os.path.basename(f).lower())]
                deleted = [f for f in prev if f not in cur]
                picked = (created + modified) if events == "any" else (
                    created if events == "created" else
                    modified if events == "modified" else deleted)
                state[key] = dict(fp, init=True)
                if initialized and picked:
                    fired.append((wf, node, {"file": picked[0], "files": picked[:20],
                                             "event": events}))

            elif t == "trigger.website":
                url = str(cfg.get("url") or "")
                if not url:
                    continue
                every = float(cfg.get("every", 15) or 15) * 60
                last = float(st.get("at", 0) or 0)
                if last and now - last < max(30.0, every):
                    continue
                state[key] = {"at": now, **(st or {})}
                state[key]["at"] = now
                check = str(cfg.get("check") or "content")
                try:
                    res = _http(url, "GET", {}, None, timeout=20)
                    body = res.get("body") or ""
                    digest = hashlib.sha256(body.encode("utf-8", "replace")).hexdigest()
                    payload = {"url": url, "status": res["status"],
                               "changed": False, "preview": body[:400]}
                    if check == "status":
                        if st.get("status") not in (None, res["status"]):
                            payload["changed"] = True
                        payload["previous"] = st.get("status")
                        fire = payload["changed"] or st.get("status") is None
                        if st.get("status") is None:
                            fire = True
                    elif check == "keyword":
                        kw = str(cfg.get("keyword") or "")
                        had = bool(st.get("found"))
                        found = bool(kw) and kw.lower() in body.lower()
                        payload["changed"] = found != had
                        payload["keyword"] = kw
                        payload["found"] = found
                        fire = payload["changed"]
                    else:  # content
                        payload["changed"] = bool(st.get("hash")) and digest != st.get("hash")
                        fire = payload["changed"]
                    state[key].update({"status": res["status"], "hash": digest,
                                       "found": bool(str(cfg.get("keyword") or "").lower()
                                                     in body.lower()) if cfg.get("keyword") else False})
                    if fire:
                        fired.append((wf, node, payload))
                except Exception as e:
                    if st.get("status") not in (None, 0):
                        fired.append((wf, node, {"url": url, "status": 0,
                                                 "changed": True, "error": str(e)[:200]}))
                    state[key]["status"] = 0

            elif t == "trigger.event":
                want = str(cfg.get("event") or "")
                if not want:
                    continue
                try:
                    import journal as _j
                    entries = _j.read_journal(40)
                except Exception:
                    entries = []
                last_ts = float(st.get("ts", 0) or 0)
                hits = [e for e in entries
                        if float(e.get("ts", 0) or 0) > last_ts
                        and (want == "*" or e.get("event") == want)]
                if hits:
                    state[key] = {"ts": store.now()}
                    fired.append((wf, node, {"event": want, "count": len(hits),
                                             "last": hits[0].get("line", "")}))

    _save_watch_state(state)
    for wf, node, payload in fired:
        run_workflow(wf["id"], trigger=node.get("type", "auto"), payload=payload, wait=False)
    return [{"workflow": wf.get("name"), "node": node.get("id"),
             "payload": payload} for wf, node, payload in fired]


_WATCH = {"enabled": True}


def set_enabled(on: bool) -> dict:
    """Pause / resume the file+website watchers (performance mode)."""
    _WATCH["enabled"] = bool(on)
    return {"watchers": _WATCH["enabled"]}


def start_background(context: dict) -> str:
    global _THREAD
    _CONTEXT.update(context or {})
    if _THREAD and _THREAD.is_alive():
        return "already running"
    _STOP.clear()

    def loop():
        # first pass only records the baseline state
        try:
            check_watchers()
        except Exception:
            pass
        while not _STOP.wait(5.0):
            if not _WATCH["enabled"]:
                continue
            try:
                check_watchers()
            except Exception as e:
                print(f"[JMAK5] workflow watcher: {e}")
    _THREAD = threading.Thread(target=loop, daemon=True, name="j4-workflow-watch")
    _THREAD.start()
    return "watcher started"


def shutdown():
    _STOP.set()
    return "stopped"


def boot(context: dict):
    _CONTEXT.update(context or {})
    return "workflow engine ready"


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
def _qs1(qs, k, d=""):
    v = (qs or {}).get(k)
    if isinstance(v, list):
        return v[0] if v else d
    return v if v is not None else d


def get_wf_list(qs):
    d = _all()
    return {"ok": True, "workflows": list_workflows(),
            "templates": [{k: t[k] for k in ("id", "name", "description", "emoji")}
                          for t in templates()],
            "node_types": NODE_TYPES,
            "running": sorted(_RUNNING)}


def get_wf_one(qs):
    w = get_workflow(_qs1(qs, "id"))
    return {"ok": bool(w), "workflow": w} if w else {"ok": False, "error": "not found"}


def get_wf_history(qs):
    return {"ok": True, "history": history(int(_qs1(qs, "limit", 60) or 60),
                                           _qs1(qs, "id", ""))}


def get_wf_templates(qs):
    return {"ok": True, "templates": templates(), "node_types": NODE_TYPES}


def post_wf_save(body):
    body = body or {}
    return save_workflow(body, body.get("id", ""))


def post_wf_delete(body):
    return delete_workflow((body or {}).get("id", ""))


def post_wf_toggle(body):
    b = body or {}
    return toggle_workflow(b.get("id", ""), b.get("enabled"))


def post_wf_run(body):
    b = body or {}
    return run_workflow(b.get("id", ""), trigger="manual",
                        payload=b.get("payload") or {}, wait=bool(b.get("wait", True)))


def post_wf_generate(body):
    b = body or {}
    gen = generate(b.get("description", ""))
    if not gen.get("ok"):
        return gen
    if b.get("save"):
        saved = save_workflow(gen["workflow"])
        return {"ok": True, "workflow": saved.get("workflow"), "generated": gen["workflow"]}
    return gen


def post_wf_template(body):
    b = body or {}
    return install_template(b.get("id", ""), b.get("name", ""))


def post_wf_check(body):
    return {"ok": True, "fired": check_watchers()}


def post_wf_hook(sub, body):
    return webhook_fire(sub, (body or {}).get("token", ""), body or {})


GET = {
    "workflows": get_wf_list,
    "workflows/one": get_wf_one,
    "workflows/history": get_wf_history,
    "workflows/templates": get_wf_templates,
}
POST = {
    "workflows/save": post_wf_save,
    "workflows/delete": post_wf_delete,
    "workflows/toggle": post_wf_toggle,
    "workflows/run": post_wf_run,
    "workflows/generate": post_wf_generate,
    "workflows/template": post_wf_template,
    "workflows/check": post_wf_check,
}
PREFIX_POST = {
    "workflows/hook/": post_wf_hook,
}
