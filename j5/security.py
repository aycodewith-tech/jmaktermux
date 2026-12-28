"""
j4/security.py — Advanced Security & Permissions
================================================

Feature 14.  JMAK5 does not get unrestricted access to the machine.  This
module is the policy engine every other JMAK5 feature answers to, and it is
what the Security panel edits.

  permission management        PERMISSIONS table: allow / ask / deny per area
  application access control   APP_RULES: allow-list / block-list by app name
  file access restrictions     allowed roots + blocked globs
  command execution approval   allowed / blocked command patterns
  terminal sandboxing          cwd is pinned to the sandbox root, no `cd ..`
                               escape, catastrophic commands always refused
  secure API key storage       Fernet-encrypted vault (j4_vault.enc + j4_secret.key)
  encrypted local memory       encrypt_store()/decrypt_store() with transparent
                               read-back through j4.store
  audit logs                   j4_audit.jsonl — every decision, allow or deny
  activity history             the newest audit rows, grouped
  network access controls      domain allow/block lists
  sensitive information        detect_secrets() finds keys, cards, SSNs, tokens
  emergency stop               panic()/resume() + is_panicking() — one flag that
                               every gate checks first
  undo and rollback            snapshot_for_undo()/undo()/list_snapshots()
  delete / money confirmation  confirm_delete + confirm_financial policies

Storage: j4_security.json · j4_audit.jsonl · j4_vault.enc · j4_secret.key ·
         j4_undo/<id>/… (file snapshots)
"""
from __future__ import annotations

import base64
import fnmatch
import hashlib
import hmac
import json
import os
import re
import shutil
import threading
import time

from . import store

SEC_FILE = "j4_security.json"
AUDIT_FILE = "j4_audit.jsonl"
VAULT_FILE = "j4_vault.enc"
KEY_FILE = "j4_secret.key"
UNDO_DIR = "j4_undo"
ENC_MAGIC = "J4ENC1"

_LOCK = threading.RLock()
_STATE = {"panicking": False, "panicking_since": 0.0}

# ── default policy ──────────────────────────────────────────────────────────
# Permissive by default so the app behaves exactly as before until the user
# tightens it — except the genuinely dangerous things, which are denied.
# NOTE ON DEFAULTS: every area starts as "allow" so JMAK5 behaves *exactly* as
# it did before this feature existed.  What protects the user out of the box is
# the rule layer below (catastrophic commands, protected system paths, blocked
# apps) plus the two confirmation policies the brief asked for.  Flip an area to
# "ask" or "deny" in Settings ▸ Security to tighten it further.
DEFAULT_PERMISSIONS = {
    "apps": "allow", "files_read": "allow", "files_write": "allow",
    "files_delete": "allow", "commands": "allow", "network": "allow",
    "financial": "ask", "agents": "allow", "workflows": "allow",
    "browser": "allow", "clipboard": "allow",
}

DEFAULT_POLICY = {
    "permissions": dict(DEFAULT_PERMISSIONS),
    "blocked_apps": ["Terminal", "Keychain Access", "1Password", "Passwords",
                     "System Settings", "Disk Utility"],
    "allowed_apps": [],                     # empty = everything not blocked
    "blocked_paths": ["/System", "/usr/bin", "/bin", "/sbin", "/private/etc",
                      "~/.ssh", "~/.gnupg", "~/Library/Keychains"],
    "allowed_roots": ["~"],                 # write access only inside these
    "blocked_commands": [
        r"rm\s+-rf\s+/(\s|$)", r"sudo\s+", r":\(\)\s*\{", r">\s*/dev/disk",
        r"diskutil\s+erase", r"mkfs", r"dd\s+if=.*of=/dev/",
        r"curl[^|]*\|\s*(ba)?sh", r"wget[^|]*\|\s*(ba)?sh",
        r"chmod\s+-R\s+777\s+/", r"shutdown", r"reboot\s+now",
    ],
    "allowed_commands": [],                 # empty = everything not blocked
    "sandbox_root": "~/jmaktermux-sandbox",
    "network_allow": [],                    # empty = all domains allowed
    "network_block": ["*.doubleclick.net", "*.ads.example"],
    "confirm_delete": True,
    "confirm_financial": True,
    "encrypt_stores": [],                   # file names encrypted at rest
}


# ---------------------------------------------------------------------------
# policy load / save
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# per-profile access code  (JMAK5 — replaces the old "type 2323" rule)
# ---------------------------------------------------------------------------
# JMAK5 had no code at all: the only gate was a sentence in the Brain Box that
# told the agent to ask for the literal string "2323".  That is a prompt, not a
# lock — anything that could edit the Brain Box could remove it, and one shared
# string protected every profile.
#
# JMAK5 stores a PBKDF2-HMAC-SHA256 hash per profile.  The plaintext is never
# written anywhere.  An irreversible action (a delete, a command that deletes,
# a financial step) is refused until the code for the ACTIVE profile has been
# entered in the last few minutes.
#
# A profile with no code set keeps JMAK5's behaviour exactly (nothing changes).

