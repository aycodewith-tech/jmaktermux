"""
j4/agents.py — Multi-Agent System · Agent Personalities · Collaboration
=======================================================================

Features 3 and 9.

  * A **roster of specialised agents**.  Each agent has a role, a personality
    (persona), its own system prompt, an optional model override and its own
    tool allow-list.  The user can add, edit and delete agents and roles.
  * **Agent personalities** — reusable trait sets (tone, verbosity, formality,
    creativity, risk appetite, autonomy) that are compiled into the agent's
    system prompt, so `Coder` can be terse and technical while `Writer` is
    expansive and creative.
  * **Collaboration** — several agents work one goal together.  Four modes:
      - sequential : each agent hands its output to the next (pipeline)
      - parallel   : every agent attacks the same goal independently
      - review     : worker -> reviewer -> fixer
      - debate     : advocate vs critic -> judge decides
    A collaboration is recorded as a session of steps.  When an LLM runner is
    registered (``set_runner``, wired by app.py to the real agent manager) the
    steps are actually executed; without one the session is saved as a fully
    planned hand-off so the UI can show exactly who does what.

Storage: ``j4_agents.json`` (roster + personas), ``j4_collab.json`` (sessions).
"""
from __future__ import annotations

import threading

from . import store

AGENTS_FILE = "j4_agents.json"
COLLAB_FILE = "j4_collab.json"
MAX_SESSIONS = 60

_LOCK = threading.RLock()
_RUNNER = {"fn": None}
_CONTEXT = {}


# ---------------------------------------------------------------------------
# defaults
# ---------------------------------------------------------------------------
def default_personas() -> list:
    return [
        {"id": "concise", "name": "Concise Operator",
         "emoji": "⚡", "traits": ["direct", "no filler", "action first"],
         "tone": "neutral", "verbosity": 1, "formality": 2, "creativity": 2,
         "risk_appetite": 2, "autonomy": 4,
         "instructions": "Answer in the fewest words that still prove the work. "
                         "Never pad, never apologise, never repeat the request."},
        {"id": "analyst", "name": "Deep Analyst",
         "emoji": "🔬", "traits": ["methodical", "evidence driven", "sceptical"],
         "tone": "precise", "verbosity": 4, "formality": 3, "creativity": 2,
         "risk_appetite": 1, "autonomy": 2,
         "instructions": "Show your reasoning in short numbered steps. Cite the "
                         "tool output that supports every claim. Flag uncertainty."},
        {"id": "builder", "name": "Pragmatic Builder",
         "emoji": "🛠", "traits": ["ship it", "test first", "minimal diff"],
         "tone": "technical", "verbosity": 2, "formality": 1, "creativity": 3,
         "risk_appetite": 3, "autonomy": 4,
         "instructions": "Prefer working code over prose. Make the smallest change "
                         "that solves the problem, then run it to prove it works."},
        {"id": "creative", "name": "Creative Writer",
         "emoji": "✍️", "traits": ["expressive", "structured", "audience aware"],
         "tone": "warm", "verbosity": 4, "formality": 2, "creativity": 5,
         "risk_appetite": 3, "autonomy": 3,
         "instructions": "Write with rhythm and clarity. Lead with the point, then "
                         "support it. Vary sentence length; avoid clichés."},
        {"id": "auditor", "name": "Careful Auditor",
         "emoji": "🛡", "traits": ["paranoid", "checks everything", "cautious"],
         "tone": "formal", "verbosity": 3, "formality": 4, "creativity": 1,
         "risk_appetite": 1, "autonomy": 1,
         "instructions": "Assume nothing. Verify every mutation with a read-back. "
                         "Refuse to declare success without proof, and list risks."},
        {"id": "scout", "name": "Fast Scout",
         "emoji": "🛰", "traits": ["curious", "broad", "quick"],
         "tone": "casual", "verbosity": 2, "formality": 1, "creativity": 3,
         "risk_appetite": 3, "autonomy": 4,
         "instructions": "Cover ground fast. Gather facts from many sources, then "
                         "summarise what matters and what can be ignored."},
    ]


