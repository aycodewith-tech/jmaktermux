"""
j4/overlay.py — Agent Activity Warning · Visual Mouse · Global Overlay ·
                Background Agent Mode
=======================================================

Feature 6 — a warning around the screen while the agent is driving the computer,
            plus a **visual mouse** so the user can see where the agent is and
            what it is clicking, in real time.
Feature 15 — a **global overlay**: a keyboard shortcut that summons the assistant
            over any application without leaving the current workspace.
Feature 16 — **background agent mode**: approved tasks keep running while the
            user works on something else.

The native pieces (the red screen frame, the cursor halo, the floating input
panel) are drawn with AppKit.  They are created lazily and every call is wrapped
so that a machine without pyobjc — or a headless test — still works: the state
is always published over the app's event bus, and the web UI draws its own
in-app version of the same warnings.
"""
from __future__ import annotations

import threading
import time

from . import store

STATE_FILE = "j4_overlay.json"

_LOCK = threading.RLock()
_STATE = {
    "active": False,          # the agent is driving the computer
    "action": "",             # what it is doing right now
    "since": 0.0,
    "cursor": None,           # {"x":…, "y":…, "at":…}
    "click": None,            # {"x":…, "y":…, "at":…}
    "trail": [],              # last N cursor positions
}
_CONTEXT = {}
_NATIVE = {"frame": None, "halo": None, "panel": None, "error": "",
           "hotkey": None, "available": None}
_WATCHDOG = {"on": False}

DEFAULT_HOTKEY = "cmd+shift+space"


# ---------------------------------------------------------------------------
# state + settings
# ---------------------------------------------------------------------------
def _cfg() -> dict:
    d = store.read_json(STATE_FILE, None)
    if not isinstance(d, dict):
        d = {}
    d.setdefault("hotkey", DEFAULT_HOTKEY)
    d.setdefault("show_frame", True)
    d.setdefault("show_cursor", True)
    d.setdefault("background_enabled", True)
    d.setdefault("max_parallel", 1)
    return d


def _save_cfg(d: dict) -> bool:
    return store.write_json(STATE_FILE, d)


def settings() -> dict:
    return _cfg()


def set_settings(fields: dict) -> dict:
    d = _cfg()
    for k in ("hotkey", "max_parallel"):
        if k in (fields or {}):
            d[k] = str(fields[k])[:40] if k == "hotkey" else max(1, min(4, int(fields[k] or 1)))
    for k in ("show_frame", "show_cursor", "background_enabled"):
        if k in (fields or {}):
            d[k] = bool(fields[k])
    _save_cfg(d)
    return {"ok": True, "settings": d}


def _publish(event: dict):
    """Push to the app's event bus so the web UI can react immediately."""
    try:
        bus = _CONTEXT.get("bus")
        if bus is not None:
            bus.publish(event)
    except Exception:
        pass


def state() -> dict:
    s = dict(_STATE)
    s["cursor"] = dict(s["cursor"]) if s.get("cursor") else None
    s["click"] = dict(s["click"]) if s.get("click") else None
    s["trail"] = list(s.get("trail") or [])[-40:]
    s["native"] = {"available": _NATIVE["available"],
                   "error": _NATIVE["error"],
                   "frame": bool(_NATIVE["frame"]),
                   "halo": bool(_NATIVE["halo"]),
                   "panel": bool(_NATIVE["panel"]),
                   "hotkey": str(_cfg().get("hotkey", DEFAULT_HOTKEY)),
                   "hotkey_ok": bool(_NATIVE.get("hotkey_ok")),
                   "hotkey_error": _NATIVE.get("hotkey_error", ""),
                   "draw_error": _NATIVE.get("draw_error", ""),
                   "alpha": _NATIVE.get("alpha"),
                   "timer_ticks": _NATIVE.get("ticks", 0),
                   "timer_scheduled": bool(_NATIVE.get("timer_scheduled"))}
    s["settings"] = _cfg()
    s["uptime_seconds"] = round(time.time() - _STATE["since"], 1) if _STATE["active"] else 0
    return s


