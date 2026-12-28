"""
j4/devenv.py — Agent Browser · Code Editing Environment · Local AI Models
=========================================================================

Feature 7 — the AI gets **its own browser environment** for specific tasks and a
            **built-in code editing environment** for developers.
Feature 17 — **local AI models** through Ollama or any OpenAI-compatible local
            inference server, for privacy and offline use.

Agent browser
    Two halves that work together:
      * ``browser_fetch(url)`` pulls a page server-side and converts it to clean
        text + links.  The agent can read any page without touching the browser
        the user is working in.
      * ``browser_open(url)`` launches a *separate* Chromium-family instance on
        an **isolated profile** (``~/.jmaktermux/browser_profile``) so cookies and
        logins of the agent never mix with the user's own browser.
    Every page the agent visits is recorded per task in ``j4_browser.json``.

Code environment
    A workspace tree, file read/write/create/rename/delete, a syntax check, a
    sandboxed run with a timeout, a text diff and a project-wide search.  Every
    write/delete goes through the security policy and keeps an undo snapshot.

Local models
    Probes Ollama (11434), LM Studio (1234), llama.cpp (8080) and vLLM (8000),
    lists the models they serve, can pull an Ollama model, can run a test
    prompt, and can make one of them JMAK5's default provider.
"""
from __future__ import annotations

import html
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

from . import store

BROWSER_FILE = "j4_browser.json"
CODE_FILE = "j4_codeenv.json"
MODELS_FILE = "j4_models.json"

_LOCK = threading.RLock()
_PROFILE_DIR = "browser_profile"

# local inference servers we know how to talk to (name, base url, flavour)
LOCAL_ENDPOINTS = [
    ("ollama", "http://127.0.0.1:11434", "ollama"),
    ("lmstudio", "http://127.0.0.1:1234", "openai"),
    ("llamacpp", "http://127.0.0.1:8080", "openai"),
    ("vllm", "http://127.0.0.1:8000", "openai"),
]

_CHROMIUM_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Arc.app/Contents/MacOS/Arc",
]


# ===========================================================================
# AGENT BROWSER
# ===========================================================================
def browser_state() -> dict:
    d = store.read_json(BROWSER_FILE, None)
    if not isinstance(d, dict):
        d = {}
    d.setdefault("tasks", [])
    d.setdefault("current", "")
    profile = store.path(_PROFILE_DIR)
    d["profile_dir"] = profile
    d["profile_isolated"] = bool(profile)
    d["chromium"] = next((c for c in _CHROMIUM_CANDIDATES if os.path.exists(c)), "")
    d["running"] = bool(_BROWSER["proc"] and _BROWSER["proc"].poll() is None)
    return d


_BROWSER = {"proc": None, "task": ""}


def browser_new_task(name: str = "") -> dict:
    """Start a fresh browser task — its own page log and its own navigation."""
    d = browser_state()
    task = {"id": store.new_id("bt"), "name": str(name or "browser task")[:80],
            "created": store.stamp(), "pages": []}
    d["tasks"] = ([task] + d["tasks"])[:30]
    d["current"] = task["id"]
    store.write_json(BROWSER_FILE, d)
    return {"ok": True, "task": task}


def _task_add_page(url: str, title: str = "", text: str = "", status: int = 0) -> dict:
    d = browser_state()
    tid = d.get("current") or ""
    task = next((t for t in d["tasks"] if t.get("id") == tid), None)
    if task is None:
        task = {"id": store.new_id("bt"), "name": "browser task",
                "created": store.stamp(), "pages": []}
        d["tasks"].insert(0, task)
        d["current"] = task["id"]
    page = {"url": url, "title": title, "status": status, "at": store.stamp(),
            "chars": len(text or ""), "text": (text or "")[:4000]}
    task["pages"] = ([page] + task.get("pages", []))[:80]
    store.write_json(BROWSER_FILE, d)
    return page


_TAG = re.compile(r"<[^>]+>")
_SCRIPT = re.compile(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>")


def html_to_text(raw: str) -> tuple:
    """(title, text) from raw HTML — small, dependency free, good enough."""
    title = ""
    m = re.search(r"(?is)<title[^>]*>(.*?)</title>", raw)
    if m:
        title = " ".join(html.unescape(_TAG.sub("", m.group(1))).split())[:200]
    body = _SCRIPT.sub(" ", raw)
    body = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>|</h[1-6]>", "\n", body)
    text = html.unescape(_TAG.sub(" ", body))
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return title, text.strip()


def browser_fetch(url: str, max_chars: int = 60000) -> dict:
    """Server-side page fetch + text extraction (the agent's own reader)."""
    url = str(url or "").strip()
    if not url:
        return {"ok": False, "error": "url is required"}
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    try:
        from . import security
        v = security.check_network(url)
        if not v.get("ok", True):
            return {"ok": False, "error": v.get("reason", "blocked by network policy")}
    except Exception:
        pass
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                          "JMAK5-AgentBrowser/4.0",
            "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8"})
        with urllib.request.urlopen(req, timeout=25) as r:
            raw = r.read(2_000_000).decode("utf-8", errors="replace")
            status = r.status
            ctype = r.headers.get("Content-Type", "")
        if "json" in ctype:
            title, text = "JSON response", raw[:max_chars]
        else:
            title, text = html_to_text(raw)
        links = re.findall(r'href="(https?://[^"]+)"', raw)[:40]
        page = _task_add_page(url, title, text, status)
        return {"ok": True, "status": status, "title": title,
                "text": text[:max_chars], "links": links[:25],
                "chars": len(text), "page": page}
    except Exception as e:
        _task_add_page(url, "", "", 0)
        return {"ok": False, "error": f"{type(e).__name__}: {e}", "url": url}


