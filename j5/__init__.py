"""
j4 — the JMAK5 feature hub
==========================

Every new JMAK5 feature lives in its own module inside this package and
publishes a ``GET`` / ``POST`` dict of handlers.  This file collects them into
one router that app.py mounts at ``/api/j5/<route>``.

Design rules (they are what keeps the rest of the app untouched):

  * additive only — nothing here is imported by the old code paths;
  * every handler takes ``(qs)`` or ``(body)`` and returns a dict that is
    JSON-serialised by the caller;
  * a failure inside one feature can never take the app down: every call is
    wrapped, and a broken module is simply skipped with a reason reported by
    ``/api/j5/health``.
"""
from __future__ import annotations

import importlib
import threading
import traceback

# modules in load order — the router tolerates any of them failing to import
_MODULES = [
    "store",        # shared helpers
    "prompt",       # three-tier prompt builder (j5)
    "agents",       # 3 + 9  multi-agent system · personalities · collaboration
    "cognition",    # 4 + 5  context awareness · self-correction · planning · memory
    "knowledge",    # 11     knowledge base · personal memory
    "skills",       # 11b    agent skills (replaces plugins)
    "workflow",     # 8      workflow automation engine
    "sysmon",       # 10     system intelligence & monitoring
    "security",     # 14     security, permissions, audit, undo
    "overlay",      # 6 + 15 + 16  agent warning · visual mouse · global overlay · background
    "devenv",       # 7 + 17 agent browser · code editor · local AI models
    "integration",  # 13     web apps integrations
    "appstore",     # 13b    the JMAK App Store (build / install / import web apps)
    "workspaces",   # 18 + 19 task replay · project workspaces
    "brainbox",     # 12     brain box + continuous mode
    "dashboard",    # 20     notifications · dashboard layout
    "appearance",   # 21     appearance settings · performance modes (j5)
]

GET: dict = {}
POST: dict = {}
PREFIX_GET: dict = {}
PREFIX_POST: dict = {}
LOADED: dict = {}
FAILED: dict = {}
_LOADED_ONCE = False
_LOCK = threading.RLock()


def load(force: bool = False) -> None:
    """Import every feature module and collect its routes."""
    global _LOADED_ONCE
    with _LOCK:
        if _LOADED_ONCE and not force:
            return
        for name in _MODULES:
            full = f"{__name__}.{name}"
            try:
                mod = importlib.import_module(full)
                if force:
                    mod = importlib.reload(mod)
            except Exception as e:                       # pragma: no cover
                FAILED[name] = f"{type(e).__name__}: {e}"
                continue
            for k, fn in (getattr(mod, "GET", None) or {}).items():
                GET[k] = fn
                LOADED.setdefault(name, []).append("GET " + k)
            for k, fn in (getattr(mod, "POST", None) or {}).items():
                POST[k] = fn
                LOADED.setdefault(name, []).append("POST " + k)
            for k, fn in (getattr(mod, "PREFIX_GET", None) or {}).items():
                PREFIX_GET[k] = fn
                LOADED.setdefault(name, []).append("GET " + k + "*")
            for k, fn in (getattr(mod, "PREFIX_POST", None) or {}).items():
                PREFIX_POST[k] = fn
                LOADED.setdefault(name, []).append("POST " + k + "*")
            LOADED.setdefault(name, [])
            FAILED.pop(name, None)
        _LOADED_ONCE = True


# ---------------------------------------------------------------------------
# dispatch
# ---------------------------------------------------------------------------
def _call(fn, arg):
    try:
        out = fn(arg)
        if out is None:
            return {"ok": True}
        return out
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}",
                "trace": traceback.format_exc()[-1200:]}


def _prefix_match(table: dict, sub: str):
    """Longest matching prefix route -> (handler, remainder)."""
    best = None
    for p in table:
        if sub.startswith(p) and (best is None or len(p) > len(best)):
            best = p
    return (table[best], sub[len(best):]) if best else (None, "")


def handle_get(sub: str, qs: dict) -> dict:
    load()
    fn = GET.get(sub)
    if fn is None:
        pfn, rest = _prefix_match(PREFIX_GET, sub)
        if pfn is not None:
            return _call(lambda a: pfn(rest, a), qs or {})
    if fn is None:
        return {"ok": False, "error": f"unknown JMAK5 route: GET /api/j5/{sub}",
                "routes": sorted(GET)}
    return _call(fn, qs or {})


def handle_post(sub: str, body: dict) -> dict:
    load()
    fn = POST.get(sub)
    if fn is None:
        pfn, rest = _prefix_match(PREFIX_POST, sub)
        if pfn is not None:
            return _call(lambda a: pfn(rest, a), body or {})
    if fn is None:
        return {"ok": False, "error": f"unknown JMAK5 route: POST /api/j5/{sub}",
                "routes": sorted(POST)}
    return _call(fn, body or {})


def health(qs: dict = None) -> dict:
    load()
    return {"ok": True, "modules": sorted(LOADED), "failed": FAILED,
            "routes": {"get": sorted(GET), "post": sorted(POST)},
            "counts": {"get": len(GET), "post": len(POST)}}


def routes() -> dict:
    load()
    return {"get": sorted(GET), "post": sorted(POST)}


# ---------------------------------------------------------------------------
# boot hooks — called once by app.py when the server starts
# ---------------------------------------------------------------------------
def boot(context: dict = None) -> dict:
    """Give every feature module the live app handles it may want.

    ``context`` carries: agent (AgentManager), bus (EventBus), confirmer,
    device, mcp, port.  Modules that need it store the reference; modules that
    do not simply ignore it.
    """
    load()
    done = {}
    context = context or {}
    for name in _MODULES:
        full = f"{__name__}.{name}"
        mod = None
        try:
            mod = importlib.import_module(full)
        except Exception as e:
            done[name] = f"import failed: {e}"
            continue
        fn = getattr(mod, "boot", None)
        if callable(fn):
            try:
                done[name] = fn(context) or "ok"
            except Exception as e:
                done[name] = f"boot failed: {type(e).__name__}: {e}"
        else:
            done[name] = "no boot hook"
    return done


def start_background(context: dict = None) -> dict:
    """Start every module's background worker (workflow ticker, monitors…)."""
    load()
    started = {}
    for name in _MODULES:
        try:
            mod = importlib.import_module(f"{__name__}.{name}")
        except Exception:
            continue
        fn = getattr(mod, "start_background", None)
        if callable(fn):
            try:
                started[name] = fn(context or {}) or "started"
            except Exception as e:
                started[name] = f"failed: {type(e).__name__}: {e}"
    return started


def shutdown() -> None:
    """Stop background workers (used by Hard Stop / Disconnect)."""
    stopped = []
    for name in _MODULES:
        try:
            mod = importlib.import_module(f"{__name__}.{name}")
        except Exception:
            continue
        fn = getattr(mod, "shutdown", None)
        if callable(fn):
            try:
                fn(); stopped.append(name)
            except Exception:
                pass
    return stopped


# health is a real route too, so the UI can show what loaded
GET["health"] = lambda qs: health(qs)

# the router is usable immediately: app.py imports `j4` and calls handle_get
load()