# ---------------------------------------------------------------------------
# feature 6 — agent activity + visual mouse
# ---------------------------------------------------------------------------
def set_agent_active(active: bool, action: str = "", source: str = "agent") -> dict:
    with _LOCK:
        if active and not _STATE["active"]:
            _STATE["since"] = time.time()
            _STATE["trail"] = []
        _STATE["active"] = bool(active)
        # remember WHO switched it on, so the watchdog only ever releases the
        # activity it set itself and never cancels an API/agent-driven session
        _STATE["source"] = str(source or "agent") if active else ""
        if action:
            _STATE["action"] = str(action)[:200]
        if not active:
            _STATE["action"] = ""
        snap = {"active": _STATE["active"], "action": _STATE["action"],
                "source": source, "at": store.now()}
    _publish({"type": "agent_activity", **snap})
    _native_sync()
    return {"ok": True, **snap}


def cursor(x, y, click: bool = False) -> dict:
    """Report where the agent's pointer is (and whether it just clicked)."""
    try:
        x, y = float(x), float(y)
    except Exception:
        return {"ok": False, "error": "x and y must be numbers"}
    now = time.time()
    with _LOCK:
        _STATE["cursor"] = {"x": x, "y": y, "at": now}
        trail = _STATE.get("trail") or []
        trail.append({"x": x, "y": y, "at": now})
        _STATE["trail"] = trail[-40:]
        if click:
            _STATE["click"] = {"x": x, "y": y, "at": now}
    _publish({"type": "agent_cursor", "x": x, "y": y, "click": bool(click), "at": now})
    _native_invalidate()
    return {"ok": True, "x": x, "y": y, "click": bool(click)}


def clear_cursor() -> dict:
    with _LOCK:
        _STATE["cursor"] = None
        _STATE["click"] = None
        _STATE["trail"] = []
    _native_invalidate()
    return {"ok": True}


# ---------------------------------------------------------------------------
# the native screen frame + cursor halo (AppKit)
# ---------------------------------------------------------------------------
def _apphelper_call(fn):
    """Run ``fn`` on the Cocoa main thread — or say clearly why it cannot.

    AppKit refuses to create an NSWindow off the main thread
    (NSInternalInconsistencyException), so the three cases are:

      1. pywebview is running  → NSApplication's run loop is alive
         → ``AppHelper.callAfter`` is the correct, thread-safe route;
      2. we are already on the main thread (plain script / tests)
         → run inline, which is allowed;
      3. a worker thread with no run loop (browser mode, --no-native)
         → refuse politely: the caller falls back to the in-app overlay.
    """
    running = False
    try:
        import Cocoa
        app = Cocoa.NSApplication.sharedApplication()
        running = bool(app and app.isRunning())
    except Exception:
        running = False
    if running:
        try:
            from PyObjCTools import AppHelper
            AppHelper.callAfter(fn)
            return True
        except Exception:
            pass
    if threading.current_thread() is threading.main_thread():
        try:
            fn()
            return True
        except Exception as e:
            _NATIVE["error"] = f"{type(e).__name__}: {e}"
            return False
    _NATIVE["available"] = False
    _NATIVE["error"] = ("the native overlay needs JMAK5's own window: AppKit only "
                        "creates windows on the main thread. Start JMAK5 without "
                        "--no-native / --browser — the in-app overlay works either way.")
    return False