def default_agents() -> list:
    return [
        {"id": "orchestrator", "name": "Orchestrator", "emoji": "🧭",
         "role": "Plans the work, delegates to specialists and assembles the answer.",
         "persona": "concise", "model": "", "tools": "*", "enabled": True,
         "capabilities": ["planning", "delegation", "synthesis"]},
        {"id": "researcher", "name": "Researcher", "emoji": "🔎",
         "role": "Finds information on the machine and the web and cites sources.",
         "persona": "scout", "model": "", "tools": "*", "enabled": True,
         "capabilities": ["web", "files", "summarising"]},
        {"id": "coder", "name": "Coder", "emoji": "💻",
         "role": "Writes, edits, runs and debugs code.",
         "persona": "builder", "model": "", "tools": "*", "enabled": True,
         "capabilities": ["coding", "testing", "refactoring"]},
        {"id": "writer", "name": "Writer", "emoji": "📝",
         "role": "Turns results into clear documents, emails and reports.",
         "persona": "creative", "model": "", "tools": "*", "enabled": True,
         "capabilities": ["writing", "editing", "summarising"]},
        {"id": "analyst", "name": "Analyst", "emoji": "📊",
         "role": "Reads data, finds patterns and reports what it means.",
         "persona": "analyst", "model": "", "tools": "*", "enabled": True,
         "capabilities": ["data", "charts", "reasoning"]},
        {"id": "reviewer", "name": "Reviewer", "emoji": "🛡",
         "role": "Checks another agent's work and rejects anything unproven.",
         "persona": "auditor", "model": "", "tools": "*", "enabled": True,
         "capabilities": ["review", "verification", "risk"]},
    ]


# ---------------------------------------------------------------------------
# storage
# ---------------------------------------------------------------------------
def _load() -> dict:
    d = store.read_json(AGENTS_FILE, None)
    if not isinstance(d, dict):
        d = {}
    changed = False
    if not isinstance(d.get("agents"), list) or not d["agents"]:
        d["agents"] = default_agents()
        changed = True
    if not isinstance(d.get("personas"), list) or not d["personas"]:
        d["personas"] = default_personas()
        changed = True
    if not d.get("default_agent"):
        d["default_agent"] = d["agents"][0]["id"] if d["agents"] else ""
        changed = True
    if changed:
        store.write_json(AGENTS_FILE, d)
    return d


def _save(d: dict) -> bool:
    return store.write_json(AGENTS_FILE, d)


def _clean_agent(raw: dict, existing: dict = None) -> dict:
    existing = existing or {}
    a = dict(existing)
    a["name"] = str(raw.get("name") or a.get("name") or "Untitled agent").strip()[:80]
    a["role"] = str(raw.get("role") or a.get("role") or "").strip()[:400]
    a["emoji"] = str(raw.get("emoji") or a.get("emoji") or "🤖").strip()[:4]
    a["persona"] = str(raw.get("persona") or a.get("persona") or "concise")
    a["model"] = str(raw.get("model") or a.get("model") or "").strip()[:120]
    a["system_prompt"] = str(raw.get("system_prompt") or a.get("system_prompt") or "")[:4000]
    a["notes"] = str(raw.get("notes") or a.get("notes") or "")[:1000]
    tools = raw.get("tools", a.get("tools", "*"))
    if isinstance(tools, str):
        tools = "*" if tools.strip() in ("*", "*all*", "all", "") else \
            [t.strip() for t in tools.split(",") if t.strip()]
    if not isinstance(tools, list):
        tools = "*"
    a["tools"] = tools
    caps = raw.get("capabilities", a.get("capabilities", []))
    if isinstance(caps, str):
        caps = [c.strip() for c in caps.split(",") if c.strip()]
    a["capabilities"] = caps if isinstance(caps, list) else []
    a["enabled"] = bool(raw.get("enabled", a.get("enabled", True)))
    a["temperature"] = raw.get("temperature", a.get("temperature", None))
    if a["temperature"] is not None:
        try:
            a["temperature"] = max(0.0, min(2.0, float(a["temperature"])))
        except Exception:
            a["temperature"] = None
    if not a.get("id"):
        a["id"] = store.new_id("ag")
        a["created"] = store.now()
    a.setdefault("created", store.now())
    a["updated"] = store.now()
    return a


