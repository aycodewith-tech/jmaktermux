"""
j5_ui.py — the JMAK5 Termux front-end for every new feature
====================================================

This module holds the CSS + HTML + JavaScript that app.py injects into the page
it already serves.  Nothing in the original UI is edited: the script adds its own
sidebar buttons, modal panels, the Brain Box in the composer, the activity
banner, the visual mouse, the notification bell and the resizable panels.

It talks to the backend only through ``/api/j5/<route>``.
"""

CSS = r"""
/* ══════════════════ JMAK5 feature UI ══════════════════ */
.j4-btn{ display:flex; align-items:center; gap:8px; }
.j4-panel-tabs{ display:flex; gap:6px; flex-wrap:wrap; margin:2px 0 14px; }
.j4-tab{ background:transparent; border:1px solid var(--border2); color:var(--dim);
  padding:6px 14px; border-radius:15px; font-size:12px; cursor:pointer; font-family:inherit; }
.j4-tab.active{ background:var(--text); color:var(--bg); border-color:var(--text); font-weight:700; }
.j4-card{ background:var(--surface2); border:1px solid var(--border); border-radius:12px;
  padding:12px 14px; margin-bottom:10px; }
.j4-row{ display:flex; gap:8px; align-items:center; flex-wrap:wrap; }
.j4-grid{ display:grid; grid-template-columns:repeat(auto-fit,minmax(210px,1fr)); gap:10px; }
.j4-stat{ background:var(--surface3); border:1px solid var(--border); border-radius:10px;
  padding:10px 12px; }
.j4-stat .k{ font-size:11px; color:var(--dim2); text-transform:uppercase; letter-spacing:.04em; }
.j4-stat .v{ font-size:19px; font-weight:800; margin-top:2px; }
.j4-bar{ height:7px; border-radius:5px; background:var(--surface4); overflow:hidden; margin-top:6px; }
.j4-bar > i{ display:block; height:100%; background:var(--grad, var(--primary)); }
.j4-pill{ font-size:10.5px; padding:2px 8px; border-radius:9px; background:var(--surface3);
  color:var(--dim); border:1px solid var(--border); }
.j4-pill.ok{ background:var(--ok-bg); color:var(--ok-fg); border-color:var(--ok-line); }
.j4-pill.bad{ background:var(--bad-bg); color:var(--bad-fg); border-color:var(--bad-line); }
.j4-pill.warn{ background:var(--warn-bg); color:var(--warn-fg); border-color:var(--border); }
.j4-muted{ color:var(--dim2); font-size:11.5px; }
.j4-input, .j4-panel select, .j4-panel textarea, .j4-panel input[type=text],
.j4-panel input[type=number], .j4-panel input[type=password]{ width:100%; }
.j4-list{ max-height:330px; overflow:auto; }
.j4-item{ display:flex; gap:10px; align-items:flex-start; padding:9px 2px;
  border-bottom:1px solid var(--hairline); }
.j4-item .grow{ flex:1; min-width:0; }
.j4-item .t{ font-weight:700; font-size:13px; }
.j4-item .s{ font-size:11.5px; color:var(--dim); }
.j4-del{ background:transparent; border:1px solid var(--border2); color:var(--danger);
  border-radius:8px; font-size:11px; padding:3px 8px; cursor:pointer; font-family:inherit; }
.j4-del:hover{ background:var(--bad-bg); }
.j4-ed{ background:transparent; border:1px solid var(--border2); color:var(--text);
  border-radius:8px; font-size:11px; padding:3px 8px; cursor:pointer; font-family:inherit; }

/* workflow builder */
.wf-wrap{ display:grid; grid-template-columns:186px 1fr 250px; gap:10px; min-height:430px; }
.wf-palette{ background:var(--surface2); border:1px solid var(--border); border-radius:12px;
  padding:8px; overflow:auto; max-height:470px; }
.wf-pal-group{ font-size:10px; text-transform:uppercase; letter-spacing:.06em;
  color:var(--dim3); margin:8px 2px 4px; }
.wf-pal-item{ display:flex; gap:7px; align-items:center; padding:6px 8px; border-radius:8px;
  background:var(--surface3); border:1px solid var(--border); margin-bottom:5px;
  font-size:11.5px; cursor:grab; }
.wf-pal-item:hover{ border-color:var(--primary); }
.wf-canvas{ position:relative; background:
  radial-gradient(circle, var(--border) 1px, transparent 1px) 0 0/18px 18px, var(--surface-deep);
  border:1px solid var(--border); border-radius:12px; overflow:auto; min-height:470px; }
.wf-node{ position:absolute; min-width:150px; max-width:190px; background:var(--surface2);
  border:1px solid var(--border2); border-radius:11px; padding:8px 10px; cursor:move;
  font-size:11.5px; user-select:none; box-shadow:0 3px 10px var(--shadow); }
.wf-node.sel{ border-color:var(--primary); box-shadow:0 0 0 2px var(--primary)55; }
.wf-node .h{ display:flex; gap:6px; align-items:center; font-weight:700; }
.wf-node .c{ color:var(--dim2); font-size:10.5px; margin-top:2px; word-break:break-all; }
.wf-node .port{ position:absolute; right:-9px; top:50%; width:16px; height:16px;
  margin-top:-8px; border-radius:50%; background:var(--primary); border:2px solid var(--bg);
  cursor:crosshair; }
.wf-node .in{ position:absolute; left:-7px; top:50%; width:12px; height:12px; margin-top:-6px;
  border-radius:50%; background:var(--surface4); border:2px solid var(--border2); }
.wf-edge{ position:absolute; height:2px; background:var(--primary); transform-origin:0 50%;
  pointer-events:none; opacity:.85; }
.wf-edge.false{ background:var(--warning); }
.wf-insp{ background:var(--surface2); border:1px solid var(--border); border-radius:12px;
  padding:10px; overflow:auto; max-height:470px; }
.wf-insp label{ font-size:11px; color:var(--dim2); }
.wf-linking{ outline:2px dashed var(--warning); }

/* activity banner + visual mouse (feature 6) */
.j4-prog{ display:flex; align-items:center; gap:8px; margin:6px 0 2px; }
.j4-prog-bar{ flex:1; height:6px; border-radius:99px; background:rgba(148,163,184,.22); overflow:hidden; }
.j4-prog-bar i{ display:block; height:100%; border-radius:99px; background:linear-gradient(90deg,#4d6bfe,#22d3ee);
  transition:width .4s ease; }
#j4-banner{ position:fixed; left:50%; top:10px; transform:translateX(-50%) translateY(-120%);
  background:linear-gradient(135deg,#b91c1c,#ef4444); color:#fff; padding:4px 12px;
  border-radius:999px; font-size:10.5px; font-weight:600; letter-spacing:.1px; z-index:9990;
  display:flex; gap:6px; align-items:center; box-shadow:0 4px 14px rgba(0,0,0,.35);
  transition:transform .28s cubic-bezier(.2,.9,.2,1); pointer-events:none; max-width:62vw;
  line-height:1.35; opacity:.95; }
#j4-banner.on{ transform:translateX(-50%) translateY(0); }
/* JMAK5: the banner used to be 12.5px bold with 9x22 padding — much too loud for
   something that sits on screen the whole time the agent works. */
#j4-banner .dotp{ width:6px; height:6px; border-radius:50%; background:#fff; flex:0 0 6px;
  animation:j4pulse 1s infinite; }
#j4-banner #j4-banner-t{ overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
@keyframes j4pulse{ 0%,100%{opacity:1} 50%{opacity:.25} }
#j4-ring{ position:fixed; inset:0; border:3px solid rgba(239,68,68,.42); border-radius:2px;
  pointer-events:none; z-index:9985; opacity:0; transition:opacity .2s;
  box-shadow:inset 0 0 60px rgba(239,68,68,.10); }
#j4-ring.on{ opacity:1; }
#j4-mouse{ position:fixed; width:26px; height:26px; margin:-13px 0 0 -13px; border-radius:50%;
  border:2.5px solid #4d6bfe; box-shadow:0 0 0 3px rgba(77,107,254,.22), 0 0 16px rgba(77,107,254,.5);
  pointer-events:none; z-index:9995; opacity:0; transition:opacity .15s; }
#j4-mouse.on{ opacity:1; }
#j4-mouse::after{ content:''; position:absolute; left:50%; top:50%; width:6px; height:6px;
  margin:-3px 0 0 -3px; border-radius:50%; background:#fff; }
#j4-click{ position:fixed; width:14px; height:14px; margin:-7px 0 0 -7px; border-radius:50%;
  border:3px solid #fbbf24; pointer-events:none; z-index:9996; opacity:0; }
#j4-click.go{ animation:j4click .7s ease-out; }
@keyframes j4click{ 0%{opacity:1; transform:scale(.4)} 100%{opacity:0; transform:scale(2.6)} }

/* brain box (feature 12) */
#j4-bb-fab{ background:transparent; border:1px solid var(--border2); color:var(--text);
  border-radius:9px; font-size:12px; padding:5px 9px; cursor:pointer; font-family:inherit; }
#j4-bb-fab.on{ background:var(--grad, var(--primary)); color:#fff; border-color:transparent; }
#j4-bb-pop{ position:fixed; z-index:9000; width:min(520px,92vw); background:var(--panel);
  border:1px solid var(--border2); border-radius:14px; padding:14px;
  box-shadow:0 18px 50px var(--shadow2); display:none; }
#j4-bb-pop.on{ display:block; }
#j4-bb-pop h4{ margin:0 0 8px; font-size:13px; }

/* notification bell (feature 20) */
#j4-bell{ position:relative; }
#j4-bell .cnt{ position:absolute; top:-5px; right:-6px; background:var(--danger); color:#fff;
  border-radius:9px; font-size:9.5px; padding:1px 5px; font-weight:800; }
#j4-notif-pop{ position:fixed; z-index:9000; width:min(400px,92vw); background:var(--panel);
  border:1px solid var(--border2); border-radius:14px; box-shadow:0 18px 50px var(--shadow2);
  padding:10px; display:none; }
#j4-notif-pop.on{ display:block; }

/* resizable panels (feature 20) */
#j4-side-grip{ position:absolute; right:-3px; top:0; bottom:0; width:6px; cursor:col-resize;
  background:transparent; z-index:120; }
#j4-side-grip:hover{ background:var(--primary); opacity:.5; }
/* the rail is the positioning context for its resize grip — but only on the
   desktop layout; below 860px app.py turns the rail into an off-canvas drawer
   (position:fixed) and this rule must not override that. */
@media (min-width:861px){ #sidebar{ position:relative; } }
#j4-right{ position:fixed; right:0; top:0; bottom:0; background:var(--panel);
  border-left:1px solid var(--border); z-index:140; overflow:auto; padding:12px;
  max-width:96vw; /* never wider than the window — it must not cover its own close button */
  transition:transform .22s; transform:translateX(100%); box-shadow:-8px 0 30px var(--shadow); }
#j4-right.on{ transform:translateX(0); }
#j4-right-grip{ position:absolute; left:-3px; top:0; bottom:0; width:6px; cursor:col-resize; }
body.j4-compact #chat{ font-size:12.5px; }

/* global overlay (feature 15) */
#j4-ov{ position:fixed; inset:0; z-index:9500; background:rgba(0,0,0,.55);
  display:none; align-items:flex-start; justify-content:center; padding-top:14vh; }
#j4-ov.on{ display:flex; }
#j4-ov .box{ width:min(640px,94vw); background:var(--panel); border:1px solid var(--border2);
  border-radius:16px; padding:16px; box-shadow:0 24px 70px var(--shadow2); }
#j4-ov input{ font-size:15px; }

/* dashboard */
.j4-widget{ background:var(--surface2); border:1px solid var(--border); border-radius:12px;
  padding:12px; margin-bottom:10px; }
.j4-widget h5{ margin:0 0 8px; font-size:12.5px; display:flex; gap:8px; align-items:center; }
.j4-scroll{ max-height:300px; overflow:auto; }
.j4-kv{ display:flex; justify-content:space-between; font-size:12px; padding:3px 0; }
"""