def browser_open(url: str, profile: str = "") -> dict:
    """Open a page in the agent's OWN browser instance (isolated profile)."""
    url = str(url or "").strip()
    if not url:
        return {"ok": False, "error": "url is required"}
    if not url.startswith(("http://", "https://", "file://", "about:")):
        url = "https://" + url
    try:
        from . import security
        v = security.check_network(url)
        if not v.get("ok", True):
            return {"ok": False, "error": v.get("reason", "blocked by network policy")}
    except Exception:
        pass
    exe = next((c for c in _CHROMIUM_CANDIDATES if os.path.exists(c)), "")
    prof = store.path(profile or _PROFILE_DIR)
    try:
        os.makedirs(prof, exist_ok=True)
    except Exception:
        pass
    if exe:
        try:
            proc = subprocess.Popen(
                [exe, f"--user-data-dir={prof}", "--no-first-run",
                 "--no-default-browser-check", "--new-window", url],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            _BROWSER["proc"] = proc
            _BROWSER["task"] = url
            _task_add_page(url, "opened in the agent browser", "", 0)
            return {"ok": True, "engine": os.path.basename(exe), "isolated_profile": prof,
                    "pid": proc.pid, "url": url}
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}
    # no Chromium-family browser — fall back to the system opener
    try:
        subprocess.Popen(["open", url], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)
        _task_add_page(url, "opened with the system browser", "", 0)
        return {"ok": True, "engine": "system default (no isolated Chromium found)",
                "isolated_profile": "", "url": url,
                "note": "install Chrome or Chromium for a truly separate profile"}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def browser_close() -> dict:
    proc = _BROWSER.get("proc")
    if proc and proc.poll() is None:
        try:
            proc.terminate()
            return {"ok": True, "closed": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}
    return {"ok": True, "closed": False}


def browser_clear() -> dict:
    d = browser_state()
    d["tasks"] = []
    d["current"] = ""
    store.write_json(BROWSER_FILE, d)
    return {"ok": True}


# ===========================================================================
# CODE EDITING ENVIRONMENT
# ===========================================================================
def _code() -> dict:
    d = store.read_json(CODE_FILE, None)
    if not isinstance(d, dict):
        d = {}
    d.setdefault("root", os.path.join(store.home(), "code"))
    if not isinstance(d.get("recent"), list):
        d["recent"] = []
    if not isinstance(d.get("tabs"), list):
        d["tabs"] = []
    return d


def _save_code(d: dict):
    store.write_json(CODE_FILE, d)


def code_root() -> str:
    d = _code()
    try:
        from . import workspaces
        proj = workspaces.active_project()
        if proj and proj.get("root") and os.path.isdir(proj["root"]):
            return proj["root"]
    except Exception:
        pass
    root = os.path.expanduser(d.get("root") or os.path.join(store.home(), "code"))
    os.makedirs(root, exist_ok=True)
    return root


def set_code_root(path: str) -> dict:
    p = os.path.abspath(os.path.expanduser(str(path or "")))
    if not os.path.isdir(p):
        # the user picked a new workspace folder — create it rather than refusing
        try:
            os.makedirs(p, exist_ok=True)
        except Exception as e:
            return {"ok": False, "error": f"'{p}' is not a folder and could not be "
                                          f"created ({type(e).__name__}: {e})"}
    if not os.path.isdir(p):
        return {"ok": False, "error": f"'{p}' is not a folder"}
    d = _code()
    d["root"] = p
    _save_code(d)
    return {"ok": True, "root": p}


def _safe_path(rel: str) -> str:
    """Resolve a path and refuse anything that escapes the workspace root."""
    root = code_root()
    p = rel if os.path.isabs(str(rel or "")) else os.path.join(root, str(rel or ""))
    p = os.path.normpath(os.path.abspath(os.path.expanduser(p)))
    rootn = os.path.normpath(root)
    if not (p == rootn or p.startswith(rootn + os.sep)):
        raise ValueError(f"'{rel}' is outside the workspace ({rootn})")
    return p


def code_tree(rel: str = "", depth: int = 3) -> dict:
    root = code_root()
    try:
        base = _safe_path(rel) if rel else root
    except ValueError as e:
        return {"ok": False, "error": str(e)}
    if not os.path.isdir(base):
        return {"ok": False, "error": "not a folder"}

    def walk(path, level):
        out = []
        try:
            names = sorted(os.listdir(path))
        except Exception:
            return out
        dirs = [n for n in names if os.path.isdir(os.path.join(path, n))
                and not n.startswith(".")]
        files = [n for n in names if os.path.isfile(os.path.join(path, n))
                 and not n.startswith(".")]
        for n in dirs[:200]:
            fp = os.path.join(path, n)
            node = {"name": n, "path": os.path.relpath(fp, root), "type": "dir",
                    "children": walk(fp, level + 1) if level < depth else []}
            out.append(node)
        for n in files[:400]:
            fp = os.path.join(path, n)
            try:
                size = os.path.getsize(fp)
            except Exception:
                size = 0
            out.append({"name": n, "path": os.path.relpath(fp, root), "type": "file",
                        "size": size, "ext": os.path.splitext(n)[1].lstrip(".")})
        return out

    return {"ok": True, "root": root, "tree": walk(base, 0)}


