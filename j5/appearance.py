"""
j4/appearance.py — Appearance settings + performance modes
==========================================================

JMAK5 had one theme switch.  JMAK5 lets the user shape the app and — more
importantly — tell it how much of this Mac to use while it is open.

Appearance
    theme        dark | light | system
    accent       any hex colour (drives buttons, links, the active tab…)
    font_scale   0.85 – 1.30   (applied to the root font size)
    density      compact | comfortable | spacious
    radius       sharp | round | pill
    motion       on | off      (turns every animation off)

Performance mode — the one that actually changes behaviour
    low       the app stays out of the way: polling every 15 s, no animations,
              background system monitor paused, overlay off
    balanced  the default: polling every 5 s, monitor every 30 s
    high      polling every 2 s, monitor every 10 s, animations on

Everything is plain CSS variables, so switching costs nothing and is reversible.
Storage: j4_appearance.json
"""
from __future__ import annotations

import re
import threading

from . import store

FILE = "j4_appearance.json"
_LOCK = threading.RLock()
_CONTEXT = {}

THEMES = ("dark", "light", "system")
DENSITIES = ("compact", "comfortable", "spacious")
RADII = ("sharp", "round", "pill")
MODES = ("low", "balanced", "high")

MODE_CONFIG = {
    # poll_ms  : how often the UI refreshes j4 state
    # monitor_s: how often the system monitor samples
    # motion   : are animations allowed
    # bg       : do background workers/Watchers run
    "low":      {"poll_ms": 15000, "monitor_s": 120, "motion": "off", "bg": False,
                 "label": "Low — quiet, minimal CPU"},
    "balanced": {"poll_ms": 5000,  "monitor_s": 30,  "motion": "on",  "bg": True,
                 "label": "Balanced — the default"},
    "high":     {"poll_ms": 2000,  "monitor_s": 10,  "motion": "on",  "bg": True,
                 "label": "High — live updates, more CPU"},
}

DEFAULT = {"theme": "dark", "accent": "#4d6bfe", "font_scale": 1.0,
           "density": "comfortable", "radius": "round", "motion": "on",
           "mode": "balanced"}


def _clamp(v, lo, hi, dflt):
    try:
        return max(lo, min(hi, float(v)))
    except Exception:
        return dflt


def _doc() -> dict:
    d = store.read_json(FILE, None)
    if not isinstance(d, dict):
        d = {}
    for k, v in DEFAULT.items():
        d.setdefault(k, v)
    return d


def _save(d: dict) -> bool:
    d["updated"] = store.stamp()
    return store.write_json(FILE, d)


def _clean(raw: dict, cur: dict) -> dict:
    d = dict(cur)
    r = raw or {}
    if r.get("theme") in THEMES:
        d["theme"] = r["theme"]
    if r.get("accent"):
        a = str(r["accent"]).strip()
        if re.fullmatch(r"#[0-9a-fA-F]{3,8}", a):
            d["accent"] = a
    if "font_scale" in r:
        d["font_scale"] = round(_clamp(r["font_scale"], 0.85, 1.30, 1.0), 2)
    if r.get("density") in DENSITIES:
        d["density"] = r["density"]
    if r.get("radius") in RADII:
        d["radius"] = r["radius"]
    if r.get("motion") in ("on", "off"):
        d["motion"] = r["motion"]
    if r.get("mode") in MODES:
        d["mode"] = r["mode"]
    return d


def get() -> dict:
    d = _doc()
    cfg = dict(MODE_CONFIG[d.get("mode", "balanced")])
    return {"ok": True, **d, "modes": list(MODES),
            "mode_config": MODE_CONFIG, "effective": cfg,
            "motion_effective": "off" if (d.get("motion") == "off"
                                          or cfg.get("motion") == "off") else "on"}


def set_appearance(fields: dict) -> dict:
    with _LOCK:
        d = _clean(fields or {}, _doc())
        _save(d)
    # the performance mode drives the running app
    try:
        apply_mode(d.get("mode", "balanced"))
    except Exception:
        pass
    store.to_journal("appearance_changed", detail=f"theme={d['theme']} mode={d['mode']} "
                                                  f"accent={d['accent']}")
    return get()


def set_mode(mode: str) -> dict:
    mode = mode if mode in MODES else "balanced"
    with _LOCK:
        d = _doc()
        d["mode"] = mode
        _save(d)
    res = apply_mode(mode)
    return {**get(), "applied": res}


def apply_mode(mode: str) -> dict:
    """Push the performance mode into the modules that actually cost CPU."""
    cfg = MODE_CONFIG.get(mode, MODE_CONFIG["balanced"])
    out = {"mode": mode, **cfg}
    # the system monitor: sample interval
    try:
        from . import sysmon
        fn = getattr(sysmon, "set_interval", None)
        if callable(fn):
            out["monitor"] = fn(int(cfg["monitor_s"]))
        else:
            out["monitor"] = "no interval hook"
    except Exception as e:
        out["monitor"] = f"sysmon: {e}"
    # background workers (workflow watcher, file watch)
    try:
        from . import workflow
        fn = getattr(workflow, "set_enabled", None)
        if callable(fn):
            out["watchers"] = fn(bool(cfg["bg"]))
    except Exception as e:
        out["watchers"] = f"workflow: {e}"
    return out


