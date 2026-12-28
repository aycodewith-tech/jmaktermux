"""
j5_page.py — page-side glue for the JMAK5 Termux feature UI
===========================================================

Two things the JMAK5 front-end (j5_ui.py) needs that ARIA's stylesheet did not
have:

  * a small alias block — j5_ui's CSS is written against the JMAK5 palette
    (``--surface2``, ``--border2``, ``--ok-bg`` …).  The alias maps every one
    of those onto the colour ARIA already uses, so the panels look native and
    not like a bolted-on widget.
  * the Appearance panel (theme · accent · text size · density · corners ·
    animations · performance mode).  The backend is ``j5/appearance.py``; this
    is its UI.  Switching costs nothing — it is all CSS variables — and
    "performance mode" really re-arms the refresh timers.
"""
from __future__ import annotations

ALIAS_CSS = r"""
/* ══ JMAK5 Termux: palette aliases so the feature UI matches the app ══ */
:root{
  --surface2:var(--panel); --surface3:var(--panel2); --surface4:#475569;
  --border2:var(--border); --dim2:#94a3b8; --dim3:#64748b;
  --hairline:rgba(148,163,184,.16);
  --grad:linear-gradient(135deg,var(--primary),var(--accent));
  --brand-grad:linear-gradient(135deg,var(--primary),var(--accent));
  --shadow:0 10px 30px rgba(2,6,23,.45); --shadow2:0 16px 44px rgba(2,6,23,.6);
  --surface-deep:rgba(15,23,42,.55);
  --ok-bg:#064e3b; --ok-fg:#6ee7b7; --ok-line:#065f46;
  --bad-bg:#7f1d1d; --bad-fg:#fca5a5; --bad-line:#991b1b;
  --warn-bg:#78350f; --warn-fg:#fcd34d;
}
body.light{
  --bg:#f5f7fb; --panel:#ffffff; --panel2:#eef2f7; --border:#cbd5e1;
  --text:#0f172a; --dim:#55647c; --dim2:#64748b; --dim3:#94a3b8;
  --surface2:#ffffff; --surface3:#eef2f7; --surface4:#cbd5e1;
  --border2:#cbd5e1; --hairline:rgba(15,23,42,.08);
  --surface-deep:rgba(255,255,255,.75);
  --ok-bg:#d1fae5; --ok-fg:#065f46; --ok-line:#6ee7b7;
  --bad-bg:#fee2e2; --bad-fg:#991b1b; --bad-line:#fca5a5;
  --warn-bg:#fef3c7; --warn-fg:#92400e;
  --shadow:0 10px 26px rgba(15,23,42,.12); --shadow2:0 18px 40px rgba(15,23,42,.18);
}
.ic-svg{ vertical-align:-2px; }
.ic-wrap{ display:inline-flex; align-items:center; }
.j5-nav{ display:flex; flex-direction:column; gap:3px; padding:6px 8px; overflow:auto;
  flex:1 1 auto; min-height:0; border-top:1px solid var(--border);
  border-bottom:1px solid var(--border); margin:6px 0; }
.j5-nav .j5-nav-h{ font-size:9.5px; letter-spacing:.09em; text-transform:uppercase;
  color:var(--dim3); padding:2px 6px 4px; }
.j5-nav .j4-btn{ display:flex; align-items:center; gap:8px; width:100%; text-align:left;
  background:transparent; border:1px solid transparent; color:var(--text);
  padding:7px 9px; border-radius:8px; font-size:12.5px; cursor:pointer; font-family:inherit; }
.j5-nav .j4-btn:hover{ background:var(--panel2); border-color:var(--border); }
body.light .j5-nav .j4-btn{ color:var(--text); }
"""