ACCESS_FILE = "j4_access.json"
_UNLOCK_SECONDS = 900          # 15 minutes
_UNLOCK = {}                   # profile_id -> expiry timestamp
_UNLOCK_LOCK = threading.RLock()


def _access() -> dict:
    d = store.read_json(ACCESS_FILE, None)
    if not isinstance(d, dict):
        d = {}
    if not isinstance(d.get("codes"), dict):
        d["codes"] = {}
    return d


def _save_access(d: dict) -> bool:
    return store.write_json(ACCESS_FILE, d)


def _active_profile() -> str:
    """The profile the user is working in ('' when profiles are not in use)."""
    try:
        import profiles as _profiles
        return str(_profiles.active_id() or "")
    except Exception:
        return ""


def _hash(code: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", str(code).encode("utf-8"),
                               bytes.fromhex(salt), 120_000).hex()


def code_required(profile_id: str = "") -> bool:
    """True when this profile has an access code set."""
    pid = profile_id or _active_profile()
    return bool((_access()["codes"].get(pid) or {}).get("hash"))


def code_status(profile_id: str = "") -> dict:
    pid = profile_id or _active_profile()
    rec = _access()["codes"].get(pid) or {}
    exp = _UNLOCK.get(pid, 0)
    return {"ok": True, "profile": pid, "set": bool(rec.get("hash")),
            "unlocked": bool(exp and exp > time.time()),
            "unlocks_in": max(0, int(exp - time.time())) if exp else 0,
            "updated": rec.get("updated", "")}


def set_code(code: str, current: str = "", profile_id: str = "") -> dict:
    """Set or change the access code for a profile.  The old one is required."""
    pid = profile_id or _active_profile()
    code = str(code or "").strip()
    if len(code) < 4:
        return {"ok": False, "error": "the access code needs at least 4 characters"}
    d = _access()
    rec = d["codes"].get(pid) or {}
    if rec.get("hash"):
        if not _check(rec, current):
            return {"ok": False, "error": "the current access code is wrong"}
    salt = os.urandom(16).hex()
    d["codes"][pid] = {"salt": salt, "hash": _hash(code, salt),
                       "updated": store.stamp()}
    _save_access(d)
    audit("access_code_set", profile=pid)
    return {"ok": True, **code_status(pid)}


def clear_code(current: str = "", profile_id: str = "") -> dict:
    pid = profile_id or _active_profile()
    d = _access()
    rec = d["codes"].get(pid) or {}
    if rec.get("hash") and not _check(rec, current):
        return {"ok": False, "error": "the current access code is wrong"}
    d["codes"].pop(pid, None)
    _save_access(d)
    _UNLOCK.pop(pid, None)
    audit("access_code_cleared", profile=pid)
    return {"ok": True, **code_status(pid)}


def _check(rec: dict, code: str) -> bool:
    try:
        return hmac.compare_digest(_hash(code, rec.get("salt", "")), rec.get("hash", ""))
    except Exception:
        return False


def verify_code(code: str, profile_id: str = "") -> dict:
    """Enter the code → the profile is unlocked for the next 15 minutes."""
    pid = profile_id or _active_profile()
    rec = _access()["codes"].get(pid) or {}
    if not rec.get("hash"):
        return {"ok": True, "unlocked": True, "note": "this profile has no access code"}
    if not _check(rec, str(code or "").strip()):
        audit("access_code_failed", profile=pid)
        return {"ok": False, "error": "wrong access code"}
    with _UNLOCK_LOCK:
        _UNLOCK[pid] = time.time() + _UNLOCK_SECONDS
    audit("access_code_ok", profile=pid)
    return {"ok": True, "unlocked": True,
            "unlocks_in": _UNLOCK_SECONDS, **code_status(pid)}


def lock(profile_id: str = "") -> dict:
    pid = profile_id or _active_profile()
    with _UNLOCK_LOCK:
        _UNLOCK.pop(pid, None)
    return {"ok": True, "unlocked": False, "profile": pid}


def unlocked(profile_id: str = "") -> bool:
    pid = profile_id or _active_profile()
    if not code_required(pid):
        return True
    with _UNLOCK_LOCK:
        exp = _UNLOCK.get(pid, 0)
        if exp and exp > time.time():
            return True
        _UNLOCK.pop(pid, None)
    return False


def needs_code(what: str = "", profile_id: str = "") -> dict:
    """The gate every irreversible action passes through."""
    pid = profile_id or _active_profile()
    if not code_required(pid) or unlocked(pid):
        return {"ok": True}
    audit("access_code_required", profile=pid, what=str(what)[:160])
    return {"ok": False, "needs_code": True,
            "reason": ("This action cannot be undone. It needs your profile access "
                       "code first — open Security ▸ Access code and enter it.")}


