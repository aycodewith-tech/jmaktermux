"""
j4/sysmon.py — System Intelligence & Monitoring
===============================================

Feature 10.  Everything the brief lists, measured for real on this machine:

  CPU · RAM · GPU · disk · network · battery · temperature (only when the
  hardware exposes it — otherwise it says so instead of inventing a number) ·
  running processes · startup applications · storage cleanup suggestions ·
  resource-usage alerts · application crash detection · performance
  recommendations.

``psutil`` does the heavy lifting where it can.  Whatever psutil cannot see on
macOS (GPU, login items, crash reports) is read from the system's own tools
(``system_profiler``, ``osascript``, ``~/Library/Logs/DiagnosticReports``).

Storage: ``j4_monitor.json`` (thresholds + alert history).
"""
from __future__ import annotations

import glob
import json
import os
import plistlib
import shutil
import subprocess
import threading
import time

from . import store

try:
    import psutil
    PSUTIL = True
except Exception:                                    # pragma: no cover
    psutil = None
    PSUTIL = False

MON_FILE = "j4_monitor.json"
ALERT_LOG = "j4_alerts.jsonl"

_LOCK = threading.RLock()
_GPU_CACHE = {"at": 0.0, "value": None}
_STOP = threading.Event()
_THREAD = None
_CONTEXT = {}

DEFAULT_THRESHOLDS = {"cpu": 85, "ram": 88, "disk": 90, "battery_low": 20,
                      "temp": 85, "interval": 30}


# ---------------------------------------------------------------------------
# settings
# ---------------------------------------------------------------------------
def _cfg() -> dict:
    d = store.read_json(MON_FILE, None)
    if not isinstance(d, dict):
        d = {}
    th = d.get("thresholds") if isinstance(d.get("thresholds"), dict) else {}
    merged = dict(DEFAULT_THRESHOLDS)
    merged.update({k: v for k, v in th.items() if k in DEFAULT_THRESHOLDS})
    d["thresholds"] = merged
    if not isinstance(d.get("alerts"), list):
        d["alerts"] = []
    return d


def _save(d: dict):
    store.write_json(MON_FILE, d)


def get_thresholds() -> dict:
    return _cfg()["thresholds"]


def set_thresholds(fields: dict) -> dict:
    d = _cfg()
    for k, v in (fields or {}).items():
        if k in DEFAULT_THRESHOLDS:
            try:
                d["thresholds"][k] = max(1, min(100, int(float(v))))
            except Exception:
                pass
    _save(d)
    return {"ok": True, "thresholds": d["thresholds"]}


# ---------------------------------------------------------------------------
# collectors
# ---------------------------------------------------------------------------
def cpu_info() -> dict:
    out = {"percent": None, "per_core": [], "cores": None, "load": None,
           "available": PSUTIL}
    if not PSUTIL:
        return out
    try:
        out["percent"] = psutil.cpu_percent(interval=0.25)
        out["per_core"] = [round(x, 1) for x in psutil.cpu_percent(interval=0.0, percpu=True)]
        out["cores"] = psutil.cpu_count(logical=False) or psutil.cpu_count()
        out["threads"] = psutil.cpu_count()
        try:
            la = psutil.getloadavg()
            out["load"] = [round(x, 2) for x in la]
        except Exception:
            out["load"] = [round(x, 2) for x in os.getloadavg()]
        try:
            f = psutil.cpu_freq()
            if f:
                out["freq_mhz"] = round(f.current)
        except Exception:
            pass
    except Exception as e:
        out["error"] = str(e)
    return out


def ram_info() -> dict:
    if not PSUTIL:
        return {"available": False}
    try:
        v = psutil.virtual_memory()
        s = psutil.swap_memory()
        return {"available": True, "percent": round(v.percent, 1),
                "total_gb": round(v.total / 1e9, 1), "used_gb": round(v.used / 1e9, 1),
                "free_gb": round(v.available / 1e9, 1),
                "swap_percent": round(s.percent, 1),
                "swap_used_gb": round(s.used / 1e9, 1)}
    except Exception as e:
        return {"available": False, "error": str(e)}


