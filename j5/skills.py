"""
j4/skills.py — the Agent Skill system (replaces the old "Plugins" concept)
==========================================================================

A **plugin** is capability: a `.py` file that exposes one callable tool.
A **skill** is know-how that *names* the capability: when to use it, the steps,
which tools it may touch, how to prove each step landed, and what to do when a
step fails.

JMAK5 only had plugins — hands with no written procedure above them.  JMAK5 adds
the skill record and keeps the plugin as the tool a skill may call.

A skill record
--------------
    name            stable, filesystem-safe id            "deploy-flask-app"
    title           human title                           "Deploy a Flask app"
    trigger         ONE line: "Use when the user asks…"   (this is what routes)
    tags            extra retrieval vocabulary (never shown in the prompt)
    steps           numbered, imperative, each checkable
    tools           the tools this skill is allowed to call
    preconditions   what must be true before step 1
    verify          the read-only check that proves each step landed
    failure_branches [{if, then}]
    gates           irreversible steps that need the user's access PIN
    example         one worked run, so the shape of success is unambiguous
    version / author / provenance / last_validated
    uses / successes / failures   → used to rank the index

Three-tier loading (see j4/prompt.py)
-------------------------------------
    tier 1  skills_index()   always in the prompt: name + trigger, one line each
    tier 2  skills_prompt()  the FULL body of the skills this request matched
    tier 3  skills/one?id=…  the whole record, on demand (the agent asks)

Learning loop
-------------
    distill()        a verified run becomes a draft skill the user approves
    note_failure()   a wall we hit is appended so we don't hit it twice
    record_use()     successes/failures move a skill up or down the index

Governance
----------
    * every edit writes a ``.bak`` next to the store,
    * every create/update/delete/use is appended to ``j4_audit.jsonl``,
    * ``provenance`` is user | jmak5 | imported — an imported skill is a
      "pasted script" and is not auto-trusted,
    * a tool-plugin that fails to import keeps its last working version
      (see ``PluginManager.load_all`` rollback).

Storage: ``j4_skills.json`` (+ ``skills/`` for packaged tool skills).
"""
from __future__ import annotations

import os
import re
import shutil
import threading
import time

from . import store

SKILLS_FILE = "j4_skills.json"
AUDIT_FILE = "j4_audit.jsonl"
MAX_SKILLS = 500

_LOCK = threading.RLock()
_CONTEXT = {}

KINDS = ("skill", "tool")


# ---------------------------------------------------------------------------
# storage
# ---------------------------------------------------------------------------
def _doc() -> dict:
    d = store.read_json(SKILLS_FILE, None)
    if not isinstance(d, dict):
        d = {}
    if not isinstance(d.get("skills"), list):
        d["skills"] = []
    d.setdefault("version", 1)
    return d


def _backup() -> None:
    """Keep the previous store next to the new one — every edit is revertible."""
    try:
        src = store.path(SKILLS_FILE)
        if os.path.exists(src):
            shutil.copy2(src, src + ".bak")
    except Exception:
        pass


def _save(d: dict) -> bool:
    _backup()
    d["updated"] = store.stamp()
    return store.write_json(SKILLS_FILE, d)


def _audit(event: str, **fields) -> None:
    try:
        store.append_jsonl(AUDIT_FILE,
                           {"ts": store.stamp(), "kind": "skill", "event": event,
                            **fields}, cap=4000)
    except Exception:
        pass


def _slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")
    return (s or "skill")[:60]


def _as_lines(v) -> list:
    if v is None:
        return []
    if isinstance(v, str):
        return [x.strip(" -•\t") for x in v.split("\n") if x.strip(" -•\t")]
    if isinstance(v, list):
        out = []
        for x in v:
            if isinstance(x, dict):
                out.append(x)
            else:
                t = str(x).strip(" -•\t")
                if t:
                    out.append(t)
        return out
    return [str(v)]