def _clean_persona(raw: dict, existing: dict = None) -> dict:
    existing = existing or {}
    p = dict(existing)
    p["name"] = str(raw.get("name") or p.get("name") or "Untitled persona").strip()[:60]
    p["emoji"] = str(raw.get("emoji") or p.get("emoji") or "🎭").strip()[:4]
    p["tone"] = str(raw.get("tone") or p.get("tone") or "neutral")[:40]
    p["instructions"] = str(raw.get("instructions") or p.get("instructions") or "")[:2000]
    traits = raw.get("traits", p.get("traits", []))
    if isinstance(traits, str):
        traits = [t.strip() for t in traits.split(",") if t.strip()]
    p["traits"] = traits if isinstance(traits, list) else []
    for k in ("verbosity", "formality", "creativity", "risk_appetite", "autonomy"):
        try:
            p[k] = max(1, min(5, int(raw.get(k, p.get(k, 3)))))
        except Exception:
            p[k] = 3
    if not p.get("id"):
        p["id"] = store.new_id("pe")
    p["updated"] = store.now()
    return p


# ---------------------------------------------------------------------------
# agent CRUD  (feature 3 + 9)
# ---------------------------------------------------------------------------
def list_agents() -> list:
    return _load()["agents"]


def get_agent(aid: str):
    for a in list_agents():
        if a.get("id") == aid:
            return a
    return None


def create_agent(payload: dict):
    with _LOCK:
        d = _load()
        a = _clean_agent(payload or {})
        a["id"] = store.new_id("ag")
        a["created"] = store.now()
        d["agents"].append(a)
        _save(d)
        store.to_journal("agent_created", agent=a["name"], agent_id=a["id"], role=a["role"])
        return a


def update_agent(aid: str, payload: dict):
    with _LOCK:
        d = _load()
        for i, a in enumerate(d["agents"]):
            if a.get("id") == aid:
                new = _clean_agent(payload or {}, existing=a)
                new["id"] = aid
                d["agents"][i] = new
                _save(d)
                store.to_journal("agent_updated", agent=new["name"], agent_id=aid)
                return new
        return None


def delete_agent(aid: str):
    with _LOCK:
        d = _load()
        before = len(d["agents"])
        if before <= 1:
            return {"ok": False, "error": "at least one agent must remain"}
        gone = [a for a in d["agents"] if a.get("id") == aid]
        d["agents"] = [a for a in d["agents"] if a.get("id") != aid]
        if len(d["agents"]) == before:
            return {"ok": False, "error": "agent not found"}
        if d.get("default_agent") == aid:
            d["default_agent"] = d["agents"][0]["id"]
        _save(d)
        store.to_journal("agent_deleted",
                         agent=(gone[0].get("name") if gone else aid), agent_id=aid)
        return {"ok": True, "deleted": aid}


def set_default_agent(aid: str):
    with _LOCK:
        d = _load()
        if not any(a.get("id") == aid for a in d["agents"]):
            return {"ok": False, "error": "agent not found"}
        d["default_agent"] = aid
        _save(d)
        return {"ok": True, "default_agent": aid}


def default_agent_id() -> str:
    return _load().get("default_agent") or ""


# ---------------------------------------------------------------------------
# persona CRUD
# ---------------------------------------------------------------------------
def list_personas() -> list:
    return _load()["personas"]


def get_persona(pid: str):
    for p in list_personas():
        if p.get("id") == pid:
            return p
    return None


def create_persona(payload: dict):
    with _LOCK:
        d = _load()
        p = _clean_persona(payload or {})
        p["id"] = store.new_id("pe")
        d["personas"].append(p)
        _save(d)
        return p


def update_persona(pid: str, payload: dict):
    with _LOCK:
        d = _load()
        for i, p in enumerate(d["personas"]):
            if p.get("id") == pid:
                new = _clean_persona(payload or {}, existing=p)
                new["id"] = pid
                d["personas"][i] = new
                _save(d)
                return new
        return None


def delete_persona(pid: str):
    with _LOCK:
        d = _load()
        if len(d["personas"]) <= 1:
            return {"ok": False, "error": "at least one persona must remain"}
        n = len(d["personas"])
        d["personas"] = [p for p in d["personas"] if p.get("id") != pid]
        if len(d["personas"]) == n:
            return {"ok": False, "error": "persona not found"}
        # agents that used it fall back to the first persona
        for a in d["agents"]:
            if a.get("persona") == pid:
                a["persona"] = d["personas"][0]["id"]
        _save(d)
        return {"ok": True, "deleted": pid}


