"""
j4/appstore.py — the JMAK App Store
===================================

JMAK5's "Web apps" panel was a list of *remote API endpoints* (GitHub, Slack…).
JMAK5 turns it into an **App Store**: a place where

  * JMAK **builds** a web app / PWA from a description and installs it,
  * the user **imports** one — a single ``.html`` file, or a whole folder of
    files (relative paths preserved),
  * installed apps are **served by the app itself** at ``/apps/<slug>/`` so they
    run inside the JMAK window or in Safari, and can be installed as a PWA,
  * the agent can **use** them: every installed app is listed in its prompt
    with its URL and what it is for, and it can open or fetch them.

Storage: ``j4_appstore.json`` (metadata) + ``~/.jmakX/apps/<slug>/`` (files).
Third-party paths are sanitised: no ``..``, no absolute paths, no symlinks.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import threading
import time

from . import store

APPS_FILE = "j4_appstore.json"
_LOCK = threading.RLock()
_CONTEXT = {}

MAX_FILES = 400
MAX_FILE_BYTES = 4_000_000
ALLOWED_EXT = {".html", ".htm", ".css", ".js", ".mjs", ".json", ".svg", ".png",
               ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".txt", ".md", ".wasm",
               ".map", ".woff", ".woff2", ".ttf", ".mp3", ".ogg", ".wav"}


# ---------------------------------------------------------------------------
# storage
# ---------------------------------------------------------------------------
def apps_root() -> str:
    d = os.path.join(store.home(), "apps")
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        pass
    return d


def _doc() -> dict:
    d = store.read_json(APPS_FILE, None)
    if not isinstance(d, dict):
        d = {}
    if not isinstance(d.get("apps"), list):
        d["apps"] = []
    return d


def _save(d: dict) -> bool:
    d["updated"] = store.stamp()
    return store.write_json(APPS_FILE, d)


def _slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")
    return (s or "app")[:48]


# ---------------------------------------------------------------------------
# install
# ---------------------------------------------------------------------------
def _clean_rel(path: str) -> str:
    """A safe relative path inside an app folder (or '' when invalid)."""
    p = str(path or "").replace("\\", "/").strip()
    p = p.lstrip("/")
    while p.startswith("./"):
        p = p[2:]
    if not p or ".." in p.split("/") or "\x00" in p:
        return ""
    parts = [x for x in p.split("/") if x not in ("", ".")]
    if not parts or any(x.startswith(".") for x in parts):
        return ""
    return "/".join(parts)


def _app_dir(slug: str) -> str:
    return os.path.join(apps_root(), slug)


def _find_app(aid: str):
    for a in _doc()["apps"]:
        if a.get("id") == aid or a.get("slug") == aid:
            return a
    return None


def _unique_slug(base: str) -> str:
    taken = {a.get("slug") for a in _doc()["apps"]}
    slug, i = base, 2
    while slug in taken:
        slug = f"{base}-{i}"
        i += 1
    return slug


def _write_files(slug: str, files: list) -> tuple:
    """Write an app's files.  Returns (written, skipped)."""
    root = _app_dir(slug)
    os.makedirs(root, exist_ok=True)
    written, skipped = [], []
    for i, f in enumerate(files or []):
        if i >= MAX_FILES:
            skipped.append("too many files")
            break
        rel = _clean_rel((f or {}).get("path", ""))
        content = (f or {}).get("content", "")
        if not rel:
            skipped.append(f"bad path: {(f or {}).get('path')!r}")
            continue
        ext = os.path.splitext(rel)[1].lower()
        if ext and ext not in ALLOWED_EXT:
            skipped.append(f"{rel} (type {ext} not allowed)")
            continue
        data = content
        if isinstance(content, str) and content.startswith("data:") and ";base64," in content:
            import base64
            try:
                data = base64.b64decode(content.split(";base64,", 1)[1])
            except Exception:
                skipped.append(f"{rel} (bad base64)")
                continue
        if isinstance(data, str):
            if len(data.encode("utf-8", "ignore")) > MAX_FILE_BYTES:
                skipped.append(f"{rel} (too big)")
                continue
            out = os.path.join(root, rel)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with open(out, "w", encoding="utf-8") as fh:
                fh.write(data)
        else:
            if len(data) > MAX_FILE_BYTES:
                skipped.append(f"{rel} (too big)")
                continue
            out = os.path.join(root, rel)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with open(out, "wb") as fh:
                fh.write(data)
        written.append(rel)
    return written, skipped


def _entry_for(files: list) -> str:
    names = [(_clean_rel((f or {}).get("path", "")) or "") for f in (files or [])]
    for want in ("index.html", "index.htm", "app.html", "main.html"):
        if want in names:
            return want
    for n in names:
        if n.lower().endswith((".html", ".htm")):
            return n
    return names[0] if names else "index.html"