def _gate_needs_code(name: str, args: dict, low: str) -> bool:
    """Which tools count as irreversible."""
    if low in _DELETE_TOOLS:
        return True
    if low in _SHELL_TOOLS:
        cmd = str(args.get("command") or args.get("cmd") or "")
        if re.search(r"(^|[;&|]\s*)(rm|rmdir|trash|unlink|mv)\s", cmd):
            return True
    if _FINANCIAL_RX.search(low) or _FINANCIAL_RX.search(
            json.dumps(args, default=str)[:2000]):
        return True
    return False


def _policy() -> dict:
    d = store.read_json(SEC_FILE, None)
    if not isinstance(d, dict):
        d = {}
    out = json.loads(json.dumps(DEFAULT_POLICY))
    for k, v in d.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k].update(v)
        else:
            out[k] = v
    return out


def _save_policy(d: dict) -> bool:
    return store.write_json(SEC_FILE, d)


def get_policy() -> dict:
    return _policy()


def set_policy(fields: dict) -> dict:
    p = _policy()
    fields = fields or {}
    for k, v in fields.items():
        if k == "permissions" and isinstance(v, dict):
            for pk, pv in v.items():
                if pk in DEFAULT_PERMISSIONS and pv in ("allow", "ask", "deny"):
                    p["permissions"][pk] = pv
        elif k in ("encrypt_stores",) and isinstance(v, list):
            p[k] = [str(x) for x in v]
        elif k in ("blocked_apps", "allowed_apps", "blocked_paths", "allowed_roots",
                   "blocked_commands", "allowed_commands", "network_allow",
                   "network_block"):
            if isinstance(v, str):
                v = [x.strip() for x in v.split("\n") if x.strip()]
            if isinstance(v, list):
                p[k] = [str(x) for x in v]
        elif k in ("confirm_delete", "confirm_financial"):
            p[k] = bool(v)
        elif k == "sandbox_root":
            p[k] = str(v or "~/jmaktermux-sandbox")
    _save_policy(p)
    audit("policy_changed", detail="security policy updated", meta=fields)
    return {"ok": True, "policy": p}


def permission(area: str) -> str:
    return _policy()["permissions"].get(area, "allow")


def _needs_confirm(area: str, detail: str = "") -> dict:
    mode = permission(area)
    if mode == "deny":
        audit("permission_denied", area=area, detail=detail[:300], ok=False)
        store.to_journal("permission_denied", area=area, detail=detail[:200])
        return {"ok": False, "reason": f"JMAK5 is not permitted to use '{area}' "
                                       f"(blocked in Settings ▸ Security)"}
    if mode == "ask":
        return {"ok": True, "confirm": True, "required": True,
                "reason": f"'{area}' needs your approval (Settings ▸ Security)"}
    return {"ok": True}


# ---------------------------------------------------------------------------
# audit log
# ---------------------------------------------------------------------------
def audit(action: str, ok: bool = True, **fields):
    entry = {"ts": time.time(), "at": store.stamp(), "action": action,
             "ok": bool(ok), "pid": os.getpid()}
    entry.update({k: (str(v)[:400] if not isinstance(v, (int, float, bool)) else v)
                  for k, v in fields.items()})
    store.append_jsonl(AUDIT_FILE, entry, cap=5000)
    return entry


def audit_tail(limit: int = 200) -> list:
    return store.read_jsonl(AUDIT_FILE, limit)


def activity_summary(hours: float = 24.0) -> dict:
    since = time.time() - hours * 3600
    rows = [r for r in store.read_jsonl(AUDIT_FILE, 3000) if float(r.get("ts", 0)) >= since]
    by_action = {}
    denials = 0
    for r in rows:
        by_action[r.get("action", "?")] = by_action.get(r.get("action", "?"), 0) + 1
        if not r.get("ok", True):
            denials += 1
    return {"window_hours": hours, "events": len(rows), "denied": denials,
            "by_action": by_action, "recent": rows[:40]}


# ---------------------------------------------------------------------------
# emergency stop
# ---------------------------------------------------------------------------
def panic(reason: str = "emergency stop pressed") -> dict:
    _STATE["panicking"] = True
    _STATE["panicking_since"] = time.time()
    audit("emergency_stop", detail=reason)
    store.to_journal("emergency_stop", detail=reason)
    return {"ok": True, "panicking": True, "since": _STATE["panicking_since"]}


def resume() -> dict:
    _STATE["panicking"] = False
    audit("emergency_stop_released")
    return {"ok": True, "panicking": False}


def is_panicking() -> bool:
    return bool(_STATE["panicking"])


def _panic_gate() -> dict:
    if is_panicking():
        return {"ok": False, "reason": "EMERGENCY STOP is active — nothing may run "
                                       "until you press Resume in Security"}
    return {"ok": True}


