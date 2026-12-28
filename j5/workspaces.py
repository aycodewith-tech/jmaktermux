"""
j4/workspaces.py — Project Workspaces + Task Replay
===================================================

Feature 19 — **project / session workspaces**.  Each project has its own memory,
            files, agents, instructions and task history, so switching project
            really switches context instead of mixing everything together.

Feature 18 — **task replay**.  Every run is recorded action by action (tool,
            arguments, result).  The user can open the record, inspect exactly
            what the agent did, **repeat** the supported operations and **undo**
            the ones that changed files (rollback uses the snapshots kept by
            j4/security.py).

Storage: j4_projects.json · j4_replay.jsonl
"""
from __future__ import annotations

import json
import os
import threading

from . import store

PROJ_FILE = "j4_projects.json"
REPLAY_FILE = "j4_replay.jsonl"

_LOCK = threading.RLock()
_TLS = threading.local()
_CONTEXT = {}

# tools whose effect can be repeated safely by the replay engine
REPEATABLE = {
    "write_file", "read_file", "list_dir", "shell", "screenshot", "read_screen",
    "ui_dump", "click_text", "tap", "type_text", "press_key", "open_url",
    "web_fetch", "http_request", "launch_app", "notify", "toast", "journal_note",
    "create_chart", "create_diagram", "create_html_view", "search_files",
}
# tools that change state and therefore keep an undo snapshot
UNDOABLE = {"write_file", "shell", "delete_file", "move_file", "write_plugin"}


# ===========================================================================
# 19 — PROJECT WORKSPACES
# ===========================================================================
def _store_doc() -> dict:
    d = store.read_json(PROJ_FILE, None)
    if not isinstance(d, dict):
        d = {}
    if not isinstance(d.get("projects"), list):
        d["projects"] = []
    d.setdefault("active", "")
    return d


def _save(d: dict) -> bool:
    return store.write_json(PROJ_FILE, d)


def _clean(raw: dict, existing: dict = None) -> dict:
    e = dict(existing or {})
    e["name"] = " ".join(str(raw.get("name") or e.get("name") or "Untitled project").split())[:120]
    e["description"] = str(raw.get("description") or e.get("description") or "")[:600]
    e["instructions"] = str(raw.get("instructions") or e.get("instructions") or "")[:4000]
    root = raw.get("root", e.get("root", ""))
    e["root"] = os.path.abspath(os.path.expanduser(str(root))) if root else ""
    for key in ("memory", "agents", "files", "history"):
        v = raw.get(key, e.get(key, []))
        if isinstance(v, str):
            v = [x.strip() for x in v.split("\n") if x.strip()]
        e[key] = v if isinstance(v, list) else []
    e["color"] = str(raw.get("color") or e.get("color") or "#4d6bfe")[:16]
    e["emoji"] = str(raw.get("emoji") or e.get("emoji") or "📁")[:4]
    if not e.get("id"):
        e["id"] = store.new_id("pj")
        e["created"] = store.stamp()
    e.setdefault("created", store.stamp())
    e["updated"] = store.stamp()
    return e


def list_projects() -> list:
    return _store_doc()["projects"]


def get_project(pid: str):
    for p in list_projects():
        if p.get("id") == pid:
            return p
    return None


def active_project_id() -> str:
    return _store_doc().get("active", "")


def active_project() -> dict:
    pid = active_project_id()
    return get_project(pid) or {}


def create_project(payload: dict) -> dict:
    with _LOCK:
        d = _store_doc()
        p = _clean(payload or {})
        p["id"] = store.new_id("pj")
        d["projects"].append(p)
        if not d.get("active"):
            d["active"] = p["id"]
        _save(d)
        return {"ok": True, "project": p}


def update_project(pid: str, payload: dict) -> dict:
    with _LOCK:
        d = _store_doc()
        for i, p in enumerate(d["projects"]):
            if p.get("id") == pid:
                new = _clean(payload or {}, existing=p)
                new["id"] = pid
                d["projects"][i] = new
                _save(d)
                return {"ok": True, "project": new}
        return {"ok": False, "error": "project not found"}