def _dir_size(path: str) -> int:
    total = 0
    for root, _, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except Exception:
                pass
    return total


def _register(name, slug, files, written, description, kind, entry, source) -> dict:
    rec = {"id": store.new_id("app"), "name": name, "slug": slug,
           "description": description, "kind": kind, "entry": entry,
           "files": written, "file_count": len(written),
           "size": _dir_size(_app_dir(slug)),
           "url": "/apps/" + slug + "/" + entry,
           "base": "/apps/" + slug + "/",
           "created": store.stamp(), "installed_from": source,
           "enabled": True}
    with _LOCK:
        d = _doc()
        d["apps"].append(rec)
        _save(d)
    store.to_journal("app_installed", detail=f"{name} ({kind}) → {rec['url']}")
    return rec


def install_html(name: str, html: str, description: str = "") -> dict:
    """Install a single self-contained .html file."""
    html = str(html or "")
    if len(html.strip()) < 20:
        return {"ok": False, "error": "the html file is empty"}
    name = " ".join(str(name or "").split())[:80] or "Untitled app"
    slug = _unique_slug(_slug(name))
    files = [{"path": "index.html", "content": html}]
    written, skipped = _write_files(slug, files)
    if not written:
        return {"ok": False, "error": "nothing was written", "skipped": skipped}
    pwa = _add_pwa_files(slug, name, description)
    written += pwa
    return {"ok": True, "app": _register(name, slug, files, written, description,
                                         "html", "index.html", "html-upload")}


def install_folder(name: str, files: list, description: str = "") -> dict:
    """Install a folder of files (paths relative to the folder)."""
    if not isinstance(files, list) or not files:
        return {"ok": False, "error": "no files were given"}
    name = " ".join(str(name or "").split())[:80] or "Untitled app"
    slug = _unique_slug(_slug(name))
    entry = _entry_for(files)
    written, skipped = _write_files(slug, files)
    if not written:
        return {"ok": False, "error": "nothing was written", "skipped": skipped}
    if not any(w.lower().endswith((".html", ".htm")) for w in written):
        skipped.append("no .html entry point found — the app has no page to open")
    pwa = _add_pwa_files(slug, name, description)
    written += pwa
    kind = "pwa" if entry.lower().endswith(".html") else "folder"
    return {"ok": True, "app": _register(name, slug, files, written, description,
                                         kind, entry, "folder-upload"),
            "skipped": skipped}


# ---------------------------------------------------------------------------
# PWA scaffold — manifest + service worker + icon
# ---------------------------------------------------------------------------
ICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
  <rect width="512" height="512" rx="112" fill="#111827"/>
  <circle cx="256" cy="256" r="150" fill="none" stroke="#4d6bfe" stroke-width="26"/>
  <path d="M196 336V176h44v160zM272 336V176h44l0 66 44-66h52l-58 80 60 80h-54l-44-64v64z"
        fill="#e5e7eb"/>
