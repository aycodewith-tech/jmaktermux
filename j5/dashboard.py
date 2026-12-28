"""
j4/dashboard.py — Notifications, Task Alerts and the Customisable Dashboard
==========================================================================

Feature 20.

  * **Notifications** — one inbox every JMAK5 feature can push into (workflow
    runs, monitor alerts, background tasks).  Unread count, dismiss, clear.
  * **Task alerts** — which events should raise an alert (task finished, task
    failed, workflow error, resource alert, background done), so the app can be
    as noisy or as quiet as the user wants.
  * **Customisable dashboard** — the widget list (id, title, size, order,
    visible) plus the sizes of the resizable panels.  The UI reads this and
    draws whatever the user configured; nothing is hard-coded any more.

Storage: j4_dashboard.json · j4_notifications.json
"""
from __future__ import annotations

import threading

from . import store

DASH_FILE = "j4_dashboard.json"
NOTIF_FILE = "j4_notifications.json"

_LOCK = threading.RLock()
_CONTEXT = {}
MAX_NOTIFICATIONS = 200

# every widget the dashboard can show
WIDGETS = [
    {"id": "stats", "title": "Overview", "emoji": "📊", "span": 1,
     "desc": "Agents, workflows, projects and unread alerts at a glance."},
    {"id": "system", "title": "System monitor", "emoji": "🖥", "span": 2,
     "desc": "Live CPU, memory, disk, battery and the top processes."},
    {"id": "workflows", "title": "Workflows", "emoji": "⚙", "span": 1,
     "desc": "Enabled workflows and their last run."},
    {"id": "agents", "title": "Agents", "emoji": "🤖", "span": 1,
     "desc": "The agent roster and who is the default."},
    {"id": "projects", "title": "Projects", "emoji": "📁", "span": 1,
     "desc": "Project workspaces and which one is active."},
    {"id": "replay", "title": "Recent runs", "emoji": "⏪", "span": 1,
     "desc": "The last agent runs you can replay or undo."},
    {"id": "notifications", "title": "Notifications", "emoji": "🔔", "span": 1,
     "desc": "Everything JMAK5 wanted to tell you."},
    {"id": "memory", "title": "Memory", "emoji": "🧠", "span": 1,
     "desc": "What JMAK5 has learned about you."},
    {"id": "localai", "title": "Local AI", "emoji": "🦙", "span": 1,
     "desc": "Local model servers that are answering."},
]

DEFAULT_ALERTS = {
    "task_finished": True,
    "task_failed": True,
    "workflow_error": True,
    "workflow_done": False,
    "resource_alert": True,
    "background_done": True,
    "security_denied": True,
    "desktop_notifications": True,
}


# ---------------------------------------------------------------------------
# dashboard layout
# ---------------------------------------------------------------------------
def _dash() -> dict:
    d = store.read_json(DASH_FILE, None)
    if not isinstance(d, dict):
        d = {}
    lay = d.get("layout") if isinstance(d.get("layout"), dict) else {}
    if not isinstance(lay.get("widgets"), list) or not lay["widgets"]:
        lay["widgets"] = [{"id": w["id"], "visible": True, "order": i, "span": w["span"]}
                          for i, w in enumerate(WIDGETS)]
    if not isinstance(lay.get("panels"), dict):
        lay["panels"] = {"sidebar": 272, "right": 380, "right_open": False,
                         "chat_max": 980, "density": "comfortable"}
    al = d.get("alerts") if isinstance(d.get("alerts"), dict) else {}
    merged = dict(DEFAULT_ALERTS)
    merged.update({k: bool(v) for k, v in al.items() if k in DEFAULT_ALERTS})
    d["layout"] = lay
    d["alerts"] = merged
    return d


def _save_dash(d: dict) -> bool:
    return store.write_json(DASH_FILE, d)


def layout() -> dict:
    return _dash()["layout"]


def alerts_config() -> dict:
    return _dash()["alerts"]


def set_layout(fields: dict) -> dict:
    with _LOCK:
        d = _dash()
        fields = fields or {}
        if isinstance(fields.get("widgets"), list):
            known = {w["id"] for w in WIDGETS}
            clean = []
            for i, w in enumerate(fields["widgets"]):
                if not isinstance(w, dict) or w.get("id") not in known:
                    continue
                clean.append({"id": w["id"], "visible": bool(w.get("visible", True)),
                              "order": int(w.get("order", i)),
                              "span": max(1, min(3, int(w.get("span", 1) or 1)))})
            # make sure every widget exists exactly once
            have = {w["id"] for w in clean}
            for w in WIDGETS:
                if w["id"] not in have:
                    clean.append({"id": w["id"], "visible": True,
                                  "order": len(clean), "span": w["span"]})
            clean.sort(key=lambda x: x["order"])
            d["layout"]["widgets"] = clean
        if isinstance(fields.get("panels"), dict):
            for k, v in fields["panels"].items():
                if k in ("sidebar", "right", "chat_max"):
                    try:
                        d["layout"]["panels"][k] = max(160, min(1600, int(float(v))))
                    except Exception:
                        pass
                elif k == "right_open":
                    d["layout"]["panels"]["right_open"] = bool(v)
                elif k == "density" and v in ("compact", "comfortable", "spacious"):
                    d["layout"]["panels"]["density"] = v
        _save_dash(d)
        return {"ok": True, "layout": d["layout"]}


def set_alerts(fields: dict) -> dict:
    with _LOCK:
        d = _dash()
        for k, v in (fields or {}).items():
            if k in DEFAULT_ALERTS:
                d["alerts"][k] = bool(v)
        _save_dash(d)
        return {"ok": True, "alerts": d["alerts"]}


