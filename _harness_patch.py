#!/usr/bin/env python3
"""Harness-style shell patch for app.py WEB_HTML.

Layout + CSS only. Every existing element ID and every inline event binding
is preserved. No logic, computation or session-management code is touched.
"""
import io, sys

P = "app.py"
src = io.open(P, encoding="utf-8").read()

# ---------------------------------------------------------------- anchors
BODY_START = "\n<body>\n"
BODY_END = "\n<script>\nlet lastId"
STYLE_END = "\n</style>"
HTML_END = "\n</body>\n</html>'''"

assert src.count(BODY_START) == 1, "body anchor"
assert src.count(BODY_END) == 1, "script anchor"
assert src.count(STYLE_END) == 1, "style anchor"
assert src.count(HTML_END) == 1, "html end anchor"

# =================================================================== CSS
CSS = r'''

/* ==========================================================================
   HARNESS SHELL — sidebar + split panes + status bar (layout only)
   Appended after the original rules so nothing above is altered.
   ========================================================================== */
#app { display:flex; flex:1; min-height:0; min-width:0; }

/* ---- left sidebar ---- */
#sidebar { width:248px; flex:0 0 248px; display:flex; flex-direction:column;
  background:var(--panel); border-right:1px solid var(--border); min-height:0; }
#sidebar.collapsed { width:0; flex:0 0 0; border-right:none; overflow:hidden; }
#sidebar-top { display:flex; align-items:center; gap:6px; padding:10px 12px 8px; }
#sidebar-collapse { margin-left:auto; background:transparent; border:1px solid var(--border);
  color:var(--dim); width:26px; height:26px; border-radius:6px; font-size:11px;
  cursor:pointer; line-height:1; }
#sidebar-collapse:hover { background:var(--panel2); color:var(--text); }
#new-session-btn { margin:0 12px 10px; padding:9px 12px; border-radius:8px; border:none;
  background:linear-gradient(135deg,var(--primary),var(--accent)); color:#fff;
  font-size:13px; font-weight:600; cursor:pointer; text-align:left; }
#new-session-btn:hover { filter:brightness(1.12); }
#new-session-btn:active { transform:scale(0.99); }

/* ---- workspace list, grouped by machine / folder ---- */
#workspace-list { flex:1; min-height:0; overflow-y:auto; padding:0 8px 8px; }
.ws-group { margin-bottom:2px; }
.ws-head { display:flex; align-items:center; gap:6px; width:100%; padding:6px 6px;
  background:transparent; border:none; border-radius:6px; color:var(--dim);
  font-size:10.5px; font-weight:700; letter-spacing:0.4px; text-transform:uppercase;
  cursor:pointer; text-align:left; }
.ws-head:hover { background:var(--panel2); color:var(--text); }
.ws-caret { flex-shrink:0; width:9px; font-size:8px; color:var(--dim);
  transition:transform 0.15s ease; }
.ws-group.open .ws-caret { transform:rotate(90deg); }
.ws-name { flex:1; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.ws-count { flex-shrink:0; font-family:var(--mono); font-size:10px;
  color:var(--dim); opacity:0.75; font-weight:500; }
.ws-sessions { display:none; margin:0 0 6px 6px; padding-left:8px;
  border-left:1px solid var(--border); }
.ws-group.open .ws-sessions { display:block; }
.ws-item { display:flex; align-items:center; gap:6px; width:100%; padding:6px 8px;
  margin-bottom:2px; background:transparent; border:1px solid transparent;
  border-radius:6px; color:var(--text); font-size:12px; cursor:pointer; text-align:left; }
.ws-item:hover { background:var(--panel2); }
.ws-item.active { background:rgba(99,102,241,0.20); border-color:var(--primary); color:#fff; }
.ws-dot { flex-shrink:0; width:5px; height:5px; border-radius:50%;
  background:var(--border); }
.ws-item.active .ws-dot { background:var(--success); }
.ws-title { flex:1; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.ws-badge { flex-shrink:0; font-family:var(--mono); font-size:10px; color:var(--dim); }
.ws-empty { padding:8px 10px; font-size:11px; color:var(--dim); font-style:italic; }

/* ---- session controls now live in the sidebar footer ---- */
#sidebar-foot { border-top:1px solid var(--border); display:flex;
  flex-direction:column; flex-shrink:0; }
#session-bar { display:flex; gap:4px; padding:6px 8px; background:transparent;
  border-bottom:none; overflow:visible; align-items:center; flex-shrink:0; }
#session-bar select { display:none; }
#session-bar button { flex:1; padding:5px 8px; font-size:11px; border-radius:5px; }
#session-bar button.harness-hidden-new { display:none; }
#sidebar-meta { padding:0 10px 7px; font-size:10px; color:var(--dim);
  font-family:var(--mono); overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }

/* ---- right side ---- */
#main { flex:1; min-width:0; min-height:0; display:flex; flex-direction:column; }
#crumb { display:flex; align-items:center; gap:6px; min-width:0; overflow:hidden;
  font-size:12px; color:var(--dim); }
#crumb-ws { color:var(--text); font-weight:600; overflow:hidden;
  text-overflow:ellipsis; white-space:nowrap; }
#crumb-sess { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.crumb-sep { opacity:0.45; }
#crumb-machine { font-family:var(--mono); font-size:10px; color:var(--dim);
  padding:1px 6px; border-radius:4px; background:var(--panel2); white-space:nowrap; }

/* ---- split panes: each pane = header + its own output area ---- */
#panes { flex:1; min-height:0; min-width:0; display:flex; align-items:stretch; }
.pane { flex:1 1 0; min-width:0; min-height:0; display:flex; flex-direction:column;
  background:var(--bg); }
#panes.split .pane { width:50%; }
#pane-1 { border-right:none; }
#panes.split #pane-1 { border-right:1px solid var(--border); }
#panes:not(.split) #pane-2, #pane-2[hidden] { display:none; }
.pane-header { display:flex; align-items:center; gap:8px; padding:0 10px;
  height:32px; flex-shrink:0; background:var(--panel);
  border-bottom:1px solid var(--border); font-size:11px; color:var(--dim); }
.pane-dot { flex-shrink:0; width:7px; height:7px; border-radius:50%;
  background:var(--success); }
.pane-dot-2 { background:var(--info); }
.pane-agent { color:var(--text); font-weight:600; overflow:hidden;
  text-overflow:ellipsis; white-space:nowrap; }
.pane-model { font-family:var(--mono); font-size:10px; color:var(--dim);
  background:var(--panel2); padding:1px 6px; border-radius:4px; overflow:hidden;
  text-overflow:ellipsis; white-space:nowrap; max-width:45%; }
.pane-btn { flex-shrink:0; margin-left:auto; background:transparent;
  border:1px solid var(--border); color:var(--dim); width:22px; height:22px;
  border-radius:5px; font-size:10px; line-height:1; cursor:pointer; }
.pane-btn + .pane-btn { margin-left:0; }
.pane-btn:hover { background:var(--panel2); color:var(--text); }
.pane-close:hover { background:var(--danger); border-color:var(--danger); color:#fff; }
.pane-body { flex:1; min-height:0; min-width:0; display:flex; flex-direction:column; }

/* ---- pane 2 = independent terminal / output area ---- */
#chat-2 { flex:1; min-height:0; overflow-y:auto; padding:10px 12px;
  font-family:var(--mono); font-size:11px; line-height:1.55; color:var(--dim);
  -webkit-overflow-scrolling:touch; }
.t2-line { white-space:pre-wrap; word-break:break-word; padding:1px 0; }
.t2-user { color:#c4b5fd; }
.t2-agent { color:var(--text); }
.t2-tool { color:var(--dim); }
.t2-tool.ok { color:var(--success); }
.t2-tool.fail { color:var(--danger); }
.t2-phase { color:var(--dim); font-style:italic; }
.t2-error { color:var(--danger); }
.t2-empty { color:var(--dim); font-style:italic; }

/* ---- bottom status bar: inventory counts + remaining subscription % ---- */
#status-bar { display:flex; align-items:center; gap:14px; flex-shrink:0;
  padding:5px 12px; padding-bottom:calc(5px + env(safe-area-inset-bottom));
  background:var(--panel); border-top:1px solid var(--border);
  font-size:11px; color:var(--dim); overflow:hidden; }
.sb-item { display:flex; align-items:center; gap:5px; white-space:nowrap;
  font-family:var(--mono); font-size:11px; }
.sb-item b { color:var(--text); font-weight:700; }
.sb-spacer { flex:1; min-width:0; }
#sb-subs { display:flex; gap:6px; overflow:hidden; min-width:0; }
.sb-sub { display:flex; align-items:center; gap:5px; flex-shrink:0;
  padding:1px 7px; border-radius:4px; background:var(--panel2);
  font-family:var(--mono); font-size:10px; white-space:nowrap; cursor:pointer; }
.sb-sub:hover { filter:brightness(1.15); }
.sb-name { color:var(--dim); }
.sb-pct { font-weight:700; color:var(--text); }
.sb-pct.low { color:var(--danger); }
.sb-pct.mid { color:var(--warning); }
.sb-pct.high { color:var(--success); }
.sb-bar { display:inline-block; width:30px; height:4px; border-radius:2px;
  background:#0b1220; overflow:hidden; }
.sb-fill { display:block; height:100%; background:var(--success); }
.sb-fill.mid { background:var(--warning); }
.sb-fill.low { background:var(--danger); }

/* ---- responsive ---- */
@media (max-width: 900px) {
  #sidebar { width:208px; flex-basis:208px; }
  .sb-item { font-size:10px; }
}
@media (max-width: 640px) {
  #app { position:relative; }
  #sidebar { position:absolute; top:0; left:0; bottom:0; z-index:60; height:100%;
    box-shadow:0 0 40px rgba(0,0,0,0.65); }
  #sidebar.collapsed { display:none; }
  #panes.split { flex-direction:column; }
  #panes.split .pane { width:100%; height:50%; }
  #panes.split #pane-1 { border-right:none; border-bottom:1px solid var(--border); }
  .pane-model { max-width:35%; }
}
'''