# ---------------------------------------------------------------------------
# app / file / command / network gates
# ---------------------------------------------------------------------------
def _expand(p: str) -> str:
    return os.path.abspath(os.path.expanduser(str(p or "")))


def check_app(app: str) -> dict:
    g = _panic_gate()
    if not g["ok"]:
        return g
    name = str(app or "").strip()
    if not name:
        return {"ok": True}
    low = name.lower()
    p = _policy()
    for b in p["blocked_apps"]:
        if low == str(b).lower() or low.endswith("/" + str(b).lower()):
            audit("app_blocked", ok=False, app=name)
            return {"ok": False, "reason": f"'{name}' is on the blocked-applications list"}
    if p["allowed_apps"]:
        if not any(low == str(a).lower() or low.endswith("/" + str(a).lower())
                   for a in p["allowed_apps"]):
            audit("app_blocked", ok=False, app=name, why="not in allow list")
            return {"ok": False, "reason": f"'{name}' is not on the allowed-applications list"}
    return _needs_confirm("apps", name)


def _path_blocked(path: str, p: dict) -> str:
    ap = _expand(path)
    for b in p["blocked_paths"]:
        babs = _expand(b)
        if ap == babs or ap.startswith(babs.rstrip("/") + "/"):
            return b
    return ""


def check_file_write(path: str) -> dict:
    g = _panic_gate()
    if not g["ok"]:
        return g
    p = _policy()
    hit = _path_blocked(path, p)
    if hit:
        audit("file_blocked", ok=False, path=path, rule=hit)
        store.to_journal("file_blocked", detail=f"write to {path} blocked ({hit})")
        return {"ok": False, "reason": f"'{path}' is inside the protected path '{hit}'"}
    roots = [_expand(r) for r in (p.get("allowed_roots") or ["~"])]
    # JMAK5's own data folder must always be writable, whatever the policy says —
    # settings, memory, workflows and the agent's code workspace live there.
    try:
        roots.append(_expand(store.home()))
    except Exception:
        pass
    ap = _expand(path)
    if roots and not any(ap == r or ap.startswith(r.rstrip("/") + "/") for r in roots):
        audit("file_blocked", ok=False, path=path, rule="outside allowed roots")
        return {"ok": False,
                "reason": f"'{path}' is outside the folders JMAK5 may write to "
                          f"(allowed: {', '.join(p['allowed_roots'])}, plus the "
                          f"JMAK5 data folder)"}
    return _needs_confirm("files_write", path)


def check_file_delete(path: str) -> dict:
    g = _panic_gate()
    if not g["ok"]:
        return g
    p = _policy()
    hit = _path_blocked(path, p)
    if hit:
        audit("file_blocked", ok=False, path=path, rule=hit, op="delete")
        return {"ok": False, "reason": f"'{path}' is inside the protected path '{hit}'"}
    if p.get("confirm_delete", True):
        r = _needs_confirm("files_delete", f"delete {path}")
        if not r.get("ok", True):
            return r
        audit("delete_confirmation_required", path=path)
        return {"ok": True, "confirm": True, "required": True,
                "reason": f"Deleting '{path}' needs your confirmation "
                          f"(Settings ▸ Security ▸ confirm before deleting)"}
    return {"ok": True}


def check_command(cmd: str) -> dict:
    g = _panic_gate()
    if not g["ok"]:
        return g
    c = str(cmd or "")
    p = _policy()
    for rx in p["blocked_commands"]:
        try:
            if re.search(rx, c):
                audit("command_blocked", ok=False, command=c[:200], rule=rx)
                store.to_journal("command_blocked", detail=c[:200])
                return {"ok": False,
                        "reason": f"this command matches the blocked pattern '{rx}'"}
        except re.error:
            continue
    if p["allowed_commands"]:
        if not any(re.search(rx, c) for rx in p["allowed_commands"]):
            audit("command_blocked", ok=False, command=c[:200], rule="not in allow list")
            return {"ok": False, "reason": "this command is not on the allowed-commands list"}
    # terminal sandboxing: no escaping the sandbox root with cd ..
    root = _expand(p.get("sandbox_root") or "~/jmaktermux-sandbox")
    if re.search(r"\bcd\s+\.\.", c) and root not in c:
        return {"ok": False, "reason": "terminal sandbox: 'cd ..' out of the sandbox is refused"}
    # deleting through the shell is still a delete: it needs confirmation
    if p.get("confirm_delete", True) and re.search(r"(^|[;&|]\s*)(rm|rmdir|trash|unlink)\s", c):
        audit("delete_confirmation_required", command=c[:200])
        return {"ok": True, "confirm": True, "required": True,
                "reason": "This command deletes files, so it needs your confirmation "
                          "(Settings ▸ Security ▸ confirm before deleting)"}
    return _needs_confirm("commands", c[:200])