def _as_tags(v) -> list:
    if isinstance(v, str):
        v = [t.strip() for t in v.replace(";", ",").split(",")]
    if isinstance(v, list):
        return [str(t).strip() for t in v if str(t).strip()][:20]
    return []


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------
def _clean(raw: dict, existing: dict = None) -> dict:
    existing = existing or {}
    r = raw or {}
    e = dict(existing)

    def pick(key, default=""):
        if key in r and r[key] is not None:
            return r[key]
        return existing.get(key, default)

    e["title"] = " ".join(str(pick("title") or "").split())[:160]
    e["trigger"] = " ".join(str(pick("trigger") or "").split())[:400]
    e["name"] = _slug(pick("name") or e["title"] or "skill")
    if existing.get("id") and "name" not in r:
        e["name"] = existing.get("name") or e["name"]
    e["tags"] = _as_tags(pick("tags", []))
    e["steps"] = _as_lines(pick("steps", []))
    e["tools"] = _as_tags(pick("tools", []))
    e["preconditions"] = _as_lines(pick("preconditions", []))
    e["verify"] = _as_lines(pick("verify", []))
    e["failure_branches"] = [x for x in _as_lines(pick("failure_branches", []))][:20]
    e["gates"] = _as_lines(pick("gates", []))
    e["example"] = str(pick("example", "") or "")[:4000]
    e["notes"] = str(pick("notes", "") or "")[:2000]
    e["kind"] = str(pick("kind", "skill") or "skill")[:20]
    e["enabled"] = bool(pick("enabled", True))
    e["pinned"] = bool(pick("pinned", False))
    try:
        e["version"] = max(1, int(pick("version", 1) or 1))
    except Exception:
        e["version"] = 1
    e["author"] = str(pick("author", "user") or "user")[:80]
    e["provenance"] = str(pick("provenance", "user") or "user")[:20]
    e["steps_count"] = len(e["steps"])

    if not e.get("id"):
        e["id"] = store.new_id("sk")
        e["created"] = store.now()
        e["created_at"] = store.stamp()
        for k in ("uses", "successes", "failures"):
            e.setdefault(k, 0)
        e.setdefault("last_validated", "")
    e.setdefault("created", store.now())
    e.setdefault("created_at", store.stamp())
    e.setdefault("uses", 0)
    e.setdefault("successes", 0)
    e.setdefault("failures", 0)
    e.setdefault("last_validated", "")
    e["updated"] = store.now()
    e["updated_at"] = store.stamp()
    return e


def list_skills() -> list:
    out = _doc()["skills"]
    out = sorted(out, key=lambda x: (-(x.get("pinned", False)),
                                     -(x.get("successes", 0) or 0),
                                     -(x.get("updated", 0) or 0)))
    return out


def get_skill(sid: str):
    sid = str(sid or "")
    for s in _doc()["skills"]:
        if s.get("id") == sid or s.get("name") == sid:
            return s
    return None


def create_skill(payload: dict) -> dict:
    raw = dict(payload or {})
    if not (raw.get("title") or raw.get("name")):
        return {"ok": False, "error": "a skill needs a title (or a name)"}
    if not (raw.get("trigger") or "").strip():
        # a skill without a trigger can never be routed to — derive one
        raw["trigger"] = f"Use when the user asks to {raw.get('title') or raw.get('name')}."
    with _LOCK:
        d = _doc()
        e = _clean(raw)
        # unique name
        names = {s.get("name") for s in d["skills"]}
        base, i = e["name"], 2
        while e["name"] in names:
            e["name"] = f"{base}-{i}"
            i += 1
        d["skills"].append(e)
        if len(d["skills"]) > MAX_SKILLS:
            d["skills"] = d["skills"][-MAX_SKILLS:]
        _save(d)
    _audit("create", id=e["id"], name=e["name"])
    return {"ok": True, "skill": e}


