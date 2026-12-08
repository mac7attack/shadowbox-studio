const $ = id => document.getElementById(id);
const FIELDS = ['desc','text','font','style','textPos','lineHeight','winShape','winW','winH','winY','stepped','layers','size'];
const DEF = {topBorder:0.9, borderStep:0.1, minStroke:0.06, minGap:0.06, paper:0.01, spacer:0.0625, numHeight:0.35, numClear:0.15, numInset:0.25, winOverlap:0.25, winBorder:0.5, winStep:0.125, corner:'bottom-right'};
const LABELS = {topBorder:'Top frame width', borderStep:'Frame step per layer', minStroke:'Min stroke', minGap:'Min gap', paper:'Paper thickness', spacer:'Spacer thickness', numHeight:'Number height', numClear:'Number clearance', numInset:'Number inset', winOverlap:'Photo overlap', winBorder:'Window border', winStep:'Window step'};
let st = {...DEF}, sizes = [{name:'8x8x1', W:8, H:8, depth:1}, {name:'8x10x1 portrait', W:8, H:10, depth:1}, {name:'8x10x1 landscape', W:10, H:8, depth:1}];
let scene = null, history = [], result = null, photoUrl = '', ctl = null, sample = null, downloads = null, store = null;
for (let n = 3; n <= 8; n++) $('layers').add(new Option(n, n)); $('layers').value = 5;
CORNERS.forEach(c => $('corner').add(new Option(c, c)));
function fillSizes(keep) { $('size').replaceChildren(...sizes.map(s => new Option(s.name, s.name))); if (sizes.some(s => s.name === keep)) $('size').value = keep; }
function fillSettings() { $('settings').replaceChildren(...Object.keys(LABELS).map(k => { const d = document.createElement('div'), l = document.createElement('label'), i = document.createElement('input');
  l.textContent = LABELS[k] + ' (in)'; l.htmlFor = 's_'+k; i.id = 's_'+k; i.type = 'number'; i.step = '0.005'; i.value = st[k];
  i.onchange = () => { const v = parseFloat(i.value); st[k] = v > 0 || (v === 0 && k.endsWith('Step')) ? v : DEF[k]; i.value = st[k]; persist(); render(); }; d.append(l, i); return d; })); $('corner').value = st.corner; }
function applySaved(d) { if (!d) return; if (d.st) st = {...DEF, ...d.st}; if (Array.isArray(d.custom)) d.custom.forEach(c => { if (!sizes.some(s => s.name === c.name)) sizes.push(c); }); fillSizes($('size').value); fillSettings(); render(); }
async function persist() { const d = {st, custom: sizes.slice(3)};
  try { localStorage.setItem('sbx', JSON.stringify(d)); } catch (e) {}
  if (store) try { await store.set(d); $('saved').textContent = 'Settings saved.'; } catch (e) { $('saved').textContent = 'Could not save settings online; kept on this device if possible.'; } }
function cfg() { const s = sizes.find(x => x.name === $('size').value) || sizes[0], v = id => $(id).value, n = (id, d) => Number.isFinite(parseFloat(v(id))) ? parseFloat(v(id)) : d;
  return {W:s.W, H:s.H, depth:s.depth, size:s.name, layers:+v('layers'), text:v('text'), font:v('font'), style:v('style'), textPos:v('textPos'), lineHeight:Math.max(0.3, n('lineHeight', 1.2)), winShape:v('winShape'), winW:Math.max(0.5, n('winW', 3.5)), winH:Math.max(0.5, n('winH', 4.5)), winY:n('winY', 0), stepped:$('stepped').checked}; }
