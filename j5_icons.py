"""
j5_icons.py — plain stroke icons for the JMAK5 Termux UI
=======================================================

The chrome used to be emoji.  JMAK5 Termux draws a 24×24 stroke SVG instead —
the same icon set the JMAK5 desktop app uses — and a pass over the rendered page
replaces any emoji left in the DOM with the matching icon.  Inputs, options,
code and pre blocks are never touched (an <option>'s text IS its value).
"""
from __future__ import annotations

_JS = r"""
const ICON_PATHS = {
  user: '<circle cx="12" cy="8" r="4"/><path d="M4.5 20.5a7.5 7.5 0 0 1 15 0"/>',
  activity: '<path d="M3 12h4l3 8 4-16 3 8h4"/>',
  book: '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5z"/><path d="M4 20.5A2.5 2.5 0 0 1 6.5 18H20v3H6.5"/>',
  gear: '<circle cx="12" cy="12" r="3.2"/><path d="M19.4 15a1.6 1.6 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.6 1.6 0 0 0-1.8-.3 1.6 1.6 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1A1.6 1.6 0 0 0 9 19.4a1.6 1.6 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.6 1.6 0 0 0 .3-1.8 1.6 1.6 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1A1.6 1.6 0 0 0 4.6 9a1.6 1.6 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.6 1.6 0 0 0 1.8.3H9a1.6 1.6 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.6 1.6 0 0 0 1 1.5 1.6 1.6 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.6 1.6 0 0 0-.3 1.8V9a1.6 1.6 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.6 1.6 0 0 0-1.5 1z"/>',
  skills: '<rect x="3" y="3" width="8" height="8" rx="2"/><rect x="13" y="3" width="8" height="8" rx="2"/><rect x="3" y="13" width="8" height="8" rx="2"/><path d="M17 13v8M13 17h8"/>',
  calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M8 3v4M16 3v4M3 10h18"/>',
  bulb: '<path d="M9 18h6M10 21h4"/><path d="M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z"/>',
  agents: '<rect x="4" y="8" width="16" height="12" rx="3"/><path d="M12 4v4M9.2 14h.01M14.8 14h.01M9.5 17.4h5"/>',
  branch: '<circle cx="6" cy="5" r="2.5"/><circle cx="6" cy="19" r="2.5"/><circle cx="18" cy="12" r="2.5"/><path d="M6 7.5v9M8.5 5.5H13a3 3 0 0 1 3 3v1"/>',
  brain: '<path d="M9.5 4a3 3 0 0 0-3 3 3 3 0 0 0-1 5.8V16a3 3 0 0 0 4.5 2.6"/><path d="M14.5 4a3 3 0 0 1 3 3 3 3 0 0 1 1 5.8V16a3 3 0 0 1-4.5 2.6"/><path d="M12 4v16"/>',
  monitor: '<rect x="2.5" y="4" width="19" height="13" rx="2"/><path d="M8 21h8M12 17v4"/>',
  shield: '<path d="M12 3l7.5 3v6c0 4.5-3.1 7.9-7.5 9-4.4-1.1-7.5-4.5-7.5-9V6z"/><path d="M9.2 12.2l2 2 3.6-3.8"/>',
  globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.6 3.8 5.7 3.8 9S14.5 18.4 12 21c-2.5-2.6-3.8-5.7-3.8-9S9.5 5.6 12 3z"/>',
  terminal: '<rect x="2.5" y="4" width="19" height="16" rx="2"/><path d="M7 10l2.5 2.5L7 15M12.5 15H17"/>',
  folder: '<path d="M3 7.5A2 2 0 0 1 5 5.5h4l2 2.5h6a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
  history: '<path d="M3.5 12a8.5 8.5 0 1 0 2.6-6.1"/><path d="M3 4v5h5"/><path d="M12 8v4.5l3 1.8"/>',
  chart: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
  trash:     '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
  save:      '<path d="M5 3h11l3 3v15H5z"/><path d="M8 3v6h7V3M8 14h8v6H8z"/>',
  lock:      '<rect x="4.5" y="10.5" width="15" height="10" rx="2"/><path d="M8 10.5V7.5a4 4 0 0 1 8 0v3"/>',
  unlock:    '<rect x="4.5" y="10.5" width="15" height="10" rx="2"/><path d="M8 10.5V7.5a4 4 0 0 1 7.5-1.5"/>',
  plus:      '<path d="M12 5v14M5 12h14"/>',
  sliders:   '<path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/>',
  edit:      '<path d="M4 20h4l10.5-10.5a2.1 2.1 0 0 0-3-3L5 17z"/><path d="M14.5 6.5l3 3"/>',
  mic:       '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21M9 21h6"/>',
  clip:      '<path d="M20 11.5l-8.2 8.2a5 5 0 0 1-7-7l8.5-8.5a3.4 3.4 0 0 1 4.8 4.8l-8.3 8.3a1.9 1.9 0 0 1-2.7-2.7l7.6-7.6"/>',
  stop:      '<rect x="6" y="6" width="12" height="12" rx="2.5"/>',
  wrench:    '<path d="M14.5 6.5a3.9 3.9 0 0 0 5 5L21 13l-8 8-2-2 1.5-1.5a3.9 3.9 0 0 0-5-5L5 11l2-2z"/>',
  mask:      '<path d="M3 7c3-1.5 6-2 9-2s6 .5 9 2v4c0 4-3.5 7-6 8-1.6.6-4.4.6-6 0C6.5 18 3 15 3 11z"/><path d="M8.5 11h.01M15.5 11h.01M9 15c1.8 1 4.2 1 6 0"/>',
  infinity:  '<path d="M7 9c-2 0-3.5 1.3-3.5 3S5 15 7 15c3 0 5-6 10-6 2 0 3.5 1.3 3.5 3S19 15 17 15c-5 0-7-6-10-6z"/>',
  flame:     '<path d="M12 3c2.8 3.7 5 5.8 5 8.8A5 5 0 0 1 7 11.8C7 9.6 8.3 7.6 12 3z"/>',
  sun:       '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.2 4.2l1.4 1.4M18.4 18.4l1.4 1.4M2 12h2M20 12h2M4.2 19.8l1.4-1.4M18.4 5.6l1.4-1.4"/>',
  warn:      '<path d="M12 4l9 16H3z"/><path d="M12 10v4M12 17h.01"/>',
  target:    '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3.4"/>',
  bell: '<path d="M18 9a6 6 0 1 0-12 0c0 5-2 6-2 6h16s-2-1-2-6"/><path d="M10.5 20a2 2 0 0 0 3 0"/>',
  moon: '<path d="M20.5 14.3A8.5 8.5 0 0 1 9.7 3.5 8.5 8.5 0 1 0 20.5 14.3z"/>',
  volume: '<path d="M11 5L6.5 9H3v6h3.5L11 19z"/><path d="M15.5 9.2a4 4 0 0 1 0 5.6"/><path d="M18.2 6.6a7.6 7.6 0 0 1 0 10.8"/>',
  volume_off: '<path d="M11 5L6.5 9H3v6h3.5L11 19z"/><path d="M16 10l4 4M20 10l-4 4"/>',
  download: '<path d="M12 4v10M8 10.5l4 4 4-4"/><path d="M4.5 19.5h15"/>',
  refresh: '<path d="M20 12a8 8 0 1 1-2.4-5.7"/><path d="M20 4v4.5h-4.5"/>',
  search: '<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/>',
  pause: '<rect x="7" y="5" width="3.5" height="14" rx="1.2"/><rect x="13.5" y="5" width="3.5" height="14" rx="1.2"/>',
  menu: '<path d="M4 7h16M4 12h16M4 17h16"/>',
  file: '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4"/>',
  key: '<circle cx="8" cy="15" r="4"/><path d="M11 12l8-8M16 4l3 3M13.5 6.5l2.5 2.5"/>',
  rocket: '<path d="M14 4c4 1 6 3 6 6-2 4-5 6-8 7l-3-3c1-3 3-6 5-10z"/><path d="M8 15l-3 3M6 12l-2 1 1-3"/>',
  plug: '<path d="M9 3v5M15 3v5"/><path d="M6 8h12v3a6 6 0 0 1-12 0z"/><path d="M12 17v4"/>',
  check: '<path d="M4.5 12.5l5 5 10-10"/>'
};
/* JMAK5: the chrome used to be full of emoji (🗑 ✏ 💾 🎙 …).  This pass swaps any
   emoji left in the rendered UI for the matching stroke icon, so the app reads
   like a native Mac app.  It never touches inputs, options, code or pre — an
   <option>'s text IS its value. */
const EMOJI_ICON = {
  '🗑':'trash', '✏':'edit', '✏️':'edit', '📝':'edit', '💾':'save', '🎙':'mic', '🎤':'mic',
  '📎':'clip', '🛑':'stop', '🔔':'bell', '⚙':'gear', '⚙️':'gear', '🔧':'wrench',
  '🧠':'bulb', '📁':'folder', '🤖':'agents', '🌐':'globe', '📊':'chart', '📚':'book',
  '🛡':'shield', '🎭':'mask', '♾':'infinity', '🔥':'flame', '👤':'user', '☀':'sun',
  '⚠':'warn', '🎯':'target', '⏪':'history', '🖥':'monitor', '💻':'terminal',
  '🔎':'search', '📥':'download', '↻':'refresh', '＋':'plus', '+':'plus',
  '📓':'book', '📜':'history', '📄':'file', '📋':'clip', '📂':'folder', '🗂':'folder',
  '🗄':'save', '📅':'calendar', '📈':'chart', '🕘':'history', '🔊':'volume',
  '🔈':'volume_off', '🔇':'volume_off', '🩺':'activity', '⚡':'activity',
  '💡':'bulb', '💥':'flame', '🔒':'lock', '🔓':'unlock', '🔐':'lock', '🔑':'key',
  '🔌':'plug', '🚀':'rocket', '🌙':'moon', '⏸':'pause', '⏹':'stop', '☰':'menu',
  '🧹':'trash', '🧑':'user', '🦙':'brain', '🤝':'agents', '🎒':'folder',
  '➕':'plus', '✅':'check', '✎':'edit'
};
const EMOJI_RX = new RegExp('(' + Object.keys(EMOJI_ICON)
  .filter(k => k.length > 1 || k.codePointAt(0) > 0x2000)
  .map(k => k.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|') + ')', 'gu');
const NO_ICON_SEL = 'select,option,textarea,input,script,style,code,pre,.no-icons';
function iconifyEmoji(root){
  root = root || document.body;
  if (!root || !EMOJI_RX) return 0;
  let n = 0;
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
    acceptNode: function(node){
      if (!node.nodeValue || !EMOJI_RX.test(node.nodeValue)) return NodeFilter.FILTER_REJECT;
      EMOJI_RX.lastIndex = 0;
      const el = node.parentElement;
      if (!el || el.closest(NO_ICON_SEL)) return NodeFilter.FILTER_REJECT;
      return NodeFilter.FILTER_ACCEPT;
    }
  });
  const hits = [];
  while (walker.nextNode()) hits.push(walker.currentNode);
  hits.forEach(function(node){
    const frag = document.createDocumentFragment();
    let last = 0, txt = node.nodeValue;
    EMOJI_RX.lastIndex = 0;
    let mt;
    while ((mt = EMOJI_RX.exec(txt)) !== null){
      const name = EMOJI_ICON[mt[0]];
      if (!name) continue;
      if (mt.index > last) frag.appendChild(document.createTextNode(txt.slice(last, mt.index)));
      const span = document.createElement('span');
      span.className = 'ic-wrap';
      span.innerHTML = ic(name, 15);
      frag.appendChild(span);
      last = mt.index + mt[0].length;
      n++;
    }
    if (last < txt.length) frag.appendChild(document.createTextNode(txt.slice(last)));
    if (node.parentNode) node.parentNode.replaceChild(frag, node);
  });
  return n;
}
function iconifyWatch(){
  try { iconifyEmoji(document.body); } catch (e) {}
  let t = null;
  const mo = new MutationObserver(function(){
    if (t) clearTimeout(t);
    t = setTimeout(function(){ try { iconifyEmoji(document.body); } catch (e) {} }, 60);
  });
  mo.observe(document.body, {childList: true, subtree: true});
}

function ic(name, size){
  const n = size || 16;
  return '<svg class="ic-svg" width="'+n+'" height="'+n+'" viewBox="0 0 24 24" '
    + 'fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" '
    + 'stroke-linejoin="round" aria-hidden="true">' + (ICON_PATHS[name] || '') + '</svg>';
}
function j5IconsBoot(){
  try { iconifyWatch(); } catch (e) {}
  try { iconifyEmoji(document.body); } catch (e) {}
}
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', function(){ setTimeout(j5IconsBoot, 200); });
} else setTimeout(j5IconsBoot, 200);
"""


def injection() -> str:
    return "\n<script>\n" + _JS + "\n</script>\n"
