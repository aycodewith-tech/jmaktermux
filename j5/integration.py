"""
j4/integration.py — Web Apps: Integrations & Connectivity
=========================================================

Feature 13.  Users and the agent can **build, import, add, edit and delete** the
web apps JMAK5 may talk to.

  * a **catalogue** of ready-made entries (GitHub, Slack, Notion, Google Drive,
    Trello, Stripe, Home Assistant, n8n, OpenAI, OpenWeather…) that can be
    imported with one click and then edited,
  * **build your own**: name, base URL, auth style, default headers —
    stored as JSON the user can also import/export,
  * **credentials are never stored in this file**: tokens go to the encrypted
    vault in j4/security.py and are only read at request time,
  * **test** any integration with one call and see the real HTTP status,
  * the AI agent can *connect to* them two ways: through a workflow's
    ``action.integration`` node, and directly through the ``integrations`` tool
    text that is injected into its prompt.

Storage: ``j4_integrations.json`` (no secrets — those live in the vault).
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

from . import store

INT_FILE = "j4_integrations.json"
_LOCK = __import__("threading").RLock()

# ---------------------------------------------------------------------------
# catalogue — one click to add, fully editable afterwards
# ---------------------------------------------------------------------------
CATALOG = [
    {"key": "github", "name": "GitHub", "kind": "api",
     "base_url": "https://api.github.com", "auth": "bearer", "test_path": "/user",
     "desc": "Repositories, issues, pull requests and actions.",
     "docs": "https://docs.github.com/rest"},
    {"key": "slack", "name": "Slack", "kind": "webhook",
     "base_url": "https://slack.com/api", "auth": "bearer", "test_path": "/api.test",
     "desc": "Send messages and read channels.",
     "docs": "https://api.slack.com/methods"},
    {"key": "notion", "name": "Notion", "kind": "api",
     "base_url": "https://api.notion.com/v1", "auth": "bearer", "test_path": "/users/me",
     "desc": "Databases, pages and blocks.",
     "docs": "https://developers.notion.com"},
    {"key": "google_drive", "name": "Google Drive", "kind": "api",
     "base_url": "https://www.googleapis.com/drive/v3", "auth": "bearer",
     "test_path": "/about", "desc": "Files and folders in Drive.",
     "docs": "https://developers.google.com/drive/api"},
    {"key": "trello", "name": "Trello", "kind": "api",
     "base_url": "https://api.trello.com/1", "auth": "query", "test_path": "/members/me",
     "desc": "Boards, lists and cards.", "docs": "https://developer.atlassian.com/cloud/trello/"},
    {"key": "stripe", "name": "Stripe", "kind": "api",
     "base_url": "https://api.stripe.com/v1", "auth": "bearer", "test_path": "/balance",
     "desc": "Payments, customers and subscriptions. ⚠ moves money — keep "
             "the financial confirmation policy ON.",
     "docs": "https://stripe.com/docs/api"},
    {"key": "home_assistant", "name": "Home Assistant", "kind": "local",
     "base_url": "http://homeassistant.local:8123/api", "auth": "bearer",
     "test_path": "/", "desc": "Smart-home devices on your own network.",
     "docs": "https://developers.home-assistant.io/docs/api/rest/"},
    {"key": "n8n", "name": "n8n", "kind": "local",
     "base_url": "http://localhost:5678/api/v1", "auth": "bearer",
     "test_path": "/workflows", "desc": "Trigger n8n workflows.",
     "docs": "https://docs.n8n.io/api/"},
    {"key": "openai", "name": "OpenAI API", "kind": "api",
     "base_url": "https://api.openai.com/v1", "auth": "bearer", "test_path": "/models",
     "desc": "Models, files and assistants.",
     "docs": "https://platform.openai.com/docs/api-reference"},
    {"key": "openweather", "name": "OpenWeather", "kind": "api",
     "base_url": "https://api.openweathermap.org/data/2.5", "auth": "query",
     "test_path": "/weather?q=London", "desc": "Weather for any city.",
     "docs": "https://openweathermap.org/api"},
    {"key": "custom_webhook", "name": "Custom webhook", "kind": "webhook",
     "base_url": "https://example.com/hook", "auth": "none", "test_path": "",
     "desc": "POST JSON to any URL you control.", "docs": ""},
]


# ---------------------------------------------------------------------------
# storage
# ---------------------------------------------------------------------------
def _all() -> dict:
    d = store.read_json(INT_FILE, None)
    if not isinstance(d, dict):
        d = {}
    if not isinstance(d.get("integrations"), list):
        d["integrations"] = []
    return d


def _save(d: dict) -> bool:
    return store.write_json(INT_FILE, d)


def _clean(raw: dict, existing: dict = None) -> dict:
    e = dict(existing or {})
    e["name"] = " ".join(str(raw.get("name") or e.get("name") or "Untitled app").split())[:80]
    e["base_url"] = str(raw.get("base_url") or e.get("base_url") or "").strip()[:400]
    e["kind"] = str(raw.get("kind") or e.get("kind") or "api")[:30]
    e["desc"] = str(raw.get("desc") or e.get("desc") or "")[:400]
    e["docs"] = str(raw.get("docs") or e.get("docs") or "")[:300]
    e["auth"] = str(raw.get("auth") or e.get("auth") or "none")[:20]
    e["test_path"] = str(raw.get("test_path") or e.get("test_path") or "")[:200]
    e["enabled"] = bool(raw.get("enabled", e.get("enabled", True)))
    hdrs = raw.get("headers", e.get("headers", {}))
    e["headers"] = hdrs if isinstance(hdrs, dict) else {}
    e["secret_name"] = str(raw.get("secret_name") or e.get("secret_name")
                           or ("webapp_" + e["name"].lower().replace(" ", "_")))[:80]
    e["category"] = str(raw.get("category") or e.get("category") or "general")[:40]
    if not e.get("id"):
        e["id"] = store.new_id("in")
        e["created"] = store.stamp()
    e.setdefault("created", store.stamp())
    e["updated"] = store.stamp()
    return e


def list_integrations() -> list:
    out = []
    for it in _all()["integrations"]:
        it = dict(it)
        it["has_secret"] = bool(_secret(it.get("secret_name", "")))
        out.append(it)
    return out


def get_integration(iid: str):
    for it in list_integrations():
        if it.get("id") == iid or it.get("name", "").lower() == str(iid).lower():
            return it
    return None


def save_integration(payload: dict, iid: str = "") -> dict:
    raw = payload or {}
    with _LOCK:
        d = _all()
        if iid:
            for i, it in enumerate(d["integrations"]):
                if it.get("id") == iid:
                    new = _clean(raw, existing=it)
                    new["id"] = iid
                    d["integrations"][i] = new
                    _save(d)
                    _store_secret(new, raw)
                    return {"ok": True, "integration": _public(new)}
            return {"ok": False, "error": "integration not found"}
        new = _clean(raw)
        d["integrations"].append(new)
        _save(d)
        _store_secret(new, raw)
        return {"ok": True, "integration": _public(new)}


def _public(it: dict) -> dict:
    out = dict(it)
    out["has_secret"] = bool(_secret(it.get("secret_name", "")))
    out.pop("secret", None)
    return out


def _store_secret(it: dict, raw: dict):
    """A plain `secret`/`token` field in the payload goes to the encrypted vault."""
    tok = raw.get("secret")
    if tok is None:
        tok = raw.get("token")
    if tok:
        try:
            from . import security
            security.vault_put(it.get("secret_name", ""), str(tok),
                               note=f"web app: {it.get('name')}")
        except Exception:
            pass


def _secret(name: str) -> str:
    if not name:
        return ""
    try:
        from . import security
        r = security.vault_get(name)
        return r.get("value", "") if r.get("ok") else ""
    except Exception:
        return ""


def delete_integration(iid: str) -> dict:
    with _LOCK:
        d = _all()
        n = len(d["integrations"])
        d["integrations"] = [it for it in d["integrations"] if it.get("id") != iid]
        if len(d["integrations"]) == n:
            return {"ok": False, "error": "integration not found"}
        _save(d)
        return {"ok": True, "deleted": iid}


def import_catalog(key: str, name: str = "") -> dict:
    pre = next((c for c in CATALOG if c["key"] == key), None)
    if not pre:
        return {"ok": False, "error": "unknown catalogue entry"}
    return save_integration({
        "name": name or pre["name"], "base_url": pre["base_url"], "kind": pre["kind"],
        "desc": pre["desc"], "docs": pre["docs"], "auth": pre["auth"],
        "test_path": pre["test_path"], "category": pre["key"]})


def import_json(payload) -> dict:
    """Import one or many integrations from a JSON blob / list."""
    if isinstance(payload, dict):
        items = payload.get("integrations") or [payload]
    else:
        items = payload
    if not isinstance(items, list):
        return {"ok": False, "error": "expected a list of integrations"}
    added = 0
    for it in items:
        if isinstance(it, dict) and it.get("name"):
            if save_integration(it).get("ok"):
                added += 1
    return {"ok": True, "added": added}


def export_all() -> dict:
    return {"ok": True, "integrations": [_public(i) for i in list_integrations()]}


# ---------------------------------------------------------------------------
# auth + requests
# ---------------------------------------------------------------------------
def auth_headers(it: dict) -> dict:
    """Headers for a call — the token comes from the vault, never the JSON file."""
    hdrs = dict(it.get("headers") or {})
    style = str(it.get("auth") or "none")
    tok = _secret(it.get("secret_name", ""))
    if style == "bearer" and tok:
        hdrs["Authorization"] = "Bearer " + tok
    elif style == "api_key" and tok:
        hdrs[it.get("header_name") or "X-API-Key"] = tok
    elif style == "basic" and tok:
        import base64
        hdrs["Authorization"] = "Basic " + base64.b64encode(tok.encode()).decode()
    return hdrs


def _request(url: str, method: str = "GET", headers=None, body=None, timeout: int = 25):
    try:
        from . import security
        v = security.check_network(url)
        if not v.get("ok", True):
            return {"ok": False, "error": v.get("reason", "blocked by the network policy")}
    except Exception:
        pass
    data = None
    hdrs = {"User-Agent": "JMAK5/4.0", "Accept": "application/json"}
    hdrs.update(headers or {})
    if body not in (None, ""):
        if isinstance(body, (dict, list)):
            body = json.dumps(body)
        data = str(body).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    try:
        req = urllib.request.Request(url, data=data, headers=hdrs,
                                     method=(method or "GET").upper())
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read(200000).decode("utf-8", errors="replace")
            return {"ok": r.status < 400, "status": r.status, "body": raw[:200000]}
    except urllib.error.HTTPError as e:
        try:
            body = e.read(4000).decode("utf-8", errors="replace")
        except Exception:
            body = ""
        return {"ok": False, "status": e.code, "error": f"HTTP {e.code}", "body": body}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def test_integration(iid: str) -> dict:
    it = get_integration(iid)
    if not it:
        return {"ok": False, "error": "integration not found"}
    path = str(it.get("test_path") or "")
    url = str(it.get("base_url") or "").rstrip("/") + path
    if it.get("auth") == "query":
        tok = _secret(it.get("secret_name", ""))
        if tok:
            url += ("&" if "?" in url else "?") + "key=" + tok
    res = _request(url, "GET", auth_headers(it))
    return {"ok": bool(res.get("ok")), "url": url, "status": res.get("status"),
            "error": res.get("error", ""), "preview": str(res.get("body", ""))[:400]}


def call_integration(iid: str, path: str = "/", method: str = "GET",
                     body=None) -> dict:
    it = get_integration(iid)
    if not it:
        return {"ok": False, "error": "integration not found"}
    if not it.get("enabled", True):
        return {"ok": False, "error": "integration is disabled"}
    url = str(it.get("base_url") or "").rstrip("/") + "/" + str(path or "").lstrip("/")
    headers = auth_headers(it)
    if it.get("auth") == "query":
        tok = _secret(it.get("secret_name", ""))
        if tok:
            url += ("&" if "?" in url else "?") + "key=" + tok
    return _request(url, method, headers, body)


def integrations_prompt() -> str:
    """Injected into the agent prompt: the web apps it may connect to."""
    items = [i for i in list_integrations() if i.get("enabled", True)]
    if not items:
        return ""
    lines = ["# Connected web apps (you may use these)"]
    for it in items:
        lines.append(f"- {it.get('name')} — base URL {it.get('base_url')} "
                     f"(auth: {it.get('auth')}"
                     f"{', credential stored' if it.get('has_secret') else ', no credential'})"
                     f" — {it.get('desc', '')[:100]}")
    lines.append("Call them with an HTTP tool, or with an `action.integration` node in a "
                 "workflow. Never print a credential.")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
def _qs1(qs, k, d=""):
    v = (qs or {}).get(k)
    if isinstance(v, list):
        return v[0] if v else d
    return v if v is not None else d


def get_list(qs):
    return {"ok": True, "integrations": list_integrations(),
            "catalog": CATALOG, "prompt": integrations_prompt()}


def get_one(qs):
    it = get_integration(_qs1(qs, "id"))
    return {"ok": bool(it), "integration": it} if it else {"ok": False, "error": "not found"}


def get_export(qs):
    return export_all()


def post_save(body):
    b = body or {}
    return save_integration(b, b.get("id", ""))


def post_delete(body):
    return delete_integration((body or {}).get("id", ""))


def post_import_catalog(body):
    b = body or {}
    return import_catalog(b.get("key", ""), b.get("name", ""))


def post_import_json(body):
    b = body or {}
    return import_json(b.get("integrations", b))


def post_test(body):
    return test_integration((body or {}).get("id", ""))


def post_call(body):
    b = body or {}
    return call_integration(b.get("id", ""), b.get("path", "/"),
                            b.get("method", "GET"), b.get("body"))


GET = {
    "integrations": get_list,
    "integrations/one": get_one,
    "integrations/export": get_export,
}
POST = {
    "integrations/save": post_save,
    "integrations/delete": post_delete,
    "integrations/import": post_import_catalog,
    "integrations/import/json": post_import_json,
    "integrations/test": post_test,
    "integrations/call": post_call,
}
