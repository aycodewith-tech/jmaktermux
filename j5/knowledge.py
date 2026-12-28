"""
j4/knowledge.py — Knowledge Base + Personal Memory
==================================================

Feature 11: "the agent should become more useful the longer someone uses it".

Two stores, deliberately different:

  **Knowledge Base** (``j4_knowledge.json``) — documents, notes, how-tos,
  snippets and reference facts the user (or the agent) puts in.  Entries are
  chunked and full-text searchable, so the agent can pull the right passage
  into context instead of guessing.

  **Personal Memory** (``j4_persona_profile.json``) — the durable picture of the
  *person*: their name, role, preferences, dislikes, recurring projects and the
  working rules they asked for.  It is small, hand-editable, and always
  injected into the system prompt because it is true in every conversation.

Everything is plain JSON under the JMAK5 data folder, so it survives upgrades
and can be exported/imported as one file.
"""
from __future__ import annotations

import json
import re
import time

from . import store

KB_FILE = "j4_knowledge.json"
PROFILE_FILE = "j4_persona_profile.json"

MAX_ENTRIES = 5000
MAX_CONTENT = 200000


# ===========================================================================
# knowledge base
# ===========================================================================
def _kb() -> dict:
    d = store.read_json(KB_FILE, None)
    if not isinstance(d, dict):
        d = {}
    if not isinstance(d.get("entries"), list):
        d["entries"] = []
    return d


def _save_kb(d: dict) -> bool:
    return store.write_json(KB_FILE, d)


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


def _clean(raw: dict, existing: dict = None) -> dict:
    existing = existing or {}
    e = dict(existing)
    e["title"] = " ".join(str(raw.get("title") or e.get("title") or "Untitled").split())[:200]
    e["content"] = str(raw.get("content") or e.get("content") or "")[:MAX_CONTENT]
    e["kind"] = str(raw.get("kind") or e.get("kind") or "note")[:40]
    e["source"] = str(raw.get("source") or e.get("source") or "user")[:300]
    tags = raw.get("tags", e.get("tags", []))
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",") if t.strip()]
    e["tags"] = tags if isinstance(tags, list) else []
    e["pinned"] = bool(raw.get("pinned", e.get("pinned", False)))
    if not e.get("id"):
        e["id"] = store.new_id("kb")
        e["created"] = store.now()
        e["created_at"] = store.stamp()
    e.setdefault("created", store.now())
    e.setdefault("created_at", store.stamp())
    e["updated"] = store.now()
    e["updated_at"] = store.stamp()
    e["size"] = len(e["content"])
    return e


def list_entries(tag: str = "", kind: str = "", limit: int = 200) -> list:
    out = []
    for e in _kb()["entries"]:
        if tag and tag not in (e.get("tags") or []):
            continue
        if kind and e.get("kind") != kind:
            continue
        out.append(e)
    out.sort(key=lambda x: (x.get("pinned", False), x.get("updated", 0)), reverse=True)
    return out[:max(1, int(limit))]


def get_entry(eid: str):
    for e in _kb()["entries"]:
        if e.get("id") == eid:
            return e
    return None


def add_entry(payload: dict) -> dict:
    raw = payload or {}
    if not str(raw.get("content") or "").strip() and not str(raw.get("title") or "").strip():
        return {"ok": False, "error": "content is required"}
    d = _kb()
    e = _clean(raw)
    d["entries"].append(e)
    if len(d["entries"]) > MAX_ENTRIES:
        d["entries"] = d["entries"][-MAX_ENTRIES:]
    _save_kb(d)
    return {"ok": True, "entry": e}


def update_entry(eid: str, payload: dict) -> dict:
    d = _kb()
    for i, e in enumerate(d["entries"]):
        if e.get("id") == eid:
            new = _clean(payload or {}, existing=e)
            new["id"] = eid
            d["entries"][i] = new
            _save_kb(d)
            return {"ok": True, "entry": new}
    return {"ok": False, "error": "entry not found"}