# =============================================================== BODY HTML
BODY = r'''
<body>
<div id="app">
  <aside id="sidebar">
    <div id="sidebar-top">
      <div id="brand"><h1>ARIA</h1><small>HARNESS</small></div>
      <button id="sidebar-collapse" onclick="toggleSidebar()" title="Collapse sidebar">&#9668;</button>
    </div>
    <button id="new-session-btn" onclick="newSession()" title="Start a new session">&#43; New Session</button>
    <div id="workspace-list"></div>
    <div id="sidebar-foot">
      <div id="session-bar">
        <select id="session-select" onchange="switchSession(this.value)"></select>
        <button class="harness-hidden-new" onclick="newSession()">+ New</button>
        <button onclick="renameSession()">Rename</button>
        <button onclick="deleteSession()">&#10005;</button>
      </div>
      <div id="sidebar-meta">workspaces grouped by machine / folder</div>
    </div>
  </aside>
  <main id="main">
    <div id="header">
      <div id="crumb">
        <span id="crumb-ws">no workspace</span>
        <span class="crumb-sep">/</span>
        <span id="crumb-sess">no session</span>
      </div>
      <div id="actions">
        <button onclick="openSettings()" title="Settings">&#9881;</button>
        <button onclick="openPlugins()" title="Plugins">&#129513;</button>
        <button onclick="openSchedules()" title="Schedules">&#128197;</button>
        <button onclick="openLearnings()" title="Learned approaches">&#129504;</button>
      </div>
    </div>
    <div id="device-bar" onclick="openConnect()" title="Device connection — tap to pair or check root">
      <span id="mode-badge">…</span>
      <span id="strict-badge" title="Super Strict mode is ON — no chatter, only execute + verify">&#9889; STRICT</span>
      <span id="device-info">connecting…</span>
      <span id="token-meter" title="real-time token burner">&#128293; 0 tok</span>
      <span class="conn-cta" id="conn-cta">Connect</span>
    </div>
    <div id="panes">
      <section class="pane" id="pane-1">
        <div class="pane-header" id="pane-header-1">
          <span class="pane-dot"></span>
          <span class="pane-agent" id="pane-agent-1">agent</span>
          <span class="pane-model" id="pane-model-1">model</span>
          <button class="pane-btn" id="pane-split-1" onclick="toggleSplit()" title="Split panes side by side">&#8901;&#8901;</button>
          <button class="pane-btn pane-close" id="pane-close-1" onclick="closePane(1)" title="Close pane">&#10005;</button>
        </div>
        <div class="pane-body" id="pane-body-1">
          <div id="chat"></div>
          <div id="continue-bar">
            <button id="continue-btn" onclick="continueRun()">&#9654; Continue from where you left off</button>
          </div>
          <div id="input-area">
            <div id="attachment-chips"></div>
            <div id="input-top">
              <select id="agent-select"></select>
              <label id="long-term-label"><input type="checkbox" id="long-term-cb"> Long-term</label>
            </div>
            <div id="input-bottom">
              <button id="attach-btn" onclick="document.getElementById('file-input').click()" title="Attach file">&#128206;</button>
              <input type="file" id="file-input" style="display:none" multiple onchange="handleFiles(this.files)">
              <button id="mic-btn" onclick="toggleMic()" title="Voice input (speech to text)">&#127908;</button>
              <button id="speak-btn" onclick="toggleVoiceMode()" title="Voice mode: speak replies">&#128266;</button>
              <textarea id="input" placeholder="Ask ARIA to do something…" rows="1"></textarea>
              <button id="stop" onclick="stopRun()">&#9632;</button>
              <button id="send" onclick="sendMessage()">Send</button>
            </div>
          </div>
        </div>
      </section>
      <section class="pane" id="pane-2" hidden>
        <div class="pane-header" id="pane-header-2">
          <span class="pane-dot pane-dot-2"></span>
          <span class="pane-agent" id="pane-agent-2">agent</span>
          <span class="pane-model" id="pane-model-2">model</span>
          <button class="pane-btn pane-close" id="pane-close-2" onclick="closePane(2)" title="Close pane">&#10005;</button>
        </div>
        <div class="pane-body" id="pane-body-2">
          <div id="chat-2"></div>
        </div>
      </section>
    </div>
  </main>
</div>
<div id="status-bar">
  <span class="sb-item" id="sb-harnesses-item" title="Agent harnesses available to this app">Harnesses <b id="sb-harnesses">0</b></span>
  <span class="sb-item" id="sb-machines-item" title="Machines reachable right now">Machines <b id="sb-machines">0</b></span>
  <span class="sb-item" id="sb-models-item" title="Models offered by the configured providers">Models <b id="sb-models">0</b></span>
  <span class="sb-spacer"></span>
  <span id="sb-subs"></span>
</div>
<div id="modals"></div>
<div id="toast"></div>
'''