DENSITY_PAD = {
    # (row/button padding, big-button padding)
    "compact":     ("5px 9px",   "7px 14px"),
    "comfortable": ("8px 12px",  "10px 20px"),
    "spacious":    ("11px 16px", "13px 26px"),
}


def _mix(hexcol: str, other: str, t: float) -> str:
    """Blend two #rrggbb colours: t=0 gives hexcol, t=1 gives other."""
    try:
        a = str(hexcol).lstrip("#")
        b = str(other).lstrip("#")
        if len(a) == 3:
            a = "".join(ch * 2 for ch in a)
        if len(b) == 3:
            b = "".join(ch * 2 for ch in b)
        if len(a) < 6 or len(b) < 6:
            raise ValueError("short hex")
        out = []
        for k in (0, 2, 4):
            va = int(a[k:k + 2], 16)
            vb = int(b[k:k + 2], 16)
            out.append("%02x" % int(round(va + (vb - va) * t)))
        return "#" + "".join(out)
    except Exception:
        return str(hexcol)


def css() -> str:
    """The stylesheet the page injects.

    JMAK5.0 shipped a block of ``--j4-*`` variables that no rule in the app
    ever read, so every appearance control was a silent no-op.  This version
    drives the variables the app really uses (``--primary`` / ``--accent`` /
    ``--brand-grad``) and emits the geometry the settings promise: corners,
    density, text size and motion.
    """
    d = _doc()
    acc = d.get("accent", "#4d6bfe")
    scale = _clamp(d.get("font_scale", 1.0), 0.85, 1.30, 1.0)
    r = {"sharp": "4px", "round": "10px", "pill": "999px"}.get(d.get("radius", "round"), "10px")
    pad, pad_lg = DENSITY_PAD.get(d.get("density", "comfortable"),
                                  DENSITY_PAD["comfortable"])
    lo = _mix(acc, "#ffffff", 0.42)      # light stop of the brand gradient
    hi = _mix(acc, "#000000", 0.38)      # dark stop
    motion_off = (d.get("motion") == "off") or (d.get("mode") == "low")

    out = []
    # ── colour: the real variables the stylesheet reads ─────────────────
    out.append(
        ":root{ --j4-accent:%s; --j4-radius:%s; --j4-pad:%s; --j4-pad-lg:%s; "
        "--j4-font-scale:%s; --primary:%s; --accent:%s; "
        "--brand-grad:linear-gradient(135deg,%s,%s 55%%,%s); }"
        % (acc, r, pad, pad_lg, scale, acc, acc, lo, acc, hi))
    out.append(
        "body.light{ --primary:%s; --accent:%s; "
        "--brand-grad:linear-gradient(135deg,%s,%s 55%%,%s); }"
        % (acc, acc, hi, acc, lo))
    # ── corners: every rounded surface the user expects to change ───────
    out.append(
        ".modal,.modal-buttons button,.dk-run,.sess,.msg,.jrow,.toast,#composer,"
        "#continue-btn,.btn-primary,.btn-secondary,.btn-danger,.att-chip,.tb-pill,"
        ".pf-row,.sym-row,.conn-row .btn-primary,.conn-row .btn-secondary,"
        ".modal input,.modal select,.modal textarea"
        "{ border-radius:%s !important; }" % r)
    # ── density: row + button padding ───────────────────────────────────
    out.append(".sess,.dk-run,.jrow,.pf-row,.sym-row{ padding:%s !important; }" % pad)
    out.append(".modal-buttons button,.conn-row .btn-primary,"
               ".conn-row .btn-secondary{ padding:%s !important; }" % pad_lg)
    # ── text size: scales the whole UI (zoom is honoured by Chrome,
    #    Firefox and Safari 18+; it is the only way to scale a stylesheet
    #    whose every font-size is an absolute px value) ────────────────
    if abs(scale - 1.0) > 0.001:
        out.append("body{ zoom:%s; }" % scale)
    if motion_off:
        out.append("*,*::before,*::after{ animation:none !important; "
                   "transition:none !important; }")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
def get_appearance(qs):
    return {**get(), "css": css()}


def get_css(qs):
    return {"ok": True, "css": css()}


def post_set(body):
    return set_appearance(body or {})


def post_mode(body):
    return set_mode((body or {}).get("mode", "balanced"))


def post_reset(body):
    with _LOCK:
        _save(dict(DEFAULT))
    return get()


def boot(context: dict = None) -> str:
    _CONTEXT.update(context or {})
    d = _doc()
    try:
        apply_mode(d.get("mode", "balanced"))
    except Exception:
        pass
    return f"appearance: theme={d.get('theme')} mode={d.get('mode')}"


GET = {"appearance": get_appearance, "appearance/css": get_css}
POST = {"appearance/set": post_set, "appearance/mode": post_mode,
        "appearance/reset": post_reset}
