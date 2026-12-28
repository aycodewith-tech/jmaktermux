"""
j4/prompt.py — the three-tier prompt builder
=============================================

JMAK5 appended six optional blocks to the system prompt in whatever order the
loop happened to run, with no budget and no notion of importance.  The result
was a prompt where a 240-character knowledge snippet competed with the security
rules for the model's attention.

JMAK5 orders the blocks into three explicit tiers:

    tier 1 — ALWAYS      identity, who the user is, hard rules.  Never clipped.
    tier 2 — MATCHED     the skills and knowledge entries this request matched.
                         Injected **in full** (budgeted), not as a snippet.
    tier 3 — AMBIENT     project scope, integrations, memory recall, the roster
                         and the plan hint — useful, but the request can be
                         answered without them.

``build(user_input)`` returns the concatenated block for brain.py.
``report(user_input)`` returns the same thing sectioned, so the UI can show
exactly what the model was given and how big each tier was.

Additive: if anything here raises, brain.py falls back to the old loop and the
prompt is exactly what JMAK5 produced.
"""
from __future__ import annotations

import importlib

# (module, function, takes_query) in tier order
TIERS = (
    ("always", [
        ("cognition", "context_prompt", False),
        ("knowledge", "profile_prompt", False),
        ("skills", "skills_index", False),      # index only - bodies are tier 2
    ]),
    ("matched", [
        ("skills", "skills_prompt", True),
        ("knowledge", "knowledge_prompt", True),
    ]),
    ("ambient", [
        ("cognition", "memory_prompt", True),
        ("workspaces", "project_prompt", False),
        ("integration", "integrations_prompt", False),
        ("appstore", "apps_prompt", False),
    ]),
)

TIER_TITLES = {
    "always": "tier 1 · always",
    "matched": "tier 2 · matched",
    "ambient": "tier 3 · ambient",
}


def _call(mod: str, fn: str, takes_query: bool, user_input: str) -> str:
    try:
        m = importlib.import_module(f"{__name__.rsplit('.', 1)[0]}.{mod}")
        f = getattr(m, fn, None)
        if not callable(f):
            return ""
        out = f(user_input) if takes_query else f()
        return str(out or "")
    except Exception:
        return ""


def sections(user_input: str = "") -> list:
    """[{'tier','module','fn','chars','text'}] — in prompt order."""
    out = []
    for tier, entries in TIERS:
        for mod, fn, tq in entries:
            txt = _call(mod, fn, tq, user_input).strip()
            if txt:
                out.append({"tier": tier, "module": mod, "fn": fn,
                            "chars": len(txt), "text": txt})
    return out


def build(user_input: str = "") -> str:
    """The whole j4 prompt contribution, tier by tier. Leading newlines included."""
    parts = []
    secs = sections(user_input)
    # tier 1 first, unclipped
    for s in secs:
        if s["tier"] == "always":
            parts.append(s["text"])
    matched = [s for s in secs if s["tier"] == "matched"]
    if matched:
        parts.append("<!-- tier 2: matched for this request -->")
        parts.extend(s["text"] for s in matched)
    parts.extend(s["text"] for s in secs if s["tier"] == "ambient")

    # the agent roster and the plan hint stay where they were (tier 3)
    try:
        from . import agents as _agents
        roster = _agents.roster_text()
        if roster:
            parts.append("# Your agent roster (specialised agents you can delegate to)\n"
                         + roster)
    except Exception:
        pass
    try:
        from . import cognition as _cog
        plan = _cog.plan_prompt(user_input)
        if plan:
            parts.append(str(plan))
    except Exception:
        pass
    return "".join("\n\n" + p if p else "" for p in parts)


def report(user_input: str = "") -> dict:
    """Everything the prompt builder decided — for the Brain panel and tests."""
    secs = sections(user_input)
    by_tier = {}
    for t in ("always", "matched", "ambient"):
        by_tier[t] = {"title": TIER_TITLES[t],
                      "sections": [{"module": s["module"], "fn": s["fn"],
                                    "chars": s["chars"]} for s in secs if s["tier"] == t],
                      "chars": sum(s["chars"] for s in secs if s["tier"] == t)}
    text = build(user_input)
    return {"ok": True, "query": user_input, "tiers": by_tier,
            "total_chars": len(text), "text": text}


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
def _qs1(qs, k, d=""):
    v = (qs or {}).get(k)
    if isinstance(v, list):
        return v[0] if v else d
    return v if v is not None else d


def get_report(qs):
    return report(_qs1(qs, "q", ""))


def post_report(body):
    return report((body or {}).get("q", ""))


GET = {"prompt/report": get_report}
POST = {"prompt/report": post_report}