const NS = 'http://www.w3.org/2000/svg';
function svgEl(markup) { return new DOMParser().parseFromString(markup, 'image/svg+xml').documentElement; }
function stackMarkup(r) { let s = `<defs><filter id="sh" x="-20%" y="-20%" width="140%" height="140%"><feDropShadow dx="0.03" dy="0.05" stdDeviation="0.05" flood-opacity="0.45"/></filter></defs>`;
  r.layers.forEach(l => { s += `<g filter="url(#sh)">${layerPath(l)}</g>`;
    if (l.n === 1 && r.win) { const x = r.win.x-st.winOverlap, y = r.win.y-st.winOverlap, w = r.win.w+2*st.winOverlap, h = r.win.h+2*st.winOverlap;
      if (r.round) s += `<clipPath id="pc"><ellipse cx="${x+w/2}" cy="${y+h/2}" rx="${w/2}" ry="${h/2}"/></clipPath>`;
      s += `<g ${r.round ? 'clip-path="url(#pc)"' : ''}>` + (photoUrl ? `<image href="${photoUrl}" x="${x}" y="${y}" width="${w}" height="${h}" preserveAspectRatio="xMidYMid slice"/>` : `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="#b9a58c"/><text x="${r.W/2}" y="${r.win.y+r.win.h/2}" font-size="0.35" text-anchor="middle" fill="#2b2118">PHOTO</text>`) + `</g>`; } });
  if ($('showzone').checked) { const b = r.zone.box; s += `<rect x="${b.x}" y="${b.y}" width="${b.w}" height="${b.h}" fill="none" stroke="#ff00aa" stroke-width="0.04" stroke-dasharray="0.1 0.06"/>`; }
  return `<svg xmlns="${NS}" viewBox="-0.1 -0.1 ${r.W+0.2} ${r.H+0.2}" role="img" aria-label="Stacked preview">${s}</svg>`; }