def update_skill(sid: str, payload: dict) -> dict:
    with _LOCK:
        d = _doc()
        for i, s in enumerate(d["skills"]):
            if s.get("id") == sid or s.get("name") == sid:
                new = _clean(payload or {}, existing=s)
                new["id"] = s["id"]
                new["version"] = int(s.get("version", 1)) + 1
                new["created"] = s.get("created", store.now())
                new["created_at"] = s.get("created_at", store.stamp())
                d["skills"][i] = new
                _save(d)
                _audit("update", id=new["id"], name=new["name"], version=new["version"])
                return {"ok": True, "skill": new}
    return {"ok": False, "error": "skill not found"}


def delete_skill(sid: str) -> dict:
    with _LOCK:
        d = _doc()
        n = len(d["skills"])
        d["skills"] = [s for s in d["skills"] if s.get("id") != sid and s.get("name") != sid]
        if len(d["skills"]) == n:
            return {"ok": False, "error": "skill not found"}
        _save(d)
    _audit("delete", id=sid)
    return {"ok": True, "deleted": sid}


def restore_backup() -> dict:
    """Roll the whole store back to ``.bak`` — the undo for a bad edit."""
    src = store.path(SKILLS_FILE) + ".bak"
    if not os.path.exists(src):
        return {"ok": False, "error": "no backup on file"}
    try:
        shutil.copy2(src, store.path(SKILLS_FILE))
        return {"ok": True, "skills": len(_doc()["skills"])}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


# ---------------------------------------------------------------------------
# matching / ranking
# ---------------------------------------------------------------------------
_STOP = {
    "the", "and", "for", "with", "that", "this", "from", "into", "your", "you",
    "how", "what", "when", "where", "which", "who", "why", "use", "using", "used",
    "can", "could", "should", "would", "please", "need", "needs", "want", "wants",
    "make", "makes", "get", "gets", "set", "sets", "all", "any", "are", "was",
    "were", "has", "have", "had", "not", "but", "its", "our", "out", "then",
    "than", "them", "they", "there", "here", "about", "over", "under", "after",
    "before", "also", "just", "like", "one", "two", "now", "new", "way", "let",
    "does", "did", "doing", "done", "been", "being", "will", "shall", "may",
    "might", "must", "each", "per", "via", "own", "same", "other", "some",
    "such", "only", "very", "too", "more", "most", "much", "many",
}


def _words(text: str) -> list:
    return [w for w in re.split(r"\W+", (text or "").lower())
            if len(w) > 2 and w not in _STOP]


def _stems(w: str) -> list:
    out = {w}
    for suf in ("ies", "es", "s", "ing", "ed"):
        if w.endswith(suf) and len(w) > len(suf) + 2:
            out.add(w[:-len(suf)] if suf != "ies" else w[:-3] + "y")
    return [x for x in out if len(x) > 2]


def score(query: str) -> list:
    """Rank skills against a request.  Returns [(score, skill, why)]."""
    q = (query or "").lower().strip()
    words = _words(q)
    stems = sorted({st for w in words for st in _stems(w)})
    if not stems:
        return []
    ranked = []
    for s in _doc()["skills"]:
        if not s.get("enabled", True):
            continue
        trigger = (s.get("trigger") or "").lower()
        title = (s.get("title") or "").lower()
        tags = " ".join(s.get("tags") or []).lower()
        body = " ".join([str(x) for x in (s.get("steps") or [])]).lower()
        sc = 0.0
        why = []
        if q and (q in trigger or q in title):
            sc += 10.0
            why.append("phrase")
        for w in stems:
            if w in trigger:
                sc += 4.0
                why.append(w)
            if w in title:
                sc += 3.0
            if w in tags:
                sc += 2.0
            if w in body:
                sc += 1.0
        if sc > 0:
            # usage feedback: a skill that has worked ranks higher
            try:
                uses = max(1, int(s.get("uses", 0) or 0))
                sc *= 1.0 + 0.15 * min(1.0, float(s.get("successes", 0) or 0) / uses)
            except Exception:
                pass
            if s.get("pinned"):
                sc += 1.0
            ranked.append((sc, s, why[:5]))
    ranked.sort(key=lambda x: x[0], reverse=True)
    return ranked