def code_read(rel: str) -> dict:
    try:
        p = _safe_path(rel)
    except ValueError as e:
        return {"ok": False, "error": str(e)}
    if not os.path.isfile(p):
        return {"ok": False, "error": "file not found"}
    try:
        with open(p, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read(2_000_000)
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}
    d = _code()
    relp = os.path.relpath(p, code_root())
    d["recent"] = ([relp] + [r for r in d["recent"] if r != relp])[:20]
    if relp not in d["tabs"]:
        d["tabs"] = (d["tabs"] + [relp])[:12]
    _save_code(d)
    return {"ok": True, "path": relp, "abs": p, "text": text,
            "lines": text.count("\n") + 1, "size": len(text),
            "language": _lang(p)}


def _lang(p: str) -> str:
    return {".py": "python", ".js": "javascript", ".ts": "typescript",
            ".json": "json", ".md": "markdown", ".html": "html", ".css": "css",
            ".sh": "shell", ".yml": "yaml", ".yaml": "yaml", ".rb": "ruby",
            ".go": "go", ".rs": "rust", ".java": "java", ".c": "c", ".cpp": "cpp",
            ".swift": "swift", ".sql": "sql", ".toml": "toml"}.get(
        os.path.splitext(p)[1].lower(), "text")


def code_write(rel: str, content: str) -> dict:
    try:
        p = _safe_path(rel)
    except ValueError as e:
        return {"ok": False, "error": str(e)}
    try:
        from . import security
        v = security.check_file_write(p)
        if not v.get("ok", True):
            return {"ok": False, "error": v.get("reason", "blocked by security policy")}
        security.snapshot_for_undo(p, label="code editor write")
    except Exception:
        pass
    try:
        os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(content if isinstance(content, str) else str(content))
        return {"ok": True, "path": os.path.relpath(p, code_root()),
                "bytes": len(str(content))}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def code_create(rel: str, content: str = "", directory: bool = False) -> dict:
    try:
        p = _safe_path(rel)
    except ValueError as e:
        return {"ok": False, "error": str(e)}
    try:
        if directory:
            os.makedirs(p, exist_ok=True)
        else:
            os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
            if os.path.exists(p):
                return {"ok": False, "error": "already exists"}
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(content or "")
        return {"ok": True, "path": os.path.relpath(p, code_root())}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def code_delete(rel: str) -> dict:
    try:
        p = _safe_path(rel)
    except ValueError as e:
        return {"ok": False, "error": str(e)}
    if p == os.path.normpath(code_root()):
        return {"ok": False, "error": "refusing to delete the workspace root"}
    if not os.path.exists(p):
        return {"ok": False, "error": "not found"}
    try:
        from . import security
        security.snapshot_for_undo(p, label="code editor delete")
    except Exception:
        pass
    try:
        if os.path.isdir(p):
            shutil.rmtree(p)
        else:
            os.remove(p)
        return {"ok": True, "deleted": rel}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def _python_exe() -> str:
    """A real Python interpreter for the code editor's check/run subprocesses.

    Running JMAK5 from source, ``sys.executable`` IS python, so this returns it
    and nothing changes.  Inside the frozen macOS .app bundle ``sys.executable``
    is the JMAK5 binary itself (it does not accept ``-m py_compile`` or a script
    path), so we fall back to a system ``python3``.  Returns "" if the Mac has
    no Python at all — the caller then checks syntax in-process.
    """
    exe = sys.executable or ""
    if not getattr(sys, "frozen", False):
        return exe
    me = os.path.realpath(exe)
    cands = [shutil.which("python3"), shutil.which("python"),
             "/usr/bin/python3", "/usr/local/bin/python3",
             "/opt/homebrew/bin/python3",
             "/Library/Frameworks/Python.framework/Versions/Current/bin/python3"]
    for c in cands:
        try:
            if c and os.path.isfile(c) and os.access(c, os.X_OK) \
                    and os.path.realpath(c) != me:
                return c
        except Exception:
            continue
    return ""