def gpu_info(force: bool = False) -> dict:
    """GPU on macOS comes from system_profiler (slow) — cache it for 60 s."""
    now = time.time()
    if not force and _GPU_CACHE["value"] and now - _GPU_CACHE["at"] < 60:
        return _GPU_CACHE["value"]
    out = {"available": False, "devices": [], "note": ""}
    try:
        r = subprocess.run(["system_profiler", "SPDisplaysDataType", "-json"],
                           capture_output=True, timeout=25, text=True)
        data = json.loads(r.stdout or "{}")
        cards = data.get("SPDisplaysDataType") or []
        for c in cards:
            out["devices"].append({
                "model": c.get("sppci_model") or c.get("_name") or "GPU",
                "vendor": c.get("sppci_vendor") or "",
                "vram": c.get("sppci_vram") or c.get("_vram") or "",
                "cores": c.get("sppci_cores") or "",
                "metal": c.get("spdisplays_metal") or "",
                "displays": len(c.get("spdisplays_ndrvs") or []),
            })
        out["available"] = bool(out["devices"])
        if not out["devices"]:
            out["note"] = "no GPU reported by system_profiler"
        else:
            out["note"] = ("utilisation is not exposed by macOS without elevated "
                           "powermetrics access — device details are live")
    except Exception as e:
        out["note"] = f"{type(e).__name__}: {e}"
    _GPU_CACHE.update({"at": now, "value": out})
    return out


def disk_info() -> dict:
    out = {"available": False, "partitions": []}
    if not PSUTIL:
        return out
    try:
        for p in psutil.disk_partitions(all=False):
            try:
                u = psutil.disk_usage(p.mountpoint)
            except Exception:
                continue
            out["partitions"].append({
                "device": p.device, "mount": p.mountpoint, "fstype": p.fstype,
                "total_gb": round(u.total / 1e9, 1), "used_gb": round(u.used / 1e9, 1),
                "free_gb": round(u.free / 1e9, 1), "percent": round(u.percent, 1)})
        try:
            io = psutil.disk_io_counters()
            if io:
                out["read_gb"] = round(io.read_bytes / 1e9, 2)
                out["write_gb"] = round(io.write_bytes / 1e9, 2)
        except Exception:
            pass
        out["available"] = bool(out["partitions"])
        if out["partitions"]:
            out["percent"] = out["partitions"][0]["percent"]
    except Exception as e:
        out["error"] = str(e)
    return out


_NET_PREV = {"at": 0.0, "sent": 0, "recv": 0}


def net_info() -> dict:
    out = {"available": False, "interfaces": []}
    if not PSUTIL:
        return out
    try:
        io = psutil.net_io_counters()
        now = time.time()
        per_sec = {"sent": 0, "recv": 0}
        if _NET_PREV["at"] and now > _NET_PREV["at"]:
            dt = now - _NET_PREV["at"]
            per_sec = {"sent": int(max(0, io.bytes_sent - _NET_PREV["sent"]) / dt),
                       "recv": int(max(0, io.bytes_recv - _NET_PREV["recv"]) / dt)}
        _NET_PREV.update({"at": now, "sent": io.bytes_sent, "recv": io.bytes_recv})
        out.update({"available": True,
                    "sent_mb": round(io.bytes_sent / 1e6, 1),
                    "recv_mb": round(io.bytes_recv / 1e6, 1),
                    "sent_per_sec": per_sec["sent"], "recv_per_sec": per_sec["recv"],
                    "packets_sent": io.packets_sent, "packets_recv": io.packets_recv})
        try:
            addrs = psutil.net_if_addrs()
            stats = psutil.net_if_stats()
            for name, al in addrs.items():
                ip = next((a.address for a in al if a.family.name == "AF_INET"), "")
                if not ip:
                    continue
                st = stats.get(name)
                out["interfaces"].append({"name": name, "ip": ip,
                                          "up": bool(st.isup) if st else None,
                                          "speed_mbps": st.speed if st else None})
        except Exception:
            pass
        try:
            conns = psutil.net_connections(kind="inet")
            out["connections"] = len(conns)
            out["listening"] = sum(1 for c in conns if c.status == "LISTEN")
        except Exception:
            out["connections"] = None
    except Exception as e:
        out["error"] = str(e)
    return out