def _build_native():
    """Create the borderless warning window (must run on the main thread)."""
    try:
        import Cocoa
        import objc
    except Exception as e:
        _NATIVE["available"] = False
        _NATIVE["error"] = f"pyobjc AppKit missing: {e}"
        return
    if _NATIVE["frame"] is not None:
        _NATIVE["available"] = True
        return
    try:
        screen = Cocoa.NSScreen.mainScreen()
        frame = screen.frame()

        class _J4OverlayView(Cocoa.NSView):
            def isOpaque(self):
                return False

            def drawRect_(self, rect):
                try:
                    self._draw()
                except Exception as _e:
                    # keep the reason so /api/j5/overlay can report it — a silent
                    # failure here would leave the user with an invisible overlay
                    _NATIVE["draw_error"] = f"{type(_e).__name__}: {_e}"

            def _draw(self):
                st = _STATE
                b = self.bounds()
                W, H = b.size.width, b.size.height
                if _cfg().get("show_frame", True) and st.get("active"):
                    # pulsing red frame around the whole screen
                    pulse = 0.55 + 0.35 * abs((time.time() % 1.6) / 0.8 - 1.0)
                    Cocoa.NSColor.colorWithCalibratedRed_green_blue_alpha_(
                        1.0, 0.16, 0.16, min(1.0, pulse)).set()
                    path = Cocoa.NSBezierPath.bezierPathWithRect_(
                        Cocoa.NSMakeRect(3, 3, W - 6, H - 6))
                    path.setLineWidth_(6.0)
                    path.stroke()
                    # warning banner
                    text = "⚠  JMAK5 IS USING THIS COMPUTER  —  " + (st.get("action") or "working")
                    attrs = {Cocoa.NSFontAttributeName:
                             Cocoa.NSFont.boldSystemFontOfSize_(15.0),
                             Cocoa.NSForegroundColorAttributeName:
                             Cocoa.NSColor.whiteColor()}
                    s = Cocoa.NSAttributedString.alloc().initWithString_attributes_(text[:120], attrs)
                    size = s.size()
                    box = Cocoa.NSMakeRect((W - size.width) / 2 - 18, H - 62,
                                           size.width + 36, 38)
                    Cocoa.NSColor.colorWithCalibratedRed_green_blue_alpha_(
                        0.85, 0.10, 0.10, 0.92).set()
                    Cocoa.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                        box, 12, 12).fill()
                    s.drawAtPoint_(Cocoa.NSMakePoint(box.origin.x + 18,
                                                     box.origin.y + 9))
                # the visual mouse
                if _cfg().get("show_cursor", True):
                    cur = st.get("cursor")
                    if cur:
                        cx, cy = cur["x"], H - cur["y"]        # top-left -> bottom-left
                        click = st.get("click") or {}
                        age = time.time() - float(click.get("at", 0) or 0)
                        if click and age < 0.9:
                            r = 10 + 44 * age / 0.9
                            Cocoa.NSColor.colorWithCalibratedRed_green_blue_alpha_(
                                1.0, 0.85, 0.2, max(0.0, 1.0 - age / 0.9)).set()
                            ring = Cocoa.NSBezierPath.bezierPathWithOvalInRect_(
                                Cocoa.NSMakeRect(cx - r, cy - r, r * 2, r * 2))
                            ring.setLineWidth_(3.0)
                            ring.stroke()
                        Cocoa.NSColor.colorWithCalibratedRed_green_blue_alpha_(
                            0.30, 0.42, 1.0, 0.95).set()
                        outer = Cocoa.NSBezierPath.bezierPathWithOvalInRect_(
                            Cocoa.NSMakeRect(cx - 18, cy - 18, 36, 36))
                        outer.setLineWidth_(3.0)
                        outer.stroke()
                        Cocoa.NSColor.colorWithCalibratedRed_green_blue_alpha_(
                            1.0, 1.0, 1.0, 0.95).set()
                        dot = Cocoa.NSBezierPath.bezierPathWithOvalInRect_(
                            Cocoa.NSMakeRect(cx - 3, cy - 3, 6, 6))
                        dot.fill()
                        # short trail
                        tr = st.get("trail") or []
                        for i, p in enumerate(tr[-12:]):
                            alpha = 0.05 + 0.35 * (i / 12.0)
                            Cocoa.NSColor.colorWithCalibratedRed_green_blue_alpha_(
                                0.35, 0.45, 1.0, alpha).set()
                            Cocoa.NSBezierPath.bezierPathWithOvalInRect_(
                                Cocoa.NSMakeRect(p["x"] - 2.5, H - p["y"] - 2.5, 5, 5)).fill()

        view = _J4OverlayView.alloc().initWithFrame_(frame)
        win = Cocoa.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            frame, Cocoa.NSWindowStyleMaskBorderless,
            Cocoa.NSBackingStoreBuffered, False)
        win.setOpaque_(False)
        win.setBackgroundColor_(Cocoa.NSColor.clearColor())
        win.setLevel_(Cocoa.NSScreenSaverWindowLevel)
        win.setIgnoresMouseEvents_(True)
        win.setHasShadow_(False)
        try:
            win.setCollectionBehavior_(
                Cocoa.NSWindowCollectionBehaviorCanJoinAllSpaces
                | Cocoa.NSWindowCollectionBehaviorStationary
                | Cocoa.NSWindowCollectionBehaviorFullScreenAuxiliary)
        except Exception:
            pass
        win.setContentView_(view)
        win.setAlphaValue_(0.0)         # invisible until needed
        win.orderFrontRegardless()
        _NATIVE["frame"] = win
        _NATIVE["view"] = view
        _NATIVE["available"] = True
        _NATIVE["error"] = ""
        _start_timer()
    except Exception as e:
        _NATIVE["available"] = False
        _NATIVE["error"] = f"{type(e).__name__}: {e}"