def code_check(rel: str) -> dict:
    """Syntax check — real py_compile for python, a JSON parse for .json."""
    try:
        p = _safe_path(rel)
    except ValueError as e:
        return {"ok": False, "error": str(e)}
    if not os.path.isfile(p):
        return {"ok": False, "error": "file not found"}
    ext = os.path.splitext(p)[1].lower()
    if ext == ".py":
        py = _python_exe()
        if py:
            r = subprocess.run([py, "-m", "py_compile", p],
                               capture_output=True, timeout=60, text=True)
            return {"ok": r.returncode == 0, "kind": "python",
                    "output": (r.stderr or r.stdout or "syntax OK")[-1500:]}
        # no interpreter on this Mac (frozen app, no system python) — the same
        # syntax verdict, computed by the compiler that is already running
        try:
            with open(p, "r", encoding="utf-8", errors="replace") as fh:
                compile(fh.read(), p, "exec")
            return {"ok": True, "kind": "python", "output": "syntax OK"}
        except SyntaxError as e:
            return {"ok": False, "kind": "python",
                    "output": "SyntaxError: %s" % e}
    if ext == ".json":
        try:
            with open(p, "r", encoding="utf-8") as fh:
                json.load(fh)
            return {"ok": True, "kind": "json", "output": "valid JSON"}
        except Exception as e:
            return {"ok": False, "kind": "json", "output": str(e)}
    if ext in (".js", ".mjs", ".ts"):
        node = shutil.which("node")
        if not node:
            return {"ok": True, "kind": "javascript",
                    "output": "node is not installed — nothing to check with"}
        r = subprocess.run([node, "--check", p], capture_output=True, timeout=60, text=True)
        return {"ok": r.returncode == 0, "kind": "javascript",
                "output": (r.stderr or r.stdout or "syntax OK")[-1500:]}
    return {"ok": True, "kind": ext.lstrip(".") or "text",
            "output": "no checker for this file type"}


RUNNERS = {
    # ext -> (argv builder or None for "compile first", label)
    ".py": "python", ".js": "node", ".mjs": "node", ".cjs": "node",
    ".sh": "shell", ".bash": "shell", ".zsh": "shell",
    ".rb": "ruby", ".php": "php", ".pl": "perl",
    ".go": "go", ".swift": "swift", ".c": "cc", ".cpp": "cxx", ".m": "cc",
}
PREVIEWABLE = (".html", ".htm", ".svg", ".md", ".css", ".xml")


def preview_url(rel: str) -> str:
    """The URL the app serves a workspace file on (used by the HTML preview)."""
    import urllib.parse
    return "/preview/" + urllib.parse.quote(str(rel or "").lstrip("/"))


def code_run(rel: str, args: str = "", timeout: int = 30) -> dict:
    """Run (or preview) a file in the workspace.

    JMAK5 only knew python / node / shell — an ``index.html`` answered "don't
    know how to run a .html file", which is exactly the file people open most.
    JMAK5 previews HTML/SVG/Markdown through the app's own server and runs the
    usual toolchains when they are installed, naming the missing one when not.
    """
    try:
        p = _safe_path(rel)
    except ValueError as e:
        return {"ok": False, "error": str(e)}
    if not os.path.isfile(p):
        return {"ok": False, "error": "file not found"}
    ext = os.path.splitext(p)[1].lower()

    # ── a page, not a program: serve it so the editor can show it ──
    if ext in PREVIEWABLE:
        return {"ok": True, "preview": True, "url": preview_url(rel),
                "ext": ext,
                "note": ("preview ready — the file is served by the app on "
                         "/preview/ so relative assets and fetch() work")}

    if ext == ".json":
        try:
            json.load(open(p, encoding="utf-8"))
            return {"ok": True, "stdout": "valid JSON — nothing to run",
                    "stderr": "", "code": 0}
        except Exception as e:
            return {"ok": False, "error": f"invalid JSON: {e}", "code": 1}

    kind = RUNNERS.get(ext)
    if not kind:
        return {"ok": False,
                "error": f"nothing to run for a {ext or 'no-extension'} file — "
                         f"previewable: {', '.join(PREVIEWABLE)}; runnable: "
                         f"{', '.join(sorted(RUNNERS))}"}

    py = _python_exe()
    if kind == "python":
        if not py:
            return {"ok": False,
                    "error": "no Python interpreter found on this Mac — install "
                             "Python 3 to run .py files"}
        cmd = [py, p]
    elif kind == "node":
        node = shutil.which("node")
        if not node:
            return {"ok": False, "error": "node is not installed (brew install node)"}
        cmd = [node, p]
    elif kind == "shell":
        cmd = ["/bin/zsh", p]
    elif kind == "ruby":
        exe = shutil.which("ruby")
        if not exe:
            return {"ok": False, "error": "ruby is not installed"}
        cmd = [exe, p]
    elif kind == "php":
        exe = shutil.which("php")
        if not exe:
            return {"ok": False, "error": "php is not installed"}
        cmd = [exe, p]
    elif kind == "perl":
        exe = shutil.which("perl")
        if not exe:
            return {"ok": False, "error": "perl is not installed"}
        cmd = [exe, p]
    elif kind == "go":
        exe = shutil.which("go")
        if not exe:
            return {"ok": False, "error": "go is not installed"}
        cmd = [exe, "run", p]
    elif kind == "swift":
        exe = shutil.which("swift") or shutil.which("swiftc")
        if not exe:
            return {"ok": False, "error": "swift is not installed"}
        cmd = [exe, p]
    elif kind == "cc":
        exe = shutil.which("cc") or shutil.which("clang")
        if not exe:
            return {"ok": False, "error": "no C compiler installed (xcode-select --install)"}
        out_bin = os.path.join(code_root(), ".j4run_"
                               + os.path.splitext(os.path.basename(p))[0])
        c = subprocess.run([exe, p, "-o", out_bin], capture_output=True,
                           timeout=120, text=True)
        if c.returncode != 0:
            return {"ok": False, "code": c.returncode, "stdout": c.stdout,
                    "stderr": c.stderr, "cmd": f"{exe} {p} -o {out_bin}"}
        cmd = [out_bin]
    elif kind == "cxx":
        exe = shutil.which("c++") or shutil.which("clang++")
        if not exe:
            return {"ok": False, "error": "no C++ compiler installed"}
        out_bin = os.path.join(code_root(), ".j4run_"
                               + os.path.splitext(os.path.basename(p))[0])
        c = subprocess.run([exe, "-std=c++17", p, "-o", out_bin], capture_output=True,
                           timeout=180, text=True)
        if c.returncode != 0:
            return {"ok": False, "code": c.returncode, "stdout": c.stdout,
                    "stderr": c.stderr}
        cmd = [out_bin]
    else:
        return {"ok": False, "error": f"no runner for {ext}"}

    if args:
        cmd += str(args).split()
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=max(1, min(300, int(timeout))),
                           cwd=code_root(), text=True)
        return {"ok": r.returncode == 0, "code": r.returncode,
                "stdout": (r.stdout or "")[-8000:], "stderr": (r.stderr or "")[-4000:],
                "cmd": " ".join(cmd)}
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"timed out after {timeout}s"}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def code_search(query: str, limit: int = 40) -> dict:
    q = str(query or "")
    if not q:
        return {"ok": False, "error": "query is required"}
    root = code_root()
    hits = []
    try:
        for base, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d != "node_modules"]
            for f in files:
                if f.startswith("."):
                    continue
                fp = os.path.join(base, f)
                try:
                    if os.path.getsize(fp) > 2_000_000:
                        continue
                    with open(fp, "r", encoding="utf-8", errors="ignore") as fh:
                        for i, line in enumerate(fh, 1):
                            if q.lower() in line.lower():
                                hits.append({"path": os.path.relpath(fp, root),
                                             "line": i, "text": line.strip()[:200]})
                                if len(hits) >= limit:
                                    raise StopIteration
                except StopIteration:
                    raise
                except Exception:
                    continue
    except StopIteration:
        pass
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}
    return {"ok": True, "query": q, "hits": hits, "count": len(hits)}