# ---------------------------------------------------------------------------
# prompt compilation
# ---------------------------------------------------------------------------
def persona_block(persona: dict) -> str:
    if not persona:
        return ""
    scale = ("", "minimal", "low", "balanced", "high", "maximum")
    lines = [f"# Personality — {persona.get('name', '')} {persona.get('emoji', '')}".rstrip()]
    if persona.get("traits"):
        lines.append("Traits: " + ", ".join(persona["traits"]))
    lines.append(
        "Style: tone={tone} · verbosity={verbosity} · formality={formality} · "
        "creativity={creativity} · risk appetite={risk} · autonomy={autonomy}".format(
            tone=persona.get("tone", "neutral"),
            verbosity=scale[persona.get("verbosity", 3)],
            formality=scale[persona.get("formality", 3)],
            creativity=scale[persona.get("creativity", 3)],
            risk=scale[persona.get("risk_appetite", 3)],
            autonomy=scale[persona.get("autonomy", 3)]))
    if persona.get("instructions"):
        lines.append("Instructions: " + persona["instructions"])
    return "\n".join(lines)


def prompt_for(aid: str) -> str:
    """The system-prompt fragment for one agent (persona + role + own prompt)."""
    a = get_agent(aid)
    if not a:
        return ""
    parts = [f"# You are {a.get('name', 'Agent')} {a.get('emoji', '')}".rstrip()]
    if a.get("role"):
        parts.append("Role: " + a["role"])
    if a.get("capabilities"):
        parts.append("You are good at: " + ", ".join(a["capabilities"]))
    pb = persona_block(get_persona(a.get("persona")))
    if pb:
        parts.append(pb)
    if a.get("system_prompt"):
        parts.append(a["system_prompt"])
    return "\n\n".join(parts)


def roster_text(only_enabled: bool = True) -> str:
    """One-line-per-agent roster — injected into the main prompt as context."""
    out = []
    for a in list_agents():
        if only_enabled and not a.get("enabled", True):
            continue
        p = get_persona(a.get("persona")) or {}
        out.append(f"- {a.get('emoji', '')} {a.get('name')} "
                   f"(persona: {p.get('name', '—')}): {a.get('role', '')}")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# collaboration  (feature 9)
# ---------------------------------------------------------------------------
MODES = ("sequential", "parallel", "review", "debate")


def set_runner(fn) -> None:
    """Register the function that actually runs one agent turn.

    Signature: ``fn(agent_id, task_text) -> (ok, text)``.  app.py wires this to
    the real AgentManager, so a collaboration performs genuine work.  When it is
    not set the collaboration is still created and fully planned.
    """
    _RUNNER["fn"] = fn


def runner_ready() -> bool:
    """True when a model runner is registered (i.e. collaborations really run)."""
    return bool(_RUNNER["fn"])


def resolve_agent_name(aid: str) -> str:
    """Map an agent **id** (``coder``) to the **display name** the LLM runner wants.

    The app's runner speaks display names (``"Researcher"``) while a collaboration
    step carries an id.  Falls back to the id itself.
    """
    aid = str(aid or "")
    agent = get_agent(aid)
    if agent and agent.get("name"):
        return agent["name"]
    for a in list_agents():
        if a.get("name") == aid:
            return a["name"]
    return aid


def sync_engine_agents() -> int:
    """Expose every j4 agent as a real agent inside the app's AgentManager.

    The app's AgentManager only knows its three built-ins (``macOS Auto-Pilot``,
    ``Vision``, ``Communications``).  A collaboration step names a j4 agent, so
    without this bridge the runner answers *"Agent 'Coder' not found."* — which
    is exactly what happened when the runner was first wired.
    """
    am = _CONTEXT.get("agent")
    if am is None or not hasattr(am, "agents"):
        return 0
    try:
        dp = am.get_default_provider()
        dm = am.get_default_model(dp)
    except Exception:
        dp, dm = "openai", "gpt-4o-mini"
    added = 0
    for a in list_agents():
        name = a.get("name")
        if not name:
            continue
        if name in am.agents:
            # keep the prompt in sync with edits made in the Agents panel
            try:
                am.agents[name]["system_prompt"] = prompt_for(a["id"])
            except Exception:
                pass
            continue
        am.agents[name] = {"provider": dp,
                           "model": a.get("model") or dm,
                           "system_prompt": prompt_for(a["id"]),
                           "description": a.get("role", "")}
        added += 1
    return added