def _start_timer():
    try:
        import Cocoa
        if getattr(_start_timer, "_timer", None) is not None:
            return
        iv = 0.05

        class _T(Cocoa.NSObject):
            def tick_(self, timer):
                _NATIVE["ticks"] = int(_NATIVE.get("ticks", 0)) + 1
                try:
                    win = _NATIVE.get("frame")
                    if win is None:
                        return
                    want = 1.0 if (_STATE.get("active") or _STATE.get("cursor")) else 0.0
                    _NATIVE["alpha"] = float(win.alphaValue())
                    if abs(win.alphaValue() - want) > 0.01:
                        win.setAlphaValue_(want)
                    if want > 0:
                        win.setIgnoresMouseEvents_(True)
                        win.display()
                        _NATIVE["view"].setNeedsDisplay_(True)
                except Exception:
                    pass

        t = _T.alloc().init()
        _start_timer._timer = Cocoa.NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            iv, t, "tick:", None, True)
        _NATIVE["timer_target"] = t
        _NATIVE["timer_scheduled"] = (_start_timer._timer is not None)
    except Exception as e:
        _NATIVE["error"] = f"timer: {e}"


def _native_sync():
    if _NATIVE["frame"] is None and _NATIVE["available"] is not False:
        _apphelper_call(_build_native)
    else:
        _native_invalidate()


def _native_invalidate():
    try:
        v = _NATIVE.get("view")
        if v is not None:
            v.setNeedsDisplay_(True)
    except Exception:
        pass


def native_start() -> dict:
    """Create the overlay window (no-op when it already exists)."""
    if _NATIVE["frame"] is not None:
        return {"ok": True, "already": True}
    ok = _apphelper_call(_build_native)
    time.sleep(0.2)
    return {"ok": bool(_NATIVE["frame"]), "available": _NATIVE["available"],
            "error": _NATIVE["error"], "scheduled": ok}


def native_stop() -> dict:
    def _do():
        try:
            win = _NATIVE.get("frame")
            if win is not None:
                win.orderOut_(None)
            _NATIVE["frame"] = None
            _NATIVE["view"] = None
        except Exception:
            pass
    _apphelper_call(_do)
    return {"ok": True}