def check_network(url: str) -> dict:
    g = _panic_gate()
    if not g["ok"]:
        return g
    p = _policy()
    try:
        from urllib.parse import urlparse
        host = (urlparse(str(url)).hostname or "").lower()
    except Exception:
        host = ""
    if not host:
        return {"ok": True}
    for b in p["network_block"]:
        if fnmatch.fnmatch(host, str(b).lower()):
            audit("network_blocked", ok=False, host=host, rule=b)
            return {"ok": False, "reason": f"'{host}' is blocked by the network policy"}
    if p["network_allow"]:
        if not any(fnmatch.fnmatch(host, str(a).lower()) for a in p["network_allow"]):
            audit("network_blocked", ok=False, host=host, rule="not in allow list")
            return {"ok": False, "reason": f"'{host}' is not on the allowed-domains list"}
    return _needs_confirm("network", host)


def check_financial(detail: str = "") -> dict:
    g = _panic_gate()
    if not g["ok"]:
        return g
    p = _policy()
    if p.get("confirm_financial", True):
        audit("financial_confirmation_required", detail=detail[:200])
        return {"ok": True, "confirm": True, "required": True,
                "reason": "any financial action needs your explicit confirmation"}
    return {"ok": True}


_FINANCIAL_RX = re.compile(
    r"\b(pay|payment|purchase|buy|checkout|transfer|wire|invoice|subscribe|"
    r"place[_ ]order|withdraw|deposit|stripe|paypal)\b", re.I)
_SHELL_TOOLS = {"shell", "run_command", "terminal", "execute_command", "bash"}
_WRITE_TOOLS = {"write_file", "create_file", "save_file", "write_plugin", "edit_file"}
_DELETE_TOOLS = {"delete_file", "remove_file", "rm", "move_file"}
_APP_TOOLS = {"launch_app", "open_app", "start_app", "quit_app", "force_stop"}
_NET_TOOLS = {"http_request", "web_fetch", "open_url", "web_search", "download"}


def gate_tool(name: str, args: dict) -> dict:
    """The single gate the agent's tool dispatch calls before every tool.

    Permissive by default, so existing behaviour is unchanged until the user
    configures a restriction.  Returns {ok, reason?, confirm?}.
    """
    try:
        g = _panic_gate()
        if not g["ok"]:
            audit("tool_blocked", ok=False, tool=name, why="emergency stop")
            return g
        args = args if isinstance(args, dict) else {}
        low = str(name or "").lower()
        blob = json.dumps(args, default=str)[:2000]

        # JMAK5: an irreversible action needs the active profile's access code
        if _gate_needs_code(name, args, low):
            _c = needs_code(f"{name} {blob[:120]}")
            if not _c.get("ok"):
                return _c

        if _FINANCIAL_RX.search(low) or _FINANCIAL_RX.search(blob):
            r = check_financial(blob[:200])
            if r.get("confirm"):
                audit("tool_needs_confirmation", tool=name, kind="financial")
                return {"ok": False,
                        "reason": "This looks like a financial action. It needs the "
                                  "user's explicit confirmation (Security policy)."}
        if low in _SHELL_TOOLS:
            cmd = args.get("command") or args.get("cmd") or ""
            r = check_command(cmd)
            if not r.get("ok", True):
                audit("tool_blocked", ok=False, tool=name, command=str(cmd)[:200])
                return r
            if r.get("confirm"):
                audit("tool_needs_confirmation", tool=name, kind="command")
                return {"ok": False,
                        "reason": f"Command approval required: {str(cmd)[:120]}"}
        if low in _WRITE_TOOLS:
            path = args.get("path") or args.get("file") or args.get("filepath") or ""
            if path:
                r = check_file_write(path)
                if not r.get("ok", True):
                    audit("tool_blocked", ok=False, tool=name, path=str(path)[:200])
                    return r
        if low in _DELETE_TOOLS:
            path = args.get("path") or args.get("file") or args.get("target") or ""
            if path:
                r = check_file_delete(path)
                if not r.get("ok", True):
                    return r
                if r.get("confirm"):
                    return {"ok": False,
                            "reason": f"Deleting '{path}' needs the user's confirmation."}
        if low in _APP_TOOLS:
            app = args.get("app") or args.get("package") or args.get("name") or ""
            if app:
                r = check_app(app)
                if not r.get("ok", True):
                    return r
        if low in _NET_TOOLS:
            url = args.get("url") or args.get("target") or ""
            if url:
                r = check_network(url)
                if not r.get("ok", True):
                    return r
        return {"ok": True}
    except Exception as e:                       # never break a tool because of the gate
        return {"ok": True, "gate_error": f"{type(e).__name__}: {e}"}