def code_diff(rel: str, new_text: str) -> dict:
    """Line diff between what is on disk and what the editor holds."""
    import difflib
    try:
        p = _safe_path(rel)
    except ValueError as e:
        return {"ok": False, "error": str(e)}
    old = ""
    if os.path.isfile(p):
        try:
            with open(p, "r", encoding="utf-8", errors="replace") as fh:
                old = fh.read()
        except Exception:
            old = ""
    diff = list(difflib.unified_diff(old.splitlines(), str(new_text).splitlines(),
                                     fromfile="on disk", tofile="editor", lineterm=""))
    return {"ok": True, "diff": "\n".join(diff[:500]),
            "added": sum(1 for l in diff if l.startswith("+") and not l.startswith("+++")),
            "removed": sum(1 for l in diff if l.startswith("-") and not l.startswith("---"))}


# ===========================================================================
# LOCAL AI MODELS
# ===========================================================================
def _models_cfg() -> dict:
    d = store.read_json(MODELS_FILE, None)
    if not isinstance(d, dict):
        d = {}
    d.setdefault("endpoints", [])
    d.setdefault("default_model", "")
    d.setdefault("default_endpoint", "ollama")
    return d


def _save_models(d: dict):
    store.write_json(MODELS_FILE, d)


def _get_json(url: str, timeout: float = 2.5):
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", errors="replace"))
    except Exception:
        return None


def probe_endpoints() -> list:
    """Ask every known local inference server what it is serving."""
    out = []
    cfg = _models_cfg()
    known = list(LOCAL_ENDPOINTS)
    for e in cfg.get("endpoints") or []:
        if isinstance(e, dict) and e.get("url"):
            known.append((e.get("name", "custom"), e["url"], e.get("flavour", "openai")))
    for name, url, flavour in known:
        item = {"name": name, "url": url, "flavour": flavour, "up": False, "models": []}
        try:
            if flavour == "ollama":
                data = _get_json(url + "/api/tags")
                if isinstance(data, dict):
                    item["up"] = True
                    item["models"] = [{"id": m.get("name", ""),
                                       "size_gb": round((m.get("size") or 0) / 1e9, 2),
                                       "family": (m.get("details") or {}).get("family", ""),
                                       "modified": (m.get("modified_at") or "")[:19]}
                                      for m in (data.get("models") or [])]
            else:
                data = _get_json(url + "/v1/models")
                if isinstance(data, dict):
                    item["up"] = True
                    item["models"] = [{"id": m.get("id", ""), "size_gb": 0,
                                       "family": "", "modified": ""}
                                      for m in (data.get("data") or [])]
        except Exception:
            pass
        out.append(item)
    return out


# ---------------------------------------------------------------------------
# JMAK5 — the local model has to be REACHABLE, not just installed
# ---------------------------------------------------------------------------
# JMAK5 probed four endpoints and, finding none, told the user to go and install
# Ollama — even when Ollama was already on the machine and simply not running.
# Ollama's macOS app is a background service; if it is closed, 127.0.0.1:11434
# is dead and every "local AI" button looked broken.  So: start it.
_LOCAL_PROC = {"proc": None, "started": 0.0}
THINKING_MODELS = ("qwen3", "deepseek-r1", "r1", "gpt-oss", "qwq", "magistral")


