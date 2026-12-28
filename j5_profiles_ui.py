"""
j5_profiles_ui.py — user profiles + the per-profile access code (UI)
====================================================================

A profile is one complete JMAK5 Termux user: settings, API keys, chats,
skills, agents, workflows, memory, projects and attachments.
``profiles.py`` does the file work; this is its panel.

The access code lives per profile (``j5/security.py``): set one here and every
irreversible action — deleting files, destructive shell commands, financial
steps — is refused until that profile's code is entered.  It is stored as a
PBKDF2 hash, never in plain text, and never shared between profiles.
"""
from __future__ import annotations

CSS = r"""
.pf-row{ display:flex; align-items:center; gap:10px; background:var(--surface2);
  border:1px solid var(--border); border-radius:11px; padding:9px 11px; margin-bottom:7px; }
.pf-row.on{ border-color:var(--primary); }
.pf-av{ width:30px; height:30px; border-radius:50%; display:grid; place-items:center;
  background:var(--panel2); color:var(--text); font-weight:700; font-size:13px; flex:0 0 30px; }
.pf-name{ font-weight:700; font-size:13.5px; }
.pf-meta{ font-size:11px; color:var(--dim2); }
.pf-code{ background:var(--surface2); border:1px solid var(--border); border-radius:11px;
  padding:9px 11px; font-size:12px; }
"""