def boot(context: dict = None) -> str:
    """Called once by :func:`j4.boot` when the server starts.

    This is the missing link: the app always built a real
    ``run_agent(text, agent_name)`` and handed it over in the context, but
    ``agents.py`` never picked it up, so ``_RUNNER["fn"]`` stayed ``None`` and
    every collaboration was only *planned*.  Now it is wired for real, and the
    j4 roster is pushed into the app's AgentManager so a step can name ``Coder``
    and the runner knows who that is.
    """
    context = context or {}
    _CONTEXT.update(context)
    fn = context.get("run_agent")
    if not callable(fn):
        return "no runner in context"
    synced = sync_engine_agents()

    def _runner(agent_id, task):
        # a j4 agent may have been created after boot — make sure it exists
        name = resolve_agent_name(agent_id)
        am = _CONTEXT.get("agent")
        if am is not None and hasattr(am, "agents") and name not in am.agents:
            try:
                sync_engine_agents()
            except Exception:
                pass
        return fn(task, name)

    set_runner(_runner)
    return (f"runner wired ({len(list_agents())} agents, "
            f"{synced} added to the app engine)")


def _sessions() -> list:
    d = store.read_json(COLLAB_FILE, None)
    return d.get("sessions", []) if isinstance(d, dict) else []


def _save_sessions(items: list) -> bool:
    return store.write_json(COLLAB_FILE, {"sessions": items[-MAX_SESSIONS:]})


def list_collabs() -> list:
    return _sessions()


def get_collab(cid: str):
    for s in _sessions():
        if s.get("id") == cid:
            return s
    return None


def _plan_steps(goal: str, mode: str, agents: list) -> list:
    """Build the ordered hand-off plan for a collaboration."""
    goal = (goal or "").strip()
    steps = []
    n = 0

    def add(agent, task, stage):
        nonlocal n
        n += 1
        steps.append({"n": n, "agent_id": agent.get("id"), "agent": agent.get("name"),
                      "emoji": agent.get("emoji", "🤖"), "stage": stage,
                      "task": task, "status": "queued", "output": ""})

    if mode == "parallel":
        for a in agents:
            add(a, f"Do your part of this goal from your own speciality "
                   f"({', '.join(a.get('capabilities') or []) or a.get('role', '')}). "
                   f"GOAL: {goal}", "work")
    elif mode == "review":
        worker = agents[0]
        reviewer = agents[1] if len(agents) > 1 else agents[0]
        fixer = agents[2] if len(agents) > 2 else worker
        add(worker, f"Produce the work for: {goal}", "work")
        add(reviewer, f"Review the work above for: {goal}. List every defect and "
                      f"anything that is not proven.", "review")
        add(fixer, f"Fix every defect the reviewer found and re-state the result "
                   f"for: {goal}", "fix")
    elif mode == "debate":
        adv = agents[0]
        crit = agents[1] if len(agents) > 1 else agents[0]
        judge = agents[2] if len(agents) > 2 else adv
        add(adv, f"Argue FOR the best way to do: {goal}. Be specific.", "advocate")
        add(crit, f"Argue AGAINST that plan and name every risk for: {goal}", "critic")
        add(judge, f"Weigh the two arguments and decide the plan for: {goal}", "judge")
    else:  # sequential pipeline
        total = len(agents)
        for i, a in enumerate(agents):
            prev = "the previous agent's output" if i else "nothing (you start)"
            add(a, f"Step {i + 1}/{total} of the pipeline. Using {prev}, do your part "
                   f"as {a.get('name')} ({a.get('role', '')}). GOAL: {goal}", "pipeline")
    return steps


def _persist(session: dict) -> None:
    """Replace (or append) one session in the store - safe from any thread."""
    with _LOCK:
        items = _sessions()
        for i, s in enumerate(items):
            if s.get("id") == session.get("id"):
                items[i] = session
                break
        else:
            items.append(session)
        _save_sessions(items)