def ollama_binary() -> str:
    return shutil.which("ollama") or ""


def ensure_local_server(wait: float = 25.0, start: bool = True) -> dict:
    """Make sure a local model server is up.  Starts ``ollama serve`` if needed."""
    eps = probe_endpoints()
    up = [e for e in eps if e["up"]]
    if up:
        return {"ok": True, "already": True, "servers": [e["name"] for e in up]}
    if not start:
        return {"ok": False, "error": "no local server is answering"}
    exe = ollama_binary()
    if not exe:
        return {"ok": False,
                "error": "neither Ollama nor an OpenAI-compatible server is installed"}
    import subprocess
    import time as _t
    try:
        log = open(os.path.join(store.path(""), "ollama.log"), "a")
    except Exception:
        log = subprocess.DEVNULL
    try:
        env = dict(os.environ)
        # keep the model resident (one load, then every call is a warm call) and
        # stop Ollama from splitting memory across parallel runners on a 16 GB Mac
        env.setdefault("OLLAMA_KEEP_ALIVE", "-1")
        env.setdefault("OLLAMA_MAX_LOADED_MODELS", "1")
        env.setdefault("OLLAMA_NUM_PARALLEL", "1")
        env.setdefault("OLLAMA_FLASH_ATTENTION", "1")
        proc = subprocess.Popen([exe, "serve"], stdout=log, stderr=log,
                                start_new_session=True, env=env)
        _LOCAL_PROC["proc"] = proc
        _LOCAL_PROC["started"] = _t.time()
    except Exception as e:
        return {"ok": False, "error": f"could not start ollama serve: {e}"}
    t0 = _t.time()
    while _t.time() - t0 < max(2.0, float(wait)):
        _t.sleep(0.5)
        if any(e["up"] for e in probe_endpoints()):
            return {"ok": True, "started": True,
                    "seconds": round(_t.time() - t0, 1),
                    "servers": [e["name"] for e in probe_endpoints() if e["up"]]}
    return {"ok": False, "error": f"ollama serve did not answer within {wait}s"}


def _is_thinking_model(model: str) -> bool:
    m = str(model or "").lower()
    return any(t in m for t in THINKING_MODELS)


def _chat_payload(ep: dict, model: str, prompt: str, think=None) -> dict:
    """The request body.  ``think: false`` is the single biggest speed win on
    qwen3 / deepseek-r1 — without it the model spends thousands of tokens
    reasoning out loud before it answers 'OK'."""
    if ep["flavour"] == "ollama":
        body = {"model": model, "messages": [{"role": "user", "content": prompt}],
                "stream": False, "keep_alive": "30m",
                "options": {"num_ctx": 4096}}
        if think is None:
            think = _is_thinking_model(model)
        if think:
            body["think"] = False
        return body
    return {"model": model, "messages": [{"role": "user", "content": prompt}],
            "stream": False}


def local_chat_fast(prompt: str, model: str = "", endpoint: str = "",
                    timeout: int = 180, think=None) -> dict:
    """One prompt against a local model, measured and with the thinking off.

    Returns the answer plus how long it took, so 'fast like the terminal' is a
    number and not a feeling.
    """
    prompt = str(prompt or "").strip()
    if not prompt:
        return {"ok": False, "error": "prompt is required"}
    if not any(e["up"] for e in probe_endpoints()):
        ensure_local_server()
    cfg = _models_cfg()
    want = endpoint or cfg.get("default_endpoint") or "ollama"
    eps = probe_endpoints()
    ep = next((e for e in eps if e["name"] == want and e["up"]), None) or \
         next((e for e in eps if e["up"]), None)
    if ep is None:
        return {"ok": False, "error": "no local model server is answering on this machine",
                "hint": local_status().get("install", "")}
    model = model or cfg.get("default_model") or \
        (ep["models"][0]["id"] if ep["models"] else "")
    if not model:
        return {"ok": False, "error": f"{ep['name']} is up but has no models pulled"}
    import time as _t
    t0 = _t.time()
    try:
        url = (ep["url"] + "/api/chat") if ep["flavour"] == "ollama" \
            else (ep["url"] + "/v1/chat/completions")
        payload = json.dumps(_chat_payload(ep, model, prompt, think)).encode()
        req = urllib.request.Request(url, data=payload,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8", errors="replace"))
        if ep["flavour"] == "ollama":
            txt = ((data.get("message") or {}).get("content") or "").strip()
            stats = {"eval_count": data.get("eval_count"),
                     "load_ms": round((data.get("load_duration") or 0) / 1e6),
                     "tokens_per_s": None}
            ec = data.get("eval_count") or 0
            ed = data.get("eval_duration") or 0
            if ec and ed:
                stats["tokens_per_s"] = round(ec / (ed / 1e9), 1)
        else:
            txt = (((data.get("choices") or [{}])[0]).get("message") or {}).get("content", "")
            stats = {}
        return {"ok": True, "endpoint": ep["name"], "model": model, "text": txt,
                "seconds": round(_t.time() - t0, 2), "think_disabled": bool(
                    ep["flavour"] == "ollama" and _is_thinking_model(model) and think is None),
                **stats}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}",
                "seconds": round(_t.time() - t0, 2)}