</svg>"""


def _add_pwa_files(slug: str, name: str, description: str) -> list:
    """Write manifest.webmanifest + sw.js + icon.svg so it installs as a PWA."""
    root = _app_dir(slug)
    try:
        os.makedirs(root, exist_ok=True)
    except Exception:
        return []
    manifest = {
        "name": name, "short_name": name[:12], "start_url": "./index.html",
        "display": "standalone", "background_color": "#0f172a",
        "theme_color": "#0f172a", "description": description or "",
        "icons": [{"src": "icon.svg", "sizes": "any", "type": "image/svg+xml",
                   "purpose": "any maskable"}],
    }
    out = []
    try:
        with open(os.path.join(root, "manifest.webmanifest"), "w",
                  encoding="utf-8") as fh:
            json.dump(manifest, fh, indent=2)
        out.append("manifest.webmanifest")
        with open(os.path.join(root, "icon.svg"), "w", encoding="utf-8") as fh:
            fh.write(ICON_SVG)
        out.append("icon.svg")
        with open(os.path.join(root, "sw.js"), "w", encoding="utf-8") as fh:
            fh.write("const C='jmaktermux-' + self.registration.scope;\n"
                     "self.addEventListener('install', e => self.skipWaiting());\n"
                     "self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));\n"
                     "self.addEventListener('fetch', e => {\n"
                     "  e.respondWith(caches.open(C).then(async c => {\n"
                     "    const hit = await c.match(e.request);\n"
                     "    if (hit) return hit;\n"
                     "    try { const r = await fetch(e.request);\n"
                     "      if (e.request.method === 'GET' && r.status === 200)\n"
                     "        c.put(e.request, r.clone()); return r; }\n"
                     "    catch (err) { return hit || Response.error(); }\n"
                     "  }));\n"
                     "});\n")
        out.append("sw.js")
    except Exception:
        pass
    return out


def build_app(name: str, description: str = "", html: str = "") -> dict:
    """Build a PWA.  With ``html`` it installs that page; without it, JMAK
    scaffolds a working app shell (manifest + service worker + install button)
    around the description."""
    name = " ".join(str(name or "").split())[:80]
    if not name:
        return {"ok": False, "error": "give the app a name"}
    if not str(html or "").strip():
        html = scaffold_html(name, description)
    return install_html(name, html, description)


def scaffold_html(name: str, description: str = "") -> str:
    """A real, working PWA shell: installable, offline-capable, no dependencies."""
    desc = description or "Built with JMAK App Studio"
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{name}</title>
<link rel="manifest" href="manifest.webmanifest">
<meta name="theme-color" content="#0f172a">
<link rel="icon" href="icon.svg">
<link rel="apple-touch-icon" href="icon.svg">
<style>
  :root {{ color-scheme: dark; }}
  * {{ box-sizing: border-box; }}
  body {{ margin:0; font:15px/1.5 -apple-system,BlinkMacSystemFont,'SF Pro Text',sans-serif;
         background:#0f172a; color:#e5e7eb; display:flex; min-height:100vh;
         align-items:center; justify-content:center; padding:24px; }}
  main {{ width:100%; max-width:560px; background:#1e293b; border:1px solid #334155;
          border-radius:16px; padding:22px; }}
  h1 {{ margin:0 0 4px; font-size:20px; }}
  p.sub {{ margin:0 0 16px; color:#94a3b8; font-size:13px; }}
  textarea {{ width:100%; min-height:150px; background:#0f172a; color:#e5e7eb;
              border:1px solid #334155; border-radius:10px; padding:10px; font-size:14px; }}
  button {{ margin-top:12px; background:#4d6bfe; color:#fff; border:0; border-radius:10px;
            padding:9px 16px; font-size:14px; cursor:pointer; }}
  button.ghost {{ background:#334155; }}
  .row {{ display:flex; gap:8px; margin-top:10px; }}
  ul {{ margin:12px 0 0; padding-left:18px; }}
</style></head>
<body><main>
  <h1>{name}</h1>
  <p class="sub">{desc}</p>
  <textarea id="note" placeholder="Write something — it is saved on this Mac and works offline."></textarea>
  <div class="row">
    <button id="add">Add</button>
    <button class="ghost" id="install">Install</button>
    <button class="ghost" id="clear">Clear</button>
  </div>
  <ul id="list"></ul>
</main>
<script>
const KEY = 'jmak-app-{_slug(name)}';
const load = () => {{ try {{ return JSON.parse(localStorage.getItem(KEY) || '[]'); }} catch(e) {{ return []; }} }};
const save = (a) => localStorage.setItem(KEY, JSON.stringify(a));
function paint() {{
  const ul = document.getElementById('list'); ul.innerHTML = '';
  load().forEach((t, i) => {{
    const li = document.createElement('li');
    li.textContent = t + '  ';
    const b = document.createElement('button'); b.textContent = 'x'; b.className = 'ghost';
    b.style.padding = '1px 8px'; b.style.marginLeft = '6px';
    b.onclick = () => {{ const a = load(); a.splice(i,1); save(a); paint(); }};
    li.appendChild(b); ul.appendChild(li);
  }});
}}
document.getElementById('add').onclick = () => {{
  const el = document.getElementById('note'); const v = el.value.trim();
  if (!v) return; const a = load(); a.push(v); save(a); el.value = ''; paint();
}};
document.getElementById('clear').onclick = () => {{ save([]); paint(); }};
let deferred = null;
window.addEventListener('beforeinstallprompt', (e) => {{ e.preventDefault(); deferred = e; }});
document.getElementById('install').onclick = async () => {{
  if (deferred) {{ deferred.prompt(); deferred = null; }}
  else alert('Use your browser menu ▸ Add to Dock / Install app');
}};
if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(()=>{{}});
paint();
</script></body></html>
"""


# ---------------------------------------------------------------------------
# read / delete / list
# ---------------------------------------------------------------------------
def list_apps() -> list:
    out = sorted(_doc()["apps"], key=lambda a: a.get("created", ""), reverse=True)
    return out


def get_app(aid: str):
    return _find_app(aid)