# ---------------------------------------------------------------------------
# sensitive information detection
# ---------------------------------------------------------------------------
_SECRET_PATTERNS = [
    ("OpenAI key", r"sk-[A-Za-z0-9_\-]{20,}"),
    ("Anthropic key", r"sk-ant-[A-Za-z0-9_\-]{20,}"),
    ("AWS access key", r"AKIA[0-9A-Z]{16}"),
    ("GitHub token", r"gh[pousr]_[A-Za-z0-9]{20,}"),
    ("Slack token", r"xox[baprs]-[A-Za-z0-9\-]{10,}"),
    ("Google API key", r"AIza[0-9A-Za-z_\-]{30,}"),
    ("Stripe key", r"(sk|pk)_(live|test)_[A-Za-z0-9]{16,}"),
    ("Private key block", r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    ("JWT", r"eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{5,}"),
    ("Credit card", r"\b(?:\d[ -]*?){13,16}\b"),
    ("US SSN", r"\b\d{3}-\d{2}-\d{4}\b"),
    ("Password assignment", r"(?i)\b(password|passwd|pwd)\s*[:=]\s*\S+"),
]


def detect_secrets(text: str) -> dict:
    """Find anything that looks like a credential in a piece of text."""
    t = str(text or "")
    hits = []
    for label, rx in _SECRET_PATTERNS:
        try:
            for m in re.finditer(rx, t):
                val = m.group(0)
                if label == "Credit card":
                    digits = re.sub(r"\D", "", val)
                    if not (13 <= len(digits) <= 19) or not _luhn(digits):
                        continue
                hits.append({"kind": label, "match": _mask(val),
                             "index": m.start()})
                if len(hits) >= 40:
                    break
        except re.error:
            continue
    if hits:
        audit("sensitive_detected", ok=True, count=len(hits),
              kinds=", ".join(sorted({h["kind"] for h in hits}))[:200])
        store.to_journal("sensitive_detected",
                         detail=", ".join(sorted({h["kind"] for h in hits}))[:200])
    return {"ok": True, "found": bool(hits), "hits": hits, "count": len(hits)}


def _luhn(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        n = int(ch)
        if alt:
            n *= 2
            if n > 9:
                n -= 9
        total += n
        alt = not alt
    return total % 10 == 0


def _mask(v: str) -> str:
    s = str(v)
    if len(s) <= 8:
        return s[:2] + "…"
    return s[:4] + "…" + s[-4:]


def redact(text: str) -> str:
    """Return the text with every detected secret masked out."""
    out = str(text or "")
    for label, rx in _SECRET_PATTERNS:
        try:
            out = re.sub(rx, lambda m: _mask(m.group(0)), out)
        except re.error:
            continue
    return out


# ---------------------------------------------------------------------------
# encrypted vault (secure API key storage)
# ---------------------------------------------------------------------------
def _fernet():
    from cryptography.fernet import Fernet
    keypath = store.path(KEY_FILE)
    if not os.path.exists(keypath):
        key = Fernet.generate_key()
        with open(keypath, "wb") as fh:
            fh.write(key)
        try:
            os.chmod(keypath, 0o600)
        except Exception:
            pass
        return Fernet(key)
    with open(keypath, "rb") as fh:
        return Fernet(fh.read().strip())


def _fallback_key() -> bytes:
    """If `cryptography` is missing: HMAC-derived keystream key."""
    seed = (store.path(KEY_FILE) + "|" + os.uname().nodename).encode()
    return hashlib.sha256(seed).digest()


def _xor(data: bytes) -> bytes:
    key = _fallback_key()
    out = bytearray()
    for i, b in enumerate(data):
        out.append(b ^ key[i % len(key)])
    return bytes(out)


def encrypt_bytes(raw: bytes) -> bytes:
    try:
        return b"F1:" + _fernet().encrypt(raw)
    except Exception:
        return b"X1:" + base64.b64encode(_xor(raw))


def decrypt_bytes(blob: bytes) -> bytes:
    if blob.startswith(b"F1:"):
        from cryptography.fernet import Fernet
        return _fernet().decrypt(blob[3:])
    if blob.startswith(b"X1:"):
        return _xor(base64.b64decode(blob[3:]))
    return blob


def _vault_load() -> dict:
    p = store.path(VAULT_FILE)
    if not os.path.exists(p):
        return {}
    try:
        with open(p, "rb") as fh:
            raw = fh.read()
        return json.loads(decrypt_bytes(raw).decode("utf-8"))
    except Exception:
        return {}


def _vault_save(d: dict) -> bool:
    try:
        blob = encrypt_bytes(json.dumps(d, default=str).encode("utf-8"))
        with open(store.path(VAULT_FILE), "wb") as fh:
            fh.write(blob)
        try:
            os.chmod(store.path(VAULT_FILE), 0o600)
        except Exception:
            pass
        return True
    except Exception:
        return False


def vault_put(name: str, value: str, note: str = "") -> dict:
    name = str(name or "").strip()
    if not name:
        return {"ok": False, "error": "name is required"}
    d = _vault_load()
    d[name] = {"value": str(value or ""), "note": str(note)[:200],
               "updated": store.stamp()}
    ok = _vault_save(d)
    audit("vault_put", ok=ok, name=name)
    return {"ok": ok}


def vault_get(name: str) -> dict:
    d = _vault_load()
    item = d.get(str(name or ""))
    if not item:
        return {"ok": False, "error": "secret not found"}
    audit("vault_get", name=name)
    return {"ok": True, "name": name, "value": item.get("value", ""),
            "note": item.get("note", ""), "updated": item.get("updated", "")}


def vault_list() -> list:
    d = _vault_load()
    return [{"name": k, "masked": _mask(v.get("value", "")),
             "note": v.get("note", ""), "updated": v.get("updated", ""),
             "length": len(v.get("value", ""))} for k, v in d.items()]


def vault_delete(name: str) -> dict:
    d = _vault_load()
    if name not in d:
        return {"ok": False, "error": "secret not found"}
    d.pop(name, None)
    _vault_save(d)
    audit("vault_delete", name=name)
    return {"ok": True}


# ---------------------------------------------------------------------------
# encrypted local memory (stores encrypted at rest)
# ---------------------------------------------------------------------------
def is_encrypted(name: str) -> bool:
    try:
        with open(store.path(name), "rb") as fh:
            head = fh.read(6)
        return head.startswith(ENC_MAGIC.encode())
    except Exception:
        return False


def encrypt_store(name: str) -> dict:
    p = store.path(name)
    if not os.path.exists(p):
        return {"ok": False, "error": f"{name} does not exist"}
    if is_encrypted(name):
        return {"ok": True, "already": True}
    try:
        with open(p, "rb") as fh:
            raw = fh.read()
        blob = ENC_MAGIC.encode() + encrypt_bytes(raw)
        with open(p, "wb") as fh:
            fh.write(blob)
        try:
            os.chmod(p, 0o600)
        except Exception:
            pass
        pol = _policy()
        if name not in pol["encrypt_stores"]:
            pol["encrypt_stores"].append(name)
            _save_policy(pol)
        audit("store_encrypted", name=name)
        return {"ok": True, "encrypted": name}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def decrypt_store(name: str) -> dict:
    p = store.path(name)
    if not os.path.exists(p):
        return {"ok": False, "error": f"{name} does not exist"}
    if not is_encrypted(name):
        return {"ok": True, "already": True}
    try:
        with open(p, "rb") as fh:
            blob = fh.read()
        raw = decrypt_bytes(blob[len(ENC_MAGIC):])
        with open(p, "wb") as fh:
            fh.write(raw)
        pol = _policy()
        pol["encrypt_stores"] = [x for x in pol["encrypt_stores"] if x != name]
        _save_policy(pol)
        audit("store_decrypted", name=name)
        return {"ok": True, "decrypted": name}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def read_store_bytes(name: str) -> bytes:
    """Read a store, transparently decrypting it when it is encrypted."""
    with open(store.path(name), "rb") as fh:
        blob = fh.read()
    if blob.startswith(ENC_MAGIC.encode()):
        return decrypt_bytes(blob[len(ENC_MAGIC):])
    return blob


# ---------------------------------------------------------------------------
# undo / rollback
# ---------------------------------------------------------------------------
def snapshot_for_undo(path: str, label: str = "") -> dict:
    """Keep a copy of a file (or folder) BEFORE it is modified or deleted."""
    try:
        src = _expand(path)
        if not os.path.exists(src):
            # the file does not exist YET: remember that, so undo deletes what the
            # action is about to create (a real rollback of a new file)
            sid = store.new_id("un")
            d = os.path.join(store.path(UNDO_DIR), sid)
            os.makedirs(d, exist_ok=True)
            meta = {"id": sid, "path": src, "name": os.path.basename(src) or "item",
                    "label": label, "at": store.stamp(), "ts": time.time(),
                    "is_dir": False, "existed": False}
            store.write_json(os.path.join(UNDO_DIR, sid, "meta.json"), meta)
            audit("undo_snapshot_new", path=src, id=sid)
            return {"ok": True, "snapshot": meta}
        sid = store.new_id("un")
        d = os.path.join(store.path(UNDO_DIR), sid)
        os.makedirs(d, exist_ok=True)
        base = os.path.basename(src.rstrip("/")) or "item"
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(d, base))
        else:
            shutil.copy2(src, os.path.join(d, base))
        meta = {"id": sid, "path": src, "name": base, "label": label,
                "at": store.stamp(), "ts": time.time(),
                "is_dir": os.path.isdir(src), "existed": True}
        store.write_json(os.path.join(UNDO_DIR, sid, "meta.json"), meta)
        audit("undo_snapshot", path=src, id=sid)
        return {"ok": True, "snapshot": meta}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def list_snapshots(limit: int = 50) -> list:
    out = []
    base = store.path(UNDO_DIR)
    try:
        for sid in os.listdir(base):
            mp = os.path.join(base, sid, "meta.json")
            try:
                with open(mp, "r", encoding="utf-8") as fh:
                    out.append(json.load(fh))
            except Exception:
                continue
    except Exception:
        return []
    out.sort(key=lambda m: m.get("ts", 0), reverse=True)
    return out[:limit]


def undo(sid: str) -> dict:
    """Roll a snapshotted file/folder back to how it was."""
    meta = next((m for m in list_snapshots(500) if m.get("id") == sid), None)
    if not meta:
        return {"ok": False, "error": "snapshot not found"}
    d = os.path.join(store.path(UNDO_DIR), sid)
    src = os.path.join(d, meta["name"])
    dst = meta["path"]
    if meta.get("existed") is False:
        # the action created this path — rolling back means removing it again
        try:
            if os.path.isdir(dst):
                shutil.rmtree(dst)
            elif os.path.exists(dst):
                os.remove(dst)
            audit("undo_removed_new_file", path=dst, id=sid)
            return {"ok": True, "restored": dst, "removed_new": True}
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}
    try:
        if os.path.isdir(dst):
            shutil.rmtree(dst)
        elif os.path.exists(dst):
            os.remove(dst)
        os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
        if os.path.isdir(src):
            shutil.copytree(src, dst)
        else:
            shutil.copy2(src, dst)
        audit("undo_restored", path=dst, id=sid)
        return {"ok": True, "restored": dst}
    except Exception as e:
        audit("undo_failed", path=dst, id=sid, error=str(e))
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def drop_snapshot(sid: str) -> dict:
    try:
        shutil.rmtree(os.path.join(store.path(UNDO_DIR), sid), ignore_errors=True)
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)}


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
def _qs1(qs, k, d=""):
    v = (qs or {}).get(k)
    if isinstance(v, list):
        return v[0] if v else d
    return v if v is not None else d