# ---------------------------------------------------------------------------
# feature 15 — the global overlay (summon the assistant over any app)
# ---------------------------------------------------------------------------
def _build_panel():
    """A small floating input panel that appears over every app."""
    try:
        import Cocoa
    except Exception as e:
        _NATIVE["error"] = f"pyobjc AppKit missing: {e}"
        return
    if _NATIVE["panel"] is not None:
        return
    try:
        from objc import IBAction
        w, h = 620, 132
        scr = Cocoa.NSScreen.mainScreen().frame()
        x = (scr.size.width - w) / 2
        y = scr.size.height - h - 160
        win = Cocoa.NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            Cocoa.NSMakeRect(x, y, w, h),
            Cocoa.NSWindowStyleMaskTitled | Cocoa.NSWindowStyleMaskNonactivatingPanel,
            Cocoa.NSBackingStoreBuffered, False)
        win.setLevel_(Cocoa.NSFloatingWindowLevel)
        win.setTitle_("JMAK5 — ask anything")
        win.setHidesOnDeactivate_(False)
        try:
            win.setCollectionBehavior_(
                Cocoa.NSWindowCollectionBehaviorCanJoinAllSpaces
                | Cocoa.NSWindowCollectionBehaviorFullScreenAuxiliary)
        except Exception:
            pass

        class _Ctl(Cocoa.NSObject):
            @IBAction
            def send_(self, sender):
                try:
                    text = str(self.field.stringValue() or "").strip()
                    if not text:
                        return
                    self.field.setStringValue_("")
                    self.status.setStringValue_("working…")
                    overlay_submit(text)
                except Exception as e:
                    try:
                        self.status.setStringValue_(f"error: {e}")
                    except Exception:
                        pass

            @IBAction
            def close_(self, sender):
                try:
                    win.orderOut_(None)
                except Exception:
                    pass

        ctl = _Ctl.alloc().init()
        fld = Cocoa.NSTextField.alloc().initWithFrame_(Cocoa.NSMakeRect(16, h - 62, w - 32, 30))
        fld.setPlaceholderString_("Ask JMAK5 — it runs without leaving this app…")
        fld.setFont_(Cocoa.NSFont.systemFontOfSize_(14))
        win.contentView().addSubview_(fld)
        btn = Cocoa.NSButton.alloc().initWithFrame_(Cocoa.NSMakeRect(w - 110, h - 104, 94, 30))
        btn.setTitle_("Send")
        btn.setBezelStyle_(1)
        btn.setTarget_(ctl)
        btn.setAction_("send:")
        win.contentView().addSubview_(btn)
        status = Cocoa.NSTextField.alloc().initWithFrame_(Cocoa.NSMakeRect(16, 14, w - 132, 40))
        status.setStringValue_("⌘⇧Space hides / shows this panel")
        status.setEditable_(False)
        status.setBordered_(False)
        status.setDrawsBackground_(False)
        status.setFont_(Cocoa.NSFont.systemFontOfSize_(11))
        win.contentView().addSubview_(status)
        cls = Cocoa.NSButton.alloc().initWithFrame_(Cocoa.NSMakeRect(w - 110, 14, 94, 28))
        cls.setTitle_("Close")
        cls.setBezelStyle_(1)
        cls.setTarget_(ctl)
        cls.setAction_("close:")
        win.contentView().addSubview_(cls)
        ctl.field = fld
        ctl.status = status
        _NATIVE["panel"] = win
        _NATIVE["panel_ctl"] = ctl
    except Exception as e:
        _NATIVE["error"] = f"panel: {type(e).__name__}: {e}"


def overlay_show() -> dict:
    """Show the floating panel (creating it the first time)."""
    def _do():
        _build_panel()
        win = _NATIVE.get("panel")
        if win is not None:
            win.orderFrontRegardless()
            win.makeKeyWindow()
            try:
                _NATIVE["panel_ctl"].field.selectText_(None)
            except Exception:
                pass
    _apphelper_call(_do)
    time.sleep(0.15)
    _publish({"type": "overlay_panel", "visible": True})
    return {"ok": _NATIVE["panel"] is not None, "visible": True,
            "native": _NATIVE["panel"] is not None,
            "error": _NATIVE["error"]}


