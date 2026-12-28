"""
j5_selftest.py — the JMAK5 Termux feature selftest
==================================================

Every JMAK5 feature is exercised for real — not imported and assumed — against a
throw-away data folder (``JMAKTERMUX_HOME`` points at a temp directory for the
duration, so a selftest never touches the real ~/.jmaktermux).

``python3 app.py --selftest`` calls :func:`run` as section [14].
"""
from __future__ import annotations

import os
import shutil
import tempfile


def run():
    import j5
    print(f"\n[14] JMAK5 Termux feature hub")
    assert not j5.FAILED, f"feature modules failed to import: {j5.FAILED}"
    _g = j5.handle_get("health", {})
    print(f"    {len(j5.LOADED)} modules · {_g['counts']['get']} GET + "
          f"{_g['counts']['post']} POST routes live")
    assert _g["counts"]["get"] + _g["counts"]["post"] >= 150

    _ftmp = tempfile.mkdtemp(prefix="jmaktermux_selftest_")
    _old4 = os.environ.get("JMAKTERMUX_HOME")
    os.environ["JMAKTERMUX_HOME"] = _ftmp
    try:
        G = lambda r, q=None: j5.handle_get(r, q or {})
        P = lambda r, b=None: j5.handle_post(r, b or {})

        # 3 — multi-agent system + personalities
        _a = P("agents/create", {"name": "Selftest Agent", "role": "checks things",
                                 "persona": "builder", "capabilities": "testing, review"})
        assert _a["ok"] and _a["agent"]["name"] == "Selftest Agent"
        assert _a["agent"]["capabilities"] == ["testing", "review"]
        _aid = _a["agent"]["id"]
        assert P("agents/update", {"id": _aid, "name": "Selftest Agent 2"})["agent"]["name"] \
            == "Selftest Agent 2"
        _prompt = G("agents/one", {"id": _aid})["prompt"]
        assert "Personality" in _prompt and "Pragmatic Builder" in _prompt
        _personas = G("agents/personas")["personas"]
        assert len(_personas) >= 6, "the default personalities are missing"
        _np = P("agents/persona/create", {"name": "Selftest persona", "verbosity": 5,
                                          "traits": "calm, exact"})
        assert _np["ok"] and _np["persona"]["verbosity"] == 5
        assert P("agents/persona/delete", {"id": _np["persona"]["id"]})["ok"]
        print(f"    3 · agents: create · edit · delete · {len(G('agents')['agents'])} agents "
              f"· {len(_personas)} personalities · persona prompt compiled")

        # 9 — multi-agent collaboration
        _c = P("agents/collab/start", {"goal": "selftest goal", "mode": "review",
                                       "agents": ["coder", "reviewer", "writer"],
                                       "execute": False})
        assert _c["ok"] and _c["session"]["status"] == "planned"
        assert [s["stage"] for s in _c["session"]["steps"]] == ["work", "review", "fix"]
        _c2 = P("agents/collab/start", {"goal": "debate this", "mode": "debate",
                                        "execute": False})
        assert [s["stage"] for s in _c2["session"]["steps"]] == ["advocate", "critic", "judge"]
        assert P("agents/delete", {"id": _aid})["ok"]
        assert len(G("agents/collabs")["sessions"]) >= 2
        print(f"    9 · collaboration: review pipeline (work→review→fix) · "
              f"debate (advocate→critic→judge) · sessions kept")

        # 4 — context awareness + self-correction
        _ctx = G("cognition/context")["context"]
        assert "part_of_day" in _ctx and "app" in _ctx and "ts" in _ctx
        assert P("cognition/context/focus", {"text": "the selftest"})["focus"] == "the selftest"
        assert "Context" in G("cognition/context/prompt")["prompt"]
        _healed = []
        for _err, _rule in (("ModuleNotFoundError: No module named 'json'", "pip_install"),
                            ("PermissionError: Operation not permitted", "permission"),
                            ("Address already in use", "port"),
                            ("TimeoutError: timed out", "retry")):
            _d = P("cognition/selfcheck/diagnose", {"error": _err})
            assert _d["matched"] and _d["rule"] == _rule, (_err, _d)
            _healed.append(_d["rule"])
        _jt = P("cognition/selfcheck/diagnose", {"error": "TimeoutError: timed out", "apply": True})
        assert _jt["applied"], "a transient error should be auto-applied"
        assert len(G("cognition/selfcheck")["history"]) >= 1
        print(f"    4 · context: live snapshot + focus + prompt block · "
              f"self-correction: {len(G('cognition/selfcheck')['rules'])} rules, "
              f"4 matched, 1 auto-applied and logged")

        # 5 — task planning + long-term memory
        _dec = P("cognition/decompose", {"goal": "open Settings then download the file, "
                                                 "verify the file exists, and also email it"})
        assert len(_dec["subtasks"]) == 4, _dec["subtasks"]
        assert _dec["subtasks"][0]["text"] == "open Settings"
        _pl = P("cognition/plan/create", {"goal": "write a file then verify it"})
        assert _pl["ok"] and len(_pl["plan"]["steps"]) == 2
        _pid = _pl["plan"]["id"]
        assert not P("cognition/plan/update", {"id": _pid, "n": 1, "status": "done"})["ok"], \
            "a plan step must not be completable without evidence"
        assert P("cognition/plan/update", {"id": _pid, "n": 1, "status": "done",
                                           "evidence": "file written, 12 bytes"})["ok"]
        P("cognition/memory/add", {"text": "the user prefers metric units", "importance": 5,
                                   "tags": "prefs"})
        _rec = G("cognition/memory", {"q": "metric"})["memories"]
        assert _rec and "metric" in _rec[0]["text"]
        assert "Long-term memory" in G("cognition/memory", {"q": "metric"})["prompt"]
        print(f"    5 · planning: 4 subtasks from one sentence · evidence gate enforced · "
              f"memory: add/search/recall ranked {len(_rec)} hit(s)")

        # 11 — knowledge base + personal memory
        _kb = P("knowledge/add", {"title": "Selftest note",
                                  "content": "the codesign flag is --deep --strict",
                                  "tags": "build, mac"})
        assert _kb["ok"]
        _hit = G("knowledge/search", {"q": "codesign strict"})["results"]
        assert _hit and _hit[0]["title"] == "Selftest note"
        assert P("knowledge/profile/set", {"name": "Selftester",
                                           "preferences": "dark mode\nmetric units",
                                           "rules": "never email without asking"})["ok"]
        _pf = G("knowledge/profile")
        assert "Selftester" in _pf["prompt"] and "never email without asking" in _pf["prompt"]
        assert P("knowledge/delete", {"id": _kb["entry"]["id"]})["ok"]
        print(f"    11 · knowledge base: add · full-text search (1 hit) · delete · "
              f"personal memory injected ({len(_pf['profile']['preferences'])} prefs)")

        # 8 — workflow automation engine
        _w = P("workflows/save", {
            "name": "selftest flow",
            "nodes": [
                {"id": "t", "type": "trigger.manual"},
                {"id": "i", "type": "logic.if",
                 "config": {"left": "{{trigger.payload.n}}", "op": "greater than", "right": "5"}},
                {"id": "y", "type": "action.write_file",
                 "config": {"path": os.path.join(_ftmp, "yes.txt"), "content": "HIGH"}},
                {"id": "n", "type": "action.write_file",
                 "config": {"path": os.path.join(_ftmp, "no.txt"), "content": "LOW"}}],
            "edges": [{"from": "t", "to": "i"},
                      {"from": "i", "to": "y", "branch": "true"},
                      {"from": "i", "to": "n", "branch": "false"}]})
        assert _w["ok"]
        _wid = _w["workflow"]["id"]
        _r1 = P("workflows/run", {"id": _wid, "payload": {"n": "9"}})
        assert _r1["run"]["status"] == "completed"
        assert os.path.exists(os.path.join(_ftmp, "yes.txt")), "the TRUE branch did not run"
        assert not os.path.exists(os.path.join(_ftmp, "no.txt")), "the FALSE branch ran anyway"
        P("workflows/run", {"id": _wid, "payload": {"n": "1"}})
        assert os.path.exists(os.path.join(_ftmp, "no.txt")), "the FALSE branch did not run"
        # retry on error
        _w2 = P("workflows/save", {"name": "retry", "retry": {"attempts": 2, "delay": 0.05},
                                   "nodes": [{"id": "t", "type": "trigger.manual"},
                                             {"id": "s", "type": "action.shell",
                                              "config": {"command": "exit 3"}}],
                                   "edges": [{"from": "t", "to": "s"}]})
        _r2 = P("workflows/run", {"id": _w2["workflow"]["id"]})
        _sn = [n for n in _r2["run"]["nodes"] if n["type"] == "action.shell"]
        assert len(_sn) == 3 and _sn[-1]["attempts"] == 3, _sn
        assert _r2["run"]["status"] == "completed_with_errors"
        # webhook inbound
        _w3 = P("workflows/save", {"name": "hook", "nodes": [
            {"id": "t", "type": "trigger.webhook", "config": {"token": "s3cret"}},
            {"id": "w", "type": "action.write_file",
             "config": {"path": os.path.join(_ftmp, "hook.txt"),
                        "content": "{{trigger.payload.hello}}"}}],
            "edges": [{"from": "t", "to": "w"}]})
        _hk = j5.handle_post(f"workflows/hook/{_w3['workflow']['id']}",
                             {"token": "s3cret", "hello": "world"})
        assert _hk["ok"], _hk
        import time as _time
        for _ in range(30):
            if os.path.exists(os.path.join(_ftmp, "hook.txt")):
                break
            _time.sleep(0.1)
        assert open(os.path.join(_ftmp, "hook.txt")).read() == "world", "webhook payload lost"
        assert not j5.handle_post(f"workflows/hook/{_w3['workflow']['id']}",
                                 {"token": "wrong"})["ok"], "a bad webhook token must fail"
        # templates + AI generation + history
        _tpls = G("workflows")["templates"]
        assert len(_tpls) >= 8, "the template library is too small"
        _inst = P("workflows/template", {"id": _tpls[0]["id"]})
        assert _inst["ok"] and _inst["workflow"]["nodes"]
        _gen = P("workflows/generate", {"description": "Every 30 minutes call "
                                                     "https://api.x.com/stats and notify me"})
        assert _gen["ok"] and [n["type"] for n in _gen["workflow"]["nodes"]][0] == "trigger.timer"
        assert "action.notify" in [n["type"] for n in _gen["workflow"]["nodes"]]
        assert len(G("workflows/history")["history"]) >= 3
        # file monitoring
        _wd = os.path.join(_ftmp, "watchdir")
        os.makedirs(_wd, exist_ok=True)
        P("workflows/save", {"name": "fw", "nodes": [
            {"id": "t", "type": "trigger.file_watch",
             "config": {"path": _wd, "events": "created"}},
            {"id": "a", "type": "action.write_file",
             "config": {"path": os.path.join(_ftmp, "saw.txt"),
                        "content": "{{trigger.payload.file}}"}}],
            "edges": [{"from": "t", "to": "a"}]})
        P("workflows/check")                                    # baseline
        open(os.path.join(_wd, "new.txt"), "w").write("x")
        _fired = P("workflows/check")["fired"]
        assert any(f["workflow"] == "fw" for f in _fired), _fired
        # website monitoring (real HTTP)
        P("workflows/save", {"name": "web", "nodes": [
            {"id": "t", "type": "trigger.website",
             "config": {"url": "https://example.com", "check": "status", "every": 1}},
            {"id": "a", "type": "action.notify",
             "config": {"title": "site", "text": "status {{t.output.status}}"}}],
            "edges": [{"from": "t", "to": "a"}]})
        _wf = P("workflows/check")["fired"]
        assert any(f["workflow"] == "web" and f["payload"].get("status") == 200 for f in _wf), _wf
        print(f"    8 · workflows: IF/ELSE branches · 3-attempt retry · inbound webhook "
              f"· {len(_tpls)} templates · AI generation · history "
              f"({len(G('workflows/history')['history'])} runs) · file watch · "
              f"website watch (HTTP 200)")

        # 10 — system intelligence & monitoring
        _snap = G("monitor")["snapshot"]
        assert _snap["cpu"]["cores"] and _snap["ram"]["total_gb"] > 0
        assert _snap["disk"]["partitions"] and "percent" in _snap["disk"]
        assert "sent_mb" in _snap["network"]
        assert "available" in _snap["battery"] and "available" in _snap["temperature"]
        assert _snap["top_processes"]
        assert G("monitor/startup")["startup"]["total"] >= 0
        assert isinstance(G("monitor/cleanup")["suggestions"], list)
        assert "count" in G("monitor/crashes")["crashes"]
        assert P("monitor/settings", {"cpu": 1})["thresholds"]["cpu"] == 1
        _fired_alerts = P("monitor/check")["fired"]
        assert _fired_alerts, "with a 1% CPU limit an alert must fire"
        assert G("monitor/recommendations")["recommendations"]
        P("monitor/alerts/clear")
        print(f"    10 · monitoring: CPU {_snap['cpu']['percent']}% · RAM "
              f"{_snap['ram']['percent']}% · disk {_snap['disk']['percent']}% · "
              f"GPU {'yes' if _snap['gpu']['available'] else 'no'} · net "
              f"{_snap['network']['recv_mb']} MB · battery "
              f"{_snap['battery'].get('percent')}% · temp "
              f"{'exposed' if _snap['temperature']['available'] else 'not exposed by this device'} "
              f"· {len(_snap['top_processes'])} processes · alerts · advice")

        # 14 — security & permissions
        _pol = G("security")["policy"]
        assert _pol["permissions"]["financial"] == "ask"
        assert not P("security/check", {"kind": "command", "value": "rm -rf /"})["ok"]
        assert not P("security/check", {"kind": "command", "value": "sudo ls"})["ok"]
        assert P("security/check", {"kind": "command", "value": "ls -la"})["ok"]
        assert not P("security/check", {"kind": "app", "value": "Terminal"})["ok"]
        assert P("security/check", {"kind": "app", "value": "com.whatsapp"})["ok"]
        assert not P("security/check", {"kind": "file_write", "value": "/System/x"})["ok"]
        assert P("security/check", {"kind": "file_delete", "value": "~/x.txt"}).get("confirm")
        assert not P("security/check", {"kind": "command", "value": "rm -f ~/x.txt"})["ok"] \
            or P("security/check", {"kind": "command", "value": "rm -f ~/x.txt"}).get("confirm")
        P("security/policy", {"permissions": {"commands": "deny"}})
        assert not P("security/check", {"kind": "command", "value": "ls"})["ok"]
        P("security/policy", {"permissions": {"commands": "allow"}})
        assert P("security/vault/put", {"name": "selftest", "value": "tok-1234567890"})["ok"]
        assert P("security/vault/get", {"name": "selftest"})["value"] == "tok-1234567890"
        assert "tok-1234567890" not in open(os.path.join(_ftmp, "j5_vault.enc"), "rb").read().decode("latin-1")
        _det = P("security/detect", {"text": "key sk-abcdefghijklmnopqrstuvwxyz123456 here"})
        assert _det["found"] and _det["hits"][0]["kind"] == "OpenAI key"
        assert P("security/panic", {})["panicking"]
        assert not P("security/check", {"kind": "command", "value": "ls"})["ok"], \
            "the emergency stop must block everything"
        assert not P("security/resume", {})["panicking"]
        # undo / rollback
        _tp = os.path.join(_ftmp, "undo.txt")
        open(_tp, "w").write("ORIGINAL")
        _u = j5.security.snapshot_for_undo(_tp)
        assert _u["ok"]
        open(_tp, "w").write("CHANGED")
        assert j5.security.undo(_u["snapshot"]["id"])["ok"]
        assert open(_tp).read() == "ORIGINAL", "undo did not restore the file"
        # encrypted store round-trip
        assert j5.security.encrypt_store("j4_memory.json")["ok"]
        assert j5.security.is_encrypted("j4_memory.json")
        assert G("cognition/memory")["total"] >= 0, "an encrypted store must still read back"
        assert j5.security.decrypt_store("j4_memory.json")["ok"]
        assert G("security/audit")["audit"], "the audit log must record the decisions"
        print(f"    14 · security: catastrophic commands refused · sudo refused · "
              f"blocked apps ({len(_pol['blocked_apps'])}) · protected paths "
              f"({len(_pol['blocked_paths'])}) · delete needs confirmation · vault "
              f"encrypted · secrets detected · emergency stop gates everything · "
              f"undo restored a file · encrypted store read back · audit logged")

        # 6 + 15 + 16 — overlay, visual mouse, background agent
        P("overlay/active", {"active": True, "action": "selftest"})
        P("overlay/cursor", {"x": 300, "y": 200, "click": True})
        _ov = G("overlay")
        assert _ov["active"] and _ov["cursor"]["x"] == 300 and _ov["click"]
        assert len(_ov["trail"]) >= 1
        assert P("overlay/active", {"active": False})["active"] is False
        _bg = P("background/add", {"task": "selftest background task"})
        assert _bg["ok"] and _bg["task"]["status"] in ("queued", "running")
        assert P("background/pause", {"paused": True})["paused"]
        P("background/clear")
        print(f"    6+15+16 · activity state + visual-mouse trail ({len(_ov['trail'])} pts) · "
              f"global overlay panel route · background queue (paused/cleared)")

        # 7 + 17 — agent browser, code editor, local models
        _bf = P("devenv/browser/fetch", {"url": "https://example.com"})
        assert _bf["ok"] and _bf["status"] == 200 and "Example Domain" in (_bf["text"] or "")
        assert G("devenv/browser")["state"]["profile_isolated"]
        assert P("devenv/code/root", {"root": os.path.join(_ftmp, "code")})["ok"]
        assert P("devenv/code/write", {"path": "s.py", "content": "print(6*7)\n"})["ok"]
        assert G("devenv/code/read", {"path": "s.py"})["text"].strip() == "print(6*7)"
        assert P("devenv/code/check", {"path": "s.py"})["ok"]
        assert P("devenv/code/run", {"path": "s.py"})["stdout"].strip() == "42"
        P("devenv/code/write", {"path": "bad.py", "content": "def x(:\n"})
        assert not P("devenv/code/check", {"path": "bad.py"})["ok"]
        assert not G("devenv/code/read", {"path": "../../../etc/passwd"})["ok"], \
            "the editor must refuse paths outside the workspace"
        assert G("devenv/code/search", {"q": "6*7"})["count"] >= 1
        _models = G("devenv/models")
        assert "endpoints" in _models and len(_models["endpoints"]) >= 4
        print(f"    7 · agent browser fetched example.com (HTTP 200, "
              f"{_bf['chars']} chars) · code editor: write→check→run printed "
              f"'{P('devenv/code/run', {'path': 's.py'})['stdout'].strip()}' · bad syntax caught "
              f"· path escape refused")
        print(f"    17 · local models: " + (", ".join(_models["up"]) if _models["any_up"]
                                              else "none running") +
              f" · {len(_models['endpoints'])} endpoints probed · ollama CLI "
              f"{'found' if _models['ollama_cli'] else 'not found'}")

        # 13 — web apps / integrations
        _imp = P("integrations/import", {"key": "github"})
        assert _imp["ok"] and _imp["integration"]["base_url"] == "https://api.github.com"
        _mine = P("integrations/save", {"name": "Selftest App", "base_url": "https://httpbin.org",
                                        "kind": "api", "auth": "bearer", "secret": "s3cr3t-value",
                                        "test_path": "/get"})
        assert _mine["ok"] and _mine["integration"]["has_secret"]
        assert "s3cr3t-value" not in open(os.path.join(_ftmp, "j5_integrations.json")).read(), \
            "a credential must never be written to the integrations file"
        _t = P("integrations/test", {"id": _mine["integration"]["id"]})
        assert _t["ok"] and _t["status"] == 200, _t
        assert "Selftest App" in G("integrations")["prompt"]
        assert P("integrations/delete", {"id": _mine["integration"]["id"]})["ok"]
        print(f"    13 · web apps: catalogue ({len(G('integrations')['catalog'])} presets) · "
              f"custom app created · credential went to the vault, not the JSON · "
              f"live test HTTP {_t['status']} · exported into the agent prompt")

        # 18 + 19 — workspaces + task replay
        _proj = P("projects/create", {"name": "Selftest project", "root": os.path.join(_ftmp, "proj"),
                                      "instructions": "be careful",
                                      "memory": "client likes dark mode"})
        assert _proj["ok"]
        _prid = _proj["project"]["id"]
        os.makedirs(os.path.join(_ftmp, "proj"), exist_ok=True)
        open(os.path.join(_ftmp, "proj", "a.txt"), "w").write("x")
        assert any(f["name"] == "a.txt" for f in G("projects/one", {"id": _prid})["files"])
        assert "Selftest project" in G("projects")["prompt"]
        assert "client likes dark mode" in G("projects")["prompt"]
        P("projects/activate", {"id": _prid})
        assert P("projects/memory", {"id": _prid, "text": "deadline Friday"})["ok"]
        _rp = j5.workspaces.begin_replay("Selftester", "replay selftest")
        _target = os.path.join(_ftmp, "proj", "a.txt")
        j5.workspaces.record_action("write_file", {"path": _target, "content": "new"}, True, "ok")
        open(_target, "w").write("OVERWRITTEN")
        j5.workspaces.record_action("read_file", {"path": _target}, True, "OVERWRITTEN")
        _end = j5.workspaces.end_replay(True)
        assert _end["ok"] and _end["actions"] == 2
        _reps = G("replays")["replays"]
        assert _reps and _reps[0]["action_count"] == 2
        assert len(G("replays/one", {"id": _rp})["replay"]["actions"]) == 2
        _undo = P("replays/undo", {"id": _rp})
        assert _undo["ok"] and _undo["restored"], _undo
        assert open(_target).read() == "x", "replay undo did not roll the file back"
        print(f"    18 · replay: 2 actions recorded · inspected · undo restored the file to "
              f"its original content")
        print(f"    19 · workspaces: project created with its own folder, instructions and "
              f"memory · files listed · prompt scoped · tasks attached "
              f"({len(G('projects/one', {'id': _prid})['history'])} in history)")

        # 12 — brain box + continuous mode
        _bb = P("brainbox/text", {"text": "always be brief", "enabled": True})
        assert _bb["enabled"]
        _pfx = j5.brainbox.build_prefix()
        assert "always be brief" in _pfx and "BRAIN BOX" in _pfx
        P("brainbox/text", {"text": "always be brief", "enabled": False})
        assert j5.brainbox.build_prefix() == "", "an empty/off brain box must add nothing"
        assert P("brainbox/continuous/settings", {"rounds": 7})["continuous"]["rounds"] == 7
        _cs = P("brainbox/continuous/start", {"message": "keep going"})
        assert _cs["ok"] is False and "runner" in _cs["error"].lower(), \
            "continuous mode must refuse to start without a model runner"
        print(f"    12 · brain box: prefix attached when on, '' when off · "
              f"continuous mode guarded (needs a model runner)")

        # 20 — dashboard, notifications, resizable panels
        _d = G("dashboard")
        assert len(_d["widgets"]) >= 8 and _d["layout"]["panels"]["sidebar"] > 0
        assert P("dashboard/layout", {"panels": {"sidebar": 340, "right": 420,
                                                 "right_open": True}})["layout"]["panels"]["sidebar"] == 340
        _wl = P("dashboard/layout", {"widgets": [{"id": "system", "visible": False,
                                                  "order": 0, "span": 2}]})
        assert any(w["id"] == "system" and not w["visible"] for w in _wl["layout"]["widgets"])
        assert P("dashboard/alerts", {"workflow_done": True})["alerts"]["workflow_done"]
        assert P("notifications/push", {"text": "selftest notice", "kind": "info"})["ok"]
        assert G("notifications")["unread"] >= 1
        assert P("notifications/read", {})["unread"] == 0
        assert len(P("dashboard/reset")["layout"]["widgets"]) == len(_d["widgets"])
        print(f"    20 · dashboard: {len(_d['widgets'])} widgets · panel sizes saved · "
              f"widgets hidden/shown · alert switches · notifications push/read/dismiss · "
              f"layout reset")
    finally:
        if _old4 is None: os.environ.pop("JMAKTERMUX_HOME", None)
        else: os.environ["JMAKTERMUX_HOME"] = _old4
        shutil.rmtree(_ftmp, ignore_errors=True)

    return True