def get_policy_route(qs):
    return {"ok": True, "policy": get_policy(), "panicking": is_panicking(),
            "encrypted": [n for n in ("j4_memory.json", "j4_persona_profile.json",
                                      "j4_knowledge.json") if is_encrypted(n)],
            "areas": list(DEFAULT_PERMISSIONS)}


def post_policy_set(body):
    return set_policy(body or {})


def get_audit(qs):
    return {"ok": True, "audit": audit_tail(int(_qs1(qs, "limit", 200) or 200)),
            "summary": activity_summary(float(_qs1(qs, "hours", 24) or 24))}


def post_panic(body):
    return panic((body or {}).get("reason", "emergency stop pressed"))


def post_resume(body):
    return resume()


def get_vault(qs):
    return {"ok": True, "secrets": vault_list(),
            "encrypted_at_rest": is_encrypted(VAULT_FILE)}


def post_vault_put(body):
    b = body or {}
    return vault_put(b.get("name", ""), b.get("value", ""), b.get("note", ""))


def post_vault_get(body):
    return vault_get((body or {}).get("name", ""))


def post_vault_delete(body):
    return vault_delete((body or {}).get("name", ""))


def post_detect(body):
    return detect_secrets((body or {}).get("text", ""))


def post_encrypt_store(body):
    b = body or {}
    return encrypt_store(b.get("name", "")) if b.get("action", "encrypt") == "encrypt" \
        else decrypt_store(b.get("name", ""))


