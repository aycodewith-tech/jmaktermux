# JMAK5 Termux — what changed (ARIA → JMAK5 Termux 5.0.0)

Run it:  `python3 app.py`  (or `python3 app.py --selftest` to check every feature)

Data folder: **`~/.jmaktermux`**. The first start copies the old `~/.aria`
folder across (copied — never moved, never deleted). The retired trading files
(`mt5.json`, `desk.json`, `strategies.json`, `signals.jsonl`, …) are skipped, and
`plugins/` becomes `skills/`.

---

## 1 · Backlog 1–17 (the JMAK5 upgrade list), all ported

| # | Item | Where it is now |
|---|------|-----------------|
| 1 | Model runner wired (`set_runner` really called) | `j5/agents.py` `boot()` · "agents: runner wired (6 agents)" in the boot log |
| 2 | Agent id → name mapping for collaboration | same `boot()` (`6 added to the app engine`) |
| 3 | Collaboration runs in the background with progress | `j5/agents.py` — the POST returns at once, the steps run in a thread |
| 4 | `parallel` mode really parallel | `j5/agents.py` |
| 5 | Brain Box cap 6,000 → **24,000** chars | `j5/brainbox.py` (`BRAINBOX_MAX`) |
| 6 | The truncated tail of your Brain Box text | raise the cap, paste the rest — it fits now |
| 7 | Knowledge injected **in full** (was a 240-char snippet) | `j5/knowledge.py` + `j5/prompt.py` |
| 8 | Three-tier prompt (always / matched / ambient) | `j5/prompt.py` · `/api/j5/prompt/report` shows what the model was given |
| 9 | Personal memory file | `j5_knowledge.json` + `/api/j5/knowledge/profile` |
| 10 | Plugins → **Skills** (written skill + tool-skill) | `j5/skills.py`, `~/.jmaktermux/skills/`, Skills panel |
| 11 | Skill record format (trigger, steps, tools, verify, failure branches, example, version) | `j5/skills.py` |
| 12 | Three-tier skill loading (index → full body → `skill_get`) | `j5/prompt.py`, `skill_get` / `skill_feedback` tools |
| 13 | Router: model-based over the index + keyword fallback | `j5/skills.py` (`search`, `skills_index`) |
| 14 | Learning loop: distill-on-success, patch-on-failure, usage ranking | `/api/j5/skills/distill`, `/api/j5/skills/failure`, `/api/j5/skills/used` |
| 15 | Governance: `.bak` on every edit, audit log, provenance, import gating | `j5/skills.py` |
| 16 | Tool-skill rollback when an edit fails to import | `PluginManager.load_all` in `tools.py` |
| 17 | Migrate existing knowledge/plugins into skills | on first start (`_migrate_plugins_to_skills`) |

## 2 · Security: the `2323` rule is gone, each profile has its own access code

* The Brain Box is scrubbed at boot: any "type 2323" sentence is removed automatically.
* `j5/security.py` stores a **PBKDF2-HMAC-SHA256** hash per profile (120k iterations);
  the plaintext is never written anywhere.
* `j5/security.gate_tool()` now runs in front of **every** agent tool call in
  `brain.py::_dispatch_tool`, so a delete, a destructive shell command or a
  financial step is refused until the code for the **active profile** is entered
  (15-minute unlock). Another profile's code does not unlock it.
* New **Profiles** panel: create / switch / rename / delete profiles, zip
  backups, restore, and the access-code box for the current profile.

## 3 · The UI

* **Plain stroke icons** — the header, composer and every panel draw the same
  24×24 SVG icon set as the JMAK5 desktop app. An icon pass also swaps any emoji
  left in the DOM (it never touches inputs, `<option>` values, code or `<pre>`).
* **Smaller activity banner** — 10.5px/600 with 4×12 padding (was 12.5px/700
  with 9×22) and it sits at the top of the page, not across it.
* **Appearance & performance** panel: theme (dark / light / match system),
  accent colour, text size, density, corners, animations, and three performance
  modes — **low** (refresh every 15 s, monitor every 120 s, background workers
  off), **balanced** (5 s / 30 s), **high** (2 s / 10 s). The mode really re-arms
  the refresh timers and changes the monitor interval.
* **JMAK App Store (Web apps)**: build a PWA from a description, import a single
  `.html` or a whole folder (path traversal and unknown types refused), served
  by the app at `/apps/<slug>/` with a manifest + service worker, and listed in
  the agent's prompt so JMAK can use them.
* **Dev**: the code editor now previews `.html/.svg/.md/.css` in an iframe
  (`/preview/<file>`, sandboxed to the code root), runs `.py/.js/.sh/…`,
  syntax-checks, searches and diffs. The agent has its own browser.

## 4 · Local AI

* `ollama` is now a **built-in provider**, and "Use" in the Dev panel really
  switches the app to it — it writes a `provider_overrides` entry (base URL +
  model list) into `settings.json`, which `tools.py` applies on load and save.
  `brain.py` therefore reports `default model: ollama/qwen3:8b` after "Use".
* Ollama is probed, started if it is installed but not running, and the model
  is kept resident.
* **`think: false`** is sent for qwen3 / deepseek-r1 / … on every agent request:
  measured on this machine, the same prompt went from **124 s → 32 s** and
  stopped leaking "Thinking…" into the answer.
* A local run is tuned so it can finish: 6 tools, a capped system prompt
  (`local_prompt_chars`, 6,000), 5 rounds, a 600 s read timeout.
* **Honest limit:** a *full agent turn* on a CPU-only 8B model still takes
  minutes (direct local chat is sub-second warm). Use a cloud provider for long
  runs, or a smaller local model.

## 5 · Rebrand

* Title, header, prompts, log file and shortcut are **JMAK5 Termux** (v5.0.0).
* Data folder `~/.jmaktermux` (`JMAKTERMUX_HOME` overrides it for tests).
* The old `~/.aria` folder is carried over on first start and left untouched.
* `aria.sh` shortcut → `jmak5-termux.sh`.

---

## Verify it yourself

```sh
cd ~/Downloads/aria-termux
python3 app.py --selftest      # sections [14] [15] [16] are the JMAK5 features
python3 app.py                 # then open http://127.0.0.1:8790/
```

`--selftest` exercises every feature against a throw-away data folder — it never
touches `~/.jmaktermux`.