def _session_progress(session: dict) -> dict:
    steps = session.get("steps") or []
    done = [s for s in steps if s.get("status") in ("done", "failed")]
    cur = ""
    for s in steps:
        if s.get("status") == "running":
            cur = s.get("agent") or s.get("agent_id") or ""
            break
    return {"done": len(done), "total": len(steps), "current": cur,
            "percent": int(round(100.0 * len(done) / max(1, len(steps))))}


def _run_one(session: dict, step: dict, ctx: str = "") -> dict:
    """Execute a single collaboration step through the registered runner."""
    runner = _RUNNER["fn"]
    step["status"] = "running"
    session["progress"] = _session_progress(session)
    _persist(session)
    task = step.get("task") or ""
    if ctx:
        task += "\n\nCONTEXT FROM PREVIOUS STEP:\n" + ctx[-4000:]
    ok, text = False, ""
    try:
        ok, text = runner(step.get("agent_id"), task)
    except Exception as e:
        ok, text = False, f"{type(e).__name__}: {e}"
    step["status"] = "done" if ok else "failed"
    step["output"] = str(text or "")[:8000]
    step["finished"] = store.stamp()
    session["progress"] = _session_progress(session)
    _persist(session)
    return step


def execute_session(session: dict) -> dict:
    """Run every step of a session and persist progress as it goes.

    ``parallel`` really runs the steps concurrently (thread pool); the other
    modes are a pipeline that hands each step the previous output.
    """
    steps = session.get("steps") or []
    mode = session.get("mode", "sequential")
    session["status"] = "running"
    session["executed"] = True
    session["started_run"] = store.stamp()
    session["error"] = ""
    try:
        if mode == "parallel" and len(steps) > 1:
            from concurrent.futures import ThreadPoolExecutor
            workers = min(4, len(steps))
            with ThreadPoolExecutor(max_workers=workers,
                                    thread_name_prefix="collab-step") as ex:
                futures = [ex.submit(_run_one, session, st) for st in steps]
                for f in futures:
                    try:
                        f.result()
                    except Exception as e:          # pragma: no cover
                        session["error"] = f"{type(e).__name__}: {e}"
        else:
            ctx = ""
            for st in steps:
                _run_one(session, st, ctx)
                if st.get("status") == "done":
                    ctx = st.get("output") or ctx
        failed = [s for s in steps if s.get("status") == "failed"]
        session["status"] = "completed" if not failed else "completed_with_errors"
    except Exception as e:                          # pragma: no cover
        session["status"] = "error"
        session["error"] = f"{type(e).__name__}: {e}"
    session["finished"] = store.stamp()
    session["progress"] = _session_progress(session)
    _persist(session)
    try:
        store.to_journal("collab_finished", collab_id=session.get("id"),
                         status=session.get("status"), goal=(session.get("goal") or "")[:120])
    except Exception:
        pass
    return session


def start_collab(goal: str, agent_ids: list = None, mode: str = "sequential",
                 execute: bool = True, wait: bool = False) -> dict:
    """Create a collaboration.

    With a runner registered and ``execute=True`` the work starts immediately on
    a **background thread** so the HTTP request returns at once and the UI can
    poll ``agents/collabs`` for live progress.  ``wait=True`` blocks until it is
    finished (used by tests and by the CLI).
    """
    goal = str(goal or "").strip()
    if not goal:
        return {"ok": False, "error": "goal is required"}
    mode = str(mode or "sequential").lower()
    if mode not in MODES:
        mode = "sequential"
    d = _load()
    by_id = {a["id"]: a for a in d["agents"]}
    chosen = [by_id[i] for i in (agent_ids or []) if i in by_id and by_id[i].get("enabled", True)]
    if not chosen:
        chosen = [a for a in d["agents"] if a.get("enabled", True)]
    if not chosen:
        return {"ok": False, "error": "no enabled agents"}
    if mode in ("review", "debate") and len(chosen) < 2:
        # borrow from the roster so the mode has the agents it needs
        for a in d["agents"]:
            if a not in chosen:
                chosen.append(a)
            if len(chosen) >= (3 if mode == "debate" else 2):
                break

    session = {"id": store.new_id("co"), "goal": goal, "mode": mode,
               "agents": [a["id"] for a in chosen],
               "agent_names": [a.get("name") for a in chosen],
               "steps": _plan_steps(goal, mode, chosen),
               "status": "planned", "created": store.stamp(), "started": store.now(),
               "finished": None, "executed": False, "note": "",
               "progress": {"done": 0, "total": 0, "current": "", "percent": 0},
               "error": ""}
    session["progress"] = _session_progress(session)

    runner = _RUNNER["fn"]
    if execute and runner:
        session["status"] = "running"
        session["executed"] = True
        _persist(session)
        if wait:
            execute_session(session)
        else:
            t = threading.Thread(target=execute_session, args=(session,), daemon=True,
                                 name="collab-" + str(session["id"]))
            t.start()
    else:
        session["note"] = ("No model runner is registered - the collaboration was planned "
                           "and saved, but no agent was executed."
                           if execute else "planned only (execute=false)")
        session["status"] = "planned"
        _persist(session)

    store.to_journal("collab_started", goal=goal[:160], mode=mode,
                     agents=session["agent_names"], collab_id=session["id"],
                     status=session["status"])
    return {"ok": True, "session": session}