def battery_info() -> dict:
    if not PSUTIL:
        return {"available": False}
    try:
        b = psutil.sensors_battery()
        if not b:
            return {"available": False, "note": "no battery (desktop Mac)"}
        return {"available": True, "percent": round(b.percent, 1),
                "plugged": bool(b.power_plugged),
                "seconds_left": b.secsleft if b.secsleft and b.secsleft > 0 else None}
    except Exception as e:
        return {"available": False, "error": str(e)}


def temp_info() -> dict:
    """Only if the hardware exposes it.  On macOS it usually does not."""
    out = {"available": False, "sensors": [], "note": ""}
    if not PSUTIL:
        return out
    _fn = getattr(psutil, "sensors_temperatures", None)
    if not callable(_fn):
        out["note"] = ("temperature is not exposed by this hardware: macOS keeps SMC "
                       "sensors behind privileged powermetrics, and psutil has no "
                       "sensor API on darwin")
        return out
    try:
        temps = _fn() or {}
        for name, entries in temps.items():
            for e in entries:
                if e.current:
                    out["sensors"].append({"chip": name, "label": e.label or name,
                                           "current": round(e.current, 1),
                                           "high": e.high, "critical": e.critical})
        out["available"] = bool(out["sensors"])
        if out["available"]:
            out["max"] = max(s["current"] for s in out["sensors"])
        else:
            out["note"] = ("this Mac does not expose temperature sensors to "
                           "unprivileged processes (macOS hides SMC data)")
    except Exception as e:
        out["note"] = f"{type(e).__name__}: {e}"
    return out


def processes(limit: int = 15, sort: str = "cpu") -> list:
    if not PSUTIL:
        return []
    rows = []
    if sort == "cpu":
        # psutil needs one priming read before cpu_percent means anything
        try:
            for p in psutil.process_iter(["cpu_percent"]):
                pass
            time.sleep(0.2)
        except Exception:
            pass
    try:
        for p in psutil.process_iter(["pid", "name", "username", "memory_info",
                                     "cpu_percent", "create_time"]):
            try:
                info = p.info
                mem = info.get("memory_info")
                rows.append({"pid": info.get("pid"), "name": info.get("name") or "?",
                             "user": info.get("username") or "",
                             "cpu": round(info.get("cpu_percent") or 0.0, 1),
                             "mem_mb": round((mem.rss if mem else 0) / 1e6, 1),
                             "started": time.strftime("%Y-%m-%d %H:%M",
                                                      time.localtime(info.get("create_time") or 0))})
            except Exception:
                continue
    except Exception:
        pass
    key = "mem_mb" if sort == "mem" else "cpu"
    rows.sort(key=lambda r: r.get(key, 0), reverse=True)
    return rows[:max(1, int(limit))]