def delete_project(pid: str) -> dict:
    with _LOCK:
        d = _store_doc()
        n = len(d["projects"])
        d["projects"] = [p for p in d["projects"] if p.get("id") != pid]
        if len(d["projects"]) == n:
            return {"ok": False, "error": "project not found"}
        if d.get("active") == pid:
            d["active"] = d["projects"][0]["id"] if d["projects"] else ""
        _save(d)
        return {"ok": True, "deleted": pid}


def activate_project(pid: str) -> dict:
    with _LOCK:
        d = _store_doc()
        if pid and not any(p.get("id") == pid for p in d["projects"]):
            return {"ok": False, "error": "project not found"}
        d["active"] = pid
        _save(d)
        return {"ok": True, "active": pid, "project": get_project(pid) if pid else None}


def add_memory(pid: str, text: str) -> dict:
    text = " ".join(str(text or "").split())[:600]
    if not text:
        return {"ok": False, "error": "text is required"}
    d = _store_doc()
    for p in d["projects"]:
        if p.get("id") == pid:
            p.setdefault("memory", [])
            if text not in p["memory"]:
                p["memory"].append(text)
                p["memory"] = p["memory"][-300:]
            p["updated"] = store.stamp()
            _save(d)
            return {"ok": True, "project": p}
    return {"ok": False, "error": "project not found"}


def project_files(pid: str, limit: int = 200) -> dict:
    p = get_project(pid)
    if not p:
        return {"ok": False, "error": "project not found"}
    root = p.get("root") or ""
    if not root or not os.path.isdir(root):
        return {"ok": True, "root": root, "files": [],
                "note": "this project has no folder on disk yet"}
    out = []
    for base, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if not x.startswith(".") and x != "node_modules"]
        if base.count(os.sep) - root.count(os.sep) > 3:
            dirs[:] = []
            continue
        for f in files:
            if f.startswith("."):
                continue
            fp = os.path.join(base, f)
            try:
                st = os.stat(fp)
            except Exception:
                continue
            out.append({"name": f, "path": os.path.relpath(fp, root),
                        "size": st.st_size})
            if len(out) >= limit:
                break
        if len(out) >= limit:
            break
    out.sort(key=lambda x: x["path"])
    return {"ok": True, "root": root, "files": out, "count": len(out)}


def project_history(pid: str, limit: int = 100) -> list:
    p = get_project(pid)
    if not p:
        return []
    return list(p.get("history") or [])[-limit:][::-1]


def record_task(text: str, ok: bool = True, run_id: str = "") -> dict:
    """Attach a finished task to the active project (if there is one)."""
    pid = active_project_id()
    if not pid:
        return {"ok": False, "error": "no active project"}
    with _LOCK:
        d = _store_doc()
        for p in d["projects"]:
            if p.get("id") == pid:
                p.setdefault("history", [])
                p["history"].append({"text": str(text)[:400], "ok": bool(ok),
                                     "run_id": run_id, "at": store.stamp()})
                p["history"] = p["history"][-500:]
                _save(d)
                return {"ok": True, "project": pid}
    return {"ok": False, "error": "project not found"}


def project_prompt() -> str:
    """The block injected into the system prompt for the active project."""
    p = active_project()
    if not p:
        return ""
    lines = [f"# Active project — {p.get('name')}"]
    if p.get("description"):
        lines.append("Goal: " + p["description"])
    if p.get("root"):
        lines.append("Project folder: " + p["root"])
    if p.get("instructions"):
        lines.append("Project instructions (obey these in this project):\n"
                     + p["instructions"])
    if p.get("memory"):
        lines.append("Project memory:")
        for m in (p.get("memory") or [])[-20:]:
            lines.append("  • " + str(m)[:300])
    if p.get("agents"):
        try:
            from . import agents
            names = []
            for aid in p["agents"]:
                a = agents.get_agent(aid)
                if a:
                    names.append(a.get("name", aid))
            if names:
                lines.append("Agents assigned to this project: " + ", ".join(names))
        except Exception:
            pass
    if p.get("history"):
        recent = [f"{h.get('at', '')} — {h.get('text', '')[:80]}"
                  for h in (p.get("history") or [])[-3:]]
        if recent:
            lines.append("Recent tasks in this project: " + " | ".join(recent))
    return "\n".join(lines)