def reset_layout() -> dict:
    with _LOCK:
        d = _dash()
        d["layout"] = {
            "widgets": [{"id": w["id"], "visible": True, "order": i, "span": w["span"]}
                        for i, w in enumerate(WIDGETS)],
            "panels": {"sidebar": 272, "right": 380, "right_open": False,
                       "chat_max": 980, "density": "comfortable"}}
        _save_dash(d)
        return {"ok": True, "layout": d["layout"]}


# ---------------------------------------------------------------------------
# notifications
# ---------------------------------------------------------------------------
def _notifs() -> list:
    d = store.read_json(NOTIF_FILE, None)
    if isinstance(d, dict):
        items = d.get("items")
        return items if isinstance(items, list) else []
    return d if isinstance(d, list) else []


def _save_notifs(items: list) -> bool:
    return store.write_json(NOTIF_FILE, {"items": items[-MAX_NOTIFICATIONS:]})


def push_notification(text: str, title: str = "JMAK5", kind: str = "info",
                      meta: dict = None) -> dict:
    """Add one notification.  Every feature uses this — it never raises."""
    try:
        n = {"id": store.new_id("nt"), "title": str(title)[:120],
             "text": str(text)[:600], "kind": str(kind)[:30],
             "at": store.stamp(), "ts": store.now(), "read": False,
             "meta": meta if isinstance(meta, dict) else {}}
        with _LOCK:
            items = _notifs()
            items.append(n)
            _save_notifs(items)
        try:
            bus = _CONTEXT.get("bus")
            if bus is not None:
                bus.publish({"type": "notification", "notification": n,
                             "unread": unread_count()})
        except Exception:
            pass
        # mirror the important ones to the journal
        if kind in ("workflow", "system", "security", "agent"):
            store.to_journal("notification", kind=kind, detail=f"{n['title']}: {n['text']}"[:200])
        return {"ok": True, "notification": n}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def list_notifications(limit: int = 60, unread_only: bool = False) -> list:
    items = _notifs()
    if unread_only:
        items = [n for n in items if not n.get("read")]
    return items[::-1][:max(1, int(limit))]


def unread_count() -> int:
    return sum(1 for n in _notifs() if not n.get("read"))


def mark_read(nid: str = "") -> dict:
    with _LOCK:
        items = _notifs()
        for n in items:
            if not nid or n.get("id") == nid:
                n["read"] = True
        _save_notifs(items)
        return {"ok": True, "unread": unread_count()}


def dismiss(nid: str) -> dict:
    with _LOCK:
        items = _notifs()
        before = len(items)
        items = [n for n in items if n.get("id") != nid]
        if len(items) == before:
            return {"ok": False, "error": "notification not found"}
        _save_notifs(items)
        return {"ok": True, "unread": unread_count()}


def clear_all() -> dict:
    with _LOCK:
        n = len(_notifs())
        _save_notifs([])
        return {"ok": True, "removed": n}


def alert_enabled(kind: str) -> bool:
    cfg = alerts_config()
    return bool(cfg.get(kind, True))


# ---------------------------------------------------------------------------
# the snapshot the dashboard draws
# ---------------------------------------------------------------------------
def snapshot() -> dict:
    lay = layout()
    data = {"layout": lay, "alerts": alerts_config(),
            "widgets": WIDGETS,
            "notifications": list_notifications(20),
            "unread": unread_count(),
            "stats": {}}
    st = {}
    for name, fn in (
            ("agents", lambda: len(__import__("j5.agents", fromlist=["x"]).list_agents())),
            ("workflows", lambda: len(__import__("j5.workflow", fromlist=["x"]).list_workflows())),
            ("projects", lambda: len(__import__("j5.workspaces", fromlist=["x"]).list_projects())),
            ("memories", lambda: len(__import__("j5.cognition", fromlist=["x"])
                                     ._mem()["items"])),
            ("knowledge", lambda: __import__("j5.knowledge", fromlist=["x"]).stats()["entries"]),
            ("integrations", lambda: len(__import__("j5.integration", fromlist=["x"])
                                         .list_integrations())),
            ("replays", lambda: len(__import__("j5.workspaces", fromlist=["x"])
                                    .list_replays(200))),
    ):
        try:
            st[name] = fn()
        except Exception:
            st[name] = 0
    data["stats"] = st
    return data


def boot(context: dict):
    _CONTEXT.update(context or {})
    _dash()          # make sure the file exists with defaults
    return "dashboard ready"


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
def _qs1(qs, k, d=""):
    v = (qs or {}).get(k)
    if isinstance(v, list):
        return v[0] if v else d
    return v if v is not None else d


def get_dashboard(qs):
    return {"ok": True, **snapshot()}


def post_layout(body):
    return set_layout(body or {})


def post_alerts_config(body):
    return set_alerts(body or {})


def post_reset(body):
    return reset_layout()


def get_notifications(qs):
    return {"ok": True,
            "notifications": list_notifications(int(_qs1(qs, "limit", 60) or 60),
                                                _qs1(qs, "unread", "0") == "1"),
            "unread": unread_count()}


def post_notify(body):
    b = body or {}
    return push_notification(b.get("text", ""), b.get("title", "JMAK5"),
                             b.get("kind", "info"))


def post_read(body):
    return mark_read((body or {}).get("id", ""))


def post_dismiss(body):
    return dismiss((body or {}).get("id", ""))


def post_clear(body):
    return clear_all()


GET = {
    "dashboard": get_dashboard,
    "notifications": get_notifications,
}
POST = {
    "dashboard/layout": post_layout,
    "dashboard/alerts": post_alerts_config,
    "dashboard/reset": post_reset,
    "notifications/push": post_notify,
    "notifications/read": post_read,
    "notifications/dismiss": post_dismiss,
    "notifications/clear": post_clear,
}