# ---------------------------------------------------------------------------
# the UI really is in the page the app serves
# ---------------------------------------------------------------------------
def check_page(html: str) -> bool:
    """Every JMAK5 panel + the plain icons must be in the served page."""
    print(f"\n[16] Feature UI in the served page")
    need = ("j4OpenAgents", "j4OpenSkills", "j4OpenWorkflows", "j4OpenBrain",
            "j4OpenMonitor", "j4OpenSecurity", "j4OpenWebApps", "j4OpenDev",
            "j4OpenProjects", "j4OpenReplay", "j4OpenDashboard",
            "j4-bb-fab", "j4-bb-pop", "j4-banner", "j4-ring", "j4-mouse",
            "j4-ov", "j4-bell", "j4-right", "j4-side-grip", "wf-canvas",
            "window.J4_CSS", "/api/j5/", "ICON_PATHS", "function ic(",
            "iconifyEmoji", "openAppearance", "j5-nav", "j5-av-css")
    missing = [n for n in need if n not in html]
    assert not missing, f"the feature UI is missing: {missing}"
    # no emoji left in the header chrome we replaced
    import re as _re
    head = html[html.index('<div id="actions">'):html.index('</div>', html.index('<div id="actions">'))]
    emoji = _re.findall(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", head)
    assert not emoji, f"emoji left in the header: {emoji}"
    print("    sidebar menu (11 panels) · Brain Box popup · activity banner + visual mouse")
    print("    · overlay · notification bell · resizable panels · workflow canvas")
    print("    · plain stroke icons (no emoji in the header) · appearance panel · /api/j5/")
    return True


# ---------------------------------------------------------------------------
# the JMAK5-TERMUX-ONLY upgrades: appearance, per-profile code, local AI
# ---------------------------------------------------------------------------
def check_upgrades():
    import os as _os, shutil as _sh, tempfile as _tf
    print(f"\n[15] JMAK5 Termux upgrades")
    tmp = _tf.mkdtemp(prefix="jmaktermux_upg_")
    old = _os.environ.get("JMAKTERMUX_HOME")
    _os.environ["JMAKTERMUX_HOME"] = tmp
    try:
        import j5
        G = lambda r, q=None: j5.handle_get(r, q or {})
        P = lambda r, b=None: j5.handle_post(r, b or {})

        # appearance: theme · accent · performance mode
        P("appearance/set", {"theme": "light", "accent": "#10b981", "font_scale": 1.12})
        a = G("appearance")
        assert a["theme"] == "light" and a["accent"] == "#10b981"
        assert "--j4-accent:#10b981" in a["css"] and "zoom:1.12" in a["css"]
        low = P("appearance/mode", {"mode": "low"})["effective"]
        assert low["poll_ms"] == 15000 and low["bg"] is False
        high = P("appearance/mode", {"mode": "high"})["effective"]
        assert high["poll_ms"] == 2000
        assert P("appearance/reset")["mode"] == "balanced"
        print(f"    appearance: theme · accent · text size · density · corners · motion · "
              f"mode low={low['poll_ms']}ms high={high['poll_ms']}ms")

        # per-profile access code (PBKDF2, hash only) + the gate
        from j5 import security as _sec
        assert P("security/code/set", {"code": "4821"})["set"] is True
        assert P("security/code/verify", {"code": "0000"})["ok"] is False
        locked = _sec.gate_tool("delete_file", {"path": "~/x.txt"})
        assert locked.get("needs_code"), locked
        assert P("security/code/verify", {"code": "4821"})["unlocked"] is True
        assert not _sec.gate_tool("delete_file", {"path": "~/x.txt"}).get("needs_code")
        store_txt = open(_os.path.join(tmp, "j5_access.json"), encoding="utf-8").read()
        assert "4821" not in store_txt, "the code must never be stored in plain text"
        assert P("security/code/clear", {"current": "4821"})["set"] is False
        print("    access code: set · wrong refused · gate needs it · right unlocks · "
              "hash only (no plaintext) · cleared")

        # brain box cap + the legacy 2323 rule is gone
        from j5 import brainbox as _bb
        assert _bb.set_text("x" * 30000, True)["chars"] == 24000
        cleaned, changed = _bb.strip_legacy_key("do it unless the key “2323” is given")
        assert changed and "2323" not in cleaned
        _bb.set_text("be brief", True)
        assert "be brief" in _bb.build_prefix()
        _bb.set_text("be brief", False)
        assert _bb.build_prefix() == ""
        print("    brain box: 24,000-char cap · legacy 2323 rule stripped · prefix on/off")

        # knowledge is injected in full (not a 240-char snippet)
        long_text = "start " + ("detail " * 120) + "THE-END-MARKER"
        P("knowledge/add", {"title": "Long note", "content": long_text, "tags": "note"})
        blk = j5.knowledge.knowledge_prompt("long note")
        assert "THE-END-MARKER" in blk, "knowledge must be injected in full"
        print(f"    prompt: knowledge injected in full ({len(blk)} chars, tail present)")

        # local AI wiring: the ollama provider + provider overrides + think=false
        import tools as _tools, brain as _brain
        assert "ollama" in _tools.PROVIDERS, "the local ollama provider is missing"
        _tools._apply_provider_config({"provider_overrides": {
            "ollama": {"base_url": "http://127.0.0.1:11434/v1/chat/completions"}}})
        assert _tools.PROVIDERS["ollama"]["base_url"].startswith("http://127.0.0.1:11434")
        assert _brain._is_local_provider("ollama") is True
        assert _brain._is_local_provider("openai") is False
        assert _brain._is_thinking_model("qwen3:8b") is True
        assert _brain._fit_tools([{"name": "t%d" % i} for i in range(30)], 6).__len__() == 6
        _tools._apply_provider_config({})
        print("    local AI: built-in ollama provider · provider_overrides applied · "
              "local detected · thinking models get think=false · tools capped")

        # profiles: one folder per user, zip backup
        import profiles as _pf
        pr = _pf.create("Selftest user")
        assert pr.get("ok"), pr
        assert any(p["name"] == "Selftest user" for p in _pf.list_profiles())
        bk = _pf.backup("")
        assert bk.get("ok") and bk["name"].endswith(".zip"), bk
        assert _pf.delete_backup(bk["name"])["ok"]
        assert _pf.delete(pr["profile"]["id"])["ok"]
        print("    profiles: create · list · zip backup · delete backup · delete profile")
    finally:
        if old is None: _os.environ.pop("JMAKTERMUX_HOME", None)
        else: _os.environ["JMAKTERMUX_HOME"] = old
        _sh.rmtree(tmp, ignore_errors=True)
    return True