# ---------------------------------------------------------------------------
# startup applications
# ---------------------------------------------------------------------------
def startup_items() -> dict:
    """Login items + LaunchAgents — what runs when this Mac boots."""
    out = {"login_items": [], "launch_agents": [], "user_launch_agents": []}
    # macOS login items (System Events)
    try:
        r = subprocess.run(["osascript", "-e",
                            'tell application "System Events" to get the name of '
                            'every login item'], capture_output=True, timeout=10, text=True)
        if r.returncode == 0 and r.stdout.strip():
            out["login_items"] = [x.strip() for x in r.stdout.split(",") if x.strip()]
    except Exception:
        pass
    for label, path in (("launch_agents", "/Library/LaunchAgents"),
                        ("user_launch_agents", os.path.expanduser("~/Library/LaunchAgents"))):
        try:
            for f in sorted(glob.glob(os.path.join(path, "*.plist")))[:100]:
                item = {"file": os.path.basename(f), "path": f, "label": "", "program": ""}
                try:
                    with open(f, "rb") as fh:
                        pl = plistlib.load(fh)
                    item["label"] = pl.get("Label", "")
                    prog = pl.get("Program") or (pl.get("ProgramArguments") or [""])[0]
                    item["program"] = str(prog)
                except Exception:
                    pass
                out[label].append(item)
        except Exception:
            pass
    out["total"] = (len(out["login_items"]) + len(out["launch_agents"])
                    + len(out["user_launch_agents"]))
    return out


def set_startup_item(path: str, enable: bool) -> dict:
    """Enable/disable a LaunchAgent with launchctl (reversible)."""
    try:
        cmd = ["launchctl", "load" if enable else "unload", "-w", path]
        r = subprocess.run(cmd, capture_output=True, timeout=15, text=True)
        return {"ok": r.returncode == 0,
                "detail": (r.stdout or r.stderr or "")[:200], "enabled": bool(enable)}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


# ---------------------------------------------------------------------------
# storage cleanup suggestions
# ---------------------------------------------------------------------------
_CLEAN_SPOTS = [
    ("User caches", "~/Library/Caches", "Re-downloadable caches apps rebuild on their own."),
    ("Xcode DerivedData", "~/Library/Developer/Xcode/DerivedData",
     "Xcode build products — safe to delete, rebuilt on next build."),
    ("iOS DeviceSupport", "~/Library/Developer/Xcode/iOS DeviceSupport",
     "Old debug symbols for iOS devices you no longer connect."),
    ("npm cache", "~/.npm/_cacache", "npm's download cache."),
    ("pip cache", "~/Library/Caches/pip", "pip's wheel cache."),
    ("Homebrew cache", "~/Library/Caches/Homebrew", "Downloaded bottles."),
    ("Trash", "~/.Trash", "Items already in the bin."),
    ("Temp files", "/tmp", "System temp folder (never delete while an app runs)."),
    ("Logs", "~/Library/Logs", "Old application logs."),
]


def _dir_size(path: str, cap_files: int = 4000) -> dict:
    total, files, newest = 0, 0, 0.0
    try:
        for root, dirs, names in os.walk(path):
            for n in names:
                fp = os.path.join(root, n)
                try:
                    st = os.stat(fp)
                except Exception:
                    continue
                total += st.st_size
                files += 1
                newest = max(newest, st.st_mtime)
                if files >= cap_files:
                    return {"bytes": total, "files": files, "newest": newest,
                            "truncated": True}
    except Exception:
        pass
    return {"bytes": total, "files": files, "newest": newest, "truncated": False}


def cleanup_suggestions(max_scan: int = 2000) -> list:
    out = []
    for name, raw, why in _CLEAN_SPOTS:
        p = os.path.expanduser(raw)
        if not os.path.isdir(p):
            continue
        info = _dir_size(p, max_scan)
        if info["bytes"] < 20 * 1024 * 1024:          # ignore < 20 MB
            continue
        out.append({"name": name, "path": p, "why": why,
                    "size_mb": round(info["bytes"] / 1e6, 1),
                    "files": info["files"],
                    "last_touched": time.strftime(
                        "%Y-%m-%d",
                        time.localtime(info.get("newest") or time.time()))})
    out.sort(key=lambda x: x["size_mb"], reverse=True)
    # big single files in Downloads / Desktop
    for folder in ("~/Downloads", "~/Desktop"):
        p = os.path.expanduser(folder)
        try:
            big = []
            for n in os.listdir(p)[:500]:
                fp = os.path.join(p, n)
                if os.path.isfile(fp):
                    try:
                        sz = os.path.getsize(fp)
                    except Exception:
                        continue
                    if sz > 200 * 1024 * 1024:
                        big.append((sz, n))
            for sz, n in sorted(big, reverse=True)[:5]:
                out.append({"name": f"Large file: {n}", "path": os.path.join(p, n),
                            "why": "A single file over 200 MB", "size_mb": round(sz / 1e6, 1),
                            "files": 1, "last_touched": ""})
        except Exception:
            pass
    return out