def delete_entry(eid: str) -> dict:
    d = _kb()
    n = len(d["entries"])
    d["entries"] = [e for e in d["entries"] if e.get("id") != eid]
    if len(d["entries"]) == n:
        return {"ok": False, "error": "entry not found"}
    _save_kb(d)
    return {"ok": True, "deleted": eid}


def _stems(word: str) -> list:
    """A word plus a couple of cheap suffixes — no embedding call needed."""
    w = word.lower()
    out = {w}
    if w.endswith("ies") and len(w) > 4:
        out.add(w[:-3] + "y")
    if w.endswith("es") and len(w) > 4:
        out.add(w[:-2])
    if w.endswith("s") and len(w) > 3:
        out.add(w[:-1])
    if w.endswith("ing") and len(w) > 5:
        out.add(w[:-3])
    if w.endswith("ed") and len(w) > 4:
        out.add(w[:-2])
    return [x for x in out if len(x) > 2]


def search(query: str, limit: int = 6) -> list:
    """Score entries by title / tag / content overlap and say *why* they matched."""
    q = (query or "").lower().strip()
    words = _words(q)
    stems = sorted({st for w in words for st in _stems(w)})
    scored = []
    for e in _kb()["entries"]:
        title = (e.get("title") or "").lower()
        tags = " ".join(e.get("tags") or []).lower()
        content = (e.get("content") or "").lower()
        kind = (e.get("kind") or "").lower()
        score = 0.0
        why = []
        if q and q in title:
            score += 8.0
            why.append("title phrase")
        if q and q in content:
            score += 3.0
        for w in stems:
            if w in title:
                score += 3.0
                why.append(w)
            if w in tags:
                score += 2.0
            if w == kind:
                score += 1.5
            if w in content:
                score += 1.0 + min(2.0, content.count(w) * 0.2)
        if e.get("pinned"):
            score += 0.5
        if score > 0:
            scored.append((score, e, why[:4]))
    scored.sort(key=lambda x: x[0], reverse=True)
    out = []
    for score, e, why in scored[:max(1, int(limit))]:
        out.append({"id": e.get("id"), "title": e.get("title"), "kind": e.get("kind"),
                    "tags": e.get("tags"), "score": round(score, 2),
                    "matched": why,
                    "chars": len(e.get("content") or ""),
                    "snippet": _snippet(e.get("content", ""), words)})
    return out