# ===========================================================================
# 18 — TASK REPLAY
# ===========================================================================
def begin_replay(agent: str = "", user_input: str = "", project: str = "") -> str:
    """Start recording one run (called by the agent loop)."""
    rid = store.new_id("rp")
    _TLS.run = {"id": rid, "agent": agent, "input": str(user_input)[:2000],
                "project": project or active_project_id(), "actions": [],
                "started": store.stamp(), "ts": store.now()}
    return rid


def current_replay_id() -> str:
    run = getattr(_TLS, "run", None)
    return run.get("id", "") if run else ""


def record_action(tool: str, args: dict, ok: bool, out) -> dict:
    """Record one tool call into the run being executed on this thread."""
    run = getattr(_TLS, "run", None)
    if run is None:
        # an action outside a tracked run (background task, API call) still
        # gets its own one-action run so nothing is lost
        begin_replay("", "(untracked)")
        run = getattr(_TLS, "run", None)
    action = {"n": len(run["actions"]) + 1, "tool": str(tool), "ok": bool(ok),
              "at": store.stamp(),
              "args": _shrink(args), "output": _shrink(out),
              "repeatable": str(tool) in REPEATABLE,
              "undoable": str(tool) in UNDOABLE, "undo_id": "", "snapshot": ""}
    # a mutating action keeps a rollback snapshot of the file it touches
    if action["undoable"]:
        action["snapshot"] = _snapshot_for(str(tool), args if isinstance(args, dict) else {})
    run["actions"].append(action)
    return action


def _snapshot_for(tool: str, args: dict) -> str:
    path = args.get("path") or args.get("file") or ""
    if not path:
        return ""
    try:
        from . import security
        r = security.snapshot_for_undo(path, label=f"before {tool}")
        return (r.get("snapshot") or {}).get("id", "") if r.get("ok") else ""
    except Exception:
        return ""


def end_replay(ok: bool = True) -> dict:
    """Finish the run and write it to the replay log."""
    run = getattr(_TLS, "run", None)
    _TLS.run = None
    if not run:
        return {"ok": False, "error": "no run in progress"}
    run["ok"] = bool(ok)
    run["finished"] = store.stamp()
    run["ms"] = int((store.now() - run["ts"]) * 1000)
    run["action_count"] = len(run["actions"])
    store.append_jsonl(REPLAY_FILE, run, cap=500)
    if run.get("project"):
        record_task(run.get("input", ""), ok, run.get("id", ""))
    return {"ok": True, "run_id": run["id"], "actions": run["action_count"]}


def _shrink(v, limit: int = 1200):
    if v is None:
        return None
    if isinstance(v, dict):
        return {k: _shrink(x, limit) for k, x in list(v.items())[:30]}
    if isinstance(v, list):
        return [_shrink(x, limit) for x in v[:30]]
    s = str(v)
    return s if len(s) <= limit else s[:limit] + "…"


def list_replays(limit: int = 40, project: str = "") -> list:
    items = store.read_jsonl(REPLAY_FILE, 300)
    if project:
        items = [r for r in items if r.get("project") == project]
    out = []
    for r in items[:limit]:
        out.append({"id": r.get("id"), "agent": r.get("agent"),
                    "input": (r.get("input") or "")[:200], "ok": r.get("ok"),
                    "started": r.get("started"), "ms": r.get("ms"),
                    "action_count": r.get("action_count", len(r.get("actions") or [])),
                    "project": r.get("project", ""),
                    "tools": sorted({a.get("tool") for a in (r.get("actions") or [])})})
    return out


def get_replay(rid: str):
    for r in store.read_jsonl(REPLAY_FILE, 500):
        if r.get("id") == rid:
            return r
    return None


def replay_run(rid: str, only_ok: bool = True) -> dict:
    """Repeat the recorded actions of a run through the registered tool runner."""
    run = get_replay(rid)
    if not run:
        return {"ok": False, "error": "run not found"}
    runner = _CONTEXT.get("call_tool")
    if not callable(runner):
        return {"ok": False,
                "error": "no tool runner is registered — start the JMAK5 app to replay"}
    results = []
    for a in run.get("actions") or []:
        if only_ok and not a.get("ok"):
            results.append({"n": a.get("n"), "tool": a.get("tool"),
                            "status": "skipped (failed the first time)"})
            continue
        if not a.get("repeatable"):
            results.append({"n": a.get("n"), "tool": a.get("tool"),
                            "status": "skipped (not repeatable)"})
            continue
        try:
            ok, out = runner(a.get("tool"), a.get("args") or {})
            results.append({"n": a.get("n"), "tool": a.get("tool"),
                            "status": "done" if ok else "failed",
                            "output": str(out)[:400]})
        except Exception as e:
            results.append({"n": a.get("n"), "tool": a.get("tool"),
                            "status": f"error: {type(e).__name__}: {e}"})
    done = sum(1 for r in results if r["status"] == "done")
    return {"ok": True, "run_id": rid, "results": results, "repeated": done,
            "total": len(results)}