# ---------------------------------------------------------------------------
# application crash detection
# ---------------------------------------------------------------------------
def crashes(days: int = 7, limit: int = 25) -> dict:
    """Newest crash reports from ~/Library/Logs/DiagnosticReports."""
    out = {"reports": [], "count": 0, "folder": "", "note": ""}
    folder = os.path.expanduser("~/Library/Logs/DiagnosticReports")
    out["folder"] = folder
    if not os.path.isdir(folder):
        out["note"] = "no DiagnosticReports folder on this Mac"
        return out
    cutoff = time.time() - days * 86400
    files = []
    for pat in ("*.ips", "*.crash"):
        files.extend(glob.glob(os.path.join(folder, pat)))
    for f in files:
        try:
            st = os.stat(f)
            if st.st_mtime < cutoff:
                continue
            app, when = "", st.st_mtime
            try:
                with open(f, "r", encoding="utf-8", errors="replace") as fh:
                    head = fh.read(4000)
                m = None
                for line in head.splitlines()[:60]:
                    if '"app_name"' in line or '"procName"' in line:
                        try:
                            j = json.loads(line.strip().rstrip(","))
                            app = j.get("app_name") or j.get("procName") or ""
                        except Exception:
                            pass
                    if '"timestamp"' in line:
                        try:
                            j = json.loads(line.strip().rstrip(","))
                            when = None
                        except Exception:
                            pass
            except Exception:
                head = ""
            out["reports"].append({
                "file": os.path.basename(f), "path": f, "app": app or
                os.path.basename(f).split("-")[0].split("_")[0],
                "when": time.strftime("%Y-%m-%d %H:%M", time.localtime(when)),
                "size_kb": round(st.st_size / 1024, 1),
                "head": " ".join((head or "")[:300].split())})
        except Exception:
            continue
    out["reports"].sort(key=lambda r: r["when"], reverse=True)
    out["count"] = len(out["reports"])
    out["reports"] = out["reports"][:limit]
    if not out["count"]:
        out["note"] = f"no crash reports in the last {days} day(s) — that is good news"
    return out


# ---------------------------------------------------------------------------
# alerts + recommendations
# ---------------------------------------------------------------------------
def _push_alert(level: str, metric: str, text: str) -> dict:
    a = {"id": store.new_id("al"), "level": level, "metric": metric, "text": text,
         "at": store.stamp(), "ts": store.now(), "acked": False}
    d = _cfg()
    d["alerts"] = ([a] + d["alerts"])[:200]
    _save(d)
    store.append_jsonl(ALERT_LOG, a, cap=500)
    store.to_journal("monitor_alert", metric=metric, level=level, detail=text[:200])
    try:
        from . import dashboard
        dashboard.push_notification(text=text, title=f"JMAK5 · {metric}", kind="system")
    except Exception:
        pass
    return a