def delete_app(aid: str) -> dict:
    a = _find_app(aid)
    if not a:
        return {"ok": False, "error": "app not found"}
    slug = a.get("slug", "")
    d = _doc()
    d["apps"] = [x for x in d["apps"] if x.get("id") != a.get("id")]
    _save(d)
    target = _app_dir(slug)
    # only ever remove a directory that lives directly under the apps root
    if slug and os.path.commonpath([os.path.abspath(target),
                                    os.path.abspath(apps_root())]) == \
            os.path.abspath(apps_root()) and os.path.isdir(target):
        shutil.rmtree(target, ignore_errors=True)
    store.to_journal("app_deleted", detail=a.get("name", slug))
    return {"ok": True, "deleted": a.get("name"), "slug": slug}


def read_app_file(aid: str, rel: str) -> dict:
    a = _find_app(aid)
    if not a:
        return {"ok": False, "error": "app not found"}
    rel = _clean_rel(rel)
    if not rel:
        return {"ok": False, "error": "bad path"}
    fp = os.path.join(_app_dir(a["slug"]), rel)
    if not os.path.isfile(fp):
        return {"ok": False, "error": "file not found"}
    with open(fp, "r", encoding="utf-8", errors="replace") as fh:
        return {"ok": True, "path": rel, "text": fh.read()[:400000]}


def apps_prompt() -> str:
    """Injected into the agent prompt: the apps JMAK can actually use."""
    apps = [a for a in _doc()["apps"] if a.get("enabled", True)]
    if not apps:
        return ""
    lines = ["# Installed web apps (the JMAK App Store)",
             "These apps are installed on this Mac and served by JMAK itself. "
             "Open one with the browser at its URL, or fetch it to read it."]
    for a in apps[:20]:
        lines.append(f"- {a.get('name')} — {a.get('url')}"
                     + (f" — {a.get('description')}" if a.get("description") else ""))
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# boot / HTTP
# ---------------------------------------------------------------------------
def boot(context: dict = None) -> str:
    _CONTEXT.update(context or {})
    return f"{len(_doc()['apps'])} app(s) installed"


def _qs1(qs, k, d=""):
    v = (qs or {}).get(k)
    if isinstance(v, list):
        return v[0] if v else d
    return v if v is not None else d


def get_apps(qs):
    apps = list_apps()
    return {"ok": True, "apps": apps, "count": len(apps),
            "root": apps_root(), "prompt": apps_prompt()}


def get_app_one(qs):
    a = get_app(_qs1(qs, "id"))
    return {"ok": bool(a), "app": a} if a else {"ok": False, "error": "app not found"}


def get_app_file(qs):
    return read_app_file(_qs1(qs, "id"), _qs1(qs, "path"))


def post_install_html(body):
    b = body or {}
    return install_html(b.get("name", ""), b.get("html", ""), b.get("description", ""))


def post_install_folder(body):
    b = body or {}
    return install_folder(b.get("name", ""), b.get("files") or [], b.get("description", ""))


def post_build(body):
    b = body or {}
    html = b.get("html", "")
    if not html and b.get("ai"):
        # ask the app's model to write the page; falls back to the scaffold
        try:
            runner = (_CONTEXT or {}).get("run_agent")
            if callable(runner):
                prompt = ("Write ONE self-contained index.html for a web app called "
                          f"'{b.get('name','app')}'. Purpose: {b.get('description','')}. "
                          "Rules: a single HTML file, inline CSS and JS, no external "
                          "requests, dark UI, mobile friendly. Reply with the HTML only.")
                ok, out = runner(prompt, "Coder")
                if ok and "<html" in str(out).lower():
                    html = str(out)[str(out).lower().index("<html"):]
        except Exception:
            html = ""
    return build_app(b.get("name", ""), b.get("description", ""), html)


def post_delete(body):
    return delete_app((body or {}).get("id", ""))


def post_toggle(body):
    b = body or {}
    a = get_app(b.get("id", ""))
    if not a:
        return {"ok": False, "error": "app not found"}
    d = _doc()
    for x in d["apps"]:
        if x.get("id") == a["id"]:
            x["enabled"] = bool(b.get("enabled", not x.get("enabled", True)))
            _save(d)
            return {"ok": True, "app": x}
    return {"ok": False, "error": "app not found"}


def post_scaffold(body):
    b = body or {}
    return {"ok": True, "html": scaffold_html(b.get("name", "App"),
                                              b.get("description", ""))}


GET = {
    "appstore": get_apps,
    "appstore/one": get_app_one,
    "appstore/file": get_app_file,
}
POST = {
    "appstore/install": post_install_html,
    "appstore/install/folder": post_install_folder,
    "appstore/build": post_build,
    "appstore/delete": post_delete,
    "appstore/toggle": post_toggle,
    "appstore/scaffold": post_scaffold,
}