JS = r"""
/* ═══ JMAK5 Termux — user profiles + per-profile access code ═══ */
let pfData = {profiles: [], backups: [], active: '', current: {}};

async function openProfiles() {
  document.querySelectorAll('[data-pf-modal]').forEach(el => el.remove());
  const m = document.createElement('div'); m.className = 'modal-bg';
  m.setAttribute('data-pf-modal', '1');
  m.innerHTML = '<div class="modal" style="max-width:780px"><div id="pf-body">'
    + '<div class="j4-muted">loading…</div></div></div>';
  $('modals').appendChild(m);
  await pfFetch();
}
async function pfCodeRefresh() {
  const box = $('pf-code-box'); if (!box) return;
  const d = await api('/api/j5/security/code');
  if (!d || d.error) { box.textContent = 'access code state unavailable'; return; }
  box.innerHTML = d.set
    ? (d.unlocked
        ? '<span class="j4-pill ok">unlocked</span> ' + (d.unlocks_in || 0) + 's left'
        : '<span class="j4-pill">locked</span> — a code is set for this profile')
    : '<span class="j4-pill">no code</span> — irreversible actions use the normal confirmation';
}
async function pfCodePost(path, body) {
  const d = await api('/api/j5/' + path, {method: 'POST',
    headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body || {})});
  toast(d.ok ? 'done' : ('✕ ' + (d.error || d.reason || 'failed')));
  await pfCodeRefresh();
  return d;
}
async function pfCodeSet() {
  const c = ($('pf-code-1') || {}).value || '';
  const cur = ($('pf-code-2') || {}).value || '';
  if (c.length < 4) { toast('the code needs at least 4 characters'); return; }
  await pfCodePost('security/code/set', {code: c, current: cur});
  if ($('pf-code-1')) $('pf-code-1').value = '';
  if ($('pf-code-2')) $('pf-code-2').value = '';
}
async function pfCodeVerify() {
  const cur = ($('pf-code-2') || {}).value || ($('pf-code-1') || {}).value || '';
  await pfCodePost('security/code/verify', {code: cur});
  if ($('pf-code-2')) $('pf-code-2').value = '';
}
async function pfCodeClear() {
  const cur = ($('pf-code-2') || {}).value || '';
  if (!confirm('Remove the access code for this profile?')) return;
  await pfCodePost('security/code/clear', {current: cur});
}
async function pfFetch() {
  const d = await api('/api/profiles');
  if (d && !d.error) pfData = d;
  const body = $('pf-body'); if (body) body.innerHTML = pfHTML();
  try { pfCodeRefresh(); } catch (e) {}
}
function pfHTML() {
  const cur = pfData.current || {};
  const rows = (pfData.profiles || []).map(p => '<div class="pf-row ' + (p.active ? 'on' : '') + '">'
      + '<div class="pf-av">' + esc((p.name || '?').slice(0, 1).toUpperCase()) + '</div>'
      + '<div style="flex:1;min-width:0">'
      + '<div class="pf-name">' + esc(p.name) + (p.active ? ' <span class="j4-pill ok">active</span>' : '') + '</div>'
      + '<div class="pf-meta">' + esc(p.note || '') + (p.note ? ' · ' : '') + esc(p.size_human || '')
      + ' · created ' + esc((p.created || '').slice(0, 10)) + '</div></div>'
      + (p.active ? '' : '<button class="btn-primary btn-sm" onclick="pfActivate(\'' + esc(p.id) + '\')">Use</button>')
      + '<button class="btn-secondary btn-sm" onclick="pfRename(\'' + esc(p.id) + '\',\'' + esc(p.name) + '\')">Rename</button>'
      + '<button class="btn-secondary btn-sm" onclick="pfBackup(\'' + esc(p.id) + '\')">Backup</button>'
      + (p.active ? '' : '<button class="btn-danger btn-sm" onclick="pfDelete(\'' + esc(p.id) + '\',\'' + esc(p.name) + '\')">Delete</button>')
      + '</div>').join('');
  const bks = (pfData.backups || []).map(b => '<div class="pf-row">'
      + '<div class="pf-av">' + (typeof ic === 'function' ? ic('save', 15) : '') + '</div>'
      + '<div style="flex:1;min-width:0">'
      + '<div class="pf-name">' + esc(b.name) + '</div>'
      + '<div class="pf-meta">' + esc(b.profile || '') + ' · ' + esc(b.size_human) + ' · '
      + b.files + ' file(s) · ' + esc(b.modified) + '</div></div>'
      + '<button class="btn-primary btn-sm" onclick="pfRestore(\'' + esc(b.name) + '\')">Restore into this profile</button>'
      + '<button class="btn-secondary btn-sm" onclick="pfRestoreNew(\'' + esc(b.name) + '\')">Restore as new</button>'
      + '<button class="btn-danger btn-sm" onclick="pfDelBackup(\'' + esc(b.name) + '\')">Delete</button>'
      + '</div>').join('');
  return '<h3>' + (typeof ic === 'function' ? ic('user', 16) : '') + ' User profiles</h3>'
    + '<p style="font-size:12px">Each profile is a complete JMAK5 Termux user — settings, API keys, '
    + 'chats, skills, agents, workflows, memory, projects and attachments. '
    + 'Backups are zip files you can keep or move to another device.</p>'
    + '<div class="pf-code" style="margin-bottom:12px">You are using <b>' + esc(cur.name || '') + '</b>'
    + (cur.note ? ' — ' + esc(cur.note) : '') + '. Data folder: <code>' + esc(pfData.home || '') + '</code></div>'
    + '<h4>Profiles</h4>' + (rows || '<div class="j4-muted">No profiles yet.</div>')
    + '<h4>Create a new profile</h4>'
    + '<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:flex-start">'
    + '<input type="text" id="pf-new-name" placeholder="Profile name — e.g. Ada" style="flex:1;min-width:150px;margin-bottom:0">'
    + '<button class="btn-primary" onclick="pfCreate()">Create</button></div>'
    + '<label class="check" style="margin-top:8px"><input type="checkbox" id="pf-new-clone">'
    + '<span>Copy my current data into the new profile (otherwise it starts empty)</span></label>'
    + '<div class="j4-muted">Switching profiles saves the profile you leave and loads the one you pick. '
    + 'Reload the window if a setting looks stale.</div>'
    + '<h4>Access code for "' + esc(cur.name || '') + '"</h4>'
    + '<div class="pf-code" id="pf-code-box">checking…</div>'
    + '<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:flex-start;margin-top:8px">'
    + '<input type="password" id="pf-code-1" placeholder="New access code (4+ chars)" style="flex:1;min-width:170px;margin-bottom:0">'
    + '<input type="password" id="pf-code-2" placeholder="Current code (if changing)" style="flex:1;min-width:170px;margin-bottom:0">'
    + '<button class="btn-primary btn-sm" onclick="pfCodeSet()">Save code</button>'
    + '<button class="btn-secondary btn-sm" onclick="pfCodeVerify()">Unlock 15 min</button>'
    + '<button class="btn-secondary btn-sm" onclick="pfCodeClear()">Remove code</button></div>'
    + '<div class="j4-muted">Irreversible actions (deleting files, destructive shell commands, '
    + 'financial steps) are refused until this profile\'s code is entered. The code is stored as a '
    + 'PBKDF2 hash — never in plain text, and never shared between profiles.</div>'
    + '<h4>Backups</h4>'
    + '<div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px">'
    + '<button class="btn-primary btn-sm" onclick="pfBackup(\'\')">Back up the current profile now</button></div>'
    + (bks || '<div class="j4-muted">No backups yet.</div>')
    + '<div class="modal-buttons"><button class="btn-secondary" onclick="closeModal()">Close</button></div>';
}
async function pfCreate() {
  const el = $('pf-new-name'); const name = ((el && el.value) || '').trim();
  if (!name) { toast('Type a profile name first'); return; }
  const clone = !!($('pf-new-clone') || {}).checked;
  const d = await api('/api/profiles/create', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({name: name, clone: clone})});
  if (d && d.ok) { toast('Profile created: ' + name); await pfFetch(); }
  else toast('✕ ' + ((d && d.error) || 'could not create the profile'));
}
async function pfActivate(id) {
  if (!window.confirm('Switch to this profile?\n\nYour current profile is saved first, then the '
      + 'other profile\'s data is loaded.')) return;
  toast('switching profile…');
  const d = await api('/api/profiles/activate', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({id: id})});
  if (d && d.ok) { toast('Profile switched — reloading the window'); setTimeout(() => location.reload(), 900); }
  else toast('✕ ' + ((d && d.error) || 'could not switch'));
}
async function pfRename(id, old) {
  const name = window.prompt('New name for this profile:', old);
  if (!name) return;
  const d = await api('/api/profiles/rename', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({id: id, name: name})});
  if (d && d.ok) { toast('Renamed'); await pfFetch(); } else toast('✕ ' + ((d && d.error) || 'failed'));
}
async function pfDelete(id, name) {
  if (!window.confirm('Delete the profile "' + name + '" and all of its saved data? This cannot be undone.')) return;
  const d = await api('/api/profiles/delete', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({id: id})});
  if (d && d.ok) { toast('Deleted'); await pfFetch(); } else toast('✕ ' + ((d && d.error) || 'failed'));
}
async function pfBackup(id) {
  toast('writing the backup…');
  const d = await api('/api/profiles/backup', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({id: id || ''})});
  if (d && d.ok) { toast('Backup saved: ' + d.name); await pfFetch(); }
  else toast('✕ ' + ((d && d.error) || 'backup failed'));
}
async function pfRestore(name) {
  if (!window.confirm('Restore "' + name + '" into the profile you are using?\n\nWhat is there now is '
      + 'saved first, so nothing is lost. The window reloads afterwards.')) return;
  const d = await api('/api/profiles/restore', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({name: name})});
  if (d && d.ok) { toast('Restored — reloading'); setTimeout(() => location.reload(), 900); }
  else toast('✕ ' + ((d && d.error) || 'restore failed'));
}
async function pfRestoreNew(name) {
  const d = await api('/api/profiles/restore', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({name: name, as_new: true})});
  if (d && d.ok) { toast('Restored into a new profile'); await pfFetch(); }
  else toast('✕ ' + ((d && d.error) || 'restore failed'));
}
async function pfDelBackup(name) {
  if (!window.confirm('Delete the backup file "' + name + '"?')) return;
  const d = await api('/api/profiles/backup/delete', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({name: name})});
  if (d && d.ok) { toast('Backup deleted'); await pfFetch(); } else toast('✕ failed');
}
"""


def injection() -> str:
    import json as _json
    return ("\n<script>window.J5_PF_CSS = " + _json.dumps(CSS) + ";</script>\n"
            + "<script>(function(){var s=document.createElement('style');s.id='j5-pf-css';"
              "s.textContent=window.J5_PF_CSS;document.head.appendChild(s);})();</script>\n"
            + "<script>\n" + JS + "\n</script>\n")