def search(query: str, limit: int = 5) -> list:
    out = []
    for sc, s, why in score(query)[:max(1, int(limit))]:
        out.append({"id": s["id"], "name": s["name"], "title": s.get("title"),
                    "trigger": s.get("trigger"), "score": round(sc, 2),
                    "matched": why, "steps": len(s.get("steps") or []),
                    "tools": s.get("tools") or [], "kind": s.get("kind", "skill")})
    return out


# ---------------------------------------------------------------------------
# rendering
# ---------------------------------------------------------------------------
def skill_block(s: dict) -> str:
    """The full body the model gets when a skill matched (tier 2)."""
    lines = [f"## {s.get('title') or s.get('name')}  (skill: {s.get('name')})",
             f"**Use when:** {s.get('trigger', '')}"]
    if s.get("preconditions"):
        lines.append("**Before you start:** " + "; ".join(s["preconditions"]))
    if s.get("tools"):
        lines.append("**Tools allowed:** " + ", ".join(s["tools"])
                     + "  — do not use any other tool for this skill.")
    if s.get("steps"):
        lines.append("**Steps:**")
        for i, st in enumerate(s["steps"], 1):
            if isinstance(st, dict):
                lines.append(f"{i}. {st.get('step') or st.get('text') or st}")
            else:
                lines.append(f"{i}. {st}")
    if s.get("verify"):
        lines.append("**Prove it worked:** " + "; ".join(s["verify"]))
    for fb in (s.get("failure_branches") or []):
        if isinstance(fb, dict):
            lines.append(f"**If** {fb.get('if')} **then** {fb.get('then')}")
        else:
            lines.append(f"**If it fails:** {fb}")
    if s.get("gates"):
        lines.append("**Needs the user's confirmation first:** " + "; ".join(s["gates"]))
    if s.get("example"):
        lines.append("**Worked example:**\n" + s["example"][:1200])
    if s.get("notes"):
        lines.append("**Notes:** " + s["notes"])
    return "\n".join(lines)


def skills_index() -> str:
    """Tier 1 — one line per skill, always in the prompt so routing can happen."""
    items = [s for s in _doc()["skills"] if s.get("enabled", True)]
    if not items:
        return ""
    lines = ["# Skills (index) — a skill is a procedure you follow, not a suggestion.",
             f"{len(items)} skill(s). Say which skill you are following; open one with "
             "the skill_get tool when you need its full text."]
    for s in items[:60]:
        stats = ""
        if s.get("uses"):
            stats = f" [{s.get('successes', 0)}/{s['uses']} ok]"
        lines.append(f"- **{s.get('name')}** — {s.get('trigger', '')[:160]}{stats}")
    return "\n".join(lines)


def skills_prompt(query: str = "") -> str:
    """Tier 2 — the full body of every skill this request matched."""
    if not query:
        return ""
    hits = score(query)[:3]
    if not hits:
        return ""
    blocks = ["# Matched skills (tier 2 — follow these procedures)"]
    for sc, s, why in hits:
        if sc < 3.0:
            continue
        blocks.append(skill_block(s))
    if len(blocks) == 1:
        return ""
    blocks.append("If a skill applies, follow its steps in order and prove each step "
                  "with its verification before moving on.")
    return "\n\n".join(blocks)