def overlay_hide() -> dict:
    def _do():
        win = _NATIVE.get("panel")
        if win is not None:
            win.orderOut_(None)
    _apphelper_call(_do)
    _publish({"type": "overlay_panel", "visible": False})
    return {"ok": True, "visible": False}


def overlay_toggle() -> dict:
    if _NATIVE["panel"] is not None and _NATIVE["panel"].isVisible():
        return overlay_hide()
    return overlay_show()


def overlay_submit(text: str, agent: str = "") -> dict:
    """Run a command typed into the global overlay (in the background)."""
    text = " ".join(str(text or "").split())
    if not text:
        return {"ok": False, "error": "nothing to run"}
    runner = _CONTEXT.get("run_agent")
    entry = {"id": store.new_id("ov"), "text": text, "at": store.stamp(),
             "status": "running" if runner else "queued", "output": ""}
    _OVERLAY_HISTORY.append(entry)
    del _OVERLAY_HISTORY[:-50]

    if runner:
        def _work():
            try:
                ok, out = runner(text, agent)
                entry["status"] = "done" if ok else "failed"
                entry["output"] = str(out or "")[:4000]
            except Exception as e:
                entry["status"] = "failed"
                entry["output"] = f"{type(e).__name__}: {e}"
            _publish({"type": "overlay_result", "text": entry["output"][:1200],
                      "status": entry["status"]})
            try:
                ctl = _NATIVE.get("panel_ctl")
                if ctl is not None:
                    ctl.status.setStringValue_(entry["output"][:180] or entry["status"])
            except Exception:
                pass
        threading.Thread(target=_work, daemon=True, name="j4-overlay-run").start()
    else:
        entry["status"] = "queued"
        entry["output"] = "No AI runner is configured — the command was queued."
    return {"ok": True, "entry": entry}


_OVERLAY_HISTORY = []


def overlay_history(limit: int = 20) -> list:
    return list(_OVERLAY_HISTORY[-limit:])[::-1]


def install_hotkey(spec: str = "") -> dict:
    """Register the global shortcut with the app's existing Quartz hotkey engine."""
    spec = (spec or _cfg().get("hotkey") or DEFAULT_HOTKEY).strip()
    if _NATIVE.get("hotkey") is not None:
        try:
            _NATIVE["hotkey"].set_spec(spec)
            return {"ok": True, "hotkey": spec, "reused": True}
        except Exception:
            pass
    try:
        import ptt
        hk = ptt.GlobalHotkey(spec, on_down=lambda: _apphelper_call(overlay_toggle),
                              on_up=lambda: None)
        started = hk.start()
        trusted = bool(getattr(hk, "_trusted", started))
        backend = getattr(hk, "_backend", "") or ""
        alive = False
        try:
            alive = bool(hk._thread and hk._thread.is_alive())
        except Exception:
            pass
        _NATIVE["hotkey"] = hk if (started or alive) else None
        _NATIVE["hotkey_spec"] = spec
        _NATIVE["hotkey_ok"] = bool(started)
        _NATIVE["hotkey_error"] = "" if started else (
            "grant Accessibility permission to JMAK5 (System Settings ▸ Privacy & "
            "Security ▸ Accessibility)")
        _save_cfg({**_cfg(), "hotkey": spec})
        if started:
            return {"ok": True, "hotkey": spec, "backend": backend, "trusted": True}
        if alive:
            return {"ok": False, "hotkey": spec, "backend": backend, "trusted": False,
                    "registered": True,
                    "error": ("the hotkey listener is running, but macOS has not granted "
                              "Accessibility permission to JMAK5 — open System Settings ▸ "
                              "Privacy & Security ▸ Accessibility, switch JMAK5 on, then "
                              "press Re-register. Until then use the ⌘⇧Space button in "
                              "the toolbar or the in-app shortcut.")}
        return {"ok": False, "hotkey": spec, "trusted": False,
                "error": (hk.reason or "could not register the global hotkey — grant "
                          "Accessibility permission in System Settings ▸ Privacy & "
                          "Security ▸ Accessibility")}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}", "hotkey": spec}