def evaluate_alerts(snap: dict = None) -> list:
    snap = snap or snapshot()
    th = get_thresholds()
    fired = []
    cpu = (snap.get("cpu") or {}).get("percent") or 0
    if cpu >= th["cpu"]:
        fired.append(_push_alert("warning", "CPU",
                                 f"CPU is at {cpu:.0f}% (limit {th['cpu']}%)"))
    ram = (snap.get("ram") or {}).get("percent") or 0
    if ram >= th["ram"]:
        fired.append(_push_alert("warning", "RAM",
                                 f"Memory is at {ram:.0f}% (limit {th['ram']}%)"))
    disk = (snap.get("disk") or {}).get("percent") or 0
    if disk >= th["disk"]:
        fired.append(_push_alert("warning", "Disk",
                                 f"Disk is {disk:.0f}% full (limit {th['disk']}%)"))
    bat = snap.get("battery") or {}
    if bat.get("available") and not bat.get("plugged") and (bat.get("percent") or 100) <= th["battery_low"]:
        fired.append(_push_alert("warning", "Battery",
                                 f"Battery is at {bat['percent']:.0f}% and not charging"))
    tmp = snap.get("temperature") or {}
    if tmp.get("available") and (tmp.get("max") or 0) >= th["temp"]:
        fired.append(_push_alert("critical", "Temperature",
                                 f"Hardware temperature {tmp['max']:.0f}°C (limit {th['temp']}°C)"))
    return fired


def recommendations(snap: dict = None) -> list:
    """Practical, metric-driven advice — never generic filler."""
    snap = snap or snapshot()
    out = []
    cpu = (snap.get("cpu") or {}).get("percent")
    ram = (snap.get("ram") or {}).get("percent")
    disk = (snap.get("disk") or {}).get("percent")
    procs = (snap.get("top_processes") or [])
    if cpu is not None and cpu > 80 and procs:
        out.append({"title": f"CPU is busy ({cpu:.0f}%)",
                    "detail": f"{procs[0]['name']} is using {procs[0]['cpu']}%. "
                              f"Close it, or wait for its work to finish.",
                    "impact": "high"})
    if ram is not None and ram > 85 and procs:
        hogs = ", ".join(f"{p['name']} ({p['mem_mb']:.0f} MB)" for p in procs[:3])
        out.append({"title": f"Memory is nearly full ({ram:.0f}%)",
                    "detail": f"Biggest users: {hogs}. Restarting them frees memory.",
                    "impact": "high"})
    if disk is not None and disk > 85:
        out.append({"title": f"Disk is {disk:.0f}% full",
                    "detail": "Open the Storage cleanup tab — caches and old build "
                              "folders are usually the cheapest space to win back.",
                    "impact": "high"})
    swap = (snap.get("ram") or {}).get("swap_used_gb") or 0
    if swap > 2:
        out.append({"title": "macOS is swapping to disk",
                    "detail": f"{swap:.1f} GB of swap in use. Closing a few apps will "
                              f"make everything feel faster.",
                    "impact": "medium"})
    bat = snap.get("battery") or {}
    if bat.get("available") and not bat.get("plugged") and (bat.get("percent") or 100) < 30:
        out.append({"title": "Battery is getting low",
                    "detail": f"{bat['percent']:.0f}% left — plug in before long tasks.",
                    "impact": "medium"})
    cr = snap.get("crashes") or {}
    if cr.get("count"):
        top = cr["reports"][0]
        out.append({"title": f"{cr['count']} app crash report(s) in the last 7 days",
                    "detail": f"Most recent: {top.get('app')} at {top.get('when')}. "
                              f"Updating or reinstalling that app usually fixes it.",
                    "impact": "medium"})
    if not out:
        out.append({"title": "Everything looks healthy",
                    "detail": "CPU, memory, disk and battery are all inside their limits.",
                    "impact": "none"})
    return out


# ---------------------------------------------------------------------------
# the full snapshot
# ---------------------------------------------------------------------------
def snapshot(refresh_window: bool = True) -> dict:
    snap = {"at": store.stamp(), "ts": store.now(),
            "cpu": cpu_info(), "ram": ram_info(), "gpu": gpu_info(),
            "disk": disk_info(), "network": net_info(), "battery": battery_info(),
            "temperature": temp_info(),
            "top_processes": processes(8, "cpu"),
            "thresholds": get_thresholds(),
            "host": {"name": os.uname().nodename if hasattr(os, "uname") else "",
                     "platform": "macOS"}}
    if refresh_window:
        try:
            snap["crashes"] = {"count": crashes(7, 3).get("count", 0),
                               "reports": crashes(7, 3).get("reports", [])[:3]}
        except Exception:
            snap["crashes"] = {"count": 0, "reports": []}
        try:
            snap["startup"] = {"total": startup_items().get("total", 0)}
        except Exception:
            snap["startup"] = {"total": 0}
    return snap