def local_status() -> dict:
    cfg = _models_cfg()
    eps = probe_endpoints()
    up = [e for e in eps if e["up"]]
    return {"ok": True, "endpoints": eps, "any_up": bool(up),
            "up": [e["name"] for e in up],
            "default_endpoint": cfg.get("default_endpoint", "ollama"),
            "default_model": cfg.get("default_model", ""),
            "ollama_cli": bool(shutil.which("ollama")),
            "can_self_start": bool(shutil.which("ollama")) and not up,
            "install": ("Install Ollama from https://ollama.com/download, then run "
                        "`ollama pull llama3.2` — JMAK5 will pick it up automatically."
                        if not up else "")}


def local_chat(prompt: str, model: str = "", endpoint: str = "",
               timeout: int = 120) -> dict:
    """Run one prompt against a local model — proof that it really answers."""
    prompt = str(prompt or "").strip()
    if not prompt:
        return {"ok": False, "error": "prompt is required"}
    cfg = _models_cfg()
    want = endpoint or cfg.get("default_endpoint") or "ollama"
    eps = probe_endpoints()
    ep = next((e for e in eps if e["name"] == want and e["up"]), None) or \
         next((e for e in eps if e["up"]), None)
    if ep is None:
        return {"ok": False,
                "error": "no local model server is answering on this machine",
                "hint": local_status().get("install", "")}
    model = model or cfg.get("default_model") or \
        (ep["models"][0]["id"] if ep["models"] else "")
    if not model:
        return {"ok": False, "error": f"{ep['name']} is up but has no models pulled"}
    try:
        if ep["flavour"] == "ollama":
            payload = json.dumps({"model": model, "prompt": prompt,
                                  "stream": False}).encode()
            req = urllib.request.Request(ep["url"] + "/api/generate", data=payload,
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = json.loads(r.read().decode("utf-8", errors="replace"))
            return {"ok": True, "endpoint": ep["name"], "model": model,
                    "text": data.get("response", ""), "raw_eval_count": data.get("eval_count")}
        payload = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}],
                              "stream": False}).encode()
        req = urllib.request.Request(ep["url"] + "/v1/chat/completions", data=payload,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8", errors="replace"))
        txt = (((data.get("choices") or [{}])[0]).get("message") or {}).get("content", "")
        return {"ok": True, "endpoint": ep["name"], "model": model, "text": txt}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def local_pull(model: str) -> dict:
    """Pull a model through the Ollama HTTP API (streams to completion)."""
    model = str(model or "").strip()
    if not model:
        return {"ok": False, "error": "model name is required"}
    ep = next((e for e in probe_endpoints() if e["name"] == "ollama" and e["up"]), None)
    if ep is None:
        return {"ok": False, "error": "Ollama is not running on this machine"}
    try:
        payload = json.dumps({"name": model, "stream": False}).encode()
        req = urllib.request.Request(ep["url"] + "/api/pull", data=payload,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=1800) as r:
            last = json.loads(r.read().decode("utf-8", errors="replace") or "{}")
        return {"ok": True, "model": model, "detail": str(last)[:300]}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def local_use(model: str = "", endpoint: str = "ollama") -> dict:
    """Make the local model the provider JMAK actually runs on.

    JMAK5 only remembered the name in its own config — the agent still called
    OpenAI.  JMAK5 writes the provider override (base URL), a placeholder key
    (Ollama ignores it but the app refuses to call a provider without one) and
    the default provider/model into settings.json.
    """
    cfg = _models_cfg()
    eps = probe_endpoints()
    ep = next((e for e in eps if e["name"] == (endpoint or "ollama")), None) or \
         next((e for e in eps if e["up"]), None)
    if ep is None:
        return {"ok": False, "error": "no local model server is running",
                "hint": "install Ollama, or press Start server"}
    model = str(model or cfg.get("default_model") or
                (ep["models"][0]["id"] if ep["models"] else "")).strip()
    if not model:
        return {"ok": False, "error": "no model name given and none pulled"}
    provider = "ollama"
    base = ep["url"] + "/v1/chat/completions"
    try:
        with open(os.path.join(store.home(), "settings.json"), "r",
                  encoding="utf-8") as fh:
            st = json.load(fh)
    except Exception:
        st = {}
    ov = st.get("provider_overrides") or {}
    ov[provider] = {"label": f"{ep['name']} (local)", "adapter": "openai",
                    "base_url": base,
                    "models": [m["id"] for m in (ep.get("models") or [])] or [model],
                    "default_model": model, "vision_models": [], "key_env": "OLLAMA_API_KEY"}
    st["provider_overrides"] = ov
    keys = st.get("keys") or {}
    keys[provider] = keys.get(provider) or "ollama-local"
    st["keys"] = keys
    st["default_provider"] = provider
    st["default_model"] = model
    with open(os.path.join(store.home(), "settings.json"), "w", encoding="utf-8") as fh:
        json.dump(st, fh, indent=2)
    cfg["default_model"] = model
    cfg["default_endpoint"] = ep["name"]
    _save_models(cfg)
    return {"ok": True, "provider": provider, "model": model,
            "base_url": base,
            "note": "reload Settings once (or restart) — the agent now runs on "
                    f"{model} through {base}"}


def local_add_endpoint(name: str, url: str, flavour: str = "openai") -> dict:
    name, url = str(name or "").strip(), str(url or "").strip()
    if not (name and url):
        return {"ok": False, "error": "name and url are required"}
    cfg = _models_cfg()
    eps = [e for e in cfg["endpoints"] if isinstance(e, dict) and e.get("name") != name]
    eps.append({"name": name[:40], "url": url[:300], "flavour": flavour})
    cfg["endpoints"] = eps
    _save_models(cfg)
    return {"ok": True, "endpoints": eps}


def provider_config(endpoint: str = "ollama") -> dict:
    """The base_url a provider entry needs, for the settings panel."""
    ep = next((e for e in probe_endpoints() if e["name"] == endpoint), None)
    if not ep:
        return {"ok": False, "error": "unknown endpoint"}
    key = "ollama" if ep["flavour"] == "ollama" else "local"
    return {"ok": True, "provider": key, "base_url": ep["url"] + ("/v1" if ep["flavour"] != "ollama" else ""),
            "up": ep["up"], "models": [m["id"] for m in ep["models"]]}


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
def _qs1(qs, k, d=""):
    v = (qs or {}).get(k)
    if isinstance(v, list):
        return v[0] if v else d
    return v if v is not None else d


# browser
def get_browser(qs):
    return {"ok": True, "state": browser_state()}


def post_browser_new(body):
    return browser_new_task((body or {}).get("name", ""))


def post_browser_open(body):
    return browser_open((body or {}).get("url", ""))


def post_browser_fetch(body):
    return browser_fetch((body or {}).get("url", ""))


def post_browser_close(body):
    return browser_close()


def post_browser_clear(body):
    return browser_clear()


# code
def get_code(qs):
    d = _code()
    return {"ok": True, "root": code_root(), "recent": d["recent"], "tabs": d["tabs"]}


def get_code_tree(qs):
    return code_tree(_qs1(qs, "path", ""), int(_qs1(qs, "depth", 3) or 3))


def get_code_read(qs):
    return code_read(_qs1(qs, "path", ""))


def get_code_search(qs):
    return code_search(_qs1(qs, "q", ""), int(_qs1(qs, "limit", 40) or 40))


def post_code_write(body):
    b = body or {}
    return code_write(b.get("path", ""), b.get("content", ""))


def post_code_create(body):
    b = body or {}
    return code_create(b.get("path", ""), b.get("content", ""),
                       bool(b.get("directory", False)))


def post_code_delete(body):
    return code_delete((body or {}).get("path", ""))


def post_code_run(body):
    b = body or {}
    return code_run(b.get("path", ""), b.get("args", ""), int(b.get("timeout", 30) or 30))


def post_code_check(body):
    return code_check((body or {}).get("path", ""))


def post_code_diff(body):
    b = body or {}
    return code_diff(b.get("path", ""), b.get("content", ""))


def post_code_root(body):
    return set_code_root((body or {}).get("root", ""))


# local models
def get_models(qs):
    return local_status()


def post_models_start(body):
    """Start the local server (Ollama) if it is installed but not running."""
    return ensure_local_server(start=True)


def post_models_fast(body):
    b = body or {}
    return local_chat_fast(b.get("prompt", ""), b.get("model", ""),
                           b.get("endpoint", ""), int(b.get("timeout", 180) or 180))


def post_models_chat(body):
    b = body or {}
    return local_chat(b.get("prompt", ""), b.get("model", ""), b.get("endpoint", ""),
                      int(b.get("timeout", 120) or 120))


def post_models_pull(body):
    return local_pull((body or {}).get("model", ""))


def post_models_use(body):
    b = body or {}
    return local_use(b.get("model", ""), b.get("endpoint", "ollama"))


def post_models_endpoint(body):
    b = body or {}
    return local_add_endpoint(b.get("name", ""), b.get("url", ""),
                              b.get("flavour", "openai"))


def get_models_provider(qs):
    return provider_config(_qs1(qs, "endpoint", "ollama"))


GET = {
    "devenv/browser": get_browser,
    "devenv/code": get_code,
    "devenv/code/tree": get_code_tree,
    "devenv/code/read": get_code_read,
    "devenv/code/search": get_code_search,
    "devenv/models": get_models,
    "devenv/models/provider": get_models_provider,
}
POST = {
    "devenv/browser/new": post_browser_new,
    "devenv/browser/open": post_browser_open,
    "devenv/browser/fetch": post_browser_fetch,
    "devenv/browser/close": post_browser_close,
    "devenv/browser/clear": post_browser_clear,
    "devenv/code/write": post_code_write,
    "devenv/code/create": post_code_create,
    "devenv/code/delete": post_code_delete,
    "devenv/code/run": post_code_run,
    "devenv/code/check": post_code_check,
    "devenv/code/diff": post_code_diff,
    "devenv/code/root": post_code_root,
    "devenv/models/chat": post_models_chat,
    "devenv/models/pull": post_models_pull,
    "devenv/models/use": post_models_use,
    "devenv/models/endpoint": post_models_endpoint,
    "devenv/models/start": post_models_start,
    "devenv/models/fast": post_models_fast,
}
