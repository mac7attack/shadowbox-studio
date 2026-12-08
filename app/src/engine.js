/* Shadowbox engine: units are inches. Requires ClipperLib, opentype, FONTS (name -> opentype.Font) */
const S = 10000, CL = ClipperLib;
const P = pts => pts.map(p => ({X: Math.round(p[0]*S), Y: Math.round(p[1]*S)}));
function bool(op, a, b, fa = CL.PolyFillType.pftNonZero) {
  const c = new CL.Clipper(), out = new CL.Paths();
  if (a.length) c.AddPaths(a, CL.PolyType.ptSubject, true);
  if (b && b.length) c.AddPaths(b, CL.PolyType.ptClip, true);
  c.Execute(op, out, fa, CL.PolyFillType.pftNonZero); return out;
}
const union = (...s) => bool(CL.ClipType.ctUnion, [].concat(...s));
const diff = (a, b) => bool(CL.ClipType.ctDifference, a, b);
const inter = (a, b) => bool(CL.ClipType.ctIntersection, a, b);
function offset(paths, d, open) {
  const co = new CL.ClipperOffset(2, 0.002*S), out = new CL.Paths();
  co.AddPaths(paths, CL.JoinType.jtRound, open ? CL.EndType.etOpenRound : CL.EndType.etClosedPolygon);
  co.Execute(out, d*S); return out;
}
const area = p => Math.abs(p.reduce((s, c) => s + CL.Clipper.Area(c), 0)) / (S*S);
const rect = (x, y, w, h) => [P([[x,y],[x+w,y],[x+w,y+h],[x,y+h]])];
const ellipse = (x, y, rx, ry, n = 96) => [P(Array.from({length:n}, (_, i) => [x+rx*Math.cos(2*Math.PI*i/n), y+ry*Math.sin(2*Math.PI*i/n)]))];
const poly = pts => union(bool(CL.ClipType.ctUnion, [P(pts)], [], CL.PolyFillType.pftEvenOdd));
function bounds(p) { let a=1e9,b=1e9,c=-1e9,d=-1e9; p.forEach(q=>q.forEach(v=>{a=Math.min(a,v.X);b=Math.min(b,v.Y);c=Math.max(c,v.X);d=Math.max(d,v.Y)})); return {x:a/S,y:b/S,x2:c/S,y2:d/S,w:(c-a)/S,h:(d-b)/S}; }
const overlaps = (a, b) => a.x < b.x2 && b.x < a.x2 && a.y < b.y2 && b.y < a.y2;
function components(paths) {
  const c = new CL.Clipper(), tree = new CL.PolyTree();
  if (!paths.length) return [];
  c.AddPaths(paths, CL.PolyType.ptSubject, true);
  c.Execute(CL.ClipType.ctUnion, tree, CL.PolyFillType.pftNonZero, CL.PolyFillType.pftNonZero);
  const out = [];
  (function walk(n) { n.Childs().forEach(ch => { if (!ch.IsHole()) out.push([ch.Contour(), ...ch.Childs().map(h => h.Contour())]); walk(ch); }); })(tree);
  return out.sort((a, b) => area(b) - area(a));
}
function densify(contours, step = 0.04) {
  const out = [];
  contours.forEach(c => c.forEach((a, i) => { const b = c[(i+1)%c.length], n = Math.max(1, Math.ceil(Math.hypot(b.X-a.X, b.Y-a.Y)/(step*S)));
    for (let k = 0; k < n; k++) out.push([(a.X+(b.X-a.X)*k/n)/S, (a.Y+(b.Y-a.Y)*k/n)/S]); }));
  return out;
}
/* join floating pieces to the largest piece with the shortest possible bridge */
function connect(mat, width, avoid) {
  let bridges = 0;
  for (let guard = 0; guard < 25; guard++) {
    const comps = components(mat);
    const keep = comps.filter((c, i) => i === 0 || area(c) > 0.0008);
    mat = union(...keep);
    if (keep.length < 2) break;
    const main = densify(keep[0]), grid = new Map(), G = 0.25;
    main.forEach(p => { const k = Math.floor(p[0]/G)+','+Math.floor(p[1]/G); (grid.get(k) || grid.set(k, []).get(k)).push(p); });
    const bars = [];
    keep.slice(1).forEach(c => {
      let best = 1e9, A, B;
      densify([c[0]]).forEach(a => {
        const gx = Math.floor(a[0]/G), gy = Math.floor(a[1]/G);
        for (let r = 0; r < 60; r++) {
          if ((r-1)*G > best) break;
          for (let i = -r; i <= r; i++) for (let j = -r; j <= r; j++) {
            if (Math.max(Math.abs(i), Math.abs(j)) !== r) continue;
            (grid.get((gx+i)+','+(gy+j)) || []).forEach(b => { const d = Math.hypot(a[0]-b[0], a[1]-b[1]); if (d < best) { best = d; A = a; B = b; } });
          }
        }
      });
      if (!A) return;
      const ux = (B[0]-A[0])/(best||1), uy = (B[1]-A[1])/(best||1), e = width*0.6;
      const wd = area(c) > 0.5 ? Math.max(width, 0.22) : width;
      bars.push(...offset([P([[A[0]-ux*e, A[1]-uy*e], [B[0]+ux*e, B[1]+uy*e]])], wd/2, true));
      bridges++;
    });
    if (!bars.length) break;
    mat = union(mat, bars);
    if (avoid && avoid.length) mat = diff(mat, avoid);
  }
  return {mat, bridges};
}
function glyphShape(font, str, size) {
  let all = [];
  font.getPaths(str, 0, 0, size).forEach(path => {
    const cs = []; let cur = [], x = 0, y = 0;
    const bez = (f) => { for (let i = 1; i <= 10; i++) cur.push(f(i/10)); };
    path.commands.forEach(c => {
      if (c.type === 'M') { if (cur.length > 2) cs.push(P(cur)); cur = [[c.x, c.y]]; }
      else if (c.type === 'L') cur.push([c.x, c.y]);
      else if (c.type === 'Q') { const x0=x, y0=y; bez(t => { const u=1-t; return [u*u*x0+2*u*t*c.x1+t*t*c.x, u*u*y0+2*u*t*c.y1+t*t*c.y]; }); }
      else if (c.type === 'C') { const x0=x, y0=y; bez(t => { const u=1-t; return [u*u*u*x0+3*u*u*t*c.x1+3*u*t*t*c.x2+t*t*t*c.x, u*u*u*y0+3*u*u*t*c.y1+3*u*t*t*c.y2+t*t*t*c.y]; }); }
      else if (c.type === 'Z') { if (cur.length > 2) cs.push(P(cur)); cur = []; }
      if (c.x !== undefined) { x = c.x; y = c.y; }
    });
    if (cur.length > 2) cs.push(P(cur));
    if (cs.length) all = all.concat(union(cs));
  });
  return union(all);
}
const move = (p, dx, dy) => p.map(c => c.map(v => ({X: v.X+Math.round(dx*S), Y: v.Y+Math.round(dy*S)})));
function layoutText(cfg, W, H, border) {
  const lines = cfg.text.split('\n').map(s => s.trim()).filter(Boolean);
  if (!lines.length) return null;
  const font = FONTS[cfg.font], maxW = W - 2*border - 0.3, maxH = cfg.lineHeight;
  const items = lines.map(l => { const g = glyphShape(font, l, 1), b = bounds(g); if (!g.length) return null;
    const k = Math.min(maxW/b.w, maxH/b.h); return {str: l, size: k, b: bounds(glyphShape(font, l, k))}; }).filter(Boolean);
  const gap = cfg.style === 'raised' ? 0.18 : 0.12;
  const total = items.reduce((s, i) => s + i.b.h, 0) + gap*(items.length-1);
  let y = cfg.textPos === 'top' ? border + 0.2 : cfg.textPos === 'bottom' ? H - border - 0.25 - total : (H-total)/2;
  let shape = [], bars = [];
  items.forEach(i => { const dx = (W - i.b.w)/2 - i.b.x, base = y - i.b.y;
    shape = shape.concat(move(glyphShape(font, i.str, i.size), dx, base));
    bars = bars.concat(rect(border-0.05, base-0.035, W-2*border+0.1, 0.13)); y += i.b.h + gap; });
  shape = union(shape);
  return {shape, bars, box: bounds(union(shape, cfg.style === 'raised' ? [] : offset(shape, 0.2))), minSize: Math.min(...items.map(i => i.b.h)), lines: items.map(i => i.str)};
}
function sceneShape(s, W, H) {
  const u = W/100, num = (v, d) => Number.isFinite(+v) ? +v : d;
  const x = num(s.x, 50)*u, y = num(s.y, 50)*H/100, w = num(s.w, 10)*u, h = num(s.h, 15)*u, r = num(s.r, 5)*u;
  const pts = () => (Array.isArray(s.points) ? s.points.slice(0, 200) : []).map(p => [num(p[0], 0)*u, num(p[1], 0)*H/100]);
  const smooth = (p, closed) => { if (p.length < 3) return p; const out = [], n = p.length, at = i => closed ? p[(i+n)%n] : p[Math.max(0, Math.min(n-1, i))];
    for (let i = 0; i < (closed ? n : n-1); i++) { const a=at(i-1), b=at(i), c=at(i+1), d=at(i+2);
      for (let k = 0; k < 10; k++) { const t=k/10, t2=t*t, t3=t2*t; out.push([0,1].map(j => 0.5*(2*b[j]+(-a[j]+c[j])*t+(2*a[j]-5*b[j]+4*c[j]-d[j])*t2+(-a[j]+3*b[j]-3*c[j]+d[j])*t3))); } }
    if (!closed) out.push(p[n-1]); return out; };
  switch (s.type) {
    case 'ground': { let p = pts().sort((a, b) => a[0]-b[0]); if (p.length < 2) return []; p = smooth(p, false);
      return poly([[-0.1, p[0][1]], ...p, [W+0.1, p[p.length-1][1]], [W+0.1, H+0.1], [-0.1, H+0.1]]); }
    case 'polygon': { const p = pts(); return p.length > 2 ? poly(s.smooth ? smooth(p, true) : p) : []; }
    case 'line': { const p = pts(); return p.length > 1 ? offset([P(s.smooth ? smooth(p, false) : p)], Math.max(0.04, num(s.width, 1.5)*u/2), true) : []; }
    case 'circle': return ellipse(x, y, r, r);
    case 'ellipse': return ellipse(x, y, num(s.rx, 5)*u, num(s.ry, 3)*u);
    case 'rect': return rect(x, y, w, h);
    case 'pine': { const n = Math.max(3, Math.min(7, Math.round(num(s.tiers, 4)))), step = 0.85/n; let a = rect(x-w*0.07, y-h*0.2, w*0.14, h*0.25);
      for (let i = 0; i < n; i++) { const lo = 0.15 + i*step, hi = i === n-1 ? 1 : Math.min(1, lo + step*1.9), k = 1 - 0.7*i/n;
        a = union(a, poly([[x-w*k/2, y-h*lo], [x, y-h*(lo+step*0.28)], [x+w*k/2, y-h*lo], [x, y-h*hi]])); } return a; }
    case 'tree': return union(rect(x-w*0.08, y-h*0.5, w*0.16, h*0.52), ellipse(x, y-h*0.7, w*0.42, h*0.3), ellipse(x-w*0.25, y-h*0.55, w*0.25, h*0.18), ellipse(x+w*0.25, y-h*0.55, w*0.25, h*0.18));
    case 'cabin': { const body = union(rect(x-w/2, y-h*0.6, w, h*0.62), poly([[x-w*0.62, y-h*0.56], [x, y-h], [x+w*0.62, y-h*0.56]]), rect(x+w*0.22, y-h*0.98, w*0.12, h*0.3));
      return diff(body, union(rect(x-w*0.09, y-h*0.32, w*0.18, h*0.27), rect(x-w*0.38, y-h*0.42, w*0.18, h*0.18), rect(x+w*0.2, y-h*0.42, w*0.18, h*0.18))); }
    case 'star': { const n = Math.max(4, Math.min(12, num(s.n, 5))); return poly(Array.from({length: n*2}, (_, i) => { const R = i%2 ? r*0.45 : r, a = Math.PI*i/n - Math.PI/2; return [x+R*Math.cos(a), y+R*Math.sin(a)]; })); }
    case 'snowflake': { const lv = Math.max(1, Math.min(3, Math.round(num(s.detail, 2)))), arms = [];
      for (let i = 0; i < 6; i++) { const a = Math.PI*i/3, c = Math.cos(a), q = Math.sin(a); arms.push(P([[x, y], [x+r*c, y+r*q]]));
        for (let j = 0; j < lv; j++) { const f = 0.34 + 0.22*j, len = r*(0.4 - 0.08*j);
          [-0.9, 0.9].forEach(d => arms.push(P([[x+r*f*c, y+r*f*q], [x+r*f*c+len*Math.cos(a+d), y+r*f*q+len*Math.sin(a+d)]]))); } }
      const hex = poly(Array.from({length: 6}, (_, i) => [x+r*0.16*Math.cos(Math.PI*i/3), y+r*0.16*Math.sin(Math.PI*i/3)]));
      return union(offset(arms, Math.max(0.035, r*0.07), true), hex); }
    case 'scallops': { const n = Math.max(2, Math.ceil(w/(1.7*r))), sp = w/n; let a = rect(x, y-r*2, w, r*2);
      for (let i = 0; i < n; i++) a = union(a, ellipse(x+sp*(i+0.5), y, r, r, 48)); return a; }
    case 'stipple': { const R = rng(s.seed), n = Math.max(3, Math.min(80, Math.round(num(s.n, 20)))), lo = Math.max(0.4, num(s.rmin, 0.8))*u, hi = Math.max(lo, num(s.rmax, 2)*u); let a = [];
      for (let i = 0; i < n; i++) { const rr = lo + R()*(hi-lo); a = a.concat(ellipse(x + R()*w, y + R()*h, rr, rr, 24)); } return union(a); }
    case 'holly': { const L = w*0.5, hw = L*0.3; let a = [];
      [-160, -90, -20].forEach(deg => { const ang = deg*Math.PI/180, ca = Math.cos(ang), sa = Math.sin(ang), top = [], bot = [];
        for (let i = 0; i <= 28; i++) { const t = i/28, h = hw*Math.sin(Math.PI*t)*(1 + 0.22*Math.cos(t*Math.PI*7)), al = L*t;
          top.push([x+al*ca-h*sa, y+al*sa+h*ca]); bot.push([x+al*ca+h*sa, y+al*sa-h*ca]); }
        a = union(a, poly(top.concat(bot.reverse()))); });
      const br = w*0.06; return union(a, ellipse(x, y+br*0.4, br, br, 32), ellipse(x-br*1.7, y+br*1.5, br, br, 32), ellipse(x+br*1.7, y+br*1.5, br, br, 32)); }
    case 'heart': return poly(Array.from({length: 80}, (_, i) => { const t = 2*Math.PI*i/80; return [x + r*Math.pow(Math.sin(t), 3), y - r*(13*Math.cos(t)-5*Math.cos(2*t)-2*Math.cos(3*t)-Math.cos(4*t))/16]; }));
    case 'moon': return diff(ellipse(x, y, r, r), ellipse(x+r*0.5, y-r*0.3, r*0.85, r*0.85));
    case 'cloud': return union(ellipse(x, y, w*0.5, w*0.17), ellipse(x-w*0.15, y-w*0.12, w*0.22, w*0.2), ellipse(x+w*0.15, y-w*0.08, w*0.2, w*0.16));
    case 'snowman': return diff(union(ellipse(x, y-h*0.2, h*0.22, h*0.21), ellipse(x, y-h*0.5, h*0.16, h*0.15), ellipse(x, y-h*0.74, h*0.12, h*0.12), rect(x-h*0.15, y-h*0.87, h*0.3, h*0.05), rect(x-h*0.09, y-h, h*0.18, h*0.15)),
      union(ellipse(x-h*0.045, y-h*0.76, 0.035, 0.035), ellipse(x+h*0.045, y-h*0.76, 0.035, 0.035)));
    default: return [];
  }
}
const rng = seed => { let a = (Math.floor(+seed) || 1) >>> 0; return () => { a = (a + 0x6D2B79F5) >>> 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; };
const DELICATE = 0.08;
const CORNERS = ['bottom-right', 'bottom-left', 'top-right', 'top-left'];
function zoneFor(corner, W, H, n, st) {
  const digits = glyphShape(FONTS.stencil, String(n), 1), ref = bounds(glyphShape(FONTS.stencil, '0', 1)), k = st.numHeight/ref.h;
  const widest = bounds(glyphShape(FONTS.stencil, String(n), k)).w;
  const zw = st.numInset + widest + st.numClear, zh = st.numInset + st.numHeight + st.numClear;
  const right = corner.endsWith('right'), bottom = corner.startsWith('bottom');
  const box = {x: right ? W-zw : 0, y: bottom ? H-zh : 0, w: zw, h: zh}; box.x2 = box.x+zw; box.y2 = box.y+zh;
  const digit = i => { const g = glyphShape(FONTS.stencil, String(i), k), b = bounds(g);
    return move(g, (right ? W-st.numInset-b.w : st.numInset) - b.x, (bottom ? H-st.numInset-st.numHeight : st.numInset) - b.y); };
  return {box, shape: rect(box.x, box.y, zw, zh), digit, corner};
}
function windowShape(cfg, W, H, grow) {
  const w = cfg.winW;
  const h = cfg.winShape === 'square' || cfg.winShape === 'circle' ? cfg.winW : cfg.winH;
  const cx = W/2, cy = H/2 + (cfg.winY || 0), gw = w/2+grow, gh = h/2+grow;
  return cfg.winShape === 'oval' || cfg.winShape === 'circle' ? ellipse(cx, cy, gw, gh, 128) : rect(cx-gw, cy-gh, 2*gw, 2*gh);
}
function build(cfg, scene, st) {
  const W = cfg.W, H = cfg.H, N = cfg.layers, errors = [], warnings = [], info = [];
  const full = rect(0, 0, W, H), top = st.topBorder;
  const txt = layoutText(cfg, W, H, top);
  const textLayer = Math.max(2, Math.min(N, cfg.textLayer || N));
  const hasWin = cfg.winShape !== 'none';
  const winAt = k => windowShape(cfg, W, H, cfg.stepped ? (k-2)*st.winStep : 0);
  const ringAt = k => offset(winAt(k), st.winBorder);
  let winBox = null;
  if (hasWin) {
    winBox = bounds(winAt(N)); const rb = bounds(ringAt(N)), inB = bounds(winAt(2));
    if (rb.x < -0.001 || rb.y < -0.001 || rb.x2 > W+0.001 || rb.y2 > H+0.001) errors.push('Photo window is too large or too close to the edge. It needs ' + st.winBorder + ' in of solid border.');
    if (txt && overlaps(txt.box, rb)) errors.push('Text overlaps the photo window border. Shrink the window or text, or move one of them.');
    if (cfg.winShape === 'oval' || cfg.winShape === 'circle') info.push(`Trim the photo to a matching ${cfg.winShape}, ${st.winOverlap} in larger on every side.`);
    info.push(`Photo print: at least ${(inB.w+2*st.winOverlap).toFixed(2)} x ${(inB.h+2*st.winOverlap).toFixed(2)} in. Visible window: ${inB.w.toFixed(2)} x ${inB.h.toFixed(2)} in.`);
  }
  const wanted = [st.corner, ...CORNERS.filter(c => c !== st.corner)];
  let zone = null;
  for (const c of wanted) { const z = zoneFor(c, W, H, N-1, st);
    if ((!txt || !overlaps(txt.box, z.box)) && (!hasWin || !area(inter(ringAt(N), z.shape)))) { zone = z; break; } }
  if (!zone) { zone = zoneFor(st.corner, W, H, N-1, st); errors.push('Every corner conflicts with the text or photo window. Make one of them smaller.'); }
  else if (zone.corner !== st.corner) warnings.push(`Layer numbers moved to ${zone.corner} on all layers to avoid a conflict.`);
  if (zone.box.w > top+0.001 || zone.box.h > top+0.001) warnings.push('The number zone is wider than the top frame, so a solid corner tab will show on the top layer.');
  const layers = [];
  let prevArt = null, prevArtA = 0;
  for (let k = 1; k <= N; k++) {
    const meta = (scene && scene.layers || []).find(l => +l.layer === k) || {};
    let mat = full, bridges = 0, ring = [];
    if (k > 1) {
      const b = top + (N-k)*st.borderStep;
      mat = diff(full, rect(b, b, W-2*b, H-2*b)); ring = mat;
      let art = [];
      (meta.shapes || []).slice(0, 150).forEach(s => { const g = sceneShape(s || {}, W, H); if (g.length) art = s.cut ? diff(art, g) : union(art, g); });
      if (art.length) { art = offset(offset(art, -st.minStroke/2), st.minStroke/2); art = offset(offset(art, st.minGap/2), -st.minGap/2); mat = union(mat, inter(art, full)); }
      if (txt && k === textLayer) {
        if (cfg.style === 'raised') mat = union(mat, offset(txt.shape, 0.018), txt.bars);
        else mat = diff(union(mat, rect(b-0.05, txt.box.y, W-2*b+0.1, txt.box.h)), txt.shape);
      }
      if (hasWin) mat = diff(union(mat, inter(ringAt(k), full)), winAt(k));
    }
    if (k > 1) mat = offset(offset(mat, 0.02), -0.02);
    mat = union(mat, zone.shape);
    const avoid = union(hasWin && k > 1 ? winAt(k) : []);
    let c = connect(mat, Math.max(st.minStroke*1.2, 0.07), avoid); mat = c.mat; bridges += c.bridges;
    const digit = k < N ? zone.digit(k) : [];
    if (digit.length) { mat = diff(mat, digit); c = connect(mat, st.minStroke, avoid); mat = c.mat; bridges += c.bridges; }
    mat = inter(mat, full);
    try { const cl = CL.Clipper.CleanPolygons(mat, 0.0004*S); if (cl && cl.length) mat = cl; } catch (e) {}
    const pieces = components(mat).length;
    if (pieces !== 1) errors.push(`Layer ${k} is in ${pieces} pieces.`);
    const missing = area(diff(zone.shape, mat)), expect = digit.length ? area(inter(digit, zone.shape)) : 0;
    if (Math.abs(missing-expect) > 0.004) errors.push(`Layer ${k}: the number zone is not clear.`);
    if (hasWin && k > 1 && area(inter(mat, winAt(k))) > 0.002) errors.push(`Layer ${k}: the photo window is blocked.`);
    if (hasWin && k === 1 && area(diff(winAt(2), mat)) > 0.002) errors.push('Layer 1 must be solid behind the photo window.');
    const opened = offset(offset(mat, -st.minStroke*0.45), st.minStroke*0.45);
    const thin = components(diff(mat, offset(opened, 0.004))).filter(p => area(p) > 0.002).length;
    if (thin) warnings.push(`Layer ${k}: ${thin} thin spot(s) under ${st.minStroke} in. Check before cutting.`);
    const soft = offset(offset(mat, -DELICATE/2), DELICATE/2);
    const delicate = components(diff(mat, offset(soft, 0.004))).filter(p => area(p) > 0.004).length;
    if (delicate && !thin) info.push(`Layer ${k}: ${delicate} delicate spot(s) under ${DELICATE} in. Thicker is safer on 65 lb cardstock.`);
    const nodes = mat.reduce((t, c) => t + c.length, 0);
    if (nodes > 30000) warnings.push(`Layer ${k}: ${nodes} points. It may be slow in Design Space. Simplify the shapes.`);
    const art = k > 1 ? diff(mat, union(ring, zone.shape, hasWin ? ringAt(k) : [])) : [], artA = area(art);
    if (k > 1 && k < N && k !== textLayer && artA < 0.015*W*H) warnings.push(`Layer ${k} has very little artwork. Add more shapes or detail.`);
    if (k > 2 && prevArt && Math.max(artA, prevArtA) > 0.015*W*H && area(union(diff(art, prevArt), diff(prevArt, art))) < 0.25*Math.max(artA, prevArtA)) warnings.push(`Layers ${k-1} and ${k} have almost the same shape. Give each layer its own silhouette.`);
    prevArt = art; prevArtA = artA;
    if (bridges) info.push(`Layer ${k}: added ${bridges} bridge(s) so it cuts as one piece.`);
    layers.push({n: k, mat, color: meta.colorName || '', hex: /^#[0-9a-f]{6}$/i.test(meta.hex) ? meta.hex : defaultHex(k, N)});
  }
  if (W > 11.5 || H > 11.5) errors.push('Design is larger than the 11.5 x 11.5 in cut area.');
  const depth = N*st.paper + (N-1)*st.spacer;
  info.push(`Stack depth about ${depth.toFixed(2)} in of ${cfg.depth} in available.`);
  if (depth > cfg.depth) errors.push('The stack is deeper than the box. Use fewer layers or thinner spacers.');
  if (txt && txt.minSize < 0.45) warnings.push('Some text is under 0.45 in tall and may be hard to cut.');
  return {W, H, N, layers, errors, warnings, info, zone, txt, win: hasWin ? bounds(winAt(2)) : null, round: cfg.winShape === 'oval' || cfg.winShape === 'circle', depth};
}
function defaultHex(k, N) { const t = (k-1)/Math.max(1, N-1), a = [28, 52, 84], b = [238, 241, 244]; return '#' + a.map((v, i) => Math.round(v+(b[i]-v)*t).toString(16).padStart(2, '0')).join(''); }
const pathD = m => m.map(c => 'M' + c.map(v => +(v.X/S).toFixed(4) + ' ' + +(v.Y/S).toFixed(4)).join('L') + 'Z').join('');
const svgDoc = (w, h, body) => `<svg xmlns="http://www.w3.org/2000/svg" width="${w}in" height="${h}in" viewBox="0 0 ${w} ${h}">${body}</svg>\n`;
const layerPath = (l, fill) => `<path fill="${fill || l.hex}" fill-rule="evenodd" d="${pathD(l.mat)}"/>`;
const layerSvg = (r, l) => svgDoc(r.W, r.H, layerPath(l));
function combinedSvg(r) { const used = new Set(); const fills = r.layers.map(l => { let h = l.hex.toLowerCase(); while (used.has(h)) h = '#' + ((parseInt(h.slice(1), 16)+1) % 16777216).toString(16).padStart(6, '0'); used.add(h); return h; });
  return svgDoc(r.W+1.5, r.H, r.layers.map((l, i) => `<g id="layer-${l.n}">${layerPath(l, fills[i])}</g>`).join('') + `<rect id="scale-check-1in" x="${r.W+0.5}" y="0" width="1" height="1" fill="#ff00ff"/>`); }