function list(items, cls) { const u = document.createElement('ul'); u.className = cls; items.forEach(t => { const li = document.createElement('li'); li.textContent = t; u.append(li); }); return u; }
let timer;
function later() { clearTimeout(timer); $('spell').checked = false; gate(); timer = setTimeout(render, 350); }
function render() {
  clearTimeout(timer);
  $('winopts').hidden = $('winShape').value === 'none';
  $('winH').disabled = ['square','circle'].includes($('winShape').value);
  try { result = build(cfg(), scene, st); } catch (e) { console.error(e); result = null; $('checks').textContent = 'Could not build this design: ' + e.message; gate(); return; }
  const r = result;
  $('stack').replaceChildren(svgEl(stackMarkup(r)));
  const ok = document.createElement('p'); ok.textContent = r.errors.length ? 'Fix these before export:' : 'All required checks passed.'; if (r.errors.length) ok.className = 'bad';
  $('checks').replaceChildren(ok, list(r.errors, 'bad'), list(r.warnings, 'warn'), list(r.info, 'mute'));
  $('thumbs').replaceChildren(...r.layers.map(l => { const f = document.createElement('figure'), c = document.createElement('figcaption'), t = document.createElement('span'), col = document.createElement('input'), b = document.createElement('button');
    f.append(svgEl(`<svg xmlns="${NS}" viewBox="0 0 ${r.W} ${r.H}">${layerPath(l)}</svg>`));
    t.textContent = `Layer ${l.n}${l.color ? ' · ' + l.color : ''}`; col.type = 'color'; col.value = l.hex; col.setAttribute('aria-label', 'Color of layer ' + l.n);
    col.onchange = () => { scene = scene || {layers:[]}; let m = scene.layers.find(x => +x.layer === l.n); if (!m) scene.layers.push(m = {layer:l.n, shapes:[]}); m.hex = col.value; m.colorName = ''; render(); };
    b.textContent = 'SVG'; b.onclick = () => save(`layer-${l.n}.svg`, layerSvg(result, l)); b.disabled = !ready(); b.className = 'dl';
    c.append(col, t, b); f.append(c); return f; }));
  $('spellrow').hidden = !r.txt; $('spelltext').textContent = r.txt ? 'Spelling is correct: ' + r.txt.lines.map(s => `"${s}"`).join(' / ') : '';
  gate();
}
const ready = () => !!result && !result.errors.length && (!result.txt || $('spell').checked);
function gate() { const no = !ready(); $('zip').disabled = $('comb').disabled = no; document.querySelectorAll('.dl').forEach(b => b.disabled = no); }
async function save(filename, data) {
  if (!downloads) { $('exp').textContent = 'Downloads are not available in this view. Open the app in Claude on your computer.'; return; }
  try { await downloads.save({filename, data}); $('exp').textContent = 'Saved ' + filename; }
  catch (e) { $('exp').textContent = e.code === 'declined' ? 'Download cancelled.' : 'Could not save: ' + (e.code || e.message); }
}
function zipStore(files) {
  const T = Array.from({length:256}, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1; return n >>> 0; });
  const crc = b => { let c = ~0; for (const x of b) c = T[(c ^ x) & 255] ^ (c >>> 8); return ~c >>> 0; };
  const enc = new TextEncoder(), parts = [], cen = []; let off = 0;
  const hdr = (n, f) => { const b = new Uint8Array(n), d = new DataView(b.buffer); f((o, v) => d.setUint16(o, v, true), (o, v) => d.setUint32(o, v, true)); return b; };
  files.forEach(([name, text]) => { const nm = enc.encode(name), data = enc.encode(text), c = crc(data);
    const l = hdr(30, (s, i) => { i(0, 0x04034b50); s(4, 20); s(6, 0x800); s(12, 33); i(14, c); i(18, data.length); i(22, data.length); s(26, nm.length); });
    cen.push(hdr(46, (s, i) => { i(0, 0x02014b50); s(4, 20); s(6, 20); s(8, 0x800); s(14, 33); i(16, c); i(20, data.length); i(24, data.length); s(28, nm.length); i(42, off); }), nm);
    parts.push(l, nm, data); off += 30 + nm.length + data.length; });
  const size = cen.reduce((a, b) => a + b.length, 0);
  return new Blob([...parts, ...cen, hdr(22, (s, i) => { i(0, 0x06054b50); s(8, files.length); s(10, files.length); i(12, size); i(16, off); })], {type:'application/zip'});
}
const designData = () => JSON.stringify({version:1, fields:Object.fromEntries(FIELDS.map(f => [f, f === 'stepped' ? $(f).checked : $(f).value])), sizeDef: sizes.find(s => s.name === $('size').value), settings:st, scene}, null, 2);
function checkSvg(r) { const b = r.zone.box; return svgDoc(r.W, r.H, r.layers.map(l => layerPath(l)).join('') + `<rect x="${b.x}" y="${b.y}" width="${b.w}" height="${b.h}" fill="none" stroke="#ff00aa" stroke-width="0.04"/>`); }
function notes(r) { const c = cfg(); return `# Shadow box design: ${scene && scene.title || 'Untitled'}\n\nBox: ${c.size}. Material: 65 lb cardstock. Machine: Cricut Maker 5.\n\n## Design Space\n- Upload each layer SVG, or combined.svg.\n- Set each layer to ${r.W} in wide x ${r.H} in tall.\n- preview.svg and check.svg are for viewing only; do not cut them.\n- combined.svg: confirm the pink square is 1 in, then delete it.\n\n## Layers (back to front)\n${r.layers.map(l => `- Layer ${l.n}: ${l.color || l.hex}${l.n === r.N ? ' (top, no number)' : ''}`).join('\n')}\n\n## Assembly\n- Numbers are in the ${r.zone.corner} corner.\n- Add ${st.spacer} in spacers between layers.\n${r.win ? '- Tape the photo to the front of layer 1, behind the window. Keep tape clear of the number until assembled.\n' : ''}${r.info.map(i => '- ' + i).join('\n')}\n${r.warnings.map(i => '- Warning: ' + i).join('\n')}\n`; }
$('zip').onclick = () => { const r = result; save('shadowbox-design.zip', zipStore([...r.layers.map(l => [`layer-${l.n}.svg`, layerSvg(r, l)]), ['combined.svg', combinedSvg(r)], ['preview.svg', svgDoc(r.W, r.H, r.layers.map(l => layerPath(l)).join(''))], ['check.svg', checkSvg(r)], ['notes.md', notes(r)], ['design.json', designData()]])); };
$('comb').onclick = () => save('combined.svg', combinedSvg(result));
$('json').onclick = () => save('design.json', designData());
$('load').onchange = async e => { const f = e.target.files[0]; if (!f) return; try { const d = JSON.parse(await f.text());
  if (d.sizeDef && d.sizeDef.W > 0 && !sizes.some(s => s.name === d.sizeDef.name)) { sizes.push(d.sizeDef); fillSizes(); }
  FIELDS.forEach(k => { if (d.fields && k in d.fields) k === 'stepped' ? $(k).checked = !!d.fields[k] : $(k).value = d.fields[k]; });
  st = {...DEF, ...d.settings}; scene = d.scene && Array.isArray(d.scene.layers) ? d.scene : null; fillSettings(); $('spell').checked = false; $('revise').disabled = !scene || !sample; render(); $('exp').textContent = 'Design opened.';
  } catch (x) { $('exp').textContent = 'That file is not a saved design.'; } e.target.value = ''; };