# ---------------------------------------------------------------------------
# feature 16 — background agent mode
# ---------------------------------------------------------------------------
_BG = {"queue": [], "running": {}, "done": [], "paused": False}
_BG_LOCK = threading.RLock()


def _bg_persist():
    try:
        store.write_json("j4_background.json",
                         {"queue": _BG["queue"], "done": _BG["done"][-50:]})
    except Exception:
        pass


def bg_status() -> dict:
    with _BG_LOCK:
        return {"ok": True, "enabled": bool(_cfg().get("background_enabled", True)),
                "paused": _BG["paused"], "queue": [dict(t) for t in _BG["queue"]],
                "running": [dict(t) for t in _BG["running"].values()],
                "done": [dict(t) for t in _BG["done"][-20:]][::-1],
                "runner": bool(_CONTEXT.get("run_agent"))}


def bg_enqueue(task: str, agent: str = "", approved: bool = True) -> dict:
    task = " ".join(str(task or "").split())
    if not task:
        return {"ok": False, "error": "task is required"}
    if not _cfg().get("background_enabled", True):
        return {"ok": False, "error": "background agent mode is switched off in settings"}
    entry = {"id": store.new_id("bg"), "task": task[:2000], "agent": agent or "",
             "approved": bool(approved), "status": "queued", "at": store.stamp(),
             "started": None, "finished": None, "output": ""}
    with _BG_LOCK:
        _BG["queue"].append(entry)
    _bg_persist()
    _publish({"type": "background_queue", "count": len(_BG["queue"])})
    _bg_pump()
    return {"ok": True, "task": entry}


def bg_cancel(tid: str) -> dict:
    with _BG_LOCK:
        n = len(_BG["queue"])
        _BG["queue"] = [t for t in _BG["queue"] if t["id"] != tid]
        if len(_BG["queue"]) == n:
            for t in _BG["running"].values():
                if t["id"] == tid:
                    t["status"] = "cancelling"
                    return {"ok": True, "cancelling": tid}
            return {"ok": False, "error": "task not found"}
    _bg_persist()
    return {"ok": True, "cancelled": tid}


def bg_pause(paused: bool = True) -> dict:
    _BG["paused"] = bool(paused)
    if not _BG["paused"]:
        _bg_pump()
    return {"ok": True, "paused": _BG["paused"]}


def bg_clear() -> dict:
    with _BG_LOCK:
        _BG["queue"] = []
        _BG["done"] = []
    _bg_persist()
    return {"ok": True}


def _bg_pump():
    """Start queued tasks while there is a free slot and the user is not paused."""
    if _BG["paused"]:
        return
    maxp = max(1, int(_cfg().get("max_parallel", 1) or 1))
    runner = _CONTEXT.get("run_agent")
    while True:
        with _BG_LOCK:
            if not _BG["queue"] or len(_BG["running"]) >= maxp:
                return
            entry = _BG["queue"].pop(0)
            entry["status"] = "running"
            entry["started"] = store.stamp()
            _BG["running"][entry["id"]] = entry
        if not runner:
            with _BG_LOCK:
                _BG["running"].pop(entry["id"], None)
                entry["status"] = "queued"
                entry["output"] = "no AI runner configured"
                _BG["done"].append(entry)
            _bg_persist()
            return
        threading.Thread(target=_bg_run, args=(entry, runner),
                         daemon=True, name="j4-bg-task").start()


def _bg_run(entry: dict, runner):
    try:
        ok, out = runner(entry["task"], entry.get("agent") or "")
        entry["status"] = "done" if ok else "failed"
        entry["output"] = str(out or "")[:4000]
    except Exception as e:
        entry["status"] = "failed"
        entry["output"] = f"{type(e).__name__}: {e}"
    entry["finished"] = store.stamp()
    with _BG_LOCK:
        _BG["running"].pop(entry["id"], None)
        _BG["done"].append(entry)
    _bg_persist()
    _publish({"type": "background_done", "id": entry["id"],
              "status": entry["status"], "task": entry["task"][:120]})
    try:
        from . import dashboard
        dashboard.push_notification(
            text=f"Background task {entry['status']}: {entry['task'][:90]}",
            title="JMAK5 background agent", kind="agent")
    except Exception:
        pass
    _bg_pump()