def _snippet(content: str, words: list, width: int = 240) -> str:
    if not content:
        return ""
    low = content.lower()
    pos = -1
    for w in words:
        p = low.find(w)
        if p >= 0 and (pos < 0 or p < pos):
            pos = p
    if pos < 0:
        return " ".join(content[:width].split())
    start = max(0, pos - width // 3)
    return "…" + " ".join(content[start:start + width].split()) + "…"


def stats() -> dict:
    d = _kb()
    entries = d["entries"]
    kinds = {}
    for e in entries:
        kinds[e.get("kind", "note")] = kinds.get(e.get("kind", "note"), 0) + 1
    return {"entries": len(entries), "kinds": kinds,
            "chars": sum(len(e.get("content") or "") for e in entries)}


KNOWLEDGE_BUDGET = 6000      # total characters injected per turn
KNOWLEDGE_ENTRY_BUDGET = 2400  # per entry


def knowledge_prompt(query: str = "", budget: int = KNOWLEDGE_BUDGET) -> str:
    """The block the agent gets: the matched entries **in full** (budgeted).

    JMAK5 injected a 240-character snippet chosen by keyword overlap, so a 2,000
    character how-to reached the model as one fragment.  JMAK5 injects the whole
    body up to ``KNOWLEDGE_ENTRY_BUDGET`` and says explicitly when it clipped,
    with the id to read the rest.
    """
    items = search(query, 4) if query else []
    st = stats()
    if not items and not st["entries"]:
        return ""
    lines = ["# Knowledge base (tier 2 — matched reference)"]
    if st["entries"]:
        lines.append(f"{st['entries']} entries on file "
                     f"({', '.join(f'{k}: {v}' for k, v in st['kinds'].items())}).")
    used = 0
    for it in items:
        e = get_entry(it["id"]) or {}
        body = str(e.get("content") or "").strip()
        if not body:
            body = it.get("snippet", "")
        room = max(200, min(KNOWLEDGE_ENTRY_BUDGET, budget - used))
        clipped = 0
        if len(body) > room:
            clipped = len(body) - room
            body = body[:room].rstrip() + (
                f"\n… [{clipped} more characters on file — call the knowledge_read "
                f"tool with id=\"{it['id']}\" for the rest]")
        used += len(body)
        why = ", ".join(it.get("matched") or []) or "keyword match"
        lines.append(f"## {it['title']}  (id={it['id']} · matched: {why})\n{body}")
        if used >= budget:
            break
    if items:
        lines.append("Use these passages when they answer the question; say so when "
                     "you rely on them.")
    return "\n".join(lines)


def import_entries(payload) -> dict:
    """Import from a list of {title, content, tags[, kind]} or our export shape."""
    if isinstance(payload, dict):
        items = payload.get("entries")
        if items is None:
            items = [payload]
    else:
        items = payload
    if not isinstance(items, list):
        return {"ok": False, "error": "expected a list of entries"}
    added = 0
    for it in items:
        if isinstance(it, dict) and (it.get("content") or it.get("title")):
            if add_entry(it).get("ok"):
                added += 1
    return {"ok": True, "added": added}


def export_entries() -> dict:
    return {"ok": True, "entries": _kb()["entries"]}


# ===========================================================================
# personal memory (the durable picture of the user)
# ===========================================================================
_PROFILE_FIELDS = ("name", "role", "location", "language", "tone_pref", "working_hours",
                   "timezone", "notes")


def _profile() -> dict:
    d = store.read_json(PROFILE_FILE, None)
    if not isinstance(d, dict):
        d = {}
    for f in _PROFILE_FIELDS:
        d.setdefault(f, "")
    for f in ("preferences", "dislikes", "rules", "projects", "skills", "learned"):
        if not isinstance(d.get(f), list):
            d[f] = []
    return d


def _save_profile(d: dict) -> bool:
    d["updated"] = store.stamp()
    return store.write_json(PROFILE_FILE, d)


def get_profile() -> dict:
    return _profile()


def set_profile(fields: dict) -> dict:
    d = _profile()
    fields = fields or {}
    for f in _PROFILE_FIELDS:
        if f in fields:
            d[f] = str(fields[f] or "")[:400]
    for f in ("preferences", "dislikes", "rules", "projects", "skills", "learned"):
        if f in fields:
            v = fields[f]
            if isinstance(v, str):
                v = [x.strip() for x in v.split("\n") if x.strip()]
            if isinstance(v, list):
                d[f] = [str(x)[:400] for x in v][:200]
    _save_profile(d)
    return {"ok": True, "profile": d}


def profile_add(kind: str, text: str) -> dict:
    kind = kind if kind in ("preferences", "dislikes", "rules", "projects",
                            "skills", "learned") else "preferences"
    text = " ".join(str(text or "").split())[:400]
    if not text:
        return {"ok": False, "error": "text is required"}
    d = _profile()
    if text.lower() not in [x.lower() for x in d[kind]]:
        d[kind].append(text)
    _save_profile(d)
    return {"ok": True, "profile": d}


def profile_remove(kind: str, text: str) -> dict:
    d = _profile()
    if kind in d and isinstance(d[kind], list):
        d[kind] = [x for x in d[kind] if x.lower() != str(text).lower()]
        _save_profile(d)
        return {"ok": True, "profile": d}
    return {"ok": False, "error": "nothing to remove"}


def profile_prompt() -> str:
    """Always injected: who the user is and how they want to be helped."""
    p = _profile()
    lines = []
    if p.get("name"):
        lines.append(f"- Name: {p['name']}")
    if p.get("role"):
        lines.append(f"- Role: {p['role']}")
    if p.get("location"):
        lines.append(f"- Location: {p['location']}")
    if p.get("language"):
        lines.append(f"- Prefers language: {p['language']}")
    if p.get("tone_pref"):
        lines.append(f"- Preferred tone: {p['tone_pref']}")
    for f, label in (("rules", "Hard rules the user set"),
                     ("preferences", "Preferences"),
                     ("dislikes", "Dislikes"),
                     ("skills", "Skills"),
                     ("projects", "Projects"),
                     ("learned", "Things learned while working together")):
        items = p.get(f) or []
        if items:
            lines.append(f"{label}:")
            for it in items[:25]:
                lines.append(f"  • {it}")
    if not lines:
        return ""
    return "# Personal memory — who you are helping\n" + "\n".join(lines)


def learn(text: str) -> dict:
    """Record something learned while working (deduped, capped)."""
    return profile_add("learned", text)


def boot(context: dict = None) -> str:
    """Create the personal-memory file on first start so it is real, not a ghost."""
    try:
        d = _profile()
        if not store.exists(PROFILE_FILE):
            _save_profile(d)
            return "personal memory created"
    except Exception as e:
        return f"profile boot failed: {e}"
    return "knowledge ready"


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
def _qs1(qs, k, d=""):
    v = (qs or {}).get(k)
    if isinstance(v, list):
        return v[0] if v else d
    return v if v is not None else d


def get_kb(qs):
    return {"ok": True, "entries": list_entries(_qs1(qs, "tag"), _qs1(qs, "kind"),
                                                int(_qs1(qs, "limit", 200) or 200)),
            "stats": stats()}


def get_kb_one(qs):
    e = get_entry(_qs1(qs, "id"))
    return {"ok": bool(e), "entry": e} if e else {"ok": False, "error": "entry not found"}


def get_kb_search(qs):
    q = _qs1(qs, "q", "")
    return {"ok": True, "query": q, "results": search(q, int(_qs1(qs, "limit", 8) or 8)),
            "prompt": knowledge_prompt(q)}


def get_profile_route(qs):
    return {"ok": True, "profile": get_profile(), "prompt": profile_prompt()}


def post_kb_add(body):
    return add_entry(body or {})


def post_kb_update(body):
    return update_entry((body or {}).get("id", ""), body or {})


def post_kb_delete(body):
    return delete_entry((body or {}).get("id", ""))


def post_kb_import(body):
    return import_entries((body or {}).get("entries", body))


def get_kb_export(qs):
    return export_entries()


def post_profile_set(body):
    return set_profile(body or {})


def post_profile_add(body):
    body = body or {}
    return profile_add(body.get("kind", "preferences"), body.get("text", ""))


def post_profile_remove(body):
    body = body or {}
    return profile_remove(body.get("kind", "preferences"), body.get("text", ""))


def post_learn(body):
    body = body or {}
    return {"ok": True, "learned": learn(body.get("text", "")).get("profile", {})}


GET = {
    "knowledge": get_kb,
    "knowledge/one": get_kb_one,
    "knowledge/search": get_kb_search,
    "knowledge/export": get_kb_export,
    "knowledge/profile": get_profile_route,
}
POST = {
    "knowledge/add": post_kb_add,
    "knowledge/update": post_kb_update,
    "knowledge/delete": post_kb_delete,
    "knowledge/import": post_kb_import,
    "knowledge/profile/set": post_profile_set,
    "knowledge/profile/add": post_profile_add,
    "knowledge/profile/remove": post_profile_remove,
    "knowledge/learn": post_learn,
}