$('calib').onclick = () => { let m = rect(0, 0, 6, 5);
  m = diff(m, rect(0.4, 0.4, 1, 1));
  [0.03,0.045,0.06,0.08,0.1].forEach((w, i) => { const x = 1.8+i*0.5; m = diff(m, rect(x, 0.4, 0.4, 1)); m = union(m, rect(x+0.2-w/2, 0.35, w, 1.1)); m = diff(m, rect(x+0.2, 1.7, w, 0.6)); });
  const t = glyphShape(FONTS.script, 'Happy Holidays', 0.8), b = bounds(t); m = diff(m, move(t, 0.4-b.x, 2.7-b.y));
  const k = st.numHeight/bounds(glyphShape(FONTS.stencil, '0', 1)).h;
  [1,2,3,4,5,6,7,8].forEach((n, i) => { const g = glyphShape(FONTS.stencil, String(n), k), q = bounds(g); m = diff(m, move(g, 0.4+i*0.55-q.x, 4.2-q.y)); });
  m = connect(m, st.minStroke, []).mat; save('test-cut-6x5.svg', svgDoc(6, 5, layerPath({mat:m, hex:'#33566f'}))); };
function prompt(change) { const c = cfg(), r = result;
  const keep = [r.txt ? `Text is added by the app between x ${(r.txt.box.x/c.W*100).toFixed(0)}-${(r.txt.box.x2/c.W*100).toFixed(0)} and y ${(r.txt.box.y/c.H*100).toFixed(0)}-${(r.txt.box.y2/c.H*100).toFixed(0)} on layer ${c.layers}. Keep scene shapes mostly out of that area. Do not draw any letters.` : 'Do not draw any letters.',
    r.win ? `A photo window is cut at x ${(r.win.x/c.W*100).toFixed(0)}-${(r.win.x2/c.W*100).toFixed(0)}, y ${(r.win.y/c.H*100).toFixed(0)}-${(r.win.y2/c.H*100).toFixed(0)}. Compose the scene around it.` : ''].join(' ');
  return `You design layered cardstock shadow box art. Box face ${c.W} x ${c.H} inches, ${c.layers} layers. Layer 1 is the solid back (sky or background; give it a color, no shapes). Layer ${c.layers} is the front. Each layer from 2 up is one color and already has a rectangular frame (about ${(st.topBorder/c.W*100).toFixed(0)}-${((st.topBorder+(c.layers-2)*st.borderStep)/c.W*100).toFixed(0)}% of the width thick, thicker toward the back). Add shapes that grow out of that frame so each layer stays one piece: front layers hold low foreground and edge elements, back layers rise higher so they stay visible. Anything floating should be attached with a ground, trunk or line, or be a hole (cut:true).
Coordinates: x is 0-100 percent of width, y is 0-100 percent of height with 0 at top. Sizes (r, w, h, rx, ry, width) are percent of WIDTH. Shapes:
ground{points:[[x,y],...]} (smooth hill line, filled to the bottom); polygon{points,smooth?}; line{points,width,smooth?}; circle{x,y,r}; ellipse{x,y,rx,ry}; rect{x,y,w,h} (x,y top-left); pine{x,y,w,h,tiers?} (tiers 3-7, default 4) tree{x,y,w,h} cabin{x,y,w,h} (x,y = bottom center); snowman{x,y,h}; star{x,y,r,n?}; snowflake{x,y,r,detail?} (detail 1-3, default 2; r at least 4); holly{x,y,w} (x,y = where the leaves meet); scallops{x,y,w,r} (x,y = top-left of a strip that hangs down with a scalloped edge); stipple{x,y,w,h,n?,rmin?,rmax?,seed?} (random dots in a box, x,y top-left; use with "cut":true for snow, stars or sparkle); heart{x,y,r}; moon{x,y,r}; cloud{x,y,w}.
Add "cut":true to remove a shape from what is already on that layer. Shapes apply in order. Make details at least 1.5 percent wide.
Quality: use 4 to 10 shapes per layer, not 1 or 2. Give every layer its own silhouette that overlaps the layer behind it. Use smooth:true polygons and 6 or more points on hills and curves instead of straight corners. Mix large shapes with small accents (stars, dots, snowflakes, holly). Vary the size and tilt of repeated items and do not space them evenly. Frame the scene with a border or edge detail and fill empty space so nothing feels unfinished. Original artwork only: no copyrighted characters or logos.
${keep}
Reply with only JSON: {"title":string,"layers":[{"layer":1,"colorName":string,"hex":"#rrggbb","shapes":[]}, ... one entry per layer]}
Scene requested: ${c.desc || $('desc').value}
${change ? 'Current design JSON: ' + JSON.stringify(scene) + '\nApply this change and return the full updated JSON: ' + change : ''}`; }
async function ask(change) {
  if (!sample) { $('status').textContent = 'Claude is not available in this view.'; return; }
  if (!$('desc').value.trim()) { $('status').textContent = 'Describe the scene first.'; return; }
  render(); if (!result) return;
  ctl = new AbortController(); $('gen').disabled = $('revise').disabled = true; $('stop').hidden = false; $('status').textContent = 'Designing layers… this can take a minute or two.';
  try { const d = await sample.json(prompt(change), {modelTier:'complex', signal:ctl.signal, cache:false});
    if (!d || !Array.isArray(d.layers)) throw {code:'invalid_json'};
    history.push(scene); scene = d; $('undo').disabled = false; $('spell').checked = false; render(); $('status').textContent = 'Done: ' + (d.title || 'new design'); if (change) $('change').value = '';
  } catch (e) { $('status').textContent = ({cancelled:'Stopped.', not_granted:'Claude access was not allowed for this app.', rate_limited:'Usage limit reached. Try again later.', invalid_json:'Claude\'s answer was incomplete. Try again, or ask for a simpler scene.'})[e.code] || 'Something went wrong (' + (e.code || e.message) + '). Try again.'; }
  $('gen').disabled = false; $('revise').disabled = !scene; $('stop').hidden = true;
}
$('gen').onclick = () => ask(); $('revise').onclick = () => { if ($('change').value.trim()) ask($('change').value.trim()); }; $('stop').onclick = () => ctl && ctl.abort();
$('plain').onclick = () => { history.push(scene); scene = null; $('undo').disabled = false; $('revise').disabled = true; render(); };
$('undo').onclick = () => { scene = history.pop() || null; $('undo').disabled = !history.length; $('revise').disabled = !scene || !sample; render(); };
FIELDS.filter(f => f !== 'desc').forEach(f => $(f).addEventListener('input', later));
$('spell').onchange = gate; $('showzone').onchange = render; $('corner').onchange = () => { st.corner = $('corner').value; persist(); render(); };
$('photo').onchange = e => { const f = e.target.files[0]; if (!f) return; const rd = new FileReader(); rd.onload = () => { photoUrl = rd.result; render(); }; rd.readAsDataURL(f); };
$('help').onclick = () => $('helpbox').hidden = !$('helpbox').hidden;
$('addsize').onclick = () => { const W = +$('nw').value, H = +$('nh').value, depth = +$('nd').value; if (!(W >= 4 && H >= 4 && depth > 0 && W <= 11.5 && H <= 11.5)) { $('saved').textContent = 'Enter width and height from 4 to 11.5 in, and a depth.'; return; }
  const name = `${W}x${H}x${depth}`; if (!sizes.some(s => s.name === name)) sizes.push({name, W, H, depth}); fillSizes(name); persist(); render(); };
fillSizes(); fillSettings();
try { applySaved(JSON.parse(localStorage.getItem('sbx'))); } catch (e) {}
render();
(async () => { if (!window.claude) return;
  window.claude.use('sample').then(s => { sample = s; if (!s) $('status').textContent = 'Claude is not available in this view.'; $('revise').disabled = !s || !scene; });
  window.claude.use('downloads').then(d => downloads = d);
  window.claude.use('desktop').then(async d => { if (d && d.install && await d.install.state() === 'available') { $('install').hidden = false; $('install').onclick = () => d.install.request(); } }).catch(() => {});
  try { const [db, user] = await Promise.all([window.claude.use('db'), window.claude.use('user')]); if (db && user) { store = db.doc('data/users/' + await user.id() + '/settings'); const snap = await store.get(); if (snap && snap.exists) applySaved(typeof snap.data === 'function' ? snap.data() : snap.data); } } catch (e) { console.warn(e); }
})();