_CUR_INTERVAL = {"v": 30.0}


def set_interval(seconds) -> dict:
    """Change how often the monitor samples (used by the performance mode)."""
    try:
        _CUR_INTERVAL["v"] = max(5.0, min(900.0, float(seconds or 30)))
    except Exception:
        _CUR_INTERVAL["v"] = 30.0
    return {"interval": _CUR_INTERVAL["v"], "ok": True}


def _monitor_loop(interval: float):
    try:
        _CUR_INTERVAL["v"] = float(interval)
    except Exception:
        pass
    while not _STOP.wait(float(_CUR_INTERVAL["v"])):
        try:
            evaluate_alerts(snapshot(refresh_window=False))
        except Exception:
            pass


def start_background(context: dict) -> str:
    global _THREAD
    _CONTEXT.update(context or {})
    if _THREAD and _THREAD.is_alive():
        return "already running"
    _STOP.clear()
    th = get_thresholds()
    _THREAD = threading.Thread(target=_monitor_loop,
                               args=(max(10.0, float(th.get("interval", 30) or 30)),),
                               daemon=True, name="j4-sysmon")
    _THREAD.start()
    return "monitor started"


def shutdown():
    _STOP.set()
    return "stopped"


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
def _qs1(qs, k, d=""):
    v = (qs or {}).get(k)
    if isinstance(v, list):
        return v[0] if v else d
    return v if v is not None else d


def get_snapshot(qs):
    return {"ok": True, "snapshot": snapshot(),
            "recommendations": recommendations()}


def get_processes(qs):
    return {"ok": True, "processes": processes(int(_qs1(qs, "limit", 20) or 20),
                                               _qs1(qs, "sort", "cpu"))}


def get_startup(qs):
    return {"ok": True, "startup": startup_items()}


def get_cleanup(qs):
    return {"ok": True, "suggestions": cleanup_suggestions()}


def get_crashes(qs):
    return {"ok": True, "crashes": crashes(int(_qs1(qs, "days", 7) or 7))}


def get_alerts(qs):
    d = _cfg()
    return {"ok": True, "alerts": d["alerts"]}


def get_recommendations(qs):
    return {"ok": True, "recommendations": recommendations(), "snapshot": snapshot()}


def get_settings(qs):
    return {"ok": True, "thresholds": get_thresholds()}


def post_settings(body):
    return set_thresholds(body or {})


def post_alerts_ack(body):
    d = _cfg()
    aid = (body or {}).get("id", "")
    if aid:
        for a in d["alerts"]:
            if a.get("id") == aid:
                a["acked"] = True
    else:
        for a in d["alerts"]:
            a["acked"] = True
    _save(d)
    return {"ok": True}


def post_alerts_clear(body):
    d = _cfg(); d["alerts"] = []; _save(d)
    return {"ok": True}


def post_check(body):
    return {"ok": True, "fired": evaluate_alerts(snapshot(refresh_window=False))}


def post_startup_toggle(body):
    b = body or {}
    return set_startup_item(b.get("path", ""), bool(b.get("enable", True)))


GET = {
    "monitor": get_snapshot,
    "monitor/processes": get_processes,
    "monitor/startup": get_startup,
    "monitor/cleanup": get_cleanup,
    "monitor/crashes": get_crashes,
    "monitor/alerts": get_alerts,
    "monitor/recommendations": get_recommendations,
    "monitor/settings": get_settings,
}
POST = {
    "monitor/settings": post_settings,
    "monitor/alerts/ack": post_alerts_ack,
    "monitor/alerts/clear": post_alerts_clear,
    "monitor/check": post_check,
    "monitor/startup/toggle": post_startup_toggle,
}