# ---------------------------------------------------------------------------
# learning loop
# ---------------------------------------------------------------------------
def distill(payload: dict) -> dict:
    """Turn a verified run into a draft skill the user can approve."""
    p = payload or {}
    title = str(p.get("title") or p.get("goal") or "").strip()
    if not title:
        return {"ok": False, "error": "title (or the goal that was achieved) is required"}
    steps = _as_lines(p.get("steps") or [])
    tools = _as_tags(p.get("tools") or [])
    raw = {"title": title[:160],
           "name": _slug(p.get("name") or title),
           "trigger": str(p.get("trigger") or
                          f"Use when the user asks to {title[:120]}.")[:400],
           "tags": _as_tags(p.get("tags") or [w for w in _words(title)][:6]),
           "steps": steps,
           "tools": tools,
           "preconditions": _as_lines(p.get("preconditions") or []),
           "verify": _as_lines(p.get("verify") or "Read the result back and confirm it"),
           "failure_branches": _as_lines(p.get("failure_branches") or []),
           "gates": _as_lines(p.get("gates") or []),
           "example": str(p.get("example") or "")[:4000],
           "author": "jmak5-termux",
           "provenance": "distilled",
           "enabled": False}          # a draft: the user switches it on
    out = create_skill(raw)
    if out.get("ok"):
        _audit("distill", id=out["skill"]["id"], name=out["skill"]["name"])
        out["draft"] = True
    return out


def note_failure(sid: str, wall: str, fix: str) -> dict:
    """Append a wall we hit so the same skill does not hit it twice."""
    s = get_skill(sid)
    if not s:
        return {"ok": False, "error": "skill not found"}
    branches = list(s.get("failure_branches") or [])
    entry = {"if": str(wall or "")[:300], "then": str(fix or "")[:300]}
    if entry not in branches:
        branches.append(entry)
    return update_skill(s["id"], {"failure_branches": branches})


def record_use(sid: str, ok: bool = True, note: str = "") -> dict:
    with _LOCK:
        d = _doc()
        for s in d["skills"]:
            if s.get("id") == sid or s.get("name") == sid:
                s["uses"] = int(s.get("uses", 0) or 0) + 1
                if ok:
                    s["successes"] = int(s.get("successes", 0) or 0) + 1
                    s["last_validated"] = store.stamp()
                else:
                    s["failures"] = int(s.get("failures", 0) or 0) + 1
                s["updated"] = store.now()
                _save(d)
                _audit("used", id=s["id"], ok=bool(ok), note=str(note or "")[:200])
                return {"ok": True, "skill": s}
    return {"ok": False, "error": "skill not found"}


# ---------------------------------------------------------------------------
# importing a SKILL.md (the portable format)
# ---------------------------------------------------------------------------
_FM = re.compile(r"^---\s*\n(.*?)\n---\s*\n?", re.S)


def parse_markdown(text: str) -> dict:
    """Parse a SKILL.md — YAML-ish front matter + ``## Steps`` sections."""
    text = str(text or "")
    meta = {}
    body = text
    m = _FM.match(text)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, _, v = line.partition(":")
                meta[k.strip().lower()] = v.strip().strip('"').strip("'")
        body = text[m.end():]

    def section(name, nxt=("## ",)):
        out = []
        grab = False
        for line in body.splitlines():
            if line.strip().lower().startswith("## "):
                grab = name in line.lower()
                continue
            if grab and line.strip():
                out.append(line.rstrip())
        return out

    steps = [re.sub(r"^\s*(\d+[.)]|[-*])\s*", "", l) for l in section("step")]
    verify = [re.sub(r"^\s*[-*]\s*", "", l) for l in section("verify")]
    before = [re.sub(r"^\s*[-*]\s*", "", l) for l in section("before")]
    return {"title": meta.get("title") or meta.get("name") or "",
            "name": meta.get("name") or "",
            "trigger": meta.get("trigger") or meta.get("when") or "",
            "tags": meta.get("tags", ""),
            "tools": meta.get("tools", ""),
            "steps": [s for s in steps if s.strip()],
            "verify": [s for s in verify if s.strip()],
            "preconditions": [s for s in before if s.strip()],
            "example": "\n".join(section("example"))[:4000],
            "provenance": "imported", "author": meta.get("author", "imported")}