# ---------------------------------------------------------------------------
# boot — wire a watchdog that marks the agent active while a run is in flight
# ---------------------------------------------------------------------------
def _watchdog_loop():
    while _WATCHDOG["on"]:
        try:
            agent = _CONTEXT.get("agent")
            busy = bool(getattr(agent, "_current_run", None)) if agent is not None else False
            if busy and not _STATE["active"]:
                set_agent_active(True, "working on your task", source="watchdog")
            elif (not busy and _STATE["active"]
                  and _STATE.get("source") == "watchdog"):
                # only release what the watchdog itself turned on — an explicit
                # API/agent session is ended by its own set_agent_active(False)
                set_agent_active(False, source="watchdog")
        except Exception:
            pass
        time.sleep(1.0)


def boot(context: dict):
    _CONTEXT.update(context or {})
    if not _WATCHDOG["on"]:
        _WATCHDOG["on"] = True
        threading.Thread(target=_watchdog_loop, daemon=True,
                         name="j4-activity-watchdog").start()
    return "overlay ready"


def start_background(context: dict) -> str:
    _CONTEXT.update(context or {})
    res = install_hotkey()
    got = {"hotkey": res.get("ok"), "error": res.get("error", "")}
    return f"hotkey {'registered' if got['hotkey'] else got['error']}"


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
def _qs1(qs, k, d=""):
    v = (qs or {}).get(k)
    if isinstance(v, list):
        return v[0] if v else d
    return v if v is not None else d


def get_state(qs):
    return {"ok": True, **state()}


def post_active(body):
    b = body or {}
    return set_agent_active(bool(b.get("active", True)), b.get("action", ""),
                            b.get("source", "api"))


def post_cursor(body):
    b = body or {}
    return cursor(b.get("x", 0), b.get("y", 0), bool(b.get("click")))


def post_cursor_clear(body):
    return clear_cursor()


def post_native(body):
    b = body or {}
    return native_start() if b.get("action", "start") == "start" else native_stop()


def post_overlay_show(body):
    return overlay_show()


def post_overlay_hide(body):
    return overlay_hide()


def post_overlay_toggle(body):
    return overlay_toggle()


def post_overlay_submit(body):
    b = body or {}
    return overlay_submit(b.get("text", ""), b.get("agent", ""))


def get_overlay_history(qs):
    return {"ok": True, "history": overlay_history(20)}


def post_settings(body):
    return set_settings(body or {})


def post_hotkey(body):
    return install_hotkey((body or {}).get("hotkey", ""))


def get_background(qs):
    return bg_status()


def post_background_add(body):
    b = body or {}
    return bg_enqueue(b.get("task", ""), b.get("agent", ""),
                      bool(b.get("approved", True)))


def post_background_cancel(body):
    return bg_cancel((body or {}).get("id", ""))


def post_background_pause(body):
    return bg_pause(bool((body or {}).get("paused", True)))


def post_background_clear(body):
    return bg_clear()


GET = {
    "overlay": get_state,
    "overlay/history": get_overlay_history,
    "background": get_background,
}
POST = {
    "overlay/active": post_active,
    "overlay/cursor": post_cursor,
    "overlay/cursor/clear": post_cursor_clear,
    "overlay/native": post_native,
    "overlay/show": post_overlay_show,
    "overlay/hide": post_overlay_hide,
    "overlay/toggle": post_overlay_toggle,
    "overlay/submit": post_overlay_submit,
    "overlay/settings": post_settings,
    "overlay/hotkey": post_hotkey,
    "background/add": post_background_add,
    "background/cancel": post_background_cancel,
    "background/pause": post_background_pause,
    "background/clear": post_background_clear,
}