# ============================================================ VIEW SCRIPT
SCRIPT = r'''
<script>
/* ==========================================================================
   HARNESS SHELL — view layer only.
   Reads existing DOM + existing endpoints. Never calls session/store mutators
   directly except through the original bindings (newSession / switchSession).
   ========================================================================== */
(function () {
  'use strict';
  var OPEN = {};            /* workspace key -> expanded? (remembered) */
  var PROVIDERS = null, SUBS = [], MODELS = 0, SUB_SIG = null;
  var EFFECTIVE_MODEL = '', EFFECTIVE_PROVIDER = '';
  var pinned = true, rafPending = false;

  function el(id) { return document.getElementById(id); }
  /* safe JS string literal for inline onclick="..." (single-quoted, escaped) */
  function jsq(v) {
    return "'" + String(v == null ? '' : v)
      .replace(/\\/g, '\\\\').replace(/'/g, "\\'").replace(/</g, '\\u003c') + "'";
  }

  /* ---------------------------------------------------------------- machine */
  function machineLabel() {
    var badge = el('mode-badge');
    var mode = badge ? String(badge.textContent || '').trim() : '';
    if (!mode || mode === '…') return 'connecting';
    if (mode === 'none') return 'no machine';
    var info = el('device-info');
    var txt = info ? String(info.textContent || '') : '';
    txt = txt.split('·')[0].replace(/^⚠\s*/, '').trim();
    return txt || 'this device';
  }

  /* Sessions carry no workspace field in this build, so the workspace is
     derived from the session title: a path-looking title groups under that
     folder, everything else groups under this machine + the session store. */
  function groupOf(title, machine) {
    var t = String(title || '').trim();
    var p = t.match(/^(~?\/[^\s]+)/) || t.match(/^([A-Za-z]:\\[^\s]+)/);
    if (p) {
      var path = p[1].replace(/\/+$/, '');
      var cut = Math.max(path.lastIndexOf('/'), path.lastIndexOf('\\'));
      var folder = cut > 0 ? path.slice(0, cut) : path;
      return { key: 'path:' + folder, label: 'local · ' + folder,
               machine: 'local', folder: folder };
    }
    var host = t.match(/^([\w.\-]+)@([\w.\-]+)/);
    if (host) {
      return { key: 'host:' + host[2], label: host[2] + ' · ~',
               machine: host[2], folder: '~' };
    }
    return { key: 'this:' + machine, label: machine + ' · ~/.aria',
             machine: machine, folder: '~/.aria' };
  }

  /* ------------------------------------------------------------- read select */
  function readSessions() {
    var sel = el('session-select');
    var out = [];
    if (!sel) return out;
    for (var i = 0; i < sel.options.length; i++) {
      var o = sel.options[i];
      var t = String(o.textContent || '');
      var current = t.indexOf('●') >= 0;
      t = t.replace(/●/g, '').trim();
      var count = 0;
      var m = t.match(/^(.*?)\s*\((\d+)\)$/);
      if (m) { t = m[1]; count = parseInt(m[2], 10) || 0; }
      out.push({ id: o.value, title: (t || 'Untitled').trim(),
                 count: count, current: current || o.selected });
    }
    return out;
  }

  /* ------------------------------------------------------------ sidebar tree */
  function renderSidebar() {
    var host = el('workspace-list');
    if (!host) return;
    var machine = machineLabel();
    var items = readSessions();
    if (!items.length) {
      host.innerHTML = '<div class="ws-empty">no sessions yet — press “+ New Session”</div>';
      renderCrumb();
      return;
    }
    var order = [], map = {};
    items.forEach(function (it) {
      var g = groupOf(it.title, machine);
      if (!map[g.key]) { map[g.key] = g; g.items = []; order.push(g.key); }
      map[g.key].items.push(it);
    });

    var html = '';
    order.forEach(function (key) {
      var g = map[key];
      var open = OPEN[key] !== false;
      html += '<div class="ws-group' + (open ? ' open' : '') + '" data-ws="' + esc(key) + '">' +
        '<button class="ws-head" onclick="harnessToggleWs(' + jsq(key) + ')" title="' + esc(g.label) + '">' +
          '<span class="ws-caret">&#9654;</span>' +
          '<span class="ws-name">' + esc(g.label) + '</span>' +
          '<span class="ws-count">' + g.items.length + '</span>' +
        '</button><div class="ws-sessions">';
      g.items.forEach(function (it) {
        html += '<button class="ws-item' + (it.current ? ' active' : '') + '" ' +
          'onclick="harnessPickSession(' + jsq(it.id) + ')" title="' + esc(it.title) + '">' +
          '<span class="ws-dot"></span>' +
          '<span class="ws-title">' + esc(it.title) + '</span>' +
          (it.count ? '<span class="ws-badge">' + it.count + '</span>' : '') +
        '</button>';
      });
      html += '</div></div>';
    });
    host.innerHTML = html;
    renderCrumb();
  }

  function renderCrumb() {
    var machine = machineLabel();
    var active = null;
    readSessions().forEach(function (it) { if (it.current) active = it; });
    var ws = el('crumb-ws'), sn = el('crumb-sess');
    if (!active) {
      if (ws) ws.textContent = machine + ' · —';
      if (sn) sn.textContent = 'no session';
      return;
    }
    var g = groupOf(active.title, machine);
    if (ws) ws.textContent = g.label;
    if (sn) sn.textContent = active.title;
  }

  window.harnessToggleWs = function (key) {
    OPEN[key] = (OPEN[key] === false);
    renderSidebar();
  };

  window.harnessPickSession = function (id) {
    var sel = el('session-select');
    if (sel) sel.value = id;
    if (typeof switchSession === 'function') switchSession(id);
    if (window.innerWidth <= 640) {
      var sb = el('sidebar'); if (sb) sb.classList.add('collapsed');
    }
  };

  window.toggleSidebar = function () {
    var sb = el('sidebar');
    if (sb) sb.classList.toggle('collapsed');
  };

  /* ------------------------------------------------------------ split panes */
  window.toggleSplit = function () {
    var panes = el('panes'), p2 = el('pane-2'), btn = el('pane-split-1');
    if (!panes || !p2) return;
    var on = !panes.classList.contains('split');
    panes.classList.toggle('split', on);
    p2.hidden = !on;
    if (btn) btn.title = on ? 'Unsplit panes' : 'Split panes side by side';
    if (on) { mirror(true); }
    else {
      var d = el('chat-2'); if (d) d.innerHTML = '';
      Array.prototype.forEach.call((el('chat') || {}).children || [], function (n) {
        try { delete n._mirrorEl; } catch (e) { n._mirrorEl = undefined; }
      });
    }
  };

  window.closePane = function (n) {
    var panes = el('panes'); if (!panes) return;
    if (n === 2) { if (panes.classList.contains('split')) toggleSplit(); return; }
    if (panes.classList.contains('split')) { toggleSplit(); return; }
    toast('Primary pane — split first, then close the second pane');
  };

  /* --------------------------------------------- pane-2 terminal output area */
  function lineClass(node) {
    var c = (node.className || '') + '';
    if (c.indexOf('user') >= 0) return 't2-line t2-user';
    if (c.indexOf('phase') >= 0) return 't2-line t2-phase';
    if (c.indexOf('error') >= 0) return 't2-line t2-error';
    if (c.indexOf('visual') >= 0) return 't2-line t2-phase';
    if (c.indexOf('fail') >= 0) return 't2-line t2-tool fail';
    if (c.indexOf('ok') >= 0) return 't2-line t2-tool ok';
    if (c.indexOf('tool') >= 0) return 't2-line t2-tool';
    return 't2-line t2-agent';
  }
  function lineText(node) {
    var c = (node.className || '') + '';
    var t = String(node.textContent || '').replace(/\s+/g, ' ').trim();
    if (c.indexOf('user') >= 0) return '› ' + t;
    if (c.indexOf('phase') >= 0) return '· ' + t;
    if (c.indexOf('error') >= 0) return '! ' + t;
    if (c.indexOf('visual') >= 0) return '[visual] ' + (t || 'rendered');
    return t || '·';
  }
  function mirror(force) {
    var src = el('chat'), dst = el('chat-2'), panes = el('panes');
    if (!src || !dst || !panes) return;
    if (!panes.classList.contains('split')) return;
    if (!src.children.length) {
      if (dst.children.length || !dst.firstChild) {
        dst.innerHTML = '<div class="t2-empty">— no output yet —</div>';
      }
      return;
    }
    var ph = dst.querySelector('.t2-empty');
    if (ph) ph.remove();
    for (var i = 0; i < src.children.length; i++) {
      var n = src.children[i];
      var txt = lineText(n), cls = lineClass(n);
      var line = n._mirrorEl;
      if (!line) {
        line = document.createElement('div');
        line.className = cls; line.textContent = txt;
        n._mirrorEl = line; dst.appendChild(line);
      } else if (force || line.textContent !== txt || line.className !== cls) {
        line.className = cls;
        if (line.textContent !== txt) line.textContent = txt;
      }
    }
    if (pinned) dst.scrollTop = dst.scrollHeight;
  }
  function queueMirror() {
    if (rafPending) return;
    rafPending = true;
    requestAnimationFrame(function () { rafPending = false; mirror(false); });
  }

  /* ----------------------------------------------------- pane header content */
  function paneMeta() {
    var prov = '', model = '';
    var tm = el('token-meter');
    if (tm && tm.title) {
      var last = String(tm.title).split('\n').pop() || '';
      var part = last.split('·').pop().trim();
      if (part.indexOf('/') >= 0) {
        var bits = part.split('/');
        prov = bits.shift().trim();
        model = bits.join('/').trim();
      }
    }
    if (!model && EFFECTIVE_MODEL) {
      model = EFFECTIVE_MODEL; prov = EFFECTIVE_PROVIDER || '';
    }
    var sel = el('agent-select');
    var agent = (sel && sel.value) ? sel.value : 'agent';
    [1, 2].forEach(function (n) {
      var a = el('pane-agent-' + n), m = el('pane-model-' + n);
      if (a) a.textContent = agent;
      if (m) {
        m.textContent = (prov ? prov + '/' : '') + (model || 'model');
        m.title = 'agent: ' + agent + '  ·  model: ' + ((prov ? prov + '/' : '') + (model || 'unknown'));
      }
    });
  }

  /* ------------------------------------------------------------- status bar */
  function readSessionTokens() {
    var tm = el('token-meter');
    if (!tm || !tm.title) return 0;
    var m = String(tm.title).match(/Session total:\s*([\d,]+)\s*tok/);
    return m ? parseInt(m[1].replace(/,/g, ''), 10) || 0 : 0;
  }
  function budgetKey(p) { return 'aria.harness.budget.' + p; }
  function getBudget(p) {
    try { return parseInt(localStorage.getItem(budgetKey(p)) || '0', 10) || 0; }
    catch (e) { return 0; }
  }
  window.harnessSetBudget = function (p) {
    var cur = getBudget(p);
    var a = prompt('Token budget for "' + p + '" (used against this session\'s real\n' +
                   'token meter). Enter 0 to clear.\n\nArils reports no provider quota —\n' +
                   'this number is yours, and it stays on this device.',
                   cur ? String(cur) : '');
    if (a === null) return;
    var v = parseInt(a, 10);
    try {
      if (!v || v < 0) localStorage.removeItem(budgetKey(p));
      else localStorage.setItem(budgetKey(p), String(v));
    } catch (e) {}
    renderSubs();
  };
  function subClass(pct) {
    if (pct <= 15) return 'low';
    if (pct <= 40) return 'mid';
    return 'high';
  }
  function renderSubs() {
    var host = el('sb-subs');
    if (!host) return;
    var sig = SUBS.join(',');
    if (sig !== SUB_SIG) {
      SUB_SIG = sig;
      var html = '';
      SUBS.forEach(function (p) {
        html += '<span class="sb-sub" id="sb-sub-' + esc(p) + '" onclick="harnessSetBudget(' + jsq(p) + ')" ' +
          'title="remaining of the token budget you set for ' + esc(p) + ' — click to change">' +
          '<span class="sb-name">' + esc(p) + '</span>' +
          '<span class="sb-pct">—</span>' +
          '<span class="sb-bar"><span class="sb-fill" style="width:0%"></span></span>' +
        '</span>';
      });
      host.innerHTML = html || '<span class="sb-sub"><span class="sb-name">no subscription key</span></span>';
    }
    var used = readSessionTokens();
    SUBS.forEach(function (p) {
      var chip = el('sb-sub-' + p);
      if (!chip) return;
      var pctEl = chip.querySelector('.sb-pct');
      var fillEl = chip.querySelector('.sb-fill');
      var b = getBudget(p);
      if (!b) {
        pctEl.textContent = '—';
        pctEl.className = 'sb-pct';
        fillEl.style.width = '0%';
        fillEl.className = 'sb-fill';
        chip.title = 'remaining of the token budget you set for ' + p +
          ' — no budget set, click to set one.\nArils reports no provider quota.';
      } else {
        var pct = Math.max(0, Math.min(100, 100 - (used / b) * 100));
        var cls = subClass(pct);
        pctEl.textContent = Math.round(pct) + '%';
        pctEl.className = 'sb-pct ' + cls;
        fillEl.style.width = pct.toFixed(1) + '%';
        fillEl.className = 'sb-fill ' + cls;
        chip.title = p + ': ' + used.toLocaleString() + ' of ' + b.toLocaleString() +
          ' tokens used this session — ' + Math.round(pct) + '% remaining.\n' +
          'Budget is yours (localStorage); Arils reports no provider quota.';
      }
    });
  }
  function renderStatus() {
    var h = el('sb-harnesses'), m = el('sb-machines'), mo = el('sb-models');
    var sel = el('agent-select');
    if (h) h.textContent = sel ? sel.options.length : 0;
    if (m) {
      var badge = el('mode-badge');
      var mode = badge ? String(badge.textContent || '').trim() : '';
      m.textContent = (mode && mode !== 'none' && mode !== '…') ? 1 : 0;
    }
    if (mo) mo.textContent = MODELS;
    renderSubs();
  }
  async function loadProviders() {
    var d = await api('/api/settings');
    if (!d || d.error) return;
    PROVIDERS = d.providers || {};
    EFFECTIVE_MODEL = d.effective_model || '';
    EFFECTIVE_PROVIDER = d.effective_provider || '';
    var keys = (d.settings || {}).keys || {};
    var uniq = {};
    Object.keys(PROVIDERS).forEach(function (k) {
      (PROVIDERS[k].models || []).forEach(function (mm) { uniq[String(mm)] = 1; });
    });
    MODELS = Object.keys(uniq).length;
    SUBS = Object.keys(PROVIDERS).filter(function (k) { return !!keys[k]; });
    renderStatus();
  }

  /* ------------------------------------------------------------- boot + watch */
  function boot() {
    renderSidebar(); paneMeta(); renderStatus();

    var chat = el('chat');
    if (chat) {
      new MutationObserver(function (muts) {
        var reset = false;
        for (var i = 0; i < muts.length; i++) {
          var t = muts[i].target;
          if (t === chat) { reset = true; }
        }
        if (reset) {
          Array.prototype.forEach.call(chat.children, function (n) {
            try { delete n._mirrorEl; } catch (e) { n._mirrorEl = undefined; }
          });
        }
        queueMirror();
      }).observe(chat, { childList: true, subtree: true, characterData: true });
    }

    var i2 = el('chat-2');
    if (i2) i2.addEventListener('scroll', function () {
      pinned = (i2.scrollHeight - i2.scrollTop - i2.clientHeight) < 40;
    });

    var ssel = el('session-select');
    if (ssel) new MutationObserver(function () {
      renderSidebar();
    }).observe(ssel, { childList: true });

    var asel = el('agent-select');
    if (asel) new MutationObserver(function () { paneMeta(); renderStatus(); })
      .observe(asel, { childList: true });
    if (asel) asel.addEventListener('change', paneMeta);

    var info = el('device-info');
    if (info) new MutationObserver(function () { renderSidebar(); renderStatus(); })
      .observe(info, { childList: true, characterData: true, subtree: true });

    setInterval(function () { paneMeta(); renderStatus(); }, 2000);
    setInterval(function () { loadProviders(); }, 60000);
    setTimeout(function () { renderSidebar(); paneMeta(); renderStatus(); }, 300);
    setTimeout(loadProviders, 400);
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else { boot(); }
})();
</script>
'''

# ------------------------------------------------------------------- apply
body_start = src.index(BODY_START)
body_end = src.index(BODY_END, body_start)
out = src[:body_start] + BODY + src[body_end:]

out = out.replace(STYLE_END, CSS + STYLE_END, 1)
out = out.replace(HTML_END, "\n" + SCRIPT + "\n</body>\n</html>'''", 1)

io.open(P, "w", encoding="utf-8").write(out)
print("patched %s: %d -> %d bytes" % (P, len(src), len(out)))