def import_skill(payload) -> dict:
    """Import one skill from a SKILL.md text, or a list of skill dicts."""
    if isinstance(payload, list):
        n = 0
        for it in payload:
            if isinstance(it, dict) and create_skill(
                    {**it, "provenance": it.get("provenance", "imported")}).get("ok"):
                n += 1
        return {"ok": True, "added": n}
    p = payload or {}
    if isinstance(p.get("text"), str):
        p = parse_markdown(p["text"])
    if not (p.get("title") or p.get("name")):
        return {"ok": False, "error": "a SKILL.md needs a title or a name"}
    p.setdefault("provenance", "imported")
    return create_skill(p)


# ---------------------------------------------------------------------------
# tool skills (the old "plugins" — a .py that exposes one callable tool)
# ---------------------------------------------------------------------------
def tool_skills() -> list:
    """The loaded python tool-skills, as skill-shaped records."""
    pm = _CONTEXT.get("plugins")
    out = []
    try:
        for name, p in (getattr(pm, "by_name", {}) or {}).items():
            out.append({"id": "tool:" + name, "name": name, "title": name,
                        "kind": "tool", "trigger": getattr(p, "description", "") or "",
                        "description": getattr(p, "description", ""),
                        "steps": [], "tools": [name], "enabled": True,
                        "provenance": "tool", "author": "user",
                        "uses": 0, "successes": 0, "failures": 0,
                        "pinned": False, "updated": 0})
    except Exception:
        pass
    return out


def all_skills() -> list:
    """doc skills + tool skills, one list for the UI."""
    return list_skills() + tool_skills()


# ---------------------------------------------------------------------------
# boot
# ---------------------------------------------------------------------------
def boot(context: dict = None) -> str:
    """Called by j4.boot — exposes the skill store to the rest of the app."""
    _CONTEXT.update(context or {})
    try:
        n = len(_doc()["skills"])
    except Exception:
        n = 0
    try:
        tools = len(tool_skills())
    except Exception:
        tools = 0
    return f"{n} skill(s), {tools} tool-skill(s)"


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
def _qs1(qs, k, d=""):
    v = (qs or {}).get(k)
    if isinstance(v, list):
        return v[0] if v else d
    return v if v is not None else d


def get_skills(qs):
    items = all_skills()
    return {"ok": True, "skills": items, "count": len(items),
            "doc_skills": len(list_skills()), "tool_skills": len(tool_skills()),
            "index": skills_index()}


def get_skill_one(qs):
    s = get_skill(_qs1(qs, "id"))
    if not s:
        return {"ok": False, "error": "skill not found"}
    return {"ok": True, "skill": s, "block": skill_block(s)}


def get_skill_search(qs):
    q = _qs1(qs, "q", "")
    return {"ok": True, "query": q, "results": search(q),
            "prompt": skills_prompt(q)}


def post_skill_create(body):
    return create_skill(body or {})


def post_skill_update(body):
    b = dict(body or {})
    return update_skill(b.pop("id", "") or b.pop("name", ""), b)


def post_skill_delete(body):
    return delete_skill((body or {}).get("id", ""))


def post_skill_distill(body):
    return distill(body or {})


def post_skill_fail(body):
    b = body or {}
    return note_failure(b.get("id", ""), b.get("if", ""), b.get("then", ""))


def post_skill_used(body):
    b = body or {}
    return record_use(b.get("id", ""), bool(b.get("ok", True)), b.get("note", ""))


def post_skill_import(body):
    return import_skill(body or {})


def post_skill_restore(body):
    return restore_backup()


def get_skills_export(qs):
    return {"ok": True, "skills": _doc()["skills"]}


GET = {
    "skills": get_skills,
    "skills/one": get_skill_one,
    "skills/search": get_skill_search,
    "skills/export": get_skills_export,
}
POST = {
    "skills/create": post_skill_create,
    "skills/update": post_skill_update,
    "skills/delete": post_skill_delete,
    "skills/distill": post_skill_distill,
    "skills/failure": post_skill_fail,
    "skills/used": post_skill_used,
    "skills/import": post_skill_import,
    "skills/restore": post_skill_restore,
}