JS = r"""
/* ═══════════════════════════════════════════════════════════════════════════
   JMAK5 Termux — feature UI (agents · workflows · monitoring · security · dev ·
   projects · replay · dashboard · brain box · activity overlay)
   Everything here is additive: it only calls /api/j5/* and its own DOM.
   ═══════════════════════════════════════════════════════════════════════════ */
const J4 = { modals:{}, ready:false, poll:null, bb:null, overlay:false };

function j4api(path, body, method){
  const opts = {method: method || (body===undefined ? 'GET' : 'POST')};
  if (body !== undefined){
    opts.headers = {'Content-Type':'application/json'};
    opts.body = JSON.stringify(body);
  }
  return api('/api/j5/' + path, opts);
}
const j4get  = (p)      => j4api(p);
const j4post = (p, b)   => j4api(p, b || {});

/* ── generic modal ─────────────────────────────────────────────────────── */
function j4close(id){
  const el = document.querySelector('[data-j4modal="'+id+'"]');
  if (el) el.remove();
}
function j4modal(id, title, html, opts){
  opts = opts || {};
  j4close(id);
  const m = document.createElement('div');
  m.className = 'modal-bg';
  m.setAttribute('data-j4modal', id);
  m.innerHTML = '<div class="modal j4-panel" style="max-width:'+(opts.width||940)+'px">'
    + '<h3>'+title+'</h3>'
    + '<div class="j4-body">'+html+'</div>'
    + '<div class="modal-buttons">'
    + (opts.buttons || '')
    + '<button class="btn-secondary" onclick="j4close(\''+id+'\')">Close</button></div></div>';
  m.addEventListener('mousedown', function(e){ if (e.target === m) j4close(id); });
  $('modals').appendChild(m);
  return m;
}
function j4fill(id, html){
  const m = document.querySelector('[data-j4modal="'+id+'"] .j4-body');
  if (m) m.innerHTML = html;
}
function j4tab(id, html){ j4fill(id, html); }


/* ══════════════════ SKILLS — the procedures JMAK follows ══════════════════ */
async function j4OpenSkills(){
  const d = await j4get('skills');
  const list = d.skills || [];
  const rows = list.length ? list.map(function(s){
    const tool = String(s.id || '').indexOf('tool:') === 0;
    return '<div class="j4-item"><div class="j4-pill">'+(tool?'tool':'skill')+'</div>'
      + '<div class="grow"><div class="t">'+esc(s.title || s.name)
      + (s.enabled === false ? ' <span class="j4-pill">draft</span>' : '')
      + (s.provenance === 'imported' ? ' <span class="j4-pill">imported</span>' : '')
      + '</div><div class="s">'+esc(s.trigger || s.description || '')+'</div>'
      + (tool ? '' : '<div class="j4-muted">'+(s.steps||[]).length+' step(s)'
         + ((s.uses||0) ? ' · '+(s.successes||0)+'/'+s.uses+' worked' : '')+'</div>')
      + '</div><div class="j4-col">'
      + (tool ? '' : '<button class="btn-secondary btn-sm" onclick="j4SkillOpen(\''+esc(s.id)+'\')">Open</button>'
          + '<button class="btn-secondary btn-sm" onclick="j4SkillEdit(\''+esc(s.id)+'\')">Edit</button>'
          + '<button class="btn-secondary btn-sm" onclick="j4SkillToggle(\''+esc(s.id)+'\','+(s.enabled===false)+')">'+(s.enabled===false?'Enable':'Disable')+'</button>'
          + '<button class="btn-danger btn-sm" onclick="j4SkillDelete(\''+esc(s.id)+'\')">Delete</button>')
      + '</div></div>';
  }).join('') : '<div class="j4-muted">No skills yet. Create one, or import a SKILL.md.</div>';

  const body = '<div class="j4-card"><div class="j4-row" style="justify-content:space-between">'
    + '<div><b>'+list.length+' skill(s)</b> · <span class="j4-muted">'+d.doc_skills+' written · '+d.tool_skills+' tool</span></div>'
    + '<div class="j4-row">'
    + '<button class="btn-primary btn-sm" onclick="j4SkillEdit(\'\')">+ New skill</button>'
    + '<button class="btn-secondary btn-sm" onclick="j4SkillImport()">Import SKILL.md</button>'
    + '<button class="btn-secondary btn-sm" onclick="j4SkillRestore()">Restore backup</button>'
    + '</div></div>'
    + '<div class="j4-muted" style="margin-top:6px">A skill is a procedure: <b>when</b> to use it, the '
    + '<b>steps</b>, the <b>tools</b> it may touch, how to <b>prove</b> each step landed and what to do when it fails. '
    + 'The index is always in the prompt; the full text is loaded when your request matches it.</div></div>'
    + '<div id="j4-sk-list">'+rows+'</div>';
  j4modal('skills', (typeof ic === 'function' ? ic('skills', 16) : '') + ' Skills', body, {width: 900});
}
async function j4SkillOpen(id){
  const d = await j4get('skills/one?id='+encodeURIComponent(id));
  if (!d.ok){ toast('Skill not found'); return; }
  j4modal('skillone', esc(d.skill.title || d.skill.name),
    '<pre class="j4-pre" style="white-space:pre-wrap">'+esc(d.block || '')+'</pre>'
    + '<div class="j4-muted">id: '+esc(d.skill.id)+' · version '+d.skill.version
    + ' · '+(d.skill.uses||0)+' use(s)</div>', {width: 860});
}
function j4SkillEdit(id){
  j4get('skills').then(function(d){
    const s = (d.skills||[]).find(function(x){ return x.id === id; }) || {steps:[], tools:[], verify:[], preconditions:[], gates:[], tags:[]};
    const steps = (s.steps||[]).map(function(x){ return typeof x === 'string' ? x : (x.step||x.text||''); }).join('\n');
    const html = '<div class="j4-grid">'
      + '<div><label>Title</label><input id="sk-title" type="text" value="'+esc(s.title||'')+'"></div>'
      + '<div><label>Name (id)</label><input id="sk-name" type="text" value="'+esc(s.name||'')+'" placeholder="auto"></div></div>'
      + '<label>Trigger — one line. This is what decides whether the skill is loaded.</label>'
      + '<input id="sk-trigger" type="text" value="'+esc(s.trigger||'')+'" placeholder="Use when the user asks to ...">'
      + '<label>Tags (comma separated)</label><input id="sk-tags" type="text" value="'+esc((s.tags||[]).join(', '))+'">'
      + '<label>Steps — one per line, in order</label><textarea id="sk-steps" rows="7">'+esc(steps)+'</textarea>'
      + '<div class="j4-grid">'
      + '<div><label>Tools allowed (comma separated)</label><input id="sk-tools" type="text" value="'+esc((s.tools||[]).join(', '))+'" placeholder="shell, write_file"></div>'
      + '<div><label>Needs the user\'s confirmation first</label><input id="sk-gates" type="text" value="'+esc((s.gates||[]).join('; '))+'" placeholder="deleting files"></div></div>'
      + '<label>Before you start (one per line)</label><textarea id="sk-pre" rows="2">'+esc((s.preconditions||[]).join('\n'))+'</textarea>'
      + '<label>Prove it worked (one per line)</label><textarea id="sk-verify" rows="2">'+esc((s.verify||[]).join('\n'))+'</textarea>'
      + '<label>Worked example</label><textarea id="sk-example" rows="3">'+esc(s.example||'')+'</textarea>';
    j4modal('skilledit', id ? 'Edit skill' : 'New skill', html, {width: 780,
      buttons: '<button class="btn-primary" onclick="j4SkillSave(\''+esc(id||'')+'\')">Save skill</button>'});
  });
}
async function j4SkillSave(id){
  const v = function(el){ const e = $(el); return e ? e.value : ''; };
  const payload = {title:v('sk-title'), name:v('sk-name'), trigger:v('sk-trigger'), tags:v('sk-tags'),
    steps:v('sk-steps'), tools:v('sk-tools'), gates:v('sk-gates'), preconditions:v('sk-pre'),
    verify:v('sk-verify'), example:v('sk-example')};
  const d = id ? await j4post('skills/update', Object.assign({id:id}, payload))
               : await j4post('skills/create', payload);
  if (!d.ok){ toast('✕ ' + (d.error||'failed')); return; }
  j4close('skilledit'); toast('✓ Skill saved'); j4OpenSkills();
}
async function j4SkillToggle(id, enable){
  const d = await j4post('skills/update', {id:id, enabled: !!enable});
  if (!d.ok){ toast('✕ '+(d.error||'')); return; }
  j4OpenSkills();
}
async function j4SkillDelete(id){
  if (!confirm('Delete this skill? A .bak of the store is kept.')) return;
  const d = await j4post('skills/delete', {id:id});
  toast(d.ok ? '✓ deleted' : '✕ '+(d.error||''));
  j4OpenSkills();
}
function j4SkillImport(){
  j4modal('skimp', 'Import a SKILL.md',
    '<label>Paste a SKILL.md (front matter + ## Steps / ## Verify) or a JSON skill</label>'
    + '<textarea id="sk-imp" rows="12" placeholder="---\ntitle: ...\ntrigger: Use when ...\n---\n## Steps\n1. ..."></textarea>',
    {buttons: '<button class="btn-primary" onclick="j4SkillImportGo()">Import</button>'});
}
async function j4SkillImportGo(){
  const txt = ($('sk-imp')||{}).value || '';
  const d = await j4post('skills/import', {text: txt});
  if (!d.ok){ toast('✕ '+(d.error||'failed')); return; }
  j4close('skimp'); toast('✓ Imported'); j4OpenSkills();
}
async function j4SkillRestore(){
  if (!confirm('Roll the skill store back to the last backup?')) return;
  const d = await j4post('skills/restore', {});
  toast(d.ok ? '✓ restored' : '✕ '+(d.error||''));
  j4OpenSkills();
}

/* ── sidebar buttons ──────────────────────────────────────────────────── */
function j4initSidebar(){
  /* JMAK5 Termux: the Termux UI has a real sidebar, so the feature menu lives
     there (a phone header has no room for eleven labelled buttons). */
  if ($('j5-nav')) return;
  const items = [
    ['agents',   'Agents',    'j4OpenAgents',    'Specialised agents, personalities and collaboration'],
    ['skills',   'Skills',    'j4OpenSkills',    'Agent skills — the procedures JMAK follows, step by step'],
    ['branch',   'Workflows', 'j4OpenWorkflows', 'Build, schedule and monitor automation workflows'],
    ['brain',    'Brain',     'j4OpenBrain',     'Context, planning, memory, knowledge and self-correction'],
    ['monitor',  'System',    'j4OpenMonitor',   'CPU, RAM, storage, network, battery, processes'],
    ['shield',   'Security',  'j4OpenSecurity',  'Permissions, access code, vault, audit log, undo, emergency stop'],
    ['globe',    'Web apps',  'j4OpenWebApps',   'JMAK App Store — build, install and import web apps'],
    ['terminal', 'Dev',       'j4OpenDev',       'Agent browser, code editor and local AI models'],
    ['folder',   'Projects',  'j4OpenProjects',  'Workspaces with their own memory and history'],
    ['history',  'Replay',    'j4OpenReplay',    'What the agent did — inspect, repeat or undo'],
    ['chart',    'Dashboard', 'j4OpenDashboard', 'Customisable dashboard and notifications'],
    ['user',     'Profiles',  'openProfiles',    'Users, backups and the per-profile access code']
  ];
  const box = document.createElement('div');
  box.id = 'j5-nav'; box.className = 'j5-nav';
  box.innerHTML = '<div class="j5-nav-h">JMAK5 tools</div>';
  items.forEach(function(it){
    const b = document.createElement('button');
    b.className = 'j4-btn';
    b.setAttribute('onclick', it[2] + '()');
    b.title = it[3];
    b.innerHTML = (typeof ic === 'function' ? ic(it[0], 15) : '') + ' <span>' + it[1] + '</span>';
    box.appendChild(b);
  });
  const side = $('sidebar');
  if (side){
    const foot = $('sidebar-foot');
    side.insertBefore(box, foot || null);
  } else {
    const acts = $('actions');
    if (acts) acts.appendChild(box);
  }
}

/* ── notification bell (feature 20) ───────────────────────────────────── */
function j4initBell(){
  const hdr = $('header');
  if (!hdr || $('j4-bell')) return;
  const b = document.createElement('button');
  b.id = 'j4-bell';
  b.title = 'Notifications';
  b.innerHTML = (typeof ic === 'function' ? ic('bell', 17) : '') + '<span class="cnt" id="j4-bell-cnt" style="display:none">0</span>';
  b.onclick = j4ToggleNotifs;
  const anchor = $('header-new') || hdr.lastElementChild;
  hdr.insertBefore(b, anchor);
  const pop = document.createElement('div');
  pop.id = 'j4-notif-pop';
  document.body.appendChild(pop);
  b.onclick = function(e){
    e.stopPropagation();
    const r = b.getBoundingClientRect();
    pop.style.top = (r.bottom + 8) + 'px';
    pop.style.right = Math.max(10, window.innerWidth - r.right - 4) + 'px';
    pop.classList.toggle('on');
    if (pop.classList.contains('on')) j4LoadNotifs();
  };
  document.addEventListener('click', function(e){
    if (!pop.contains(e.target)) pop.classList.remove('on');
  });
}
function j4ToggleNotifs(){}
async function j4LoadNotifs(){
  const d = await j4get('notifications?limit=30');
  const pop = $('j4-notif-pop');
  if (!pop) return;
  const items = (d.notifications || []);
  pop.innerHTML = '<div class="j4-row" style="justify-content:space-between;margin-bottom:6px">'
    + '<b style="font-size:12.5px">🔔 Notifications</b>'
    + '<button class="j4-ed" onclick="j4MarkRead()">Mark all read</button></div>'
    + (items.length ? '<div class="j4-list">' + items.map(function(n){
        return '<div class="j4-item" style="'+(n.read?'':'background:var(--surface2);')+
          'border-radius:8px;padding:7px 8px">'
          + '<div class="grow"><div class="t">'+esc(n.title)+'</div>'
          + '<div class="s">'+esc(n.text)+'</div>'
          + '<div class="j4-muted">'+esc(n.at)+' · '+esc(n.kind)+'</div></div>'
          + '<button class="j4-del" onclick="j4Dismiss(\''+n.id+'\')">✕</button></div>';
      }).join('') + '</div>'
      : '<div class="j4-muted">Nothing yet.</div>');
}
async function j4MarkRead(){ await j4post('notifications/read', {}); j4BellCount(); j4LoadNotifs(); }
async function j4Dismiss(id){ await j4post('notifications/dismiss', {id:id}); j4BellCount(); j4LoadNotifs(); }
async function j4BellCount(){
  try{
    const d = await j4get('notifications?limit=1');
    const c = $('j4-bell-cnt');
    if (!c) return;
    c.style.display = d.unread ? 'inline' : 'none';
    c.textContent = d.unread > 99 ? '99+' : d.unread;
  }catch(e){}
}

/* ══════════════════ 3 + 9 — AGENTS ══════════════════ */
let J4A = {data:null, tab:'agents'};
async function j4OpenAgents(){
  j4modal('agents', '🤖 Multi-Agent System', '<div class="j4-muted">loading…</div>', {width:980});
  await j4LoadAgents();
}
async function j4LoadAgents(){
  J4A.data = await j4get('agents');
  j4PaintAgents();
}
function j4PaintAgents(){
  const d = J4A.data; if (!d) return;
  const tabs = [['agents','🤖 Agents'],['personas','🎭 Personalities'],['collab','🤝 Collaborate']]
    .map(t => '<button class="j4-tab'+(J4A.tab===t[0]?' active':'')+'" onclick="j4AgentTab(\''+t[0]+'\')">'+t[1]+'</button>').join('');
  let body = '';
  if (J4A.tab === 'agents'){
    body = '<div class="j4-row" style="margin-bottom:10px">'
      + '<button class="btn-primary btn-sm" onclick="j4AgentEdit()">＋ New agent</button>'
      + '<span class="j4-muted">'+d.agents.length+' agents · default: '
      + esc((d.agents.find(a=>a.id===d.default_agent)||{}).name || '—')+'</span></div>'
      + '<div class="j4-list">' + d.agents.map(function(a){
          const p = (d.personas||[]).find(x=>x.id===a.persona) || {};
          return '<div class="j4-item"><div style="font-size:20px">'+(a.emoji||'🤖')+'</div>'
            + '<div class="grow"><div class="t">'+esc(a.name)
            + (a.id===d.default_agent?' <span class="j4-pill ok">default</span>':'')
            + (a.enabled?'':' <span class="j4-pill">off</span>')+'</div>'
            + '<div class="s">'+esc(a.role||'no role set')+'</div>'
            + '<div class="j4-muted">persona: '+esc(p.name||'—')
            + ' · tools: '+esc(Array.isArray(a.tools)?a.tools.join(', '):a.tools)
            + (a.model?' · model: '+esc(a.model):'')+'</div></div>'
            + '<button class="j4-ed" onclick="j4AgentEdit(\''+a.id+'\')">Edit</button>'
            + '<button class="j4-ed" onclick="j4AgentDefault(\''+a.id+'\')">Default</button>'
            + '<button class="j4-del" onclick="j4AgentDel(\''+a.id+'\')">Delete</button></div>';
        }).join('') + '</div>';
  } else if (J4A.tab === 'personas'){
    body = '<div class="j4-row" style="margin-bottom:10px">'
      + '<button class="btn-primary btn-sm" onclick="j4PersonaEdit()">＋ New personality</button></div>'
      + '<div class="j4-list">' + d.personas.map(function(p){
          return '<div class="j4-item"><div style="font-size:20px">'+(p.emoji||'🎭')+'</div>'
            + '<div class="grow"><div class="t">'+esc(p.name)+'</div>'
            + '<div class="s">'+esc((p.traits||[]).join(' · '))+'</div>'
            + '<div class="j4-muted">tone '+esc(p.tone)+' · verbosity '+p.verbosity
            + ' · formality '+p.formality+' · creativity '+p.creativity
            + ' · risk '+p.risk_appetite+' · autonomy '+p.autonomy+'</div></div>'
            + '<button class="j4-ed" onclick="j4PersonaEdit(\''+p.id+'\')">Edit</button>'
            + '<button class="j4-del" onclick="j4PersonaDel(\''+p.id+'\')">Delete</button></div>';
        }).join('') + '</div>';
  } else {
    const sel = d.agents.map(a => '<option value="'+a.id+'">'+esc(a.emoji+' '+a.name)+'</option>').join('');
    body = '<div class="j4-card"><label>What should the agents work on together?</label>'
      + '<textarea id="j4c-goal" rows="2" placeholder="e.g. research our competitors and write a summary report"></textarea>'
      + '<div class="j4-row" style="margin-top:8px">'
      + '<select id="j4c-mode" style="max-width:170px">'
      + '<option value="sequential">Sequential pipeline</option>'
      + '<option value="parallel">Parallel</option>'
      + '<option value="review">Worker → reviewer → fixer</option>'
      + '<option value="debate">Debate → judge</option></select>'
      + '<select id="j4c-agents" multiple size="4" style="flex:1;min-width:220px">'+sel+'</select>'
      + '<button class="btn-primary btn-sm" onclick="j4CollabStart()">▶ Run collaboration</button></div>'
      + '<div class="j4-muted" style="margin-top:6px">'
      + (d.runner_ready ? 'A model runner is ready — the agents will really execute.'
                        : 'No model runner yet — the collaboration will be planned and saved.')
      + '</div></div>'
      + '<div id="j4c-list">' + j4CollabList((d.collabs||[])) + '</div>';
  }
  j4fill('agents', '<div class="j4-panel-tabs">'+tabs+'</div>'+body);
  j4fill('agents', '<div class="j4-panel-tabs">'+tabs+'</div>'+body);
}
function j4CollabList(items){
  if (!items.length) return '<div class="j4-muted">No collaborations yet.</div>';
  return items.map(function(s){
    return '<div class="j4-card"><div class="j4-row" style="justify-content:space-between">'
      + '<b style="font-size:12.5px">'+esc(s.goal)+'</b>'
      + '<span class="j4-pill '+(s.status.indexOf('completed')===0?'ok':'')+'">'+esc(s.status)+'</span></div>'
      + '<div class="j4-muted">'+esc(s.created)+' · '+esc(s.mode)+' · '+esc((s.agent_names||[]).join(' → '))+'</div>'
      + (s.status==='running' ? j4ProgressBar(s) : '')
      + (s.steps||[]).map(function(st){
          return '<div class="j4-item"><div class="j4-pill">'+st.n+'</div><div class="grow">'
            + '<div class="t">'+esc(st.emoji+' '+st.agent)+' <span class="j4-pill">'+esc(st.stage)+'</span></div>'
            + '<div class="s">'+esc(st.task)+'</div>'
            + (st.output?'<div class="j4-muted" style="margin-top:4px;white-space:pre-wrap">'+esc(String(st.output).slice(0,600))+'</div>':'')
            + '</div></div>';
        }).join('') + '</div>';
  }).join('');
}
function j4ProgressBar(s){
  const p = s.progress || {};
  const pct = Math.max(0, Math.min(100, p.percent || 0));
  return '<div class="j4-prog"><div class="j4-prog-bar"><i style="width:'+pct+'%"></i></div>'
    + '<span class="j4-muted" style="white-space:nowrap">'+pct+'% · '+(p.done||0)+'/'+(p.total||0)
    + (p.current ? ' · '+esc(p.current) : '')+'</span></div>';
}
function j4PollCollab(id){
  if (J4.collabTimer) clearInterval(J4.collabTimer);
  let n = 0;
  J4.collabTimer = setInterval(async function(){
    n++;
    let s = null;
    try {
      const r = await j4get('agents/collabs');
      s = (r.sessions||[]).find(x => x.id === id);
      await j4LoadCollabs();
    } catch(e) {}
    if (!s || s.status !== 'running' || n > 600){
      clearInterval(J4.collabTimer); J4.collabTimer = null;
      if (s) toast((String(s.status).indexOf('completed')===0 ? '✓ ' : '✕ ') + 'Collaboration ' + s.status);
    }
  }, 1500);
}
function j4AgentTab(t){ J4A.tab = t; j4PaintAgents(); }
async function j4LoadCollabs(){
  const d = await j4get('agents/collabs');
  const el = $('j4c-list'); if (el) el.innerHTML = j4CollabList(d.sessions||[]);
}
async function j4CollabStart(){
  const goal = ($('j4c-goal')||{}).value || '';
  if (!goal.trim()){ toast('Type what the agents should do'); return; }
  const sel = $('j4c-agents');
  const agents = sel ? Array.from(sel.selectedOptions).map(o=>o.value) : [];
  const mode = ($('j4c-mode')||{}).value || 'sequential';
  toast('🤝 starting collaboration…');
  const d = await j4post('agents/collab/start', {goal:goal, agents:agents, mode:mode});
  if (!d.ok){ toast('✕ ' + (d.error||'failed')); return; }
  toast('✓ Collaboration ' + d.session.status);
  await j4LoadCollabs();
  if (d.session && d.session.status === 'running') j4PollCollab(d.session.id);
}
function j4AgentEdit(id){
  const a = (J4A.data.agents.find(x=>x.id===id)) || {name:'',role:'',emoji:'🤖',persona:'concise',tools:'*',capabilities:[],model:'',system_prompt:'',enabled:true};
  const personas = J4A.data.personas.map(p=>'<option value="'+p.id+'"'+(p.id===a.persona?' selected':'')+'>'+esc(p.emoji+' '+p.name)+'</option>').join('');
  j4modal('agentedit', (id?'✏️ Edit agent':'＋ New agent'),
    '<div class="j4-grid">'
    + '<div><label>Name</label><input type="text" id="ae-name" value="'+esc(a.name)+'"></div>'
    + '<div><label>Emoji</label><input type="text" id="ae-emoji" value="'+esc(a.emoji||'🤖')+'"></div>'
    + '</div>'
    + '<label>Role (what this agent is for)</label><textarea id="ae-role" rows="2">'+esc(a.role||'')+'</textarea>'
    + '<div class="j4-grid">'
    + '<div><label>Personality</label><select id="ae-persona">'+personas+'</select></div>'
    + '<div><label>Model override (optional)</label><input type="text" id="ae-model" value="'+esc(a.model||'')+'" placeholder="e.g. gpt-4o-mini"></div>'
    + '</div>'
    + '<div class="j4-grid">'
    + '<div><label>Tools (comma separated, or * for all)</label><input type="text" id="ae-tools" value="'+esc(Array.isArray(a.tools)?a.tools.join(', '):a.tools)+'"></div>'
    + '<div><label>Capabilities (comma separated)</label><input type="text" id="ae-caps" value="'+esc((a.capabilities||[]).join(', '))+'"></div>'
    + '</div>'
    + '<label>Extra system prompt (optional)</label><textarea id="ae-sp" rows="3">'+esc(a.system_prompt||'')+'</textarea>'
    + '<label><input type="checkbox" id="ae-en" '+(a.enabled?'checked':'')+'> enabled</label>',
    {width:720, buttons:'<button class="btn-primary" onclick="j4AgentSave(\''+(id||'')+'\')">Save</button>'});
}
async function j4AgentSave(id){
  const body = {
    id: id || undefined,
    name: $('ae-name').value, emoji: $('ae-emoji').value, role: $('ae-role').value,
    persona: $('ae-persona').value, model: $('ae-model').value,
    tools: $('ae-tools').value, capabilities: $('ae-caps').value,
    system_prompt: $('ae-sp').value, enabled: $('ae-en').checked
  };
  const d = id ? await j4post('agents/update', body) : await j4post('agents/create', body);
  if (!d.ok){ toast('✕ '+(d.error||'failed')); return; }
  j4close('agentedit'); toast('✓ Agent saved'); await j4LoadAgents();
}
async function j4AgentDel(id){
  if (!confirm('Delete this agent?')) return;
  const d = await j4post('agents/delete', {id:id});
  if (!d.ok){ toast('✕ '+d.error); return; }
  toast('🗑 Agent deleted'); await j4LoadAgents();
}
async function j4AgentDefault(id){
  await j4post('agents/default', {id:id}); toast('✓ Default agent set'); await j4LoadAgents();
}
function j4PersonaEdit(id){
  const p = (J4A.data.personas.find(x=>x.id===id)) || {name:'',emoji:'🎭',tone:'neutral',traits:[],instructions:'',verbosity:3,formality:3,creativity:3,risk_appetite:3,autonomy:3};
  const num = (k,v)=>'<div><label>'+k+' (1-5)</label><input type="number" id="pe-'+v+'" min="1" max="5" value="'+(p[v]||3)+'"></div>';
  j4modal('personaedit', (id?'✏️ Edit personality':'＋ New personality'),
    '<div class="j4-grid"><div><label>Name</label><input type="text" id="pe-name" value="'+esc(p.name)+'"></div>'
    + '<div><label>Emoji</label><input type="text" id="pe-emoji" value="'+esc(p.emoji||'🎭')+'"></div></div>'
    + '<label>Traits (comma separated)</label><input type="text" id="pe-traits" value="'+esc((p.traits||[]).join(', '))+'">'
    + '<label>Tone</label><input type="text" id="pe-tone" value="'+esc(p.tone||'neutral')+'">'
    + '<div class="j4-grid">'+num('Verbosity','verbosity')+num('Formality','formality')
    + num('Creativity','creativity')+num('Risk appetite','risk_appetite')+num('Autonomy','autonomy')+'</div>'
    + '<label>Instructions</label><textarea id="pe-inst" rows="3">'+esc(p.instructions||'')+'</textarea>',
    {width:700, buttons:'<button class="btn-primary" onclick="j4PersonaSave(\''+(id||'')+'\')">Save</button>'});
}
async function j4PersonaSave(id){
  const body = {id:id||undefined, name:$('pe-name').value, emoji:$('pe-emoji').value,
    traits:$('pe-traits').value, tone:$('pe-tone').value, instructions:$('pe-inst').value,
    verbosity:$('pe-verbosity').value, formality:$('pe-formality').value,
    creativity:$('pe-creativity').value, risk_appetite:$('pe-risk_appetite').value,
    autonomy:$('pe-autonomy').value};
  const d = id ? await j4post('agents/persona/update', body) : await j4post('agents/persona/create', body);
  if (!d.ok){ toast('✕ '+(d.error||'failed')); return; }
  j4close('personaedit'); toast('✓ Personality saved'); await j4LoadAgents();
}
async function j4PersonaDel(id){
  if (!confirm('Delete this personality?')) return;
  const d = await j4post('agents/persona/delete', {id:id});
  if (!d.ok){ toast('✕ '+d.error); return; }
  toast('🗑 Deleted'); await j4LoadAgents();
}

/* ══════════════════ 4 + 5 + 11 + 12 — BRAIN ══════════════════ */
let J4B = {tab:'brainbox'};
async function j4OpenBrain(){
  j4modal('brain', '🧠 Brain — context · planning · memory · knowledge',
    '<div class="j4-muted">loading…</div>', {width:1000});
  await j4PaintBrain();
}
function j4BrainTabs(){
  return [['brainbox','🧠 Brain Box'],['memory','💾 Memory'],['knowledge','📚 Knowledge'],
          ['context','🎒 Context'],['plans','🗂 Plans'],['selfcheck','🔧 Self-correction']]
    .map(t=>'<button class="j4-tab'+(J4B.tab===t[0]?' active':'')+'" onclick="j4BrainTab(\''+t[0]+'\')">'+t[1]+'</button>').join('');
}
function j4BrainTab(t){ J4B.tab=t; j4PaintBrain(); }
async function j4PaintBrain(){
  const tabs = '<div class="j4-panel-tabs">'+j4BrainTabs()+'</div>';
  let body = '';
  if (J4B.tab === 'brainbox'){
    const d = await j4get('brainbox');
    body = '<div class="j4-card"><p class="j4-muted">Standing instructions attached to every command you send. '
      + 'Switch it on and JMAK5 Termux follows it until you switch it off.</p>'
      + '<textarea id="j4bb-text" rows="5" placeholder="e.g. Always answer in bullet points. Never create files outside ~/Documents.">'+esc(d.text||'')+'</textarea>'
      + '<div class="j4-row" style="margin-top:8px">'
      + '<label><input type="checkbox" id="j4bb-en" '+(d.enabled?'checked':'')+'> enabled</label>'
      + '<select id="j4bb-scope" style="max-width:160px"><option value="global"'+(d.scope==='global'?' selected':'')+'>everywhere</option>'
      + '<option value="project"'+(d.scope==='project'?' selected':'')+'>active project only</option></select>'
      + '<button class="btn-primary btn-sm" onclick="j4bbSave()">Save</button></div></div>'
      + '<div class="j4-card"><b style="font-size:12.5px">♾ Continuous mode</b>'
      + '<p class="j4-muted">The agent keeps working after each run until you stop it.</p>'
      + '<div class="j4-row"><input type="text" id="j4cont-msg" style="flex:1" placeholder="What should it keep working on?">'
      + '<input type="number" id="j4cont-rounds" min="1" max="200" value="'+(d.continuous.limit||10)+'" style="width:90px">'
      + '<button class="btn-primary btn-sm" onclick="j4Continuous()">'+(d.continuous.on?'⏹ Stop':'▶ Start')+'</button></div>'
      + '<div class="j4-muted" id="j4cont-state">'+(d.continuous.on?('running — round '+d.continuous.round+'/'+d.continuous.limit):'stopped')+'</div></div>';
  } else if (J4B.tab === 'memory'){
    const d = await j4get('cognition/memory?limit=60');
    body = '<div class="j4-card j4-row"><input type="text" id="j4mem-q" style="flex:1" placeholder="Search what JMAK5 Termux remembers…">'
      + '<button class="btn-secondary btn-sm" onclick="j4MemSearch()">Search</button></div>'
      + '<div class="j4-card j4-row"><input type="text" id="j4mem-new" style="flex:1" placeholder="Teach it something to remember…">'
      + '<select id="j4mem-kind" style="max-width:120px"><option>fact</option><option>preference</option><option>lesson</option></select>'
      + '<input type="number" id="j4mem-imp" min="1" max="5" value="4" style="width:70px" title="importance 1-5">'
      + '<button class="btn-primary btn-sm" onclick="j4MemAdd()">＋ Remember</button></div>'
      + '<div class="j4-muted">'+d.total+' memories on file</div>'
      + '<div class="j4-list" id="j4mem-list">'+(d.memories||[]).map(function(m){
          return '<div class="j4-item"><div class="j4-pill">'+esc(m.kind)+'</div><div class="grow">'
            + '<div class="t" style="font-weight:600">'+esc(m.text)+'</div>'
            + '<div class="j4-muted">importance '+m.importance+'/5 · used '+m.uses+'× · '+esc(m.created||'')+'</div></div>'
            + '<button class="j4-del" onclick="j4MemForget(\''+m.id+'\')">Forget</button></div>';
        }).join('')+'</div>';
  } else if (J4B.tab === 'knowledge'){
    const d = await j4get('knowledge?limit=120');
    const p = await j4get('knowledge/profile');
    body = '<div class="j4-card j4-row"><input type="text" id="j4kb-q" style="flex:1" placeholder="Search the knowledge base…">'
      + '<button class="btn-secondary btn-sm" onclick="j4KbSearch()">Search</button></div>'
      + '<div id="j4kb-res"></div>'
      + '<div class="j4-card"><b style="font-size:12.5px">📚 '+d.stats.entries+' entries</b> '
      + '<span class="j4-muted">'+esc(Object.keys(d.stats.kinds).map(k=>k+': '+d.stats.kinds[k]).join(' · '))+'</span>'
      + '<div class="j4-row" style="margin-top:8px">'
      + '<input type="text" id="j4kb-title" placeholder="Title" style="max-width:200px">'
      + '<input type="text" id="j4kb-tags" placeholder="tags, comma separated" style="max-width:180px">'
      + '<button class="btn-primary btn-sm" onclick="j4KbAdd()">＋ Add</button></div>'
      + '<textarea id="j4kb-content" rows="3" placeholder="What should JMAK5 Termux know?"></textarea>'
      + '<div class="j4-list" style="margin-top:8px">'+(d.entries||[]).map(function(e){
          return '<div class="j4-item"><div class="grow"><div class="t">'+esc(e.title)+'</div>'
            + '<div class="s">'+esc((e.content||'').slice(0,160))+'</div>'
            + '<div class="j4-muted">'+esc((e.tags||[]).join(', '))+' · '+esc(e.kind)+'</div></div>'
            + '<button class="j4-del" onclick="j4KbDel(\''+e.id+'\')">🗑</button></div>';
        }).join('')+'</div></div>'
      + '<div class="j4-card"><b style="font-size:12.5px">🧑 Personal memory</b>'
      + '<div class="j4-muted">Who you are — used in every conversation.</div>'
      + '<div class="j4-grid" style="margin-top:8px">'
      + ['name','role','location','language','tone_pref'].map(function(f){
          return '<div><label>'+f.replace('_',' ')+'</label><input type="text" id="j4pf-'+f+'" value="'+esc(p.profile[f]||'')+'"></div>';
        }).join('')+'</div>'
      + ['preferences','rules','dislikes'].map(function(f){
          return '<div><label>'+f+' (one per line)</label><textarea id="j4pf-'+f+'" rows="2">'+esc((p.profile[f]||[]).join('\n'))+'</textarea></div>';
        }).join('')
      + '<button class="btn-primary btn-sm" onclick="j4ProfileSave()">Save personal memory</button></div>';
  } else if (J4B.tab === 'context'){
    const d = await j4get('cognition/context');
    const c = d.context || {};
    body = '<div class="j4-card"><div class="j4-row"><input type="text" id="j4ctx-focus" style="flex:1" '
      + 'placeholder="Tell JMAK5 Termux what you are working on right now…" value="'+esc(c.focus||'')+'">'
      + '<button class="btn-primary btn-sm" onclick="j4CtxFocus()">Set focus</button></div>'
      + '<div class="j4-grid" style="margin-top:10px">'
      + '<div class="j4-stat"><div class="k">frontmost app</div><div class="v" style="font-size:14px">'+esc(c.app||'—')+'</div></div>'
      + '<div class="j4-stat"><div class="k">window</div><div class="v" style="font-size:13px">'+esc(c.window||'—')+'</div></div>'
      + '<div class="j4-stat"><div class="k">project</div><div class="v" style="font-size:14px">'+esc(c.project||'none')+'</div></div>'
      + '<div class="j4-stat"><div class="k">part of day</div><div class="v" style="font-size:14px">'+esc(c.part_of_day||'')+'</div></div>'
      + '</div><div class="j4-muted" style="margin-top:8px">Clipboard: '+esc((c.clipboard||'').slice(0,160)||'(empty)')+'</div>'
      + '<div class="j4-muted">Recent: '+esc((c.recent||[]).join(' | ').slice(0,300))+'</div></div>'
      + '<div class="j4-card"><b style="font-size:12.5px">The block the agent receives</b>'
      + '<pre style="white-space:pre-wrap;font-size:11.5px;color:var(--dim)" id="j4ctx-prompt">'+esc(await (async()=>{const x=await j4get('cognition/context/prompt');return x.prompt||'';})())+'</pre></div>';
  } else if (J4B.tab === 'plans'){
    const d = await j4get('cognition/plans');
    body = '<div class="j4-card j4-row"><input type="text" id="j4plan-goal" style="flex:1" '
      + 'placeholder="Describe a complex task — JMAK5 Termux breaks it into steps">'
      + '<button class="btn-primary btn-sm" onclick="j4PlanCreate()">Break it down</button></div>'
      + (d.plans.length ? d.plans.map(function(p){
          return '<div class="j4-card"><div class="j4-row" style="justify-content:space-between">'
            + '<b style="font-size:12.5px">'+esc(p.goal)+'</b>'
            + '<span class="j4-pill '+(p.status==='completed'?'ok':'')+'">'+esc(p.status)+' '+p.done_count+'/'+p.total+'</span></div>'
            + p.steps.map(function(s){
                return '<div class="j4-item"><div class="j4-pill">'+s.n+'</div><div class="grow">'
                  + '<div class="t" style="font-weight:600">'+esc(s.text)+'</div>'
                  + '<div class="j4-muted">'+esc(s.kind)+(s.evidence?' · evidence: '+esc(s.evidence):'')+'</div></div>'
                  + '<span class="j4-pill '+(s.status==='done'?'ok':'')+'">'+esc(s.status)+'</span>'
                  + (s.status!=='done'?'<button class="j4-ed" onclick="j4PlanDone(\''+p.id+'\','+s.n+')">✓</button>':'')
                  + '</div>';
              }).join('') + '</div>';
        }).join('') : '<div class="j4-muted">No plans yet.</div>');
  } else {
    const d = await j4get('cognition/selfcheck?limit=40');
    body = '<div class="j4-card"><b style="font-size:12.5px">How JMAK5 Termux repairs itself</b>'
      + '<div class="j4-muted">When something fails, the error text is matched against these rules '
      + 'and the matching fix is applied automatically.</div>'
      + '<div class="j4-list" style="margin-top:8px">'+(d.rules||[]).map(function(r){
          return '<div class="j4-item"><div class="j4-pill '+(r.fixable?'ok':'warn')+'">'
            + (r.fixable?'auto-fix':'needs you')+'</div><div class="grow"><div class="t">'+esc(r.id)+'</div>'
            + '<div class="s">'+esc(r.description)+'</div></div></div>';
        }).join('')+'</div></div>'
      + '<div class="j4-card"><b style="font-size:12.5px">Test it</b>'
      + '<div class="j4-row"><input type="text" id="j4sc-err" style="flex:1" placeholder="Paste an error message…">'
      + '<button class="btn-secondary btn-sm" onclick="j4SelfCheck(false)">Diagnose</button>'
      + '<button class="btn-primary btn-sm" onclick="j4SelfCheck(true)">Diagnose + fix</button></div>'
      + '<pre id="j4sc-out" style="white-space:pre-wrap;font-size:11.5px"></pre></div>'
      + '<div class="j4-card"><b style="font-size:12.5px">Repairs so far</b><div class="j4-list">'
      + ((d.history||[]).length ? d.history.map(function(h){
          return '<div class="j4-item"><div class="j4-pill '+(h.ok?'ok':'bad')+'">'+(h.ok?'fixed':'failed')+'</div>'
            + '<div class="grow"><div class="s">'+esc(h.rule)+' — '+esc(h.result)+'</div>'
            + '<div class="j4-muted">'+esc(h.ts)+'</div></div></div>';
        }).join('') : '<div class="j4-muted">Nothing repaired yet.</div>')+'</div></div>';
  }
  j4fill('brain', tabs + body);
}

/* brain box actions */
async function j4bbSave(){
  const d = await j4post('brainbox/text', {text:$('j4bb-text').value, enabled:$('j4bb-en').checked, scope:$('j4bb-scope').value});
  toast(d.enabled ? '🧠 Brain Box ON — it now rides with every command' : '🧠 Brain Box saved (off)');
  const fab = $('j4-bb-fab'); if (fab) fab.classList.toggle('on', !!d.enabled);
}
async function j4Continuous(){
  const st = await j4get('brainbox');
  if (st.continuous.on){
    await j4post('brainbox/continuous/stop', {});
    toast('⏹ Continuous mode stopped');
  } else {
    const msg = ($('j4cont-msg')||{}).value || '';
    if (!msg.trim()){ toast('Say what it should keep working on'); return; }
    const d = await j4post('brainbox/continuous/start', {message:msg, rounds:($('j4cont-rounds')||{}).value});
    if (!d.ok){ toast('✕ '+d.error); return; }
    toast('♾ Continuous mode started');
  }
  j4PaintBrain();
}
async function j4MemSearch(){ const q=$('j4mem-q').value; const d=await j4get('cognition/memory?limit=60&q='+encodeURIComponent(q));
  $('j4mem-list').innerHTML = (d.memories||[]).map(function(m){
    return '<div class="j4-item"><div class="j4-pill">'+esc(m.kind)+'</div><div class="grow">'
      + '<div class="t" style="font-weight:600">'+esc(m.text)+'</div>'
      + '<div class="j4-muted">importance '+m.importance+'/5</div></div>'
      + '<button class="j4-del" onclick="j4MemForget(\''+m.id+'\')">Forget</button></div>'; }).join('') || '<div class="j4-muted">Nothing found.</div>';
}
async function j4MemAdd(){
  const text=$('j4mem-new').value; if(!text.trim()){toast('Type something first');return;}
  const d=await j4post('cognition/memory/add',{text:text,kind:$('j4mem-kind').value,importance:$('j4mem-imp').value});
  if(!d.ok){toast('✕ '+d.error);return;} toast('💾 Remembered'); j4PaintBrain();
}
async function j4MemForget(id){ await j4post('cognition/memory/forget',{id:id}); toast('Forgotten'); j4PaintBrain(); }
async function j4KbAdd(){
  const d=await j4post('knowledge/add',{title:$('j4kb-title').value,content:$('j4kb-content').value,tags:$('j4kb-tags').value});
  if(!d.ok){toast('✕ '+d.error);return;} toast('📚 Added to the knowledge base'); j4PaintBrain();
}
async function j4KbDel(id){ await j4post('knowledge/delete',{id:id}); toast('🗑 Deleted'); j4PaintBrain(); }
async function j4KbSearch(){
  const q=$('j4kb-q').value; const d=await j4get('knowledge/search?q='+encodeURIComponent(q));
  $('j4kb-res').innerHTML='<div class="j4-card"><div class="j4-muted">'+(d.results||[]).length+' matches</div>'
    + (d.results||[]).map(r=>'<div class="j4-item"><div class="grow"><div class="t">'+esc(r.title)+'</div>'
    + '<div class="s">'+esc(r.snippet)+'</div></div><div class="j4-pill">'+r.score+'</div></div>').join('')+'</div>';
}
async function j4ProfileSave(){
  const body={name:$('j4pf-name').value,role:$('j4pf-role').value,location:$('j4pf-location').value,
    language:$('j4pf-language').value,tone_pref:$('j4pf-tone_pref').value,
    preferences:$('j4pf-preferences').value,rules:$('j4pf-rules').value,dislikes:$('j4pf-dislikes').value};
  await j4post('knowledge/profile/set', body); toast('🧑 Personal memory saved');
}
async function j4CtxFocus(){ await j4post('cognition/context/focus',{text:$('j4ctx-focus').value}); toast('🎯 Focus set'); j4PaintBrain(); }
async function j4PlanCreate(){
  const g=$('j4plan-goal').value; if(!g.trim()){toast('Describe the task');return;}
  const d=await j4post('cognition/plan/create',{goal:g});
  if(!d.ok){toast('✕ '+d.error);return;} toast('🗂 Broke it into '+d.plan.total+' steps'); j4PaintBrain();
}
async function j4PlanDone(id,n){
  const ev = prompt('What proves this step really happened?');
  if(!ev) return;
  const d=await j4post('cognition/plan/update',{id:id,n:n,status:'done',evidence:ev});
  if(!d.ok){toast('✕ '+d.error);return;} toast('✓ Step '+n+' done'); j4PaintBrain();
}
async function j4SelfCheck(apply){
  const err=$('j4sc-err').value;
  const d=await j4post(apply?'cognition/selfcheck/apply':'cognition/selfcheck/diagnose',{error:err});
  $('j4sc-out').textContent = JSON.stringify(d, null, 2);
  if (apply) j4PaintBrain();
}

/* ══════════════════ 8 — WORKFLOWS ══════════════════ */
let J4W = {list:[], types:[], templates:[], cur:null, sel:null, linking:false, drag:null};
async function j4OpenWorkflows(){
  j4modal('wf', '⚙ Workflow Automation Engine', '<div class="j4-muted">loading…</div>', {width:1180});
  await j4WfList();
}
async function j4WfList(){
  const d = await j4get('workflows');
  J4W.list = d.workflows||[]; J4W.types = d.node_types||[]; J4W.templates = d.templates||[];
  const rows = J4W.list.length ? J4W.list.map(function(w){
      return '<div class="j4-item"><div class="grow"><div class="t">'+esc(w.name)+'</div>'
        + '<div class="s">'+esc(w.description||'')+'</div>'
        + '<div class="j4-muted">'+w.node_count+' nodes · runs '+w.runs
        + (w.last_run?' · last '+esc(w.last_run)+' ('+esc(w.last_status||'')+')':'')+'</div></div>'
        + '<span class="j4-pill '+(w.enabled?'ok':'')+'">'+(w.enabled?'enabled':'paused')+'</span>'
        + '<button class="j4-ed" onclick="j4WfOpen(\''+w.id+'\')">Open</button>'
        + '<button class="j4-ed" onclick="j4WfRun(\''+w.id+'\')">▶ Run</button>'
        + '<button class="j4-ed" onclick="j4WfToggle(\''+w.id+'\')">'+(w.enabled?'Pause':'Enable')+'</button>'
        + '<button class="j4-del" onclick="j4WfDel(\''+w.id+'\')">🗑</button></div>';
    }).join('') : '<div class="j4-muted">No workflows yet — build one below or start from a template.</div>';
  const tpls = J4W.templates.map(function(t){
    return '<div class="j4-item"><div style="font-size:18px">'+esc(t.emoji||'📄')+'</div><div class="grow">'
      + '<div class="t">'+esc(t.name)+'</div><div class="s">'+esc(t.description)+'</div></div>'
      + '<button class="j4-ed" onclick="j4WfTemplate(\''+t.id+'\')">Use</button></div>';
  }).join('');
  j4fill('wf',
    '<div class="j4-row" style="margin-bottom:10px">'
    + '<button class="btn-primary btn-sm" onclick="j4WfNew()">＋ Blank workflow</button>'
    + '<button class="btn-secondary btn-sm" onclick="j4WfHistory()">🕘 History</button>'
    + '<input type="text" id="j4w-ai" style="flex:1;min-width:220px" placeholder="Describe a workflow in plain English…">'
    + '<button class="btn-secondary btn-sm" onclick="j4WfGenerate()">✨ Generate</button></div>'
    + '<div class="j4-list">'+rows+'</div>'
    + '<h4 style="margin:14px 0 6px;font-size:12.5px">Templates</h4>'
    + '<div class="j4-list">'+tpls+'</div>');
}
async function j4WfNew(){
  const d = await j4post('workflows/save', {name:'New workflow', nodes:[{id:'n1',type:'trigger.manual',x:60,y:60,config:{}}], edges:[]});
  if (!d.ok){ toast('✕ '+d.error); return; }
  J4W.cur = d.workflow; J4W.sel = null;
  j4WfBuilder();
}
async function j4WfOpen(id){
  const d = await j4get('workflows/one?id='+encodeURIComponent(id));
  if (!d.ok){ toast('✕ '+d.error); return; }
  J4W.cur = d.workflow; J4W.sel = null;
  j4WfBuilder();
}
async function j4WfTemplate(id){
  const d = await j4post('workflows/template', {id:id});
  if (!d.ok){ toast('✕ '+d.error); return; }
  toast('✓ Template added'); await j4WfList();
}
async function j4WfGenerate(){
  const desc = ($('j4w-ai')||{}).value || '';
  if (!desc.trim()){ toast('Describe the workflow first'); return; }
  const d = await j4post('workflows/generate', {description:desc, save:true});
  if (!d.ok){ toast('✕ '+(d.error||'could not generate')); return; }
  toast('✨ Generated '+d.workflow.nodes.length+' nodes');
  J4W.cur = d.workflow; j4WfBuilder();
}
async function j4WfToggle(id){ await j4post('workflows/toggle', {id:id}); await j4WfList(); }
async function j4WfDel(id){ if(!confirm('Delete this workflow?'))return; await j4post('workflows/delete', {id:id}); toast('🗑 Deleted'); await j4WfList(); }
async function j4WfRun(id){
  toast('▶ running…');
  const d = await j4post('workflows/run', {id:id, wait:true});
  if (!d.ok && !d.run){ toast('✕ '+(d.error||'failed')); return; }
  const r = d.run;
  const failed = (r.nodes||[]).filter(n=>!n.ok).length;
  toast((failed? '⚠ ' : '✓ ') + 'Ran ' + (r.nodes||[]).length + ' nodes in ' + r.ms + 'ms'
        + (failed? ' — '+failed+' failed':''));
  await j4WfHistory(id);
}
async function j4WfHistory(id){
  const d = await j4get('workflows/history?limit=30' + (id? '&id='+encodeURIComponent(id):''));
  j4modal('wfhist', '🕘 Workflow history',
    (d.history||[]).length ? d.history.map(function(h){
      return '<div class="j4-card"><div class="j4-row" style="justify-content:space-between">'
        + '<b style="font-size:12.5px">'+esc(h.workflow)+'</b>'
        + '<span class="j4-pill '+(h.status==='completed'?'ok':'warn')+'">'+esc(h.status)+'</span></div>'
        + '<div class="j4-muted">'+esc(h.started)+' · '+h.ms+'ms · trigger '+esc(h.trigger)+'</div>'
        + (h.nodes||[]).map(function(n){
            return '<div class="j4-item"><span class="j4-pill '+(n.ok?'ok':'bad')+'">'+(n.ok?'ok':'fail')+'</span>'
              + '<div class="grow"><div class="t" style="font-weight:600">'+esc(n.label)+'</div>'
              + '<div class="j4-muted">'+esc(n.type)+' · '+n.ms+'ms'
              + (n.attempts>1?' · '+n.attempts+' attempts':'')
              + (n.branch?' · branch '+esc(n.branch):'')+'</div>'
              + (n.error?'<div class="s" style="color:var(--danger)">'+esc(n.error)+'</div>':'')
              + (n.output?'<div class="j4-muted" style="white-space:pre-wrap">'+esc(JSON.stringify(n.output).slice(0,300))+'</div>':'')
              + '</div></div>';
          }).join('') + '</div>';
    }).join('') : '<div class="j4-muted">No runs recorded yet.</div>',
    {width:820});
}
function j4WfBuilder(){
  const w = J4W.cur; if (!w) return;
  const cats = {};
  J4W.types.forEach(function(t){ (cats[t.cat] = cats[t.cat]||[]).push(t); });
  const pal = Object.keys(cats).map(function(cat){
    return '<div class="wf-pal-group">'+cat+'</div>'
      + cats[cat].map(function(t){
          return '<div class="wf-pal-item" draggable="true" ondragstart="j4WfDragStart(event,\''+t.type+'\')" '
            + 'title="'+esc(t.desc)+'">'+esc(t.emoji)+' '+esc(t.label)+'</div>';
        }).join('');
  }).join('');
  j4fill('wf',
    '<div class="j4-row" style="margin-bottom:8px">'
    + '<input type="text" id="j4w-name" value="'+esc(w.name)+'" style="max-width:280px" onchange="j4WfRename(this.value)">'
    + '<button class="btn-primary btn-sm" onclick="j4WfSave()">💾 Save</button>'
    + '<button class="btn-secondary btn-sm" onclick="j4WfRun(\''+w.id+'\')">▶ Run now</button>'
    + '<button class="btn-secondary btn-sm" onclick="j4WfList()">← All workflows</button>'
    + '<span class="j4-muted" id="j4w-hint">drag nodes from the palette · click a node to edit · drag the ● port to another node to connect</span></div>'
    + '<div class="wf-wrap"><div class="wf-palette">'+pal+'</div>'
    + '<div class="wf-canvas" id="j4w-canvas" ondragover="event.preventDefault()" ondrop="j4WfDrop(event)" onclick="j4WfCanvasClick(event)">'
    + '</div><div class="wf-insp" id="j4w-insp"><div class="j4-muted">Select a node.</div></div></div>');
  j4WfDraw();
}
function j4WfDraw(){
  const w = J4W.cur, cv = $('j4w-canvas'); if (!cv || !w) return;
  let html = '';
  (w.edges||[]).forEach(function(e,i){
    const a = w.nodes.find(n=>n.id===e.from), b = w.nodes.find(n=>n.id===e.to);
    if (!a || !b) return;
    const x1 = a.x+168, y1 = a.y+26, x2 = b.x, y2 = b.y+26;
    const dx = x2-x1, dy = y2-y1, len = Math.sqrt(dx*dx+dy*dy), ang = Math.atan2(dy,dx)*180/Math.PI;
    html += '<div class="wf-edge'+(e.branch==='false'?' false':'')+'" style="left:'+x1+'px;top:'+y1+'px;'
      + 'width:'+len+'px;transform:rotate('+ang+'deg)" title="'+esc(e.branch||'always')+'"></div>';
  });
  (w.nodes||[]).forEach(function(n){
    const t = J4W.types.find(x=>x.type===n.type) || {emoji:'•', label:n.type};
    const cfgBrief = Object.keys(n.config||{}).slice(0,2).map(k=>k+'='+String(n.config[k]).slice(0,22)).join(' · ');
    html += '<div class="wf-node'+(J4W.sel===n.id?' sel':'')+'" data-id="'+n.id+'" '
      + 'style="left:'+n.x+'px;top:'+n.y+'px" '
      + 'onmousedown="j4WfNodeDown(event,\''+n.id+'\')" onclick="j4WfSelect(event,\''+n.id+'\')">'
      + '<div class="in"></div>'
      + '<div class="h">'+esc(t.emoji)+' '+esc(n.label||t.label)+'</div>'
      + '<div class="c">'+esc(cfgBrief||t.desc||'')+'</div>'
      + '<div class="port" title="drag to another node" onmousedown="event.stopPropagation()" onclick="j4WfPort(event,\''+n.id+'\')"></div>'
      + '</div>';
  });
  cv.innerHTML = html;
}
function j4WfDragStart(ev, type){ ev.dataTransfer.setData('text/j4type', type); ev.dataTransfer.effectAllowed='copy'; }
function j4WfDrop(ev){
  ev.preventDefault();
  const type = ev.dataTransfer.getData('text/j4type'); if (!type) return;
  const cv = $('j4w-canvas'), r = cv.getBoundingClientRect();
  const x = Math.max(0, ev.clientX - r.left + cv.scrollLeft - 70);
  const y = Math.max(0, ev.clientY - r.top + cv.scrollTop - 20);
  j4WfAddNode(type, x, y);
}
async function j4WfAddNode(type, x, y){
  const t = J4W.types.find(z=>z.type===type) || {label:type, fields:[]};
  const cfg = {};
  (t.fields||[]).forEach(function(f){ cfg[f.name] = f.default; });
  const id = 'n' + Math.random().toString(36).slice(2,8);
  J4W.cur.nodes.push({id:id, type:type, label:t.label, x:x||80, y:y||80, config:cfg});
  J4W.sel = id;
  j4WfDraw(); j4WfInspect(id);
}
function j4WfNodeDown(ev, id){
  if (ev.target.classList.contains('port')) return;
  const w = J4W.cur, cv = $('j4w-canvas');
  const node = w.nodes.find(n=>n.id===id); if (!node) return;
  const startX = ev.clientX, startY = ev.clientY, ox = node.x, oy = node.y;
  let moved = false;
  function mm(e){
    const dx = e.clientX-startX, dy = e.clientY-startY;
    if (Math.abs(dx)+Math.abs(dy) > 3) moved = true;
    node.x = Math.max(0, ox+dx); node.y = Math.max(0, oy+dy);
    const el = cv.querySelector('[data-id="'+id+'"]');
    if (el){ el.style.left = node.x+'px'; el.style.top = node.y+'px'; }
    j4WfDrawEdgesOnly();
  }
  function mu(){
    document.removeEventListener('mousemove', mm);
    document.removeEventListener('mouseup', mu);
    if (moved){ j4WfDraw(); }
  }
  document.addEventListener('mousemove', mm);
  document.addEventListener('mouseup', mu);
}
function j4WfDrawEdgesOnly(){
  const w = J4W.cur, cv = $('j4w-canvas'); if (!cv) return;
  cv.querySelectorAll('.wf-edge').forEach(e=>e.remove());
  let html = '';
  (w.edges||[]).forEach(function(e){
    const a = w.nodes.find(n=>n.id===e.from), b = w.nodes.find(n=>n.id===e.to);
    if (!a || !b) return;
    const x1=a.x+168,y1=a.y+26,x2=b.x,y2=b.y+26,dx=x2-x1,dy=y2-y1,len=Math.sqrt(dx*dx+dy*dy),ang=Math.atan2(dy,dx)*180/Math.PI;
    html += '<div class="wf-edge'+(e.branch==='false'?' false':'')+'" style="left:'+x1+'px;top:'+y1+'px;width:'+len+'px;transform:rotate('+ang+'deg)"></div>';
  });
  cv.insertAdjacentHTML('afterbegin', html);
}
function j4WfPort(ev, id){ ev.stopPropagation(); J4W.linking = id; toast('Now click the target node to connect'); }
function j4WfCanvasClick(ev){ if (ev.target.id === 'j4w-canvas'){ J4W.sel = null; J4W.linking=false; j4WfDraw(); j4WfInspect(null);} }
function j4WfSelect(ev, id){
  ev.stopPropagation();
  if (J4W.linking && J4W.linking !== id){
    const from = J4W.linking; J4W.linking = null;
    const a = J4W.cur.nodes.find(n=>n.id===from);
    let branch = 'always';
    if (a && a.type === 'logic.if'){
      branch = confirm('Connect on the TRUE branch?\n\nOK = true branch · Cancel = false branch') ? 'true' : 'false';
    }
    if (!J4W.cur.edges.some(e=>e.from===from && e.to===id && e.branch===branch)){
      J4W.cur.edges.push({from:from, to:id, branch:branch});
    }
    J4W.sel = id; j4WfDraw(); j4WfInspect(id); return;
  }
  J4W.sel = id; j4WfDraw(); j4WfInspect(id);
}
function j4WfInspect(id){
  const box = $('j4w-insp'); if (!box) return;
  if (!id){ box.innerHTML = '<div class="j4-muted">Select a node to edit it.</div>'; return; }
  const n = J4W.cur.nodes.find(x=>x.id===id); if (!n){ box.innerHTML=''; return; }
  const t = J4W.types.find(x=>x.type===n.type) || {fields:[], label:n.type, desc:''};
  let html = '<div class="j4-row" style="justify-content:space-between"><b style="font-size:12.5px">'
    + esc(t.emoji||'') + ' ' + esc(t.label) + '</b>'
    + '<button class="j4-del" onclick="j4WfRemoveNode(\''+id+'\')">Remove</button></div>'
    + '<div class="j4-muted" style="margin-bottom:8px">'+esc(t.desc||'')+'</div>'
    + '<label>Label</label><input type="text" value="'+esc(n.label||'')+'" oninput="j4WfSet(\''+id+'\',\'label\',this.value,true)">';
  (t.fields||[]).forEach(function(f){
    const v = (n.config||{})[f.name] === undefined ? (f.default||'') : n.config[f.name];
    html += '<label>'+esc(f.label)+'</label>';
    if (f.kind === 'select'){
      html += '<select onchange="j4WfSet(\''+id+'\',\''+f.name+'\',this.value)">'
        + (f.options||[]).map(o=>'<option'+(String(o)===String(v)?' selected':'')+'>'+esc(o)+'</option>').join('')+'</select>';
    } else if (f.kind === 'textarea'){
      html += '<textarea rows="3" oninput="j4WfSet(\''+id+'\',\''+f.name+'\',this.value)">'+esc(v)+'</textarea>';
    } else {
      html += '<input type="'+(f.kind==='number'?'number':'text')+'" value="'+esc(v)+'" oninput="j4WfSet(\''+id+'\',\''+f.name+'\',this.value)">';
    }
    if (f.hint) html += '<div class="j4-muted">'+esc(f.hint)+'</div>';
  });
  html += '<label style="margin-top:8px">Retry attempts on failure</label>'
    + '<input type="number" min="0" max="5" value="'+((n.retry||{}).attempts||2)+'" oninput="j4WfSetRetry(\''+id+'\',this.value)">'
    + '<label style="margin-top:8px"><input type="checkbox" '+(n.disabled?'':'checked')+' onchange="j4WfSet(\''+id+'\',\'__disabled\',this.checked?\'0\':\'1\')"> enabled</label>';
  box.innerHTML = html;
}
function j4WfSet(id, key, val, relabel){
  const n = J4W.cur.nodes.find(x=>x.id===id); if (!n) return;
  if (key === '__disabled'){ n.disabled = (val === '1'); return; }
  if (key === 'label'){ n.label = val; j4WfDraw(); return; }
  n.config = n.config || {}; n.config[key] = val;
  j4WfDraw();
}
function j4WfSetRetry(id, v){
  const n = J4W.cur.nodes.find(x=>x.id===id); if (!n) return;
  n.retry = {attempts: Math.max(0, parseInt(v||'0',10)), delay: (n.retry||{}).delay||1.5};
}
function j4WfRemoveNode(id){
  J4W.cur.nodes = J4W.cur.nodes.filter(n=>n.id!==id);
  J4W.cur.edges = J4W.cur.edges.filter(e=>e.from!==id && e.to!==id);
  J4W.sel = null; j4WfDraw(); j4WfInspect(null);
}
function j4WfRename(v){ J4W.cur.name = v; }
async function j4WfSave(){
  const d = await j4post('workflows/save', J4W.cur);
  if (!d.ok){ toast('✕ '+(d.error||'not saved')); return; }
  J4W.cur = d.workflow; toast('💾 Workflow saved');
}

/* ══════════════════ 10 — SYSTEM MONITOR ══════════════════ */
let J4M = {tab:'live', timer:null};
async function j4OpenMonitor(){
  j4modal('mon', '🖥 System Intelligence & Monitoring', '<div class="j4-muted">loading…</div>', {width:1000});
  await j4PaintMonitor();
  J4M.timer = setInterval(function(){
    if (!document.querySelector('[data-j4modal="mon"]')){ clearInterval(J4M.timer); return; }
    if (J4M.tab === 'live') j4PaintMonitor(true);
  }, 4000);
}
function j4MonTabs(){
  return [['live','📈 Live'],['procs','⚙ Processes'],['startup','🚀 Startup'],
          ['clean','🧹 Cleanup'],['crashes','💥 Crashes'],['alerts','🔔 Alerts'],['advice','💡 Advice']]
    .map(t=>'<button class="j4-tab'+(J4M.tab===t[0]?' active':'')+'" onclick="j4MonTab(\''+t[0]+'\')">'+t[1]+'</button>').join('');
}
function j4MonTab(t){ J4M.tab=t; j4PaintMonitor(); }
function j4bar(pct, color){
  const p = Math.max(0, Math.min(100, pct||0));
  const col = p>85? 'var(--danger)' : p>65? 'var(--warning)' : (color||'var(--primary)');
  return '<div class="j4-bar"><i style="width:'+p+'%;background:'+col+'"></i></div>';
}
async function j4PaintMonitor(quiet){
  const tabs = '<div class="j4-panel-tabs">'+j4MonTabs()+'</div>';
  let body = '';
  if (J4M.tab === 'live'){
    const d = await j4get('monitor');
    const s = d.snapshot||{};
    const cpu = s.cpu||{}, ram = s.ram||{}, disk = s.disk||{}, bat = s.battery||{},
          gpu = s.gpu||{}, net = s.network||{}, tmp = s.temperature||{};
    body = '<div class="j4-grid">'
      + '<div class="j4-stat"><div class="k">CPU</div><div class="v">'+(cpu.percent!=null?cpu.percent+'%':'—')+'</div>'
      + j4bar(cpu.percent) + '<div class="j4-muted">'+cpu.cores+' cores · load '+esc((cpu.load||[]).join(', '))+'</div></div>'
      + '<div class="j4-stat"><div class="k">Memory</div><div class="v">'+ram.percent+'%</div>'
      + j4bar(ram.percent) + '<div class="j4-muted">'+ram.used_gb+' / '+ram.total_gb+' GB · swap '+ram.swap_used_gb+' GB</div></div>'
      + '<div class="j4-stat"><div class="k">Disk</div><div class="v">'+disk.percent+'%</div>'
      + j4bar(disk.percent) + '<div class="j4-muted">'+((disk.partitions||[])[0]||{}).free_gb+' GB free</div></div>'
      + '<div class="j4-stat"><div class="k">Battery</div><div class="v">'+(bat.available? bat.percent+'%':'n/a')+'</div>'
      + '<div class="j4-muted">'+(bat.available? (bat.plugged?'plugged in':'on battery'):(bat.note||''))+'</div></div>'
      + '<div class="j4-stat"><div class="k">GPU</div><div class="v" style="font-size:13px">'
      + esc(((gpu.devices||[])[0]||{}).model || 'not reported')+'</div>'
      + '<div class="j4-muted">'+esc((gpu.note||'').slice(0,90))+'</div></div>'
      + '<div class="j4-stat"><div class="k">Network</div><div class="v">'+esc(net.recv_mb||0)+' MB</div>'
      + '<div class="j4-muted">↑ '+esc(net.sent_mb||0)+' MB · '+esc(((net.interfaces||[])[0]||{}).ip||'')+'</div></div>'
      + '<div class="j4-stat"><div class="k">Temperature</div><div class="v" style="font-size:13px">'
      + (tmp.available? tmp.max+'°C' : 'not exposed')+'</div><div class="j4-muted">'+esc((tmp.note||'').slice(0,80))+'</div></div>'
      + '</div><div class="j4-muted" style="margin-top:8px">updated '+esc(s.at||'')+'</div>';
  } else if (J4M.tab === 'procs'){
    const d = await j4get('monitor/processes?limit=25&sort=cpu');
    body = '<div class="j4-list"><table style="width:100%;font-size:12px">'
      + '<tr style="color:var(--dim2)"><th align="left">Process</th><th>PID</th><th>CPU</th><th>Memory</th><th align="left">User</th></tr>'
      + (d.processes||[]).map(p=>'<tr><td>'+esc(p.name)+'</td><td align="center">'+p.pid+'</td>'
        + '<td align="center">'+p.cpu+'%</td><td align="center">'+p.mem_mb+' MB</td>'
        + '<td>'+esc((p.user||'').slice(0,18))+'</td></tr>').join('')+'</table></div>';
  } else if (J4M.tab === 'startup'){
    const d = await j4get('monitor/startup');
    const st = d.startup||{};
    const row = (arr, kind) => (arr||[]).map(function(x){
      const name = typeof x === 'string' ? x : (x.label || x.file);
      return '<div class="j4-item"><div class="grow"><div class="t">'+esc(name)+'</div>'
        + '<div class="j4-muted">'+esc(typeof x === 'string' ? 'login item' : (x.program||x.path||'').slice(0,90))+'</div></div>'
        + (kind==='agent' && x.path ? '<button class="j4-ed" onclick="j4StartupToggle(\''+esc(x.path)+'\',false)">Disable</button>' : '')
        + '</div>';
    }).join('');
    body = '<div class="j4-card"><b style="font-size:12.5px">'+st.total+' startup items</b></div>'
      + '<div class="j4-card"><b style="font-size:12.5px">Login items</b><div class="j4-list">'+(row(st.login_items,'login')||'<div class="j4-muted">none</div>')+'</div></div>'
      + '<div class="j4-card"><b style="font-size:12.5px">Your LaunchAgents</b><div class="j4-list">'+(row(st.user_launch_agents,'agent')||'<div class="j4-muted">none</div>')+'</div></div>'
      + '<div class="j4-card"><b style="font-size:12.5px">System LaunchAgents</b><div class="j4-list" style="max-height:180px">'+(row(st.launch_agents,'agent')||'<div class="j4-muted">none</div>')+'</div></div>';
  } else if (J4M.tab === 'clean'){
    const d = await j4get('monitor/cleanup');
    body = '<div class="j4-muted" style="margin-bottom:8px">JMAK5 Termux only suggests — it never deletes anything from here.</div>'
      + (d.suggestions||[]).map(s=>'<div class="j4-item"><div class="grow"><div class="t">'+esc(s.name)+'</div>'
        + '<div class="s">'+esc(s.why)+'</div><div class="j4-muted">'+esc(s.path)+' · '+s.files+' files</div></div>'
        + '<div class="j4-pill warn">'+s.size_mb+' MB</div></div>').join('');
  } else if (J4M.tab === 'crashes'){
    const d = await j4get('monitor/crashes?days=30');
    const c = d.crashes||{};
    body = '<div class="j4-card"><b style="font-size:12.5px">'+c.count+' crash report(s) in 30 days</b>'
      + '<div class="j4-muted">'+esc(c.note||'')+'</div></div>'
      + (c.reports||[]).map(r=>'<div class="j4-item"><div class="grow"><div class="t">'+esc(r.app)+'</div>'
        + '<div class="j4-muted">'+esc(r.when)+' · '+r.size_kb+' KB · '+esc(r.file)+'</div></div></div>').join('');
  } else if (J4M.tab === 'alerts'){
    const d = await j4get('monitor/alerts');
    body = '<div class="j4-row" style="margin-bottom:8px">'
      + '<button class="j4-ed" onclick="j4MonitorCheck()">Check now</button>'
      + '<button class="j4-ed" onclick="j4AlertsClear()">Clear all</button></div>'
      + ((d.alerts||[]).length ? d.alerts.map(a=>'<div class="j4-item">'
        + '<span class="j4-pill '+(a.level==='critical'?'bad':'warn')+'">'+esc(a.level)+'</span>'
        + '<div class="grow"><div class="t">'+esc(a.metric)+'</div><div class="s">'+esc(a.text)+'</div>'
        + '<div class="j4-muted">'+esc(a.at)+'</div></div></div>').join('')
        : '<div class="j4-muted">No alerts.</div>')
      + '<div class="j4-card"><b style="font-size:12.5px">Thresholds</b><div class="j4-grid">'
      + ['cpu','ram','disk','battery_low','temp'].map(function(k){
          return '<div><label>'+k+' %</label><input type="number" id="j4th-'+k+'" value="'+((s=>s)(0))+'"></div>';
        }).join('').replace(/value="0"/g, 'value=""') + '</div>'
      + '<button class="btn-primary btn-sm" onclick="j4ThresholdsSave()">Save thresholds</button></div>';
    const th = await j4get('monitor/settings');
    ['cpu','ram','disk','battery_low','temp'].forEach(function(k){
      const el = $('j4th-'+k); if (el) el.value = (th.thresholds||{})[k];
    });
  } else {
    const d = await j4get('monitor/recommendations');
    body = (d.recommendations||[]).map(r=>'<div class="j4-item">'
      + '<span class="j4-pill '+(r.impact==='high'?'bad':r.impact==='medium'?'warn':'ok')+'">'+esc(r.impact)+'</span>'
      + '<div class="grow"><div class="t">'+esc(r.title)+'</div><div class="s">'+esc(r.detail)+'</div></div></div>').join('');
  }
  j4fill('mon', tabs + body);
}
async function j4MonitorCheck(){ const d=await j4post('monitor/check',{}); toast('Checked — '+(d.fired||[]).length+' alert(s)'); j4PaintMonitor(); }
async function j4AlertsClear(){ await j4post('monitor/alerts/clear',{}); j4PaintMonitor(); }
async function j4ThresholdsSave(){
  const body={}; ['cpu','ram','disk','battery_low','temp'].forEach(k=>{ const el=$('j4th-'+k); if(el) body[k]=el.value; });
  await j4post('monitor/settings', body); toast('Thresholds saved'); j4PaintMonitor();
}
async function j4StartupToggle(path, enable){ const d=await j4post('monitor/startup/toggle',{path:path,enable:enable});
  toast(d.ok?'✓ done':('✕ '+(d.error||d.detail||'failed'))); }

/* ══════════════════ 14 — SECURITY ══════════════════ */
let J4S = {tab:'perm'};
async function j4OpenSecurity(){
  j4modal('sec', '🛡 Security & Permissions', '<div class="j4-muted">loading…</div>', {width:1000});
  await j4PaintSecurity();
}
function j4SecTabs(){
  return [['perm','🔐 Permissions'],['rules','📋 Rules'],['vault','🔑 API keys'],
          ['audit','📜 Audit log'],['undo','↩ Undo'],['emergency','🛑 Emergency']]
    .map(t=>'<button class="j4-tab'+(J4S.tab===t[0]?' active':'')+'" onclick="j4SecTab(\''+t[0]+'\')">'+t[1]+'</button>').join('');
}
function j4SecTab(t){ J4S.tab=t; j4PaintSecurity(); }
async function j4PaintSecurity(){
  const tabs = '<div class="j4-panel-tabs">'+j4SecTabs()+'</div>';
  const d = await j4get('security');
  const p = d.policy||{};
  let body = '';
  if (J4S.tab === 'perm'){
    body = '<div class="j4-card"><b style="font-size:12.5px">What JMAK5 may do</b>'
      + '<div class="j4-muted">allow = no asking · ask = needs your approval · deny = blocked</div>'
      + '<div class="j4-grid" style="margin-top:8px">' + (d.areas||[]).map(function(a){
          const cur = (p.permissions||{})[a] || 'allow';
          return '<div><label>'+esc(a.replace(/_/g,' '))+'</label><select data-j4perm="'+a+'">'
            + ['allow','ask','deny'].map(o=>'<option'+(o===cur?' selected':'')+'>'+o+'</option>').join('')
            + '</select></div>';
        }).join('') + '</div>'
      + '<div class="j4-row" style="margin-top:10px">'
      + '<label><input type="checkbox" id="j4s-del" '+(p.confirm_delete?'checked':'')+'> confirm before deleting files</label>'
      + '<label><input type="checkbox" id="j4s-fin" '+(p.confirm_financial?'checked':'')+'> confirm before financial actions</label></div>'
      + '<button class="btn-primary btn-sm" style="margin-top:8px" onclick="j4SecSavePerms()">Save permissions</button></div>';
  } else if (J4S.tab === 'rules'){
    const lst = (k, label, hint) => '<label>'+label+' <span class="j4-muted">'+hint+'</span></label>'
      + '<textarea id="j4s-'+k+'" rows="4">'+esc((p[k]||[]).join('\n'))+'</textarea>';
    body = '<div class="j4-card">'
      + lst('blocked_apps','Blocked applications','one per line — the agent may not launch these')
      + lst('allowed_apps','Allowed applications','empty = everything not blocked')
      + lst('blocked_paths','Protected paths','globs/folders the agent may never write or delete in')
      + lst('allowed_roots','Writable roots','the only places the agent may write to')
      + lst('blocked_commands','Blocked command patterns','regular expressions')
      + lst('allowed_commands','Allowed command patterns','empty = everything not blocked')
      + lst('network_allow','Allowed domains','empty = all domains allowed')
      + lst('network_block','Blocked domains','globs, e.g. *.doubleclick.net')
      + '<label>Terminal sandbox root</label><input type="text" id="j4s-sandbox_root" value="'+esc(p.sandbox_root||'')+'">'
      + '<button class="btn-primary btn-sm" style="margin-top:8px" onclick="j4SecSaveRules()">Save rules</button></div>';
  } else if (J4S.tab === 'vault'){
    const v = await j4get('security/vault');
    body = '<div class="j4-card"><b style="font-size:12.5px">Encrypted API key vault</b>'
      + '<div class="j4-muted">Stored encrypted (Fernet) in j4_vault.enc — never in plain JSON.</div>'
      + '<div class="j4-row" style="margin-top:8px"><input type="text" id="j4v-name" placeholder="name (e.g. openai)" style="max-width:200px">'
      + '<input type="password" id="j4v-value" placeholder="secret value" style="flex:1">'
      + '<button class="btn-primary btn-sm" onclick="j4VaultPut()">＋ Store</button></div></div>'
      + ((v.secrets||[]).length ? v.secrets.map(s=>'<div class="j4-item"><div class="grow">'
          + '<div class="t">'+esc(s.name)+'</div><div class="j4-muted">'+esc(s.masked)+' · '+esc(s.note||'')+'</div></div>'
          + '<button class="j4-ed" onclick="j4VaultReveal(\''+esc(s.name)+'\')">Show</button>'
          + '<button class="j4-del" onclick="j4VaultDel(\''+esc(s.name)+'\')">🗑</button></div>').join('')
        : '<div class="j4-muted">No secrets stored yet.</div>')
      + '<div id="j4v-out"></div>'
      + '<div class="j4-card"><b style="font-size:12.5px">Encrypted memory at rest</b>'
      + '<div class="j4-muted">Encrypt a store so its contents are unreadable on disk.</div>'
      + '<div class="j4-row" style="margin-top:6px">'
      + '<select id="j4enc-file" style="max-width:260px">'
      + ['j4_memory.json','j4_persona_profile.json','j4_knowledge.json','j4_workflows.json','j4_projects.json']
          .map(f=>'<option'+( (d.encrypted||[]).includes(f)?' data-on="1"':'')+'>'+f+'</option>').join('')
      + '</select><button class="j4-ed" onclick="j4Encrypt(\'encrypt\')">🔒 Encrypt</button>'
      + '<button class="j4-ed" onclick="j4Encrypt(\'decrypt\')">🔓 Decrypt</button></div>'
      + '<div class="j4-muted">currently encrypted: '+esc((d.encrypted||[]).join(', ')||'none')+'</div></div>';
  } else if (J4S.tab === 'audit'){
    const a = await j4get('security/audit?limit=120');
    const s = a.summary||{};
    body = '<div class="j4-grid" style="margin-bottom:10px">'
      + '<div class="j4-stat"><div class="k">events (24h)</div><div class="v">'+s.events+'</div></div>'
      + '<div class="j4-stat"><div class="k">denied</div><div class="v">'+s.denied+'</div></div>'
      + '<div class="j4-stat"><div class="k">actions</div><div class="v" style="font-size:13px">'+esc(Object.keys(s.by_action||{}).slice(0,4).join(', '))+'</div></div></div>'
      + '<div class="j4-list">'+(a.audit||[]).map(function(r){
          return '<div class="j4-item"><span class="j4-pill '+(r.ok?'ok':'bad')+'">'+(r.ok?'ok':'denied')+'</span>'
            + '<div class="grow"><div class="t">'+esc(r.action)+'</div>'
            + '<div class="j4-muted">'+esc(r.at)+' · '+esc(JSON.stringify(r).slice(0,200))+'</div></div></div>';
        }).join('')+'</div>';
  } else if (J4S.tab === 'undo'){
    const u = await j4get('security/undo?limit=50');
    body = '<div class="j4-muted" style="margin-bottom:8px">Every file JMAK5 Termux changed is snapshotted first. '
      + 'Roll one back with Undo.</div>'
      + ((u.snapshots||[]).length ? u.snapshots.map(s=>'<div class="j4-item"><div class="grow">'
          + '<div class="t">'+esc(s.name)+'</div><div class="j4-muted">'+esc(s.path)+' · '+esc(s.at)
          + (s.existed===false?' · (created by JMAK5 Termux)':'')+'</div></div>'
          + '<button class="j4-ed" onclick="j4Undo(\''+s.id+'\')">↩ Undo</button></div>').join('')
        : '<div class="j4-muted">No snapshots yet.</div>');
  } else {
    body = '<div class="j4-card" style="border-color:'+(d.panicking?'var(--danger)':'var(--border)')+'">'
      + '<b style="font-size:14px">'+(d.panicking? '🛑 EMERGENCY STOP IS ACTIVE' : '🛑 Emergency stop')+'</b>'
      + '<p class="j4-muted">Stops every JMAK5 Termux action immediately: tools, workflows, background tasks and the agent. '
      + 'Nothing runs again until you resume.</p>'
      + (d.panicking
          ? '<button class="btn-primary" onclick="j4Resume()">▶ Resume</button>'
          : '<button class="btn-danger" onclick="j4Panic()">🛑 Press emergency stop</button>')
      + '</div>'
      + '<div class="j4-card"><b style="font-size:12.5px">Sensitive information detector</b>'
      + '<div class="j4-muted">Paste text to check for keys, tokens, card numbers and passwords.</div>'
      + '<textarea id="j4s-scan" rows="3" placeholder="paste text here…"></textarea>'
      + '<button class="btn-secondary btn-sm" onclick="j4ScanSecrets()">Scan</button>'
      + '<div id="j4s-scan-out"></div></div>';
  }
  j4fill('sec', tabs + body);
}
async function j4SecSavePerms(){
  const permissions = {};
  document.querySelectorAll('[data-j4perm]').forEach(function(s){ permissions[s.dataset.j4perm] = s.value; });
  const r = await j4post('security/policy', {permissions:permissions,
    confirm_delete:$('j4s-del').checked, confirm_financial:$('j4s-fin').checked});
  toast(r.ok ? '🛡 Permissions saved' : '✕ failed');
  j4PaintSecurity();
}
async function j4SecSaveRules(){
  const keys=['blocked_apps','allowed_apps','blocked_paths','allowed_roots','blocked_commands',
              'allowed_commands','network_allow','network_block'];
  const body={}; keys.forEach(k=>{ const el=$('j4s-'+k); if(el) body[k]=el.value; });
  body.sandbox_root = ($('j4s-sandbox_root')||{}).value || '';
  const r = await j4post('security/policy', body);
  toast(r.ok ? '🛡 Rules saved' : '✕ failed');
  j4PaintSecurity();
}
async function j4VaultPut(){
  const n=$('j4v-name').value, v=$('j4v-value').value;
  if(!n.trim()||!v.trim()){toast('Name and value are required');return;}
  const d=await j4post('security/vault/put',{name:n,value:v}); toast(d.ok?'🔑 Secret stored encrypted':'✕ failed');
  j4PaintSecurity();
}
async function j4VaultReveal(name){
  const d=await j4post('security/vault/get',{name:name});
  const el=$('j4v-out'); if(el) el.innerHTML='<div class="j4-card"><b>'+esc(name)+'</b><pre style="font-size:11.5px;white-space:pre-wrap">'+esc(d.value||d.error||'')+'</pre></div>';
}
async function j4VaultDel(name){ if(!confirm('Delete this secret?'))return; await j4post('security/vault/delete',{name:name}); j4PaintSecurity(); }
async function j4Encrypt(action){
  const name=$('j4enc-file').value;
  const d=await j4post('security/encrypt',{name:name, action:action});
  toast(d.ok? (action==='encrypt'?'🔒 Encrypted ':'🔓 Decrypted ')+name : ('✕ '+(d.error||'failed')));
  j4PaintSecurity();
}
async function j4Undo(id){ const d=await j4post('security/undo/restore',{id:id});
  toast(d.ok? '↩ Restored '+d.restored : ('✕ '+(d.error||'failed'))); j4PaintSecurity(); }
async function j4Panic(){ const d=await j4post('security/panic',{reason:'emergency stop button'});
  toast('🛑 EMERGENCY STOP — nothing will run until you resume'); j4PaintSecurity(); }
async function j4Resume(){ await j4post('security/resume',{}); toast('▶ Resumed'); j4PaintSecurity(); }
async function j4ScanSecrets(){
  const d=await j4post('security/detect',{text:$('j4s-scan').value});
  $('j4s-scan-out').innerHTML = d.count
    ? '<div class="j4-card"><b>'+d.count+' sensitive item(s) found</b>'+d.hits.map(h=>'<div class="j4-item"><span class="j4-pill bad">'+esc(h.kind)+'</span><div class="grow"><div class="s">'+esc(h.match)+'</div></div></div>').join('')+'</div>'
    : '<div class="j4-muted">Nothing sensitive found.</div>';
}

/* ══════════════════ 13 — WEB APPS ══════════════════ */
let J4I = null;
/* ══════════════════ THE JMAK APP STORE ══════════════════ */
let J4AS = {tab:'store', apps:[], busy:false};
async function j4OpenWebApps(){
  j4modal('apps', (typeof ic === 'function' ? ic('globe', 16) : '') + ' JMAK App Store',
          '<div class="j4-muted">loading…</div>', {width: 980});
  J4I = await j4get('integrations');
  await j4PaintStore();
}
function j4StoreTabs(){
  const n = (J4AS.apps||[]).length, m = ((J4I||{}).integrations||[]).length;
  return '<div class="j4-panel-tabs">'
    + '<button class="j4-tab'+(J4AS.tab==='store'?' active':'')+'" onclick="j4StoreTab(\'store\')">Apps ('+n+')</button>'
    + '<button class="j4-tab'+(J4AS.tab==='integ'?' active':'')+'" onclick="j4StoreTab(\'integ\')">Integrations ('+m+')</button>'
    + '</div>';
}
function j4StoreTab(t){ J4AS.tab = t; if (t === 'integ') j4PaintApps(); else j4PaintStore(); }
async function j4PaintStore(){
  const d = await j4get('appstore');
  J4AS.apps = d.apps || [];
  const rows = J4AS.apps.length ? J4AS.apps.map(function(a){
    return '<div class="j4-item"><div class="j4-pill">'+esc(a.kind||'app')+'</div>'
      + '<div class="grow"><div class="t">'+esc(a.name)
      + (a.enabled===false?' <span class="j4-pill">off</span>':'')+'</div>'
      + '<div class="s">'+esc(a.description||'')+'</div>'
      + '<div class="j4-muted">'+esc(a.url)+' · '+esc(a.file_count||0)+' file(s) · '
      + Math.round((a.size||0)/1024)+' KB · installed '+esc((a.created||'').slice(0,16))+'</div></div>'
      + '<div class="j4-col">'
      + '<button class="j4-ed" onclick="j4AppOpen(\''+esc(a.url)+'\')">Open</button>'
      + '<button class="j4-ed" onclick="j4AppToggle(\''+esc(a.id)+'\')">'+(a.enabled===false?'Enable':'Disable')+'</button>'
      + '<button class="j4-del" onclick="j4AppDelete(\''+esc(a.id)+'\',\''+esc(a.name.replace(/'/g,""))+'\')">Delete</button>'
      + '</div></div>';
  }).join('') : '<div class="j4-muted">No apps installed yet. Build one, or import an .html file or a folder.</div>';

  const body = j4StoreTabs()
    + '<div class="j4-card"><div class="j4-row" style="justify-content:space-between">'
    + '<div><b>Installed apps</b> <span class="j4-muted">served by JMAK at '+esc(d.root||'')+'</span></div>'
    + '<div class="j4-row">'
    + '<button class="btn-primary btn-sm" onclick="j4AppBuild()">+ Build a web app</button>'
    + '<button class="btn-secondary btn-sm" onclick="j4AppImportHtml()">Import .html</button>'
    + '<button class="btn-secondary btn-sm" onclick="j4AppImportFolder()">Import folder</button>'
    + '</div></div>'
    + '<div class="j4-muted" style="margin-top:6px">An app you build is a real PWA — manifest, service '
    + 'worker and icon included — and it runs inside JMAK or in Safari. Imported single .html files and '
    + 'whole folders are served the same way. JMAK can open and read every installed app.</div></div>'
    + '<div class="j4-list">' + rows + '</div>'
    + '<div id="j4s-out"></div>';
  j4fill('apps', body);
}
function j4AppOpen(url){
  window.open(url, '_blank');
  const o = $('j4s-out');
  if (o) o.innerHTML = '<div class="j4-card">Opened <code>'+esc(url)+'</code> — if no window '
    + 'appeared, open that address in Safari.</div>';
}
async function j4AppToggle(id){
  const d = await j4post('appstore/toggle', {id: id});
  toast(d.ok ? '✓ updated' : '✕ ' + (d.error||''));
  j4PaintStore();
}
async function j4AppDelete(id, name){
  if (!confirm('Delete the app "' + name + '" and its files?')) return;
  const d = await j4post('appstore/delete', {id: id});
  toast(d.ok ? '✓ deleted ' + name : '✕ ' + (d.error||''));
  j4PaintStore();
}
function j4AppBuild(){
  j4modal('appbuild', 'Build a web app',
    '<label>Name</label><input type="text" id="ab-name" placeholder="e.g. Invoice tracker">'
    + '<label>What should it do?</label><textarea id="ab-desc" rows="3" '
    + 'placeholder="Track invoices, mark them paid, see the total outstanding"></textarea>'
    + '<label>Or paste the HTML yourself (leave empty and JMAK scaffolds a working PWA)</label>'
    + '<textarea id="ab-html" rows="6" placeholder="<!doctype html> …"></textarea>',
    {width: 760, buttons: '<button class="btn-primary" onclick="j4AppBuildGo()">Build &amp; install</button>'});
}
async function j4AppBuildGo(){
  const name = ($('ab-name')||{}).value || '';
  if (!name.trim()){ toast('Give the app a name'); return; }
  toast('building…');
  const d = await j4post('appstore/build', {name: name,
    description: ($('ab-desc')||{}).value || '', html: ($('ab-html')||{}).value || ''});
  if (!d.ok){ toast('✕ ' + (d.error||'failed')); return; }
  j4close('appbuild'); toast('✓ Installed ' + d.app.name);
  await j4PaintStore();
}
function j4AppImportHtml(){
  const inp = document.createElement('input');
  inp.type = 'file'; inp.accept = '.html,.htm';
  inp.onchange = function(){
    const f = inp.files[0]; if (!f) return;
    const r = new FileReader();
    r.onload = async function(){
      const d = await j4post('appstore/install', {name: f.name.replace(/\.html?$/i,''), html: r.result});
      toast(d.ok ? '✓ Installed ' + d.app.name : '✕ ' + (d.error||''));
      j4PaintStore();
    };
    r.readAsText(f);
  };
  inp.click();
}
function j4AppImportFolder(){
  const inp = document.createElement('input');
  inp.type = 'file'; inp.webkitdirectory = true; inp.multiple = true;
  inp.onchange = async function(){
    const all = Array.from(inp.files || []);
    if (!all.length) return;
    toast('reading ' + all.length + ' file(s)…');
    const files = [];
    for (const f of all){
      const rel = (f.webkitRelativePath || f.name).split('/').slice(1).join('/') || f.name;
      if (all.length && f.size > 4000000) continue;
      files.push({path: rel, content: await f.text()});
    }
    const d = await j4post('appstore/install/folder', {name: all[0].webkitRelativePath.split('/')[0], files: files});
    toast(d.ok ? '✓ Installed ' + d.app.name : '✕ ' + (d.error||''));
    if (d.ok && (d.skipped||[]).length) console.log('skipped:', d.skipped);
    j4PaintStore();
  };
  inp.click();
}

function j4PaintApps(){
  const d = J4I||{};
  const list = (d.integrations||[]).map(function(it){
    return '<div class="j4-item"><div class="grow"><div class="t">'+esc(it.name)
      + (it.enabled?'':' <span class="j4-pill">off</span>')
      + (it.has_secret?' <span class="j4-pill ok">credential stored</span>':'')+'</div>'
      + '<div class="s">'+esc(it.base_url)+'</div>'
      + '<div class="j4-muted">'+esc(it.desc||'')+' · auth: '+esc(it.auth)+'</div></div>'
      + '<button class="j4-ed" onclick="j4AppEdit(\''+it.id+'\')">Edit</button>'
      + '<button class="j4-ed" onclick="j4AppTest(\''+it.id+'\')">Test</button>'
      + '<button class="j4-del" onclick="j4AppDel(\''+it.id+'\')">🗑</button></div>';
  }).join('');
  const cat = (d.catalog||[]).map(function(c){
    return '<div class="j4-item"><div class="grow"><div class="t">'+esc(c.name)+'</div>'
      + '<div class="s">'+esc(c.desc)+'</div><div class="j4-muted">'+esc(c.base_url)+'</div></div>'
      + '<button class="j4-ed" onclick="j4AppImport(\''+c.key+'\')">Add</button></div>';
  }).join('');
  j4fill('apps',
    j4StoreTabs()
    + '<div class="j4-row" style="margin-bottom:10px">'
    + '<button class="btn-primary btn-sm" onclick="j4AppEdit()">＋ Build a new web app</button>'
    + '<button class="btn-secondary btn-sm" onclick="j4AppImportJSON()">📥 Import JSON</button></div>'
    + '<div class="j4-list">'+(list||'<div class="j4-muted">No integrations yet.</div>')+'</div>'
    + '<h4 style="margin:14px 0 6px;font-size:12.5px">Catalogue — one click to add</h4>'
    + '<div class="j4-list">'+cat+'</div>'
    + '<div id="j4i-out"></div>');
}
function j4AppEdit(id){
  const it = ((J4I.integrations||[]).find(x=>x.id===id)) || {name:'',base_url:'',kind:'api',auth:'none',desc:'',test_path:'',headers:{}};
  j4modal('appedit', (id?'✏️ Edit web app':'＋ New web app'),
    '<div class="j4-grid"><div><label>Name</label><input type="text" id="ie-name" value="'+esc(it.name)+'"></div>'
    + '<div><label>Base URL</label><input type="text" id="ie-url" value="'+esc(it.base_url)+'" placeholder="https://api.example.com"></div></div>'
    + '<div class="j4-grid"><div><label>Kind</label><select id="ie-kind">'
    + ['api','webapp','service','local','webhook'].map(k=>'<option'+(k===it.kind?' selected':'')+'>'+k+'</option>').join('')+'</select></div>'
    + '<div><label>Auth</label><select id="ie-auth">'
    + ['none','bearer','api_key','basic','query'].map(k=>'<option'+(k===it.auth?' selected':'')+'>'+k+'</option>').join('')+'</select></div></div>'
    + '<div class="j4-grid"><div><label>Test path</label><input type="text" id="ie-test" value="'+esc(it.test_path||'')+'" placeholder="/me"></div>'
    + '<div><label>Credential (stored in the encrypted vault)</label><input type="password" id="ie-secret" placeholder="leave blank to keep"></div></div>'
    + '<label>Description</label><input type="text" id="ie-desc" value="'+esc(it.desc||'')+'">'
    + '<label>Extra headers (JSON)</label><textarea id="ie-hdr" rows="2">'+esc(JSON.stringify(it.headers||{}))+'</textarea>',
    {width:720, buttons:'<button class="btn-primary" onclick="j4AppSave(\''+(id||'')+'\')">Save</button>'});
}
async function j4AppSave(id){
  const body = {id:id||undefined, name:$('ie-name').value, base_url:$('ie-url').value,
    kind:$('ie-kind').value, auth:$('ie-auth').value, test_path:$('ie-test').value,
    desc:$('ie-desc').value, headers: JSON.parse($('ie-hdr').value || '{}')};
  if ($('ie-secret').value) body.secret = $('ie-secret').value;
  const d = await j4post('integrations/save', body);
  if (!d.ok){ toast('✕ '+(d.error||'failed')); return; }
  j4close('appedit'); toast('✓ Saved'); J4I = await j4get('integrations'); j4PaintApps();
}
async function j4AppDel(id){ if(!confirm('Delete this integration?'))return;
  await j4post('integrations/delete',{id:id}); J4I=await j4get('integrations'); j4PaintApps(); }
async function j4AppImport(key){ await j4post('integrations/import',{key:key}); toast('✓ Added'); J4I=await j4get('integrations'); j4PaintApps(); }
async function j4AppImportJSON(){
  const txt = prompt('Paste integration JSON (one object or {"integrations":[…]})');
  if (!txt) return;
  try { const d = await j4post('integrations/import/json', JSON.parse(txt));
    toast(d.ok? '✓ Added '+d.added : '✕ '+(d.error||'bad JSON'));
    J4I = await j4get('integrations'); j4PaintApps();
  } catch(e){ toast('✕ bad JSON'); }
}
async function j4AppTest(id){
  toast('testing…');
  const d = await j4post('integrations/test',{id:id});
  $('j4i-out').innerHTML = '<div class="j4-card"><b>'+(d.ok?'✓ reachable':'✕ failed')+'</b>'
    + '<div class="j4-muted">'+esc(d.url||'')+' · status '+esc(d.status||'—')+' '+esc(d.error||'')+'</div>'
    + '<pre style="font-size:11px;white-space:pre-wrap;max-height:140px;overflow:auto">'+esc((d.preview||'').slice(0,600))+'</pre></div>';
}

/* ══════════════════ 7 + 17 — DEV ══════════════════ */
let J4D = {tab:'browser', file:null, text:''};
async function j4OpenDev(){
  j4modal('dev', '💻 Developer Environment', '<div class="j4-muted">loading…</div>', {width:1080});
  await j4PaintDev();
}
function j4DevTabs(){
  return [['browser','🌐 Agent browser'],['code','⌨ Code editor'],['models','🦙 Local AI']]
    .map(t=>'<button class="j4-tab'+(J4D.tab===t[0]?' active':'')+'" onclick="j4DevTab(\''+t[0]+'\')">'+t[1]+'</button>').join('');
}
function j4DevTab(t){ J4D.tab=t; j4PaintDev(); }
async function j4PaintDev(){
  const tabs = '<div class="j4-panel-tabs">'+j4DevTabs()+'</div>';
  let body = '';
  if (J4D.tab === 'browser'){
    const d = await j4get('devenv/browser');
    const st = d.state||{};
    const task = (st.tasks||[]).find(t=>t.id===st.current) || (st.tasks||[])[0] || {pages:[]};
    body = '<div class="j4-card"><b style="font-size:12.5px">The agent has its own browser</b>'
      + '<div class="j4-muted">Profile: '+esc(st.profile_dir||'')+' — separate from your browser, so its cookies never mix with yours. '
      + (st.chromium? 'Engine: '+esc(st.chromium.split("/").pop()) : 'No Chromium found — install Chrome for a fully isolated profile.')+'</div>'
      + '<div class="j4-row" style="margin-top:8px">'
      + '<input type="text" id="j4br-url" style="flex:1" placeholder="https://…">'
      + '<button class="btn-primary btn-sm" onclick="j4BrowserOpen()">Open in agent browser</button>'
      + '<button class="btn-secondary btn-sm" onclick="j4BrowserFetch()">Fetch & read</button></div>'
      + '<div class="j4-row" style="margin-top:6px">'
      + '<button class="j4-ed" onclick="j4BrowserNew()">＋ New browser task</button>'
      + '<button class="j4-ed" onclick="j4BrowserClose()">Close agent browser</button></div></div>'
      + '<div id="j4br-out"></div>'
      + '<div class="j4-card"><b style="font-size:12.5px">Pages visited ('+(task.pages||[]).length+')</b>'
      + '<div class="j4-list">'+(task.pages||[]).map(p=>'<div class="j4-item"><div class="grow">'
        + '<div class="t">'+esc(p.title||p.url)+'</div><div class="j4-muted">'+esc(p.url)+' · '+esc(p.at)+'</div></div>'
        + '<span class="j4-pill">'+p.chars+' chars</span></div>').join('')+'</div></div>';
  } else if (J4D.tab === 'code'){
    const d = await j4get('devenv/code');
    let tree = {tree:[]};
    try { tree = await j4get('devenv/code/tree?depth=3'); } catch(e){}
    const render = (nodes, depth) => (nodes||[]).map(function(n){
      const pad = 'padding-left:'+(depth*12+2)+'px';
      if (n.type === 'dir'){
        return '<div style="'+pad+';font-size:12px;color:var(--dim)">📁 '+esc(n.name)+'</div>' + render(n.children, depth+1);
      }
      return '<div style="'+pad+';font-size:12px;cursor:pointer" onclick="j4CodeOpen(\''+esc(n.path)+'\')">📄 '+esc(n.name)+'</div>';
    }).join('');
    body = '<div class="j4-row" style="margin-bottom:8px">'
      + '<span class="j4-muted">workspace: '+esc(d.root)+'</span>'
      + '<input type="text" id="j4c-new" placeholder="new file name" style="max-width:200px">'
      + '<button class="j4-ed" onclick="j4CodeCreate()">＋ New file</button>'
      + '<button class="j4-ed" onclick="j4CodeRoot()">📂 Change folder</button></div>'
      + '<div style="display:grid;grid-template-columns:200px 1fr;gap:10px">'
      + '<div class="j4-card" style="max-height:420px;overflow:auto">'+ (render(tree.tree,0) || '<div class="j4-muted">empty folder</div>') +'</div>'
      + '<div><div class="j4-row" style="margin-bottom:6px">'
      + '<b id="j4c-name" style="font-size:12.5px">'+(J4D.file? esc(J4D.file) : 'no file open')+'</b>'
      + '<button class="btn-primary btn-sm" onclick="j4CodeSave()">💾 Save</button>'
      + '<button class="j4-ed" onclick="j4CodeCheck()">✓ Check</button>'
      + '<button class="j4-ed" onclick="j4CodeRun()">▶ Run</button>'
      + '<button class="j4-ed" onclick="j4CodeDiff()">± Diff</button></div>'
      + '<div class="j4-row" style="margin-bottom:4px">'
      + '<button class="j4-ed" onclick="j4CodePreview()">▤ Preview</button>'
      + '<button class="j4-ed" onclick="j4CodeWrap()">↵ Wrap</button>'
      + '<span class="j4-muted" id="j4c-meta"></span></div>'
      + '<textarea id="j4c-editor" rows="22" spellcheck="false" '
      + 'style="font-family:var(--mono);font-size:12.5px;line-height:1.45;tab-size:2;'
      + 'white-space:pre;overflow-wrap:normal">'+esc(J4D.text||'')+'</textarea>'
      + '<div id="j4c-preview" style="display:none;margin-top:8px">'
      + '<iframe id="j4c-frame" style="width:100%;height:340px;border:1px solid var(--line);'
      + 'border-radius:8px;background:#fff"></iframe></div>'
      + '<pre id="j4c-out" style="font-size:11.5px;white-space:pre-wrap;max-height:150px;overflow:auto"></pre></div></div>';
  } else {
    const d = await j4get('devenv/models');
    body = '<div class="j4-card"><b style="font-size:12.5px">Local AI models</b>'
      + '<div class="j4-muted">Private and offline: Ollama, LM Studio, llama.cpp or vLLM on this machine.</div>'
      + '<div class="j4-grid" style="margin-top:8px">'+(d.endpoints||[]).map(function(e){
          return '<div class="j4-stat"><div class="k">'+esc(e.name)+'</div>'
            + '<div class="v" style="font-size:13px">'+(e.up? e.models.length+' model(s)':'not running')+'</div>'
            + '<div class="j4-muted">'+esc(e.url)+'</div></div>';
        }).join('')+'</div>'
      + (d.can_self_start ? '<div style="margin-top:8px"><button class="btn-primary btn-sm" onclick="j4ModelStart()">▶ Start the local server</button>'
          + '<span class="j4-muted"> Ollama is installed but not running — one click starts it.</span></div>' : '')
      + (d.install? '<div class="j4-muted" style="margin-top:8px">'+esc(d.install)+'</div>':'')+'</div>'
      + '<div class="j4-card"><b style="font-size:12.5px">Models available</b>'
      + ((d.endpoints||[]).filter(e=>e.up).flatMap(e=>e.models.map(m=>
          '<div class="j4-item"><div class="grow"><div class="t">'+esc(m.id)+'</div>'
          + '<div class="j4-muted">'+esc(e.name)+' · '+esc(m.size_gb)+' GB'+(m.family?' · '+esc(m.family):'')+'</div></div>'
          + '<button class="j4-ed" onclick="j4ModelUse(\''+esc(m.id)+'\',\''+esc(e.name)+'\')">Use</button>'
          + '<button class="j4-ed" onclick="j4ModelTest(\''+esc(m.id)+'\',\''+esc(e.name)+'\')">Test</button></div>')).join('')
        || '<div class="j4-muted">No local model is answering.</div>')+'</div>'
      + '<div class="j4-card"><b style="font-size:12.5px">Pull a model (Ollama)</b>'
      + '<div class="j4-row"><input type="text" id="j4m-pull" placeholder="e.g. llama3.2" style="flex:1">'
      + '<button class="btn-secondary btn-sm" onclick="j4ModelPull()">⬇ Pull</button></div>'
      + '<div class="j4-muted">default: '+esc(d.default_model||'none')+' @ '+esc(d.default_endpoint||'')+'</div></div>'
      + '<div id="j4m-out"></div>';
  }
  j4fill('dev', tabs + body);
  try { if (J4D.tab === 'code') j4CodeBindEditor(); } catch(e) {}
}
async function j4BrowserNew(){ await j4post('devenv/browser/new',{name:'task'}); toast('🌐 New browser task'); j4PaintDev(); }
async function j4BrowserOpen(){
  const url=$('j4br-url').value; if(!url.trim()){toast('Enter a URL');return;}
  const d=await j4post('devenv/browser/open',{url:url});
  toast(d.ok? '🌐 Opened in the agent browser ('+d.engine+')' : '✕ '+(d.error||'failed'));
  j4PaintDev();
}
async function j4BrowserFetch(){
  const url=$('j4br-url').value; if(!url.trim()){toast('Enter a URL');return;}
  toast('reading the page…');
  const d=await j4post('devenv/browser/fetch',{url:url});
  $('j4br-out').innerHTML = d.ok
    ? '<div class="j4-card"><b>'+esc(d.title||'')+'</b> <span class="j4-pill">HTTP '+d.status+'</span>'
      + '<div class="j4-muted">'+d.chars+' characters · '+esc(d.url||url)+'</div>'
      + '<pre style="font-size:11.5px;white-space:pre-wrap;max-height:200px;overflow:auto">'+esc((d.text||'').slice(0,2000))+'</pre></div>'
    : '<div class="j4-card"><b>✕ '+esc(d.error||'failed')+'</b></div>';
}
async function j4BrowserClose(){ await j4post('devenv/browser/close',{}); toast('Closed'); j4PaintDev(); }
async function j4CodeOpen(path){
  const d = await j4get('devenv/code/read?path='+encodeURIComponent(path));
  if (!d.ok){ toast('✕ '+d.error); return; }
  J4D.file = d.path; J4D.text = d.text;
  j4PaintDev();
}
async function j4CodeSave(){
  if (!J4D.file){ toast('Open a file first'); return; }
  const d = await j4post('devenv/code/write',{path:J4D.file, content:$('j4c-editor').value});
  toast(d.ok? '💾 Saved '+d.path+' ('+d.bytes+' bytes)' : '✕ '+(d.error||'failed'));
  if (d.ok){ J4D.text = $('j4c-editor').value; }
}
async function j4CodeCreate(){
  const name = ($('j4c-new')||{}).value; if(!name.trim()){toast('Type a file name');return;}
  const d = await j4post('devenv/code/create',{path:name, content:''});
  if(!d.ok){toast('✕ '+d.error);return;} toast('✓ Created'); j4CodeOpen(d.path);
}
async function j4CodeRoot(){
  const p = prompt('Folder for the code workspace', '');
  if (!p) return;
  const d = await j4post('devenv/code/root',{root:p});
  toast(d.ok? '📂 '+d.root : '✕ '+(d.error||'failed')); j4PaintDev();
}
async function j4CodeCheck(){
  if(!J4D.file){toast('Open a file first');return;}
  await j4post('devenv/code/write',{path:J4D.file, content:$('j4c-editor').value});
  const d = await j4post('devenv/code/check',{path:J4D.file});
  $('j4c-out').textContent = (d.ok?'✓ ':'✕ ') + (d.output||'');
  toast(d.ok? '✓ syntax OK':'✕ '+(d.output||'check failed').slice(0,60));
}
async function j4CodeRun(){
  if(!J4D.file){toast('Open a file first');return;}
  await j4post('devenv/code/write',{path:J4D.file, content:$('j4c-editor').value});
  toast('▶ running…');
  const t0 = performance.now();
  const d = await j4post('devenv/code/run',{path:J4D.file});
  const ms = Math.round(performance.now() - t0);
  if (d.preview){                       /* an .html / .svg / .md page */
    j4ShowPreview(d.url);
    $('j4c-out').textContent = '▤ preview: ' + d.url + '  ·  ' + ms + ' ms';
    toast('▤ Preview ready');
    return;
  }
  $('j4c-out').textContent = (d.ok? '' : 'exit '+d.code+'\n') + (d.stdout||'') + (d.stderr||'') + (d.error||'')
    + (d.ok ? '\n— ' + ms + ' ms' : '');
  toast(d.ok? '✓ ran in ' + ms + ' ms' : '✕ exit '+d.code);
}
function j4ShowPreview(url){
  const box = $('j4c-preview'), fr = $('j4c-frame');
  if (!box || !fr) return;
  box.style.display = 'block';
  fr.src = url + (url.indexOf('?') < 0 ? '?' : '&') + 't=' + Date.now();
}
async function j4CodePreview(){
  if(!J4D.file){toast('Open a file first');return;}
  await j4post('devenv/code/write',{path:J4D.file, content:$('j4c-editor').value});
  const d = await j4post('devenv/code/run',{path:J4D.file});
  if (d.preview) j4ShowPreview(d.url);
  else toast('nothing to preview for this file');
}
function j4CodeWrap(){
  const e = $('j4c-editor'); if (!e) return;
  const on = e.style.whiteSpace === 'pre-wrap';
  e.style.whiteSpace = on ? 'pre' : 'pre-wrap';
  e.style.overflowWrap = on ? 'normal' : 'anywhere';
}
function j4CodeBindEditor(){
  const e = $('j4c-editor'); if (!e || e.dataset.j4k) return;
  e.dataset.j4k = '1';
  e.addEventListener('keydown', function(ev){
    if (ev.key === 'Tab'){                       /* indent instead of leaving */
      ev.preventDefault();
      const a = e.selectionStart, b = e.selectionEnd;
      e.value = e.value.slice(0, a) + '  ' + e.value.slice(b);
      e.selectionStart = e.selectionEnd = a + 2;
    }
    if ((ev.metaKey || ev.ctrlKey) && ev.key.toLowerCase() === 's'){
      ev.preventDefault(); j4CodeSave();
    }
  });
  e.addEventListener('input', j4CodeMeta);
  j4CodeMeta();
}
function j4CodeMeta(){
  const e = $('j4c-editor'), m = $('j4c-meta'); if (!e || !m) return;
  const lines = e.value.split('\n').length;
  m.textContent = lines + ' line(s) · ' + e.value.length + ' chars · ⌘S saves';
}
async function j4CodeDiff(){
  if(!J4D.file){toast('Open a file first');return;}
  const d = await j4post('devenv/code/diff',{path:J4D.file, content:$('j4c-editor').value});
  $('j4c-out').textContent = d.diff || 'no changes';
}
async function j4ModelUse(model, endpoint){
  const d = await j4post('devenv/models/use',{model:model, endpoint:endpoint});
  toast(d.ok? '🦙 Default local model: '+d.default_model : '✕ failed');
  j4PaintDev();
}
async function j4ModelStart(){
  toast('starting the local server…');
  const d = await j4post('devenv/models/start',{});
  toast(d.ok ? ('✓ local server up' + (d.seconds ? ' in '+d.seconds+'s' : '')) : ('✕ ' + (d.error||'failed')));
  j4PaintDev();
}
async function j4ModelTest(model, endpoint){
  toast('asking '+model+'…');
  const t0 = performance.now();
  const d = await j4post('devenv/models/fast',{prompt:'Reply with exactly: JMAK5 Termux local OK', model:model, endpoint:endpoint, timeout:180});
  d.seconds = d.seconds || Math.round((performance.now()-t0)/100)/10;
  $('j4m-out').innerHTML = '<div class="j4-card"><b>'+(d.ok?'✓ ':'✕ ')+esc(d.model||model)+'</b>'
    + (d.seconds ? ' <span class="j4-pill">'+d.seconds+'s</span>' : '')
    + (d.tokens_per_s ? ' <span class="j4-pill">'+d.tokens_per_s+' tok/s</span>' : '')
    + (d.think_disabled ? ' <span class="j4-pill">thinking off</span>' : '')
    + '<pre style="font-size:11.5px;white-space:pre-wrap">'+esc((d.text||d.error||'').slice(0,600))+'</pre></div>';
}
async function j4ModelPull(){
  const m = ($('j4m-pull')||{}).value; if(!m.trim()){toast('Type a model name');return;}
  toast('⬇ pulling '+m+' — this can take a while…');
  const d = await j4post('devenv/models/pull',{model:m});
  toast(d.ok? '✓ pulled '+m : '✕ '+(d.error||'failed'));
  j4PaintDev();
}

/* ══════════════════ 19 — PROJECTS ══════════════════ */
async function j4OpenProjects(){
  j4modal('proj', '📁 Project Workspaces', '<div class="j4-muted">loading…</div>', {width:960});
  await j4PaintProjects();
}
async function j4PaintProjects(){
  const d = await j4get('projects');
  const rows = (d.projects||[]).map(function(p){
    return '<div class="j4-item"><div style="font-size:18px">'+esc(p.emoji||'📁')+'</div>'
      + '<div class="grow"><div class="t">'+esc(p.name)+(p.id===d.active?' <span class="j4-pill ok">active</span>':'')+'</div>'
      + '<div class="s">'+esc(p.description||'')+'</div>'
      + '<div class="j4-muted">'+esc(p.root||'no folder')+' · '+(p.memory||[]).length+' memories · '+(p.history||[]).length+' tasks</div></div>'
      + '<button class="j4-ed" onclick="j4ProjActivate(\''+p.id+'\')">Use</button>'
      + '<button class="j4-ed" onclick="j4ProjEdit(\''+p.id+'\')">Edit</button>'
      + '<button class="j4-del" onclick="j4ProjDel(\''+p.id+'\')">🗑</button></div>';
  }).join('');
  j4fill('proj',
    '<div class="j4-row" style="margin-bottom:10px">'
    + '<button class="btn-primary btn-sm" onclick="j4ProjEdit()">＋ New project</button>'
    + (d.active?'<button class="btn-secondary btn-sm" onclick="j4ProjActivate(\'\')">Leave project (global)</button>':'')
    + '</div><div class="j4-list">'+(rows||'<div class="j4-muted">No projects yet.</div>')+'</div>'
    + (d.prompt? '<div class="j4-card"><b style="font-size:12.5px">What the agent receives</b>'
       + '<pre style="font-size:11.5px;white-space:pre-wrap">'+esc(d.prompt)+'</pre></div>':''));
}
function j4ProjEdit(id){
  const all = (window.J4_PROJ||[]);
  j4get('projects').then(function(d){
    window.J4_PROJ = d.projects||[];
    const p = (window.J4_PROJ.find(x=>x.id===id)) || {name:'',description:'',root:'',instructions:'',memory:[],emoji:'📁'};
    j4modal('projedit', (id?'✏️ Edit project':'＋ New project'),
      '<div class="j4-grid"><div><label>Name</label><input type="text" id="pr-name" value="'+esc(p.name)+'"></div>'
      + '<div><label>Emoji</label><input type="text" id="pr-emoji" value="'+esc(p.emoji||'📁')+'"></div></div>'
      + '<label>Description</label><input type="text" id="pr-desc" value="'+esc(p.description||'')+'">'
      + '<label>Folder on disk</label><input type="text" id="pr-root" value="'+esc(p.root||'')+'" placeholder="/Users/you/projects/site">'
      + '<label>Instructions for this project (obeyed in every task here)</label>'
      + '<textarea id="pr-inst" rows="3">'+esc(p.instructions||'')+'</textarea>'
      + '<label>Project memory (one per line)</label>'
      + '<textarea id="pr-mem" rows="3">'+esc((p.memory||[]).join('\n'))+'</textarea>',
      {width:720, buttons:'<button class="btn-primary" onclick="j4ProjSave(\''+(id||'')+'\')">Save</button>'});
  });
}
async function j4ProjSave(id){
  const body = {id:id||undefined, name:$('pr-name').value, emoji:$('pr-emoji').value,
    description:$('pr-desc').value, root:$('pr-root').value, instructions:$('pr-inst').value,
    memory:$('pr-mem').value};
  const d = id ? await j4post('projects/update', body) : await j4post('projects/create', body);
  if(!d.ok){toast('✕ '+(d.error||'failed'));return;}
  j4close('projedit'); toast('✓ Project saved'); j4PaintProjects();
}
async function j4ProjDel(id){ if(!confirm('Delete this project?'))return;
  await j4post('projects/delete',{id:id}); toast('🗑 Deleted'); j4PaintProjects(); }
async function j4ProjActivate(id){ await j4post('projects/activate',{id:id||''});
  toast(id?'📁 Switched project':'Left the project'); j4PaintProjects(); }

/* ══════════════════ 18 — TASK REPLAY ══════════════════ */
async function j4OpenReplay(){
  j4modal('replay', '⏪ Task Replay', '<div class="j4-muted">loading…</div>', {width:920});
  await j4PaintReplay();
}
async function j4PaintReplay(){
  const d = await j4get('replays?limit=40');
  const rows = (d.replays||[]).map(function(r){
    return '<div class="j4-item"><div class="grow"><div class="t">'+esc(r.input||'(no text)')+'</div>'
      + '<div class="j4-muted">'+esc(r.started)+' · '+esc(r.agent||'')+' · '+r.action_count+' actions · '
      + r.ms+'ms '+(r.ok?'':'· <span class="j4-pill bad">incomplete</span>')+'</div>'
      + '<div class="j4-muted">'+esc((r.tools||[]).join(', '))+'</div></div>'
      + '<button class="j4-ed" onclick="j4ReplayInspect(\''+r.id+'\')">Inspect</button>'
      + '<button class="j4-ed" onclick="j4ReplayRun(\''+r.id+'\')">↻ Repeat</button>'
      + '<button class="j4-ed" onclick="j4ReplayUndo(\''+r.id+'\')">↩ Undo</button></div>';
  }).join('');
  j4fill('replay', '<div class="j4-muted" style="margin-bottom:8px">Every run is recorded action by action. '
    + 'Repeat re-runs the safe operations; Undo rolls back the files it changed.</div>'
    + '<div class="j4-list">'+(rows||'<div class="j4-muted">No runs recorded yet — ask JMAK5 Termux to do something first.</div>')+'</div>'
    + '<div id="j4rp-out"></div>');
}
async function j4ReplayInspect(id){
  const d = await j4get('replays/one?id='+encodeURIComponent(id));
  if(!d.ok){toast('✕ '+d.error);return;}
  const r = d.replay;
  $('j4rp-out').innerHTML = '<div class="j4-card"><b style="font-size:12.5px">'+esc(r.input)+'</b>'
    + '<div class="j4-muted">'+esc(r.started)+' · '+esc(r.agent||'')+'</div></div>'
    + (r.actions||[]).map(function(a){
        return '<div class="j4-item"><div class="j4-pill '+(a.ok?'ok':'bad')+'">'+a.n+'</div>'
          + '<div class="grow"><div class="t">'+esc(a.tool)+'</div>'
          + '<div class="j4-muted">'+esc(a.at)+(a.repeatable?' · repeatable':'')+(a.undoable?' · undoable':'')
          + (a.snapshot?' · snapshot kept':'')+'</div>'
          + '<div class="j4-muted" style="white-space:pre-wrap">'+esc(JSON.stringify(a.args||{}).slice(0,260))+'</div>'
          + (a.ok?'':'<div class="s" style="color:var(--danger)">'+esc(String(a.output||'').slice(0,200))+'</div>')
          + '</div></div>';
      }).join('');
}
async function j4ReplayRun(id){
  toast('↻ repeating…');
  const d = await j4post('replays/run',{id:id});
  if(!d.ok){toast('✕ '+d.error);return;}
  toast('↻ '+d.repeated+' of '+d.total+' operations repeated');
  $('j4rp-out').innerHTML = '<div class="j4-card"><b>Repeat result</b>'
    + (d.results||[]).map(r=>'<div class="j4-item"><div class="j4-pill">'+r.n+'</div><div class="grow">'
      + '<div class="t">'+esc(r.tool)+'</div><div class="j4-muted">'+esc(r.status)+'</div></div></div>').join('')+'</div>';
}
async function j4ReplayUndo(id){
  if(!confirm('Roll back every file this run changed?')) return;
  const d = await j4post('replays/undo',{id:id});
  toast(d.ok? '↩ Restored '+d.restored.length+' file(s)' : '✕ '+(d.error||'failed'));
}

/* ══════════════════ 20 — DASHBOARD ══════════════════ */
async function j4OpenDashboard(){
  j4modal('dash', '📊 Dashboard', '<div class="j4-muted">loading…</div>', {width:1000});
  await j4PaintDashboard();
}
async function j4PaintDashboard(){
  const d = await j4get('dashboard');
  const st = d.stats||{};
  const lay = d.layout||{};
  const vis = (lay.widgets||[]).filter(w=>w.visible);
  const widgets = vis.map(function(w){
    const meta = (d.widgets||[]).find(x=>x.id===w.id) || {title:w.id, emoji:'•'};
    let inner = '';
    if (w.id === 'stats'){
      inner = '<div class="j4-grid">'
        + [['agents',st.agents],['workflows',st.workflows],['projects',st.projects],
           ['memories',st.memories],['knowledge',st.knowledge],['integrations',st.integrations],
           ['runs',st.replays]]
        .map(x=>'<div class="j4-stat"><div class="k">'+x[0]+'</div><div class="v">'+(x[1]||0)+'</div></div>').join('')+'</div>';
    } else if (w.id === 'notifications'){
      inner = (d.notifications||[]).slice(0,6).map(n=>'<div class="j4-kv"><span>'+esc(n.title)+'</span>'
        + '<span class="j4-muted">'+esc(n.at.slice(5,16))+'</span></div>').join('') || '<div class="j4-muted">Nothing yet.</div>';
    } else if (w.id === 'system'){
      inner = '<div class="j4-muted">Open the 🖥 System panel for the live monitor.</div>';
    } else if (w.id === 'workflows'){
      inner = '<div class="j4-muted">'+st.workflows+' workflow(s) — open ⚙ Workflows to manage them.</div>';
    } else if (w.id === 'agents'){
      inner = '<div class="j4-muted">'+st.agents+' agent(s) — open 🤖 Agents to edit them.</div>';
    } else if (w.id === 'projects'){
      inner = '<div class="j4-muted">'+st.projects+' project(s) — open 📁 Projects.</div>';
    } else if (w.id === 'replay'){
      inner = '<div class="j4-muted">'+st.replays+' recorded run(s) — open ⏪ Replay.</div>';
    } else if (w.id === 'memory'){
      inner = '<div class="j4-muted">'+st.memories+' memories, '+st.knowledge+' knowledge entries.</div>';
    } else if (w.id === 'localai'){
      inner = '<div class="j4-muted">Open 💻 Dev ▸ Local AI to see local model servers.</div>';
    }
    return '<div class="j4-widget"><h5>'+esc(meta.emoji)+' '+esc(meta.title)+'</h5>'+inner+'</div>';
  }).join('');
  const toggles = (d.widgets||[]).map(function(w){
    const cur = (lay.widgets||[]).find(x=>x.id===w.id) || {visible:true, span:w.span, order:0};
    return '<div class="j4-item"><div class="grow"><div class="t">'+esc(w.emoji+' '+w.title)+'</div>'
      + '<div class="j4-muted">'+esc(w.desc)+'</div></div>'
      + '<label><input type="checkbox" data-j4w="'+w.id+'" data-j4span="'+cur.span+'" '+(cur.visible?'checked':'')+'> show</label></div>';
  }).join('');
  const panels = lay.panels||{};
  j4fill('dash',
    '<div class="j4-panel-tabs">'
    + '<button class="j4-tab active" onclick="j4DashTab(0)">Overview</button>'
    + '<button class="j4-tab" onclick="j4DashTab(1)">Customise</button></div>'
    + '<div id="j4d-0">'+widgets+'</div>'
    + '<div id="j4d-1" style="display:none">'
    + '<div class="j4-card"><b style="font-size:12.5px">Widgets</b>'+toggles+'</div>'
    + '<div class="j4-card"><b style="font-size:12.5px">Panel sizes</b><div class="j4-grid">'
    + '<div><label>Sidebar width (px)</label><input type="number" id="j4p-sidebar" value="'+(panels.sidebar||272)+'"></div>'
    + '<div><label>Right panel width (px)</label><input type="number" id="j4p-right" value="'+(panels.right||380)+'"></div>'
    + '<div><label>Reading width (px)</label><input type="number" id="j4p-chat" value="'+(panels.chat_max||980)+'"></div>'
    + '<div><label>Density</label><select id="j4p-density">'
    + ['compact','comfortable','spacious'].map(x=>'<option'+(x===(panels.density||'comfortable')?' selected':'')+'>'+x+'</option>').join('')+'</select></div>'
    + '</div><button class="btn-primary btn-sm" onclick="j4DashSave()">Save dashboard</button></div>'
    + '<div class="j4-card"><b style="font-size:12.5px">Task alerts</b><div class="j4-grid">'
    + Object.keys(d.alerts||{}).map(function(k){
        return '<label><input type="checkbox" data-j4alert="'+k+'" '+(d.alerts[k]?'checked':'')+'> '+esc(k.replace(/_/g,' '))+'</label>';
      }).join('')+'</div><button class="btn-secondary btn-sm" style="margin-top:8px" onclick="j4DashAlerts()">Save alerts</button></div>'
    + '<div class="j4-card"><b style="font-size:12.5px">Notifications</b>'
    + '<div class="j4-row"><button class="j4-ed" onclick="j4MarkRead()">Mark all read</button></div>'
    + '<div class="j4-list" style="margin-top:6px">'+(d.notifications||[]).map(n=>'<div class="j4-item">'
      + '<div class="grow"><div class="t">'+esc(n.title)+'</div><div class="s">'+esc(n.text)+'</div>'
      + '<div class="j4-muted">'+esc(n.at)+'</div></div></div>').join('')+'</div></div>'
    + '</div>');
}
function j4DashTab(i){
  [0,1].forEach(function(n){ const el=$('j4d-'+n); if(el) el.style.display = (n===i?'':'none'); });
  document.querySelectorAll('[data-j4modal="dash"] .j4-tab').forEach(function(b,k){ b.classList.toggle('active', k===i); });
}
async function j4DashSave(){
  const widgets = [];
  document.querySelectorAll('[data-j4w]').forEach(function(cb){
    widgets.push({id:cb.dataset.j4w, visible:cb.checked, order:widgets.length,
                  span:parseInt(cb.dataset.j4span||'1',10)});
  });
  const panels = {sidebar:$('j4p-sidebar').value, right:$('j4p-right').value,
                  chat_max:$('j4p-chat').value, density:$('j4p-density').value};
  const d = await j4post('dashboard/layout', {widgets:widgets, panels:panels});
  if (d.ok){ j4ApplyPanels(d.layout.panels); toast('📊 Dashboard saved'); }
  j4PaintDashboard();
}
async function j4DashAlerts(){
  const body = {};
  document.querySelectorAll('[data-j4alert]').forEach(function(cb){ body[cb.dataset.j4alert] = cb.checked; });
  await j4post('dashboard/alerts', body); toast('🔔 Alert settings saved');
}

/* ══════════════════ resizable panels (feature 20) ══════════════════ */
function j4ApplyPanels(p){
  if (!p) return;
  if (p.sidebar) document.documentElement.style.setProperty('--sbw', p.sidebar + 'px');
  if (p.chat_max) ['chat','input-area','continue-bar'].forEach(function(id){
    const el = $(id);
    if (el && window.innerWidth >= 1600){
      el.style.paddingLeft = 'max(22px, calc(50% - ' + (p.chat_max/2) + 'px))';
      el.style.paddingRight = el.style.paddingLeft;
    }
  });
  document.body.classList.toggle('j4-compact', p.density === 'compact');
  const right = $('j4-right');
  if (right){
    right.style.width = (p.right || 380) + 'px';
    right.classList.toggle('on', !!p.right_open);
  }
}
function j4initResize(){
  const sb = $('sidebar');
  if (sb && !$('j4-side-grip')){
    const g = document.createElement('div');
    g.id = 'j4-side-grip'; g.title = 'Drag to resize the sidebar';
    sb.appendChild(g);
    let startX = 0, startW = 0;
    g.addEventListener('mousedown', function(e){
      e.preventDefault();
      startX = e.clientX;
      startW = sb.getBoundingClientRect().width;
      function mm(ev){
        const w = Math.max(190, Math.min(520, startW + ev.clientX - startX));
        document.documentElement.style.setProperty('--sbw', w + 'px');
        sb.style.width = w + 'px';
      }
      function mu(){
        document.removeEventListener('mousemove', mm);
        document.removeEventListener('mouseup', mu);
        j4SavePanel('sidebar', Math.round(sb.getBoundingClientRect().width));
      }
      document.addEventListener('mousemove', mm);
      document.addEventListener('mouseup', mu);
    });
  }
  if (!$('j4-right')){
    const r = document.createElement('div');
    r.id = 'j4-right';
    r.innerHTML = '<div id="j4-right-grip" title="Drag to resize"></div>'
      + '<div class="j4-row" style="justify-content:space-between">'
      + '<b style="font-size:12.5px">📊 Live dashboard</b>'
      + '<button class="j4-ed" onclick="j4ToggleRight(false)">✕</button></div>'
      + '<div id="j4-right-body" class="j4-muted">loading…</div>';
    document.body.appendChild(r);
    let startX = 0, startW = 0;
    $('j4-right-grip').addEventListener('mousedown', function(e){
      e.preventDefault(); startX = e.clientX; startW = r.getBoundingClientRect().width;
      function mm(ev){
        const w = Math.max(240, Math.min(720, startW - (ev.clientX - startX)));
        r.style.width = w + 'px';
      }
      function mu(){
        document.removeEventListener('mousemove', mm);
        document.removeEventListener('mouseup', mu);
        j4SavePanel('right', Math.round(r.getBoundingClientRect().width));
      }
      document.addEventListener('mousemove', mm);
      document.addEventListener('mouseup', mu);
    });
    // a small toolbar button to open it
    const hdr = $('header');
    if (hdr && !$('j4-right-btn')){
      const b = document.createElement('button');
      b.id = 'j4-right-btn'; b.textContent = '📊'; b.title = 'Dashboard panel';
      b.onclick = function(){ j4ToggleRight(); };
      hdr.insertBefore(b, $('theme-btn') || hdr.lastElementChild);
    }
  }
}
let j4SavingPanel = null;
function j4SavePanel(k, v){
  clearTimeout(j4SavingPanel);
  j4SavingPanel = setTimeout(function(){ j4post('dashboard/layout', {panels:{[k]: v}}); }, 350);
}
async function j4ToggleRight(force){
  const r = $('j4-right'); if (!r) return;
  const on = (force === undefined) ? !r.classList.contains('on') : !!force;
  r.classList.toggle('on', on);
  j4post('dashboard/layout', {panels:{right_open: on}});
  if (on) j4PaintRight();
}
async function j4PaintRight(){
  const b = $('j4-right-body'); if (!b) return;
  const d = await j4get('dashboard');
  const st = d.stats||{};
  b.innerHTML = '<div class="j4-grid" style="grid-template-columns:1fr 1fr">'
    + [['agents',st.agents],['workflows',st.workflows],['projects',st.projects],['memories',st.memories],
       ['knowledge',st.knowledge],['runs',st.replays]]
      .map(x=>'<div class="j4-stat"><div class="k">'+x[0]+'</div><div class="v">'+(x[1]||0)+'</div></div>').join('')
    + '</div>'
    + '<div class="j4-muted" style="margin:10px 0 4px">Notifications</div>'
    + (d.notifications||[]).slice(0,8).map(n=>'<div class="j4-item"><div class="grow"><div class="t">'
      + esc(n.title)+'</div><div class="s">'+esc(n.text)+'</div></div></div>').join('')
    + '<div class="j4-muted" style="margin-top:10px">unread: '+(d.unread||0)+'</div>';
}

/* ══════════════════ 12 — BRAIN BOX IN THE COMPOSER ══════════════════ */
function j4initBrainBox(){
  const row = $('input-top') || $('composer-row');
  if (!row || $('j4-bb-fab')) return;
  const fab = document.createElement('button');
  fab.id = 'j4-bb-fab';
  fab.type = 'button';
  fab.title = 'Brain Box — standing instructions attached to every command';
  fab.textContent = '🧠 Brain Box';
  fab.onclick = function(e){ e.stopPropagation(); j4ToggleBrainBox(); };
  row.appendChild(fab);

  const pop = document.createElement('div');
  pop.id = 'j4-bb-pop';
  pop.innerHTML = '<h4>🧠 Brain Box</h4>'
    + '<div class="j4-muted" style="margin-bottom:6px">These instructions are attached to every command you send.</div>'
    + '<textarea id="j4bb-pop-text" rows="4" placeholder="e.g. Always answer in bullet points."></textarea>'
    + '<div class="j4-row" style="margin-top:8px">'
    + '<label><input type="checkbox" id="j4bb-pop-en"> on</label>'
    + '<button type="button" class="btn-primary btn-sm" onclick="j4bbPopSave()">Save</button>'
    + '<button type="button" class="btn-secondary btn-sm" onclick="j4bbPopContinuous()">♾ Continuous mode</button>'
    + '<button type="button" class="btn-secondary btn-sm" onclick="j4ToggleBrainBox(false)">Close</button></div>';
  document.body.appendChild(pop);
  document.addEventListener('click', function(e){
    if (!pop.contains(e.target) && e.target !== fab) pop.classList.remove('on');
  });
  j4RefreshBrainBox();
}
async function j4RefreshBrainBox(){
  try{
    const d = await j4get('brainbox');
    const fab = $('j4-bb-fab');
    if (fab) fab.classList.toggle('on', !!d.enabled);
    const t = $('j4bb-pop-text'); if (t) t.value = d.text || '';
    const e = $('j4bb-pop-en'); if (e) e.checked = !!d.enabled;
    J4.bb = d;
  }catch(err){}
}
function j4ToggleBrainBox(force){
  const pop = $('j4-bb-pop'), fab = $('j4-bb-fab');
  if (!pop) return;
  const on = (force === undefined) ? !pop.classList.contains('on') : !!force;
  if (on){
    const r = fab.getBoundingClientRect();
    pop.style.left = Math.max(8, Math.min(window.innerWidth-540, r.left - 40)) + 'px';
    pop.style.bottom = (window.innerHeight - r.top + 10) + 'px';
    j4RefreshBrainBox();
  }
  pop.classList.toggle('on', on);
}
async function j4bbPopSave(){
  const d = await j4post('brainbox/text', {text:$('j4bb-pop-text').value, enabled:$('j4bb-pop-en').checked});
  const fab = $('j4-bb-fab'); if (fab) fab.classList.toggle('on', !!d.enabled);
  toast(d.enabled ? '🧠 Brain Box ON — attached to every command' : '🧠 Brain Box saved (off)');
}
async function j4bbPopContinuous(){
  const st = await j4get('brainbox');
  if (st.continuous.on){ await j4post('brainbox/continuous/stop',{}); toast('⏹ Continuous mode stopped'); return; }
  const msg = ($('input')||{}).value || '';
  if (!msg.trim()){ toast('Type what it should keep working on in the message box first'); return; }
  const d = await j4post('brainbox/continuous/start', {message:msg});
  if (!d.ok){ toast('✕ '+d.error); return; }
  toast('♾ Continuous mode started — press Stop to end it');
}

/* ══════════════════ 6 — ACTIVITY BANNER + VISUAL MOUSE ══════════════════ */
function j4initActivity(){
  if ($('j4-banner')) return;
  const b = document.createElement('div');
  b.id = 'j4-banner';
  b.innerHTML = '<span class="dotp"></span><span id="j4-banner-t">JMAK5 Termux is using this device</span>';
  document.body.appendChild(b);
  const ring = document.createElement('div'); ring.id = 'j4-ring'; document.body.appendChild(ring);
  const m = document.createElement('div'); m.id = 'j4-mouse'; document.body.appendChild(m);
  const c = document.createElement('div'); c.id = 'j4-click'; document.body.appendChild(c);
  window.addEventListener('pointermove', function(ev){
    // if the agent cursor is not being driven, mirror the real pointer so the
    // user always sees where "the mouse" is
    if (!J4.agentCursorAt || Date.now() - J4.agentCursorAt > 2500) return;
  });
}
function j4SetActivity(on, action){
  const b = $('j4-banner'), ring = $('j4-ring'), m = $('j4-mouse');
  if (!b) return;
  b.classList.toggle('on', !!on);
  ring.classList.toggle('on', !!on);
  if (action) $('j4-banner-t').textContent = 'JMAK5 Termux is using this device — ' + action;
  if (!on){ m.classList.remove('on'); }
}
function j4SetCursor(x, y, click){
  const m = $('j4-mouse');
  if (!m) return;
  m.style.left = x + 'px'; m.style.top = y + 'px';
  m.classList.add('on');
  J4.agentCursorAt = Date.now();
  if (click){
    const c = $('j4-click');
    c.style.left = x + 'px'; c.style.top = y + 'px';
    c.classList.remove('go'); void c.offsetWidth; c.classList.add('go');
  }
}

/* ══════════════════ 15 — GLOBAL OVERLAY (in-app half) ══════════════════ */
function j4initOverlay(){
  if ($('j4-ov')) return;
  const o = document.createElement('div');
  o.id = 'j4-ov';
  o.innerHTML = '<div class="box"><div class="j4-row" style="justify-content:space-between">'
    + '<b style="font-size:13px">JMAK5 Termux — ask without leaving what you are doing</b>'
    + '<span class="j4-muted">Esc to close</span></div>'
    + '<input type="text" id="j4-ov-in" placeholder="What should JMAK5 do?" style="margin-top:10px">'
    + '<div class="j4-row" style="margin-top:10px">'
    + '<button class="btn-primary btn-sm" onclick="j4OverlaySubmit()">Send</button>'
    + '<button class="btn-secondary btn-sm" onclick="j4OverlayNative()">Open the floating native panel</button>'
    + '<span class="j4-muted" id="j4-ov-hint"></span></div>'
    + '<pre id="j4-ov-out" style="white-space:pre-wrap;font-size:11.5px;max-height:220px;overflow:auto;margin-top:8px"></pre></div>';
  document.body.appendChild(o);
  o.addEventListener('mousedown', function(e){ if (e.target === o) j4OverlayHide(); });
  o.querySelector('#j4-ov-in').addEventListener('keydown', function(e){
    if (e.key === 'Enter'){ j4OverlaySubmit(); }
    if (e.key === 'Escape'){ j4OverlayHide(); }
  });
  document.addEventListener('keydown', function(e){
    if (e.altKey && (e.code === 'Space' || e.key === ' ')){
      e.preventDefault(); j4OverlayShow();
    }
    if (e.key === 'Escape') j4OverlayHide();
  });
  const hdr = $('header');
  if (hdr && !$('j4-ov-btn')){
    const b = document.createElement('button');
    b.id = 'j4-ov-btn'; b.textContent = '✦ Overlay'; b.title = 'Global overlay (Alt+Space)';
    b.onclick = j4OverlayShow;
    hdr.insertBefore(b, $('theme-btn') || hdr.lastElementChild);
  }
}
function j4OverlayShow(){
  const o = $('j4-ov'); if (!o) return;
  o.classList.add('on');
  setTimeout(function(){ const i = $('j4-ov-in'); if (i) i.focus(); }, 60);
}
function j4OverlayHide(){ const o = $('j4-ov'); if (o) o.classList.remove('on'); }
async function j4OverlaySubmit(){
  const i = $('j4-ov-in'); const text = (i.value||'').trim();
  if (!text) return;
  i.value = '';
  $('j4-ov-out').textContent = 'working…';
  const d = await j4post('overlay/submit', {text:text});
  if (!d.ok){ $('j4-ov-out').textContent = '✕ ' + (d.error||'failed'); return; }
  $('j4-ov-out').textContent = d.entry.status === 'queued'
    ? 'Queued — no model runner is configured yet.\n' + (d.entry.output||'')
    : 'Sent. The answer will appear here and in the chat.';
  setTimeout(async function(){
    const h = await j4get('overlay/history');
    const e = (h.history||[])[0];
    if (e) $('j4-ov-out').textContent = (e.output||e.status||'');
  }, 4000);
}
async function j4OverlayNative(){
  const d = await j4post('overlay/show', {});
  $('j4-ov-hint').textContent = d.native
    ? 'Native panel shown — it floats above every app.'
    : ('In-app overlay only: ' + (d.error||'native panel unavailable'));
}

/* ══════════════════ 16 — BACKGROUND AGENT ══════════════════ */
async function j4OpenBackground(){
  j4modal('bg', '🌙 Background Agent Mode', '<div class="j4-muted">loading…</div>', {width:820});
  await j4PaintBackground();
}
async function j4PaintBackground(){
  const d = await j4get('background');
  const rows = (d.queue||[]).concat(d.running||[]).map(t=>'<div class="j4-item">'
    + '<span class="j4-pill warn">'+esc(t.status)+'</span><div class="grow">'
    + '<div class="t">'+esc(t.task)+'</div><div class="j4-muted">'+esc(t.at)+'</div></div>'
    + '<button class="j4-del" onclick="j4BgCancel(\''+t.id+'\')">✕</button></div>').join('');
  const done = (d.done||[]).map(t=>'<div class="j4-item"><span class="j4-pill '+(t.status==='done'?'ok':'bad')+'">'
    + esc(t.status)+'</span><div class="grow"><div class="t">'+esc(t.task)+'</div>'
    + '<div class="j4-muted">'+esc(t.finished||'')+'</div>'
    + (t.output? '<div class="j4-muted" style="white-space:pre-wrap">'+esc(String(t.output).slice(0,300))+'</div>':'')
    + '</div></div>').join('');
  j4fill('bg',
    '<div class="j4-card"><b style="font-size:12.5px">Agents keep working while you do something else</b>'
    + '<div class="j4-muted">Approved tasks run in the background and report back when they finish.</div>'
    + '<div class="j4-row" style="margin-top:8px"><input type="text" id="j4bg-task" style="flex:1" '
    + 'placeholder="e.g. tidy up my Downloads folder and tell me what moved">'
    + '<button class="btn-primary btn-sm" onclick="j4BgAdd()">＋ Queue task</button></div>'
    + '<div class="j4-row" style="margin-top:6px">'
    + (d.paused? '<button class="j4-ed" onclick="j4BgPause(false)">▶ Resume queue</button>'
               : '<button class="j4-ed" onclick="j4BgPause(true)">⏸ Pause queue</button>')
    + '<button class="j4-ed" onclick="j4BgClear()">Clear history</button>'
    + '<span class="j4-muted">'+(d.runner? 'runner ready':'no model runner configured')+'</span></div></div>'
    + '<div class="j4-card"><b style="font-size:12.5px">Queued / running</b>'
    + '<div class="j4-list">'+(rows||'<div class="j4-muted">Queue is empty.</div>')+'</div></div>'
    + '<div class="j4-card"><b style="font-size:12.5px">Finished</b>'
    + '<div class="j4-list">'+(done||'<div class="j4-muted">Nothing finished yet.</div>')+'</div></div>');
}
async function j4BgAdd(){
  const t = ($('j4bg-task')||{}).value; if(!t.trim()){toast('Describe the task');return;}
  const d = await j4post('background/add',{task:t});
  toast(d.ok? '🌙 Queued in the background' : '✕ '+(d.error||'failed'));
  j4PaintBackground();
}
async function j4BgCancel(id){ await j4post('background/cancel',{id:id}); j4PaintBackground(); }
async function j4BgPause(p){ await j4post('background/pause',{paused:p}); j4PaintBackground(); }
async function j4BgClear(){ await j4post('background/clear',{}); j4PaintBackground(); }

/* ══════════════════ live event hook-up ══════════════════ */
function j4HookEvents(){
  if (J4.hooked) return;
  J4.hooked = true;
  // the page's own SSE poll() dispatches through handleEvent(); wrap it so we
  // can react to the new events without modifying the original function.
  if (typeof window.handleEvent === 'function'){
    const orig = window.handleEvent;
    window.handleEvent = function(ev){
      try{
        if (ev.type === 'agent_activity'){ j4SetActivity(!!ev.active, ev.action||''); }
        else if (ev.type === 'agent_cursor'){ j4SetCursor(ev.x, ev.y, ev.click); }
        else if (ev.type === 'notification'){ j4BellCount(); if (ev.notification) toast('🔔 ' + ev.notification.title + ' — ' + ev.notification.text); }
        else if (ev.type === 'continuous'){ const el=$('j4cont-state'); if (el) el.textContent = ev.on ? ('running — round '+(ev.round||0)+'/'+(ev.limit||0)) : 'stopped'; }
        else if (ev.type === 'overlay_result'){ const o=$('j4-ov-out'); if (o) o.textContent = ev.text || ''; }
      }catch(e){}
      return orig.apply(this, arguments);
    };
  }
  // mirror the same activity locally while a run is streaming
  if (typeof window.sendMessage === 'function' && !J4.sentWrapped){
    J4.sentWrapped = true;
    const send = window.sendMessage;
    window.sendMessage = function(){
      const r = send.apply(this, arguments);
      j4post('overlay/active', {active:true, action:'working on your request', source:'ui'});
      const inp = $('input'); if (inp) J4._lastInput = inp.value;
      return r;
    };
  }
}

/* ══════════════════ boot ══════════════════ */
async function j4Init(){
  if (J4.ready) return;
  J4.ready = true;
  try{
    const st = document.createElement('style');
    st.textContent = (window.J4_CSS || '');
    document.head.appendChild(st);
  }catch(e){}
  j4initSidebar();
  j4initBell();
  j4initBrainBox();
  j4initActivity();
  j4initOverlay();
  j4initResize();
  j4HookEvents();
  j4BellCount();
  j4RefreshBrainBox();
  try{
    const d = await j4get('dashboard');
    j4ApplyPanels((d.layout||{}).panels || {});
  }catch(e){}
  setInterval(j4BellCount, 20000);
  // if the agent is already driving when the page loads, show it
  try{
    const o = await j4get('overlay');
    if (o.active) j4SetActivity(true, o.action||'');
    if (o.cursor) j4SetCursor(o.cursor.x, o.cursor.y, false);
  }catch(e){}
}
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function(){ setTimeout(j4Init, 900); });
else setTimeout(j4Init, 900);
"""


def injection() -> str:
    """The <script> block app.py appends to the page it already serves."""
    import json as _json
    return ("\n<script>window.J4_CSS = " + _json.dumps(CSS) + ";</script>\n"
            "<script>\n" + JS + "\n</script>\n")