def delete_collab(cid: str):
    items = [s for s in _sessions() if s.get("id") != cid]
    _save_sessions(items)
    return {"ok": True, "deleted": cid}


# ---------------------------------------------------------------------------
# HTTP routes
# ---------------------------------------------------------------------------
def _qs1(qs, k, d=""):
    v = (qs or {}).get(k)
    if isinstance(v, list):
        return v[0] if v else d
    return v if v is not None else d


def get_agents(qs):
    d = _load()
    return {"ok": True, "agents": d["agents"], "personas": d["personas"],
            "default_agent": d.get("default_agent", ""),
            "modes": list(MODES),
            "runner_ready": bool(_RUNNER["fn"])}


def get_agent_one(qs):
    aid = _qs1(qs, "id")
    a = get_agent(aid)
    if not a:
        return {"ok": False, "error": "agent not found"}
    return {"ok": True, "agent": a, "prompt": prompt_for(aid)}


def get_personas(qs):
    return {"ok": True, "personas": list_personas()}


def get_collabs(qs):
    return {"ok": True, "sessions": _sessions()[::-1], "modes": list(MODES)}


def post_agent_create(body):
    return {"ok": True, "agent": create_agent(body or {})}


def post_agent_update(body):
    a = update_agent((body or {}).get("id", ""), body or {})
    return {"ok": bool(a), "agent": a} if a else {"ok": False, "error": "agent not found"}


def post_agent_delete(body):
    return delete_agent((body or {}).get("id", ""))


def post_agent_default(body):
    return set_default_agent((body or {}).get("id", ""))


def post_persona_create(body):
    return {"ok": True, "persona": create_persona(body or {})}


def post_persona_update(body):
    p = update_persona((body or {}).get("id", ""), body or {})
    return {"ok": bool(p), "persona": p} if p else {"ok": False, "error": "persona not found"}


def post_persona_delete(body):
    return delete_persona((body or {}).get("id", ""))


def post_collab_start(body):
    body = body or {}
    return start_collab(body.get("goal", ""), body.get("agents") or [],
                        body.get("mode", "sequential"),
                        execute=bool(body.get("execute", True)),
                        wait=bool(body.get("wait", False)))


def post_collab_delete(body):
    return delete_collab((body or {}).get("id", ""))


def post_agents_reset(body):
    d = _load()
    d["agents"] = default_agents()
    d["personas"] = default_personas()
    d["default_agent"] = d["agents"][0]["id"]
    _save(d)
    return {"ok": True, "agents": d["agents"], "personas": d["personas"]}


GET = {
    "agents": get_agents,
    "agents/one": get_agent_one,
    "agents/personas": get_personas,
    "agents/collabs": get_collabs,
}
POST = {
    "agents/create": post_agent_create,
    "agents/update": post_agent_update,
    "agents/delete": post_agent_delete,
    "agents/default": post_agent_default,
    "agents/persona/create": post_persona_create,
    "agents/persona/update": post_persona_update,
    "agents/persona/delete": post_persona_delete,
    "agents/collab/start": post_collab_start,
    "agents/collab/delete": post_collab_delete,
    "agents/reset": post_agents_reset,
}