APPEARANCE_JS = r"""
/* ═══ JMAK5 Termux — appearance settings + performance mode ═══ */
let J5AV = {open:false};
let J5_TIMERS = [];
function j5AvApplyCss(css){
  let el = document.getElementById('j5-av-css');
  if (!el){ el = document.createElement('style'); el.id = 'j5-av-css'; document.head.appendChild(el); }
  el.textContent = css || '';
}
function j5AvThemeFor(t){
  if (t === 'system'){
    try { return window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark'; }
    catch (e) { return 'dark'; }
  }
  return t === 'light' ? 'light' : 'dark';
}
function j5AvApplyTheme(t){
  document.body.classList.toggle('light', j5AvThemeFor(t) === 'light');
}
function j5ApplyPoll(ms){
  const n = Math.max(800, Number(ms) || 5000);
  try { (window.J5_BASE_TIMERS || []).forEach(clearInterval); } catch (e) {}
  try { J5_TIMERS.forEach(clearInterval); } catch (e) {}
  J5_TIMERS = [];
  if (typeof refreshStatus === 'function') J5_TIMERS.push(setInterval(refreshStatus, n));
  if (typeof refreshTokens === 'function') J5_TIMERS.push(setInterval(refreshTokens, n));
  if (typeof refreshSessions === 'function') J5_TIMERS.push(setInterval(refreshSessions, Math.max(15000, n * 3)));
}
async function avReload(){
  let d;
  try { d = await api('/api/j5/appearance'); } catch (e) { return {}; }
  if (!d || d.error) return d || {};
  j5AvApplyCss(d.css);
  J5AV.theme = d.theme || 'dark';
  j5AvApplyTheme(J5AV.theme);
  j5ApplyPoll(((d.effective || {}).poll_ms) || 5000);
  return d;
}
async function openAppearance(){
  const d = await api('/api/j5/appearance');
  if (!d || d.error){ toast('appearance unavailable'); return; }
  const sw = (name, cur, opts) => opts.map(function(o){
    return '<button class="btn-'+(cur===o[0]?'primary':'secondary')+' btn-sm" '
      + 'onclick="avSet(\''+name+'\',\''+o[0]+'\')">'+o[1]+'</button>';
  }).join(' ');
  const html = '<h3>'+ic('sliders', 16)+' Appearance &amp; performance</h3>'
    + '<div class="j4-muted" style="margin-bottom:10px">Make JMAK5 Termux look and behave the way you like. '
    + 'These settings are saved on this device and apply immediately.</div>'
    + '<h4>Theme</h4><div class="j4-row">' + sw('theme', d.theme,
        [['dark','Dark'],['light','Light'],['system','Match system']]) + '</div>'
    + '<h4>Accent colour</h4><div class="j4-row">'
    + ['#4d6bfe','#0ea5e9','#10b981','#f59e0b','#ef4444','#a855f7','#64748b']
        .map(c => '<span onclick="avSet(\'accent\',\''+c+'\')" title="'+c+'" '
          + 'style="display:inline-block;width:26px;height:26px;border-radius:8px;margin-right:8px;'
          + 'background:'+c+';border:2px solid '+(d.accent===c?'#fff':'transparent')+';cursor:pointer"></span>').join('')
    + '<input type="color" value="'+esc(d.accent)+'" onchange="avSet(\'accent\', this.value)" '
    + 'style="width:42px;height:28px;padding:0;border:0;background:none">'
    + '</div>'
    + '<h4>Text size</h4><div class="j4-row">' + sw('font_scale', String(d.font_scale),
        [['0.9','Small'],['1','Default'],['1.12','Large'],['1.25','Extra large']]) + '</div>'
    + '<h4>Density</h4><div class="j4-row">' + sw('density', d.density,
        [['compact','Compact'],['comfortable','Comfortable'],['spacious','Spacious']]) + '</div>'
    + '<h4>Corners</h4><div class="j4-row">' + sw('radius', d.radius,
        [['sharp','Sharp'],['round','Round'],['pill','Pill']]) + '</div>'
    + '<h4>Animations</h4><div class="j4-row">' + sw('motion', d.motion,
        [['on','On'],['off','Off']]) + '</div>'
    + '<h4>Performance mode</h4>'
    + '<div class="j4-row">'
    + ['low','balanced','high'].map(function(m){
        return '<button class="btn-'+(d.mode===m?'primary':'secondary')+' btn-sm" onclick="avMode(\''+m+'\')">'
          + m.toUpperCase() + '</button>';
      }).join('')
    + '</div>'
    + '<div class="j4-muted" style="margin-top:6px">' + esc((d.mode_config[d.mode]||{}).label || '')
    + ' · refresh every ' + Math.round(((d.mode_config||{})[d.mode]||{}).poll_ms/1000||5) + 's'
    + ' · monitor every ' + ((d.mode_config||{})[d.mode]||{}).monitor_s + 's</div>'
    + '<div class="modal-buttons"><button class="btn-secondary" onclick="avReset()">Reset to defaults</button>'
    + '<button class="btn-secondary" onclick="closeModal()">Close</button></div>';
  const m = document.createElement('div'); m.className = 'modal-bg';
  m.setAttribute('data-av-modal','1');
  m.innerHTML = '<div class="modal" style="max-width:620px">'+html+'</div>';
  $('modals').appendChild(m);
}
async function avSet(k, v){
  await api('/api/j5/appearance/set', {method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({[k]: v})});
  await avReload();
  document.querySelectorAll('[data-av-modal]').forEach(e=>e.remove());
  openAppearance();
}
async function avMode(m){
  const d = await api('/api/j5/appearance/mode', {method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({mode: m})});
  await avReload();
  toast('performance mode: ' + m);
  document.querySelectorAll('[data-av-modal]').forEach(e=>e.remove());
  openAppearance();
}
async function avReset(){
  await api('/api/j5/appearance/reset', {method:'POST', headers:{'Content-Type':'application/json'}, body:'{}'});
  await avReload();
  document.querySelectorAll('[data-av-modal]').forEach(e=>e.remove());
  openAppearance();
  toast('appearance reset');
}
async function avBoot(){ try { await avReload(); } catch (e) {} }
if (document.readyState === 'loading')
  document.addEventListener('DOMContentLoaded', function(){ setTimeout(avBoot, 150); });
else setTimeout(avBoot, 150);
"""


def injection() -> str:
    import json as _json
    return ("\n" + _json.dumps(ALIAS_CSS).join(["<script>window.J5_ALIAS_CSS = ", ";</script>\n"])
            + "<script>\n(function(){var s=document.createElement('style');s.id='j5-alias-css';"
              "s.textContent=window.J5_ALIAS_CSS;document.head.appendChild(s);})();\n</script>\n"
            + "<script>\n" + APPEARANCE_JS + "\n</script>\n")