def undo_run(rid: str) -> dict:
    """Roll back every file snapshot taken during a run."""
    run = get_replay(rid)
    if not run:
        return {"ok": False, "error": "run not found"}
    try:
        from . import security
    except Exception as e:
        return {"ok": False, "error": f"security module unavailable: {e}"}
    restored, failed, skipped = [], [], []
    for a in reversed(run.get("actions") or []):
        sid = a.get("snapshot") or ""
        if not sid:
            if a.get("undoable"):
                skipped.append({"n": a.get("n"), "tool": a.get("tool"),
                                "why": "no snapshot was taken"})
            continue
        res = security.undo(sid)
        if res.get("ok"):
            restored.append({"n": a.get("n"), "tool": a.get("tool"),
                             "path": res.get("restored")})
        else:
            failed.append({"n": a.get("n"), "tool": a.get("tool"),
                           "error": res.get("error", "")})
    return {"ok": True, "run_id": rid, "restored": restored, "failed": failed,
            "skipped": skipped}


def delete_replay(rid: str) -> dict:
    items = [r for r in store.read_jsonl(REPLAY_FILE, 500) if r.get("id") != rid]
    lines = "\n".join(json.dumps(r, default=str) for r in items[::-1])
    try:
        with open(store.path(REPLAY_FILE), "w", encoding="utf-8") as fh:
            fh.write(lines + ("\n" if lines else ""))
        return {"ok": True, "deleted": rid}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def boot(context: dict):
    _CONTEXT.update(context or {})
    return "workspaces ready"


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
def _qs1(qs, k, d=""):
    v = (qs or {}).get(k)
    if isinstance(v, list):
        return v[0] if v else d
    return v if v is not None else d


def get_projects(qs):
    return {"ok": True, "projects": list_projects(), "active": active_project_id(),
            "prompt": project_prompt()}


def get_project_one(qs):
    p = get_project(_qs1(qs, "id"))
    if not p:
        return {"ok": False, "error": "project not found"}
    return {"ok": True, "project": p,
            "files": project_files(p["id"]).get("files", []),
            "history": project_history(p["id"], 100)}


def post_project_create(body):
    return create_project(body or {})


def post_project_update(body):
    b = body or {}
    return update_project(b.get("id", ""), b)


def post_project_delete(body):
    return delete_project((body or {}).get("id", ""))


def post_project_activate(body):
    return activate_project((body or {}).get("id", ""))


def post_project_memory(body):
    b = body or {}
    return add_memory(b.get("id", ""), b.get("text", ""))


def get_replays(qs):
    return {"ok": True, "replays": list_replays(int(_qs1(qs, "limit", 40) or 40),
                                                _qs1(qs, "project", ""))}


def get_replay_one(qs):
    r = get_replay(_qs1(qs, "id"))
    return {"ok": bool(r), "replay": r} if r else {"ok": False, "error": "run not found"}


def post_replay_run(body):
    return replay_run((body or {}).get("id", ""), bool((body or {}).get("only_ok", True)))


def post_replay_undo(body):
    return undo_run((body or {}).get("id", ""))


def post_replay_delete(body):
    return delete_replay((body or {}).get("id", ""))


GET = {
    "projects": get_projects,
    "projects/one": get_project_one,
    "replays": get_replays,
    "replays/one": get_replay_one,
}
POST = {
    "projects/create": post_project_create,
    "projects/update": post_project_update,
    "projects/delete": post_project_delete,
    "projects/activate": post_project_activate,
    "projects/memory": post_project_memory,
    "replays/run": post_replay_run,
    "replays/undo": post_replay_undo,
    "replays/delete": post_replay_delete,
}