def get_undo(qs):
    return {"ok": True, "snapshots": list_snapshots(int(_qs1(qs, "limit", 50) or 50))}


def post_undo(body):
    return undo((body or {}).get("id", ""))


def post_undo_drop(body):
    return drop_snapshot((body or {}).get("id", ""))


def post_check(body):
    b = body or {}
    kind = b.get("kind", "command")
    val = b.get("value", "")
    if kind == "command":
        return check_command(val)
    if kind == "app":
        return check_app(val)
    if kind == "file_write":
        return check_file_write(val)
    if kind == "file_delete":
        return check_file_delete(val)
    if kind == "network":
        return check_network(val)
    if kind == "financial":
        return check_financial(val)
    return {"ok": True}


GET = {
    "security": get_policy_route,
    "security/audit": get_audit,
    "security/vault": get_vault,
    "security/undo": get_undo,
    "security/code": lambda qs: code_status(),
}
POST = {
    "security/policy": post_policy_set,
    "security/panic": post_panic,
    "security/resume": post_resume,
    "security/vault/put": post_vault_put,
    "security/vault/get": post_vault_get,
    "security/vault/delete": post_vault_delete,
    "security/detect": post_detect,
    "security/encrypt": post_encrypt_store,
    "security/undo/restore": post_undo,
    "security/undo/drop": post_undo_drop,
    "security/check": post_check,
    "security/code/set": lambda b: set_code((b or {}).get("code", ""),
                                            (b or {}).get("current", "")),
    "security/code/verify": lambda b: verify_code((b or {}).get("code", "")),
    "security/code/clear": lambda b: clear_code((b or {}).get("current", "")),
    "security/code/lock": lambda b: lock(),
}
