/* Shadowbox Studio — Modern Frontend Client */
const $ = (id) => document.getElementById(id);

const HELP_DOCS = {
  creationMode: {
    title: "Creation Mode",
    body: "Choose how artwork is created. Nano Banana generates rich flat papercut art and traces it into cardstock layers. Vector AI asks Gemini 4 to place crisp geometric motifs. Presets load ready-to-cut templates offline.",
    tip: "Start with Nano Banana for custom art, or Presets to test Cricut exports immediately."
  },
  imageModel: {
    title: "Nano Banana Image Model",
    body: "Selects which Google Gemini image generation model creates your layered artwork. Nano Banana 2.1 balances speed, crisp silhouettes, and quality; Nano Banana Pro offers maximum studio detail.",
    tip: "Nano Banana 2.1 is recommended for fast iterative shadowbox design."
  },
  desc: {
    title: "Scene Description",
    body: "Describe the subjects, mood, and depth you want across the layers. Do not include text here—add words in Vector Text Overlay so letters stay welded and cuttable.",
    tip: "Mention foreground, midground, and background elements (e.g., 'pine frame in front, cabin in middle, mountains and moon in back')."
  },
  stylePreset: {
    title: "Art Style",
    body: "Guides Nano Banana's visual aesthetic while keeping flat, unshaded color bands that trace cleanly into cardstock silhouettes.",
    tip: "Layered Papercut gives the boldest, easiest-to-weed cuts on 65 lb cardstock."
  },
  paletteHint: {
    title: "Color Mood (Optional)",
    body: "Suggests a cardstock palette such as 'winter blues and white', 'warm desert sunset', or 'sage green and cream'. You can recolor any individual layer afterward.",
    tip: "High-contrast palettes separate into cleaner layers when traced."
  },
  sourcePhoto: {
    title: "Photo-to-Shadowbox",
    body: "Upload a reference photo to turn the photo itself into layered cardstock art. Click 'Generate with Nano Banana' to restyle it into clean papercut silhouettes, or 'Direct Trace Photo' to vectorize it offline.",
    tip: "For framing a real printed photo behind a cutout, use the Photo Window section below instead."
  },
  smoothing: {
    title: "Edge Smoothness",
    body: "Controls median denoising and vector simplification during tracing (0 = crispest detail, 3 = smoothest curves and fewest nodes).",
    tip: "Higher smoothness prevents Cricut Design Space lag and reduces tiny jagged corners."
  },
  invertTones: {
    title: "Tone Order",
    body: "Controls which brightness tones map to the back vs. front layers. Choose 'Light Back → Dark Front' for glowing skies behind dark silhouettes, or 'Dark Back → Light Front' for snowy white foregrounds over a night sky.",
    tip: "Switch this and click Re-trace to flip depth order instantly without calling Gemini again."
  },
  cumulative: {
    title: "Cumulative Layer Backing",
    body: "When checked, each deeper layer also includes solid backing behind layers in front of it. This guarantees sturdy overlap and eliminates floating gaps.",
    tip: "Keep checked for classic shadowboxes; uncheck only for experimental stencil cutouts."
  },
  textModel: {
    title: "Gemini Reasoning Model",
    body: "Selects the Gemini 4 model used for structured procedural vector layouts and automated Vision QA inspections.",
    tip: "Gemini 4 Hydrogen is fast and well-balanced for both layout JSON and visual critique."
  },
  procDesc: {
    title: "Vector Scene Description",
    body: "Describes a scene composed from clean geometric primitives (hills, tiered pines, cabins, snowmen, 6-fold snowflakes, holly, scallops, moons, hearts, stars).",
    tip: "Produces ultra-low node counts and razor-sharp vector curves."
  },
  presetSelect: {
    title: "Starter Template",
    body: "Built-in multi-layer shadowbox designs that work completely offline—great for testing colors, text overlays, photo windows, and Cricut exports.",
    tip: "You can customize colors, add text, or export any template right away."
  },
  changeInput: {
    title: "Conversational Revision",
    body: "Describe an edit to your existing design (e.g., 'add two deer on the left hill' or 'make the cabin larger'). Nano Banana edits your current artwork while keeping the rest intact.",
    tip: "Use Undo anytime to step back to the previous version."
  },
  size: {
    title: "Box Size",
    body: "Sets the exact outer width, height, and usable interior depth of your shadow box frame in inches. All cut layers match this outer rectangle.",
    tip: "Add custom measured frame sizes in the Calibration panel below."
  },
  layers: {
    title: "Number of Layers",
    body: "Total cardstock sheets stacked from back (Layer 1, solid) to front (top layer). Default is 5 layers, which fits nicely inside a 1-inch deep box with 1/16 in spacers.",
    tip: "More layers increase depth; check the Stack Depth badge to ensure it fits your box."
  },
  text: {
    title: "Exact Vector Text",
    body: "Type the exact wording to include (press Enter for multiple lines). Text is converted to welded TrueType vector outlines—never altered by AI.",
    tip: "You will be asked to confirm spelling before exporting cut files."
  },
  font: {
    title: "Font Family",
    body: "Choose from five open-licensed fonts tuned for cardstock cutting: flowing scripts for greetings, bold serif/sans for titles, or stencil for bridged cut-outs.",
    tip: "Script fonts look best in 'Raised letters' style."
  },
  style: {
    title: "Text Style",
    body: "'Raised letters' welds letters onto thin horizontal support bars attached to the frame. 'Cut out of banner' punches the letters out of a solid horizontal cardstock strip and auto-bridges centers.",
    tip: "Use Cut out of banner with Allerta Stencil for clean negative-space greetings."
  },
  textPos: {
    title: "Text Position",
    body: "Places your text block near the Top, Center, or Bottom inside the frame opening.",
    tip: "If using a centered Photo Window, place text at the Top or Bottom so they don't collide."
  },
  textLayer: {
    title: "Text Layer",
    body: "Selects which layer carries the vector text (default is the frontmost top layer so text casts a clean shadow over the scene).",
    tip: "Moving text one layer back creates a recessed framed-title effect."
  },
  lineHeight: {
    title: "Max Line Height (in)",
    body: "Maximum vertical height of each text line in inches. Text automatically scales down if needed to fit within the frame width.",
    tip: "Keep letters at least 0.5 in tall so fine-point blades don't tear 65 lb cardstock."
  },
  winShape: {
    title: "Photo Window Shape",
    body: "Cuts a matching opening through layers 2 through N while keeping Layer 1 solid so you can tape a real printed photograph behind the scene.",
    tip: "Choose None if your shadowbox is pure layered artwork."
  },
  winW: {
    title: "Window Width (in)",
    body: "Visible horizontal opening width in inches on Layer 2. The validator calculates the minimum printed photo size including tape overlap.",
    tip: "For a 4×6 photo, a 3.5 in wide window leaves 0.25 in overlap on each side."
  },
  winH: {
    title: "Window Height (in)",
    body: "Visible vertical opening height in inches (locked to Width when Square or Circle is chosen).",
    tip: "For a 4×6 portrait photo, 5.5 in tall leaves 0.25 in overlap top and bottom."
  },
  winY: {
    title: "Vertical Offset (in)",
    body: "Shifts the photo window down (+) or up (−) from vertical center in inches to make room for text or foreground art.",
    tip: "Try +0.6 in when placing a title along the top."
  },
  stepped: {
    title: "Stepped Photo Window",
    body: "Gradually widens the photo window on each higher layer, creating a classic gallery mat bevel effect.",
    tip: "Layer 2 remains the smallest opening that defines the visible photo area."
  },
  photo: {
    title: "Preview Photo",
    body: "Temporarily displays a local photo behind the window in your browser preview so you can check framing and cropping. Never uploaded to the server.",
    tip: "Purely for preview—exported SVGs never embed images."
  },
  corner: {
    title: "Layer Number Corner",
    body: "Preferred corner where stencil assembly digits (1 to N−1) are cut. The top layer stays solid over this zone so numbers disappear once assembled.",
    tip: "If text or a photo window conflicts, the engine automatically moves numbers to a clear corner on all layers."
  },
  showZone: {
    title: "Show Number Zone",
    body: "Draws a dashed magenta box around the reserved corner zone so you can verify numbers stay clear of your artwork and hidden behind the frame lip.",
    tip: "Included as check.png inside your exported ZIP bundle."
  },
  spellCheck: {
    title: "Spelling Approval Gate",
    body: "Confirms you have double-checked every letter and punctuation mark in the stacked preview before cutting cardstock.",
    tip: "Export buttons unlock once all required errors are resolved and spelling is approved."
  },
  saveName: {
    title: "Save to Server Library",
    body: "Saves your full design (settings, traced layers, source image, and revision history) to the Docker volume so you can reopen it from any computer on your network.",
    tip: "Saved files live in /app/data/designs inside your persistent volume."
  },
  loadFile: {
    title: "Import design.json",
    body: "Restores a previously downloaded design.json file—including custom box dimensions, calibration settings, and layer artwork.",
    tip: "Every exported ZIP bundle includes a design.json for repeatable edits."
  },
  nw: { title: "Custom Box Width", body: "Measured interior width of your shadow box opening in inches (4.0 to 11.5 in max for a 12×12 Cricut mat).", tip: "Measure the backing board that came with your frame." },
  nh: { title: "Custom Box Height", body: "Measured interior height of your shadow box opening in inches (4.0 to 11.5 in max).", tip: "Swap width and height to add both portrait and landscape presets." },
  nd: { title: "Usable Depth", body: "Measured space between the glass and the back board in inches. Used to verify your stacked layers + spacers will fit.", tip: "Most 1-inch labeled boxes have ~0.85–1.0 in usable depth." },
  nlip: { title: "Frame Lip", body: "How far the front frame rim overlaps the cardstock edge in inches. Helps ensure layer numbers stay tucked neatly out of sight.", tip: "Typically 0.25 in on standard retail shadow boxes." },
  loginPassword: { title: "Access Password", body: "Enter the APP_PASSWORD configured in the server's .env file to unlock Shadowbox Studio.", tip: "Sessions stay signed in for 14 days via an HTTP-only cookie." },
  // Dynamic calibration fields
  s_top_border_in: { title: "Top Frame Width", body: "Border width around the frontmost (top) cardstock layer in inches.", tip: "0.9 in gives a sturdy gallery frame and hides the number zone cleanly." },
  s_border_step_in: { title: "Frame Step per Layer", body: "Extra border thickness added to each deeper layer to create stepped depth and hide side edges.", tip: "0.1 in per layer creates a subtle recessed tunnel effect." },
  s_min_stroke_in: { title: "Minimum Stroke Width", body: "Thinnest allowed solid cardstock bridge or strip in inches. Anything narrower is thickened or flagged.", tip: "0.06 in is the practical minimum for 65 lb cardstock; 0.08 in+ is safer." },
  s_min_gap_in: { title: "Minimum Cut Gap", body: "Narrowest allowed space between adjacent cut lines in inches to prevent tearing.", tip: "Match your test-cut calibration result (default 0.06 in)." },
  s_paper_thickness_in: { title: "Paper Thickness", body: "Thickness of a single sheet of cardstock in inches (65 lb cardstock ≈ 0.010 in).", tip: "Used to compute total stack depth." },
  s_spacer_thickness_in: { title: "Spacer Thickness", body: "Thickness of foam dots or cardstock spacers placed between layers (1/16 in = 0.0625 in).", tip: "Use 0.0625 in or 0.125 in foam mounting strips for crisp shadows." },
  s_num_height_in: { title: "Number Height", body: "Height of the stencil assembly digit cut into layers 1 through N−1.", tip: "0.35 in cuts cleanly and stays easy to read during assembly." },
  s_num_clearance_in: { title: "Number Clearance", body: "Solid cardstock margin reserved around the stencil digit so artwork never collides with it.", tip: "0.15 in prevents fragile cuts near the corner." },
  s_num_inset_in: { title: "Number Inset", body: "Distance from the outer corner edges to the stencil digit in inches.", tip: "Keep at least equal to your frame lip (e.g., 0.25 in) so digits remain visible if needed." },
  s_win_overlap_in: { title: "Photo Overlap", body: "Extra margin your printed photo needs beyond the visible window opening on each side for taping.", tip: "0.25 in per side gives room for acid-free tape." },
  s_win_border_in: { title: "Window Border", body: "Minimum solid cardstock ring maintained around the photo window cutout so each layer stays strong.", tip: "0.5 in prevents bowing around large windows." },
  s_win_step_in: { title: "Window Step", body: "Extra radius/width added to each higher layer when Stepped Window is enabled.", tip: "0.125 in (1/8 in) produces a classic tiered mat look." },
  layerColor: { title: "Cardstock Layer Colors", body: "Click any layer's color swatch to match your real 65 lb cardstock colors. Changing colors updates the stacked preview, combined.svg, and notes.md cardstock list.", tip: "Individual layer SVGs always export as a single solid fill color." },
};

const CALIB_FIELDS = [
  ["top_border_in", "Top frame width (in)", null],
  ["border_step_in", "Frame step/layer (in)", null],
  ["min_stroke_in", "Min stroke (in)", null],
  ["min_gap_in", "Min gap (in)", null],
  ["paper_thickness_in", "Paper thickness (in)", null],
  ["spacer_thickness_in", "Spacer thickness (in)", null],
  ["height_in", "Number height (in)", "layer_number"],
  ["clearance_in", "Number clearance (in)", "layer_number"],
  ["inset_in", "Number inset (in)", "layer_number"],
  ["overlap_in", "Photo overlap (in)", "photo_window"],
  ["min_border_in", "Window border (in)", "photo_window"],
  ["step_in", "Window step (in)", "photo_window"],
];

let state = {
  mode: "ai-image",
  settings: null,
  sizes: [],
  scene: null,
  history: [],
  built: null,
  sourceImageB64: null,
  sourceMime: "image/png",
  interactionId: null,
  photoDataUrl: "",
  geminiConfigured: false,
  authRequired: false,
  buildTimer: null,
  busy: false,
};

// ---------------------------------------------------------------------------
// Theme & Toast
// ---------------------------------------------------------------------------
function initTheme() {
  const saved = localStorage.getItem("sbx_theme");
  const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
  const theme = saved || (prefersDark ? "dark" : "light");
  document.documentElement.setAttribute("data-theme", theme);
  $("themeBtn").textContent = theme === "dark" ? "Light Mode" : "Dark Mode";
}

$("themeBtn").onclick = () => {
  const cur = document.documentElement.getAttribute("data-theme");
  const next = cur === "dark" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", next);
  localStorage.setItem("sbx_theme", next);
  $("themeBtn").textContent = next === "dark" ? "Light Mode" : "Dark Mode";
};

let toastTimer = null;
function showToast(msg) {
  const t = $("toast");
  t.textContent = msg;
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { t.hidden = true; }, 2800);
}

// ---------------------------------------------------------------------------
// Help Popover Engine (handles every .help-btn across static & dynamic fields)
// ---------------------------------------------------------------------------
let activeHelpBtn = null;

function closeHelp() {
  $("helpPopover").hidden = true;
  if (activeHelpBtn) {
    activeHelpBtn.classList.remove("active");
    activeHelpBtn = null;
  }
}

function openHelp(btn) {
  const key = btn.getAttribute("data-help");
  const doc = HELP_DOCS[key];
  if (!doc) return;
  if (activeHelpBtn === btn && !$("helpPopover").hidden) {
    closeHelp();
    return;
  }
  closeHelp();
  activeHelpBtn = btn;
  btn.classList.add("active");

  $("helpPopTitle").textContent = doc.title;
  $("helpPopBody").textContent = doc.body;
  if (doc.tip) {
    $("helpPopTip").textContent = "Tip: " + doc.tip;
    $("helpPopTip").hidden = false;
  } else {
    $("helpPopTip").hidden = true;
  }

  const pop = $("helpPopover");
  pop.hidden = false;
  const rect = btn.getBoundingClientRect();
  const pw = pop.offsetWidth;
  const ph = pop.offsetHeight;
  let left = rect.right + 8;
  let top = rect.top - 8;
  if (left + pw > window.innerWidth - 12) {
    left = Math.max(12, rect.left - pw - 8);
  }
  if (top + ph > window.innerHeight - 12) {
    top = Math.max(12, window.innerHeight - ph - 12);
  }
  pop.style.left = `${left}px`;
  pop.style.top = `${top}px`;
}

document.addEventListener("click", (e) => {
  const btn = e.target.closest(".help-btn");
  if (btn) {
    e.preventDefault();
    e.stopPropagation();
    openHelp(btn);
    return;
  }
  if (!$("helpPopover").hidden && !$("helpPopover").contains(e.target)) {
    closeHelp();
  }
});

$("helpPopClose").onclick = closeHelp;
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeHelp(); });
window.addEventListener("resize", closeHelp);

// ---------------------------------------------------------------------------
// API Helper
// ---------------------------------------------------------------------------
async function api(url, opts = {}) {
  const res = await fetch(url, {
    credentials: "same-origin",
    ...opts,
    headers: {
      ...(opts.body && typeof opts.body === "string" ? { "Content-Type": "application/json" } : {}),
      ...(opts.headers || {}),
    },
  });
  if (res.status === 401) {
    $("loginModal").hidden = false;
    throw new Error("Sign in required.");
  }
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (err && err.detail) msg = err.detail;
    } catch (_) {}
    throw new Error(msg);
  }
  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) return res.json();
  return res.blob();
}

// ---------------------------------------------------------------------------
// Config & Form Binding
// ---------------------------------------------------------------------------
function getCfg() {
  const s = state.sizes.find((x) => x.name === $("size").value) || state.sizes[0] || { name: "8x8x1", width_in: 8, height_in: 8, depth_in: 1 };
  const n = (id, d) => {
    const v = parseFloat($(id).value);
    return Number.isFinite(v) ? v : d;
  };
  const N = parseInt($("layers").value, 10) || 5;
  return {
    W: s.width_in,
    H: s.height_in,
    depth: s.depth_in,
    size: s.name,
    layers: N,
    text: $("text").value,
    font: $("font").value,
    style: $("style").value,
    textPos: $("textPos").value,
    textLayer: parseInt($("textLayer").value, 10) || N,
    lineHeight: Math.max(0.3, n("lineHeight", 1.1)),
    winShape: $("winShape").value,
    winW: Math.max(0.5, n("winW", 3.5)),
    winH: Math.max(0.5, n("winH", 4.5)),
    winY: n("winY", 0),
    stepped: $("stepped").checked,
  };
}

function fillLayerSelects(keepLayers, keepTextLayer) {
  const prevL = keepLayers || parseInt($("layers").value, 10) || 5;
  $("layers").replaceChildren(...[3, 4, 5, 6, 7, 8].map((n) => new Option(`${n} layers`, n)));
  $("layers").value = String(prevL);
  syncTextLayerOptions(keepTextLayer);
}

function syncTextLayerOptions(preferred) {
  const N = parseInt($("layers").value, 10) || 5;
  const cur = preferred || parseInt($("textLayer").value, 10) || N;
  const opts = [];
  for (let k = N; k >= 2; k--) {
    opts.push(new Option(k === N ? `Layer ${k} (Top)` : `Layer ${k}`, String(k)));
  }
  $("textLayer").replaceChildren(...opts);
  $("textLayer").value = String(Math.max(2, Math.min(N, cur)));
}

function fillSizes(selected) {
  const keep = selected || $("size").value;
  $("size").replaceChildren(
    ...state.sizes.map((s) => new Option(`${s.name} (${s.width_in}×${s.height_in}")`, s.name))
  );
  if (state.sizes.some((s) => s.name === keep)) $("size").value = keep;
}

function renderCalibrationFields() {
  const st = state.settings;
  const grid = $("settingsGrid");
  grid.replaceChildren();
  CALIB_FIELDS.forEach(([key, label, group]) => {
    const wrap = document.createElement("div");
    wrap.className = "field";
    const row = document.createElement("div");
    row.className = "field-label-row";
    const lab = document.createElement("label");
    const inputId = group ? `cal_${group}_${key}` : `cal_${key}`;
    lab.htmlFor = inputId;
    lab.textContent = label;
    const helpKey = group === "layer_number" ? `s_num_${key}` : group === "photo_window" ? `s_win_${key}` : `s_${key}`;
    const hbtn = document.createElement("button");
    hbtn.type = "button";
    hbtn.className = "help-btn";
    hbtn.setAttribute("data-help", helpKey);
    hbtn.setAttribute("aria-label", `Help for ${label}`);
    hbtn.textContent = "?";
    row.append(lab, hbtn);

    const inp = document.createElement("input");
    inp.id = inputId;
    inp.type = "number";
    inp.step = "0.005";
    inp.value = group ? st[group][key] : st[key];
    inp.onchange = async () => {
      const v = parseFloat(inp.value);
      if (!Number.isFinite(v) || v < 0) return;
      if (group) state.settings[group][key] = v;
      else state.settings[key] = v;
      await persistConfig();
      scheduleBuild();
    };
    wrap.append(row, inp);
    grid.append(wrap);
  });
  $("corner").value = st.layer_number.corner || "bottom-right";
}

async function persistConfig() {
  try {
    await api("/api/config", {
      method: "PUT",
      body: JSON.stringify({ settings: state.settings, sizes: state.sizes }),
    });
    $("savedStatus").textContent = "Calibration & sizes saved to server.";
  } catch (e) {
    $("savedStatus").textContent = "Could not save settings: " + e.message;
  }
}

// ---------------------------------------------------------------------------
// Live Build & Render
// ---------------------------------------------------------------------------
function scheduleBuild(delay = 220, resetSpell = false) {
  clearTimeout(state.buildTimer);
  if (resetSpell) {
    $("spellCheck").checked = false;
    updateExportGate();
  }
  state.buildTimer = setTimeout(runBuild, delay);
}

async function runBuild() {
  clearTimeout(state.buildTimer);
  const shape = $("winShape").value;
  $("winOpts").hidden = shape === "none";
  $("winH").disabled = shape === "square" || shape === "circle";
  try {
    const data = await api("/api/build", {
      method: "POST",
      body: JSON.stringify({
        cfg: getCfg(),
        scene: state.scene,
        settings: state.settings,
        showZone: $("showZone").checked,
        photoDataUrl: state.photoDataUrl,
      }),
    });
    applyBuildResult(data);
  } catch (e) {
    $("checksBox").innerHTML = `<div class="checks-banner bad">Build error: ${escapeHtml(e.message)}</div>`;
    state.built = null;
    updateExportGate();
  }
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function applyBuildResult(r) {
  state.built = r;
  $("stackStage").innerHTML = r.stackSvg;
  $("depthPill").textContent = `${r.depth.toFixed(2)}" / ${r.boxDepth.toFixed(2)}" depth`;

  // Checks
  const box = $("checksBox");
  box.replaceChildren();
  const banner = document.createElement("div");
  banner.className = "checks-banner " + (r.errors.length ? "bad" : "ok");
  banner.textContent = r.errors.length
    ? `${r.errors.length} issue(s) must be fixed before export`
    : "All Cricut cutting & assembly checks passed";
  box.append(banner);

  const addList = (items, cls) => {
    if (!items || !items.length) return;
    const ul = document.createElement("ul");
    ul.className = "check-list " + cls;
    items.forEach((txt) => {
      const li = document.createElement("li");
      li.textContent = txt;
      ul.append(li);
    });
    box.append(ul);
  };
  addList(r.errors, "bad");
  addList(r.warnings, "warn");
  addList(r.info, "info");

  // Layers thumbnails
  const grid = $("thumbsGrid");
  grid.replaceChildren(
    ...r.thumbs.map((l) => {
      const card = document.createElement("div");
      card.className = "layer-card";

      const svgBox = document.createElement("div");
      svgBox.className = "layer-svg-box";
      svgBox.innerHTML = l.svg;

      const meta = document.createElement("div");
      meta.className = "layer-meta";

      const top = document.createElement("div");
      top.className = "layer-top";
      top.innerHTML = `<span>Layer ${l.n}${l.n === r.N ? " (Top)" : ""}</span><span class="layer-stats">${l.nodes.toLocaleString()} pts</span>`;

      const ctrl = document.createElement("div");
      ctrl.className = "layer-controls";
      const col = document.createElement("input");
      col.type = "color";
      col.value = l.hex;
      col.title = `Cardstock color for Layer ${l.n}`;
      col.onchange = () => {
        if (!state.scene) state.scene = { mode: "plain", title: r.title, layers: [] };
        let entry = state.scene.layers.find((x) => Number(x.layer) === l.n);
        if (!entry) {
          entry = { layer: l.n, shapes: [] };
          state.scene.layers.push(entry);
        }
        entry.hex = col.value;
        entry.colorName = col.value;
        runBuild();
      };

      const dl = document.createElement("button");
      dl.type = "button";
      dl.className = "btn btn-sm layer-dl";
      dl.textContent = "SVG";
      dl.disabled = !isExportReady();
      dl.onclick = () => downloadExport(`/api/export/layer/${l.n}`, `layer-${l.n}.svg`);

      ctrl.append(col, dl);
      meta.append(top, ctrl);
      card.append(svgBox, meta);
      return card;
    })
  );

  // Spelling approval
  if (r.txt) {
    $("spellRow").hidden = false;
    $("spellText").textContent = "Spelling approved: " + r.txt.lines.map((s) => `"${s}"`).join(" / ");
  } else {
    $("spellRow").hidden = true;
  }

  $("reviseBtn").disabled = state.busy || (!state.scene && !state.sourceImageB64);
  $("undoBtn").disabled = state.busy || state.history.length === 0;
  updateExportGate();
}

function isExportReady() {
  if (!state.built || state.built.errors.length > 0) return false;
  if (state.built.txt && !$("spellCheck").checked) return false;
  return true;
}

function updateExportGate() {
  const ready = isExportReady();
  $("zipBtn").disabled = !ready;
  $("combBtn").disabled = !ready;
  document.querySelectorAll(".layer-dl").forEach((b) => { b.disabled = !ready; });
}

// ---------------------------------------------------------------------------
// Mode Tabs & AI Generation
// ---------------------------------------------------------------------------
document.querySelectorAll(".seg-tab").forEach((tab) => {
  tab.onclick = () => {
    document.querySelectorAll(".seg-tab").forEach((t) => t.classList.remove("active"));
    tab.classList.add("active");
    state.mode = tab.getAttribute("data-mode");
    $("panelAiImage").hidden = state.mode !== "ai-image";
    $("panelProcedural").hidden = state.mode !== "procedural";
    $("panelPreset").hidden = state.mode !== "preset";
  };
});

function setBusy(flag, message = "", isError = false) {
  state.busy = flag;
  $("genImageBtn").disabled = flag;
  $("genProcBtn").disabled = flag;
  $("retraceBtn").disabled = flag;
  $("directTraceBtn").disabled = flag;
  $("qaBtn").disabled = flag;
  $("reviseBtn").disabled = flag || (!state.scene && !state.sourceImageB64);
  const st = $("aiStatus");
  st.className = "status-msg" + (isError ? " error" : "");
  st.innerHTML = flag ? `<span class="spinner" style="border-color:var(--border-strong);border-top-color:var(--accent);margin-right:6px;vertical-align:-2px"></span>${escapeHtml(message)}` : escapeHtml(message);
}

function pushUndo() {
  state.history.push({
    scene: state.scene ? JSON.parse(JSON.stringify(state.scene)) : null,
    sourceImageB64: state.sourceImageB64,
    sourceMime: state.sourceMime,
    interactionId: state.interactionId,
  });
  if (state.history.length > 15) state.history.shift();
  $("undoBtn").disabled = false;
}

function updateSourceThumb() {
  if (state.sourceImageB64) {
    $("sourceThumb").src = `data:${state.sourceMime};base64,${state.sourceImageB64}`;
    $("sourceThumbWrap").hidden = false;
    $("retraceBtn").hidden = false;
  } else {
    $("sourceThumbWrap").hidden = true;
    $("retraceBtn").hidden = true;
  }
}

let uploadedPhotoB64 = null;
let uploadedPhotoMime = "image/png";

$("sourcePhoto").onchange = (e) => {
  const f = e.target.files[0];
  if (!f) {
    uploadedPhotoB64 = null;
    $("directTraceBtn").hidden = true;
    return;
  }
  uploadedPhotoMime = f.type || "image/png";
  const rd = new FileReader();
  rd.onload = () => {
    const res = String(rd.result || "");
    uploadedPhotoB64 = res.includes(",") ? res.split(",", 2)[1] : res;
    $("directTraceBtn").hidden = false;
    showToast("Photo loaded — use Nano Banana to restyle or Direct Trace.");
  };
  rd.readAsDataURL(f);
};

$("smoothing").oninput = () => { $("smoothVal").textContent = $("smoothing").value; };

async function runNanoBanana(changeRequest = null) {
  const desc = $("desc").value.trim();
  const isPhotoStyle = !changeRequest && !!uploadedPhotoB64;
  if (!desc && !isPhotoStyle && !changeRequest) {
    setBusy(false, "Describe the scene or upload a photo first.", true);
    return;
  }
  setBusy(true, changeRequest ? "Nano Banana is revising your artwork…" : "Nano Banana is painting & tracing your shadowbox layers…");
  $("qaBox").hidden = true;
  try {
    const data = await api("/api/generate/image", {
      method: "POST",
      body: JSON.stringify({
        cfg: getCfg(),
        settings: state.settings,
        description: desc,
        stylePreset: $("stylePreset").value,
        paletteHint: $("paletteHint").value.trim(),
        model: $("imageModel").value,
        invertTones: $("invertTones").value === "true",
        smoothing: parseInt($("smoothing").value, 10),
        cumulative: $("cumulative").checked,
        previousInteractionId: changeRequest ? state.interactionId : null,
        referenceImageB64: changeRequest ? state.sourceImageB64 : uploadedPhotoB64,
        referenceMime: changeRequest ? state.sourceMime : uploadedPhotoMime,
        changeRequest,
        photoToPapercut: isPhotoStyle,
        showZone: $("showZone").checked,
        photoDataUrl: state.photoDataUrl,
      }),
    });
    pushUndo();
    state.scene = data.scene;
    state.sourceImageB64 = data.sourceImageB64;
    state.sourceMime = data.sourceMime || "image/png";
    state.interactionId = data.interactionId || null;
    updateSourceThumb();
    applyBuildResult(data.build);
    if (changeRequest) $("changeInput").value = "";
    setBusy(false, `Generated with ${data.model} and traced into ${data.build.N} cuttable layers.`);
    showToast("Artwork generated!");
  } catch (e) {
    setBusy(false, e.message, true);
  }
}

async function runRetrace(imgB64, title) {
  if (!imgB64) return;
  setBusy(true, "Tracing tonal bands into vector layers…");
  try {
    const data = await api("/api/retrace", {
      method: "POST",
      body: JSON.stringify({
        cfg: getCfg(),
        settings: state.settings,
        imageB64: imgB64,
        invertTones: $("invertTones").value === "true",
        smoothing: parseInt($("smoothing").value, 10),
        cumulative: $("cumulative").checked,
        title: title || $("desc").value.trim().slice(0, 48) || "Traced Shadowbox",
        showZone: $("showZone").checked,
        photoDataUrl: state.photoDataUrl,
      }),
    });
    pushUndo();
    state.scene = data.scene;
    state.sourceImageB64 = imgB64;
    updateSourceThumb();
    applyBuildResult(data.build);
    setBusy(false, `Re-traced into ${data.build.N} layers (no API call used).`);
  } catch (e) {
    setBusy(false, e.message, true);
  }
}

async function runProcedural(changeRequest = null) {
  const desc = $("procDesc").value.trim() || $("desc").value.trim();
  if (!desc && !changeRequest) {
    setBusy(false, "Describe the vector scene first.", true);
    return;
  }
  setBusy(true, changeRequest ? "Gemini 4 is revising vector shapes…" : "Gemini 4 is composing vector layers…");
  try {
    const data = await api("/api/generate/procedural", {
      method: "POST",
      body: JSON.stringify({
        cfg: getCfg(),
        settings: state.settings,
        description: desc,
        currentScene: changeRequest ? state.scene : null,
        changeRequest,
        model: $("textModel").value,
        showZone: $("showZone").checked,
        photoDataUrl: state.photoDataUrl,
      }),
    });
    pushUndo();
    state.scene = data.scene;
    state.sourceImageB64 = null;
    state.interactionId = null;
    updateSourceThumb();
    applyBuildResult(data.build);
    if (changeRequest) $("changeInput").value = "";
    setBusy(false, `Built vector design: ${data.scene.title || "Done"}`);
  } catch (e) {
    setBusy(false, e.message, true);
  }
}

$("genImageBtn").onclick = () => runNanoBanana(null);
$("directTraceBtn").onclick = () => runRetrace(uploadedPhotoB64, "Photo Shadowbox");
$("retraceBtn").onclick = () => runRetrace(state.sourceImageB64, state.scene?.title);
$("genProcBtn").onclick = () => runProcedural(null);

$("reviseBtn").onclick = () => {
  const ch = $("changeInput").value.trim();
  if (!ch) return;
  if (state.sourceImageB64 || state.scene?.mode === "traced") {
    runNanoBanana(ch);
  } else {
    runProcedural(ch);
  }
};

$("loadPresetBtn").onclick = async () => {
  const id = $("presetSelect").value;
  if (!id) return;
  try {
    const preset = await api(`/api/presets/${id}`);
    pushUndo();
    state.scene = preset;
    state.sourceImageB64 = null;
    state.interactionId = null;
    updateSourceThumb();
    await runBuild();
    showToast(`Loaded "${preset.title}"`);
  } catch (e) {
    setBusy(false, e.message, true);
  }
};

function clearArtwork() {
  pushUndo();
  state.scene = null;
  state.sourceImageB64 = null;
  state.interactionId = null;
  updateSourceThumb();
  $("qaBox").hidden = true;
  runBuild();
}
$("plainBtn").onclick = clearArtwork;
$("clearArtBtn").onclick = clearArtwork;

$("undoBtn").onclick = () => {
  const prev = state.history.pop();
  if (!prev) return;
  state.scene = prev.scene;
  state.sourceImageB64 = prev.sourceImageB64;
  state.sourceMime = prev.sourceMime || "image/png";
  state.interactionId = prev.interactionId;
  updateSourceThumb();
  runBuild();
};

// ---------------------------------------------------------------------------
// Gemini Vision QA
// ---------------------------------------------------------------------------
$("qaBtn").onclick = async () => {
  setBusy(true, "Gemini Vision is inspecting your rendered preview…");
  try {
    const rep = await api("/api/qa", {
      method: "POST",
      body: JSON.stringify({
        cfg: getCfg(),
        scene: state.scene,
        settings: state.settings,
        description: $("desc").value.trim() || $("procDesc").value.trim() || state.scene?.title || "",
      }),
    });
    const qa = $("qaBox");
    qa.hidden = false;
    qa.innerHTML = `
      <div class="qa-score-row">
        <span class="qa-score">${rep.score}/10</span>
        <span class="card-badge">${escapeHtml(rep.verdict.replace("_", " "))}</span>
        <span style="font-weight:600;font-size:13px">${escapeHtml(rep.summary)}</span>
      </div>
      ${rep.strengths?.length ? `<div class="layer-stats" style="margin-top:4px"><b>Strengths:</b> ${rep.strengths.map(escapeHtml).join(" · ")}</div>` : ""}
      ${rep.issues?.length ? `<div style="color:var(--warn);font-size:12.5px;margin-top:4px"><b>Issues:</b> ${rep.issues.map(escapeHtml).join(" · ")}</div>` : ""}
      ${rep.suggested_revision ? `<div class="btn-row"><button type="button" id="applyQaFix" class="btn btn-sm btn-primary">Use Suggested Revision</button><span class="layer-stats" style="align-self:center">"${escapeHtml(rep.suggested_revision)}"</span></div>` : ""}
    `;
    const fixBtn = $("applyQaFix");
    if (fixBtn) {
      fixBtn.onclick = () => {
        $("changeInput").value = rep.suggested_revision;
        $("changeInput").focus();
        showToast("Copied suggested revision into Revise Artwork.");
      };
    }
    setBusy(false, "Vision QA complete.");
  } catch (e) {
    setBusy(false, e.message, true);
  }
};

// ---------------------------------------------------------------------------
// Downloads, Exports & Saved Library
// ---------------------------------------------------------------------------
function triggerBlobDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function downloadExport(endpoint, filename) {
  try {
    const blob = await api(endpoint, {
      method: "POST",
      body: JSON.stringify({
        cfg: getCfg(),
        scene: state.scene,
        settings: state.settings,
        showZone: $("showZone").checked,
      }),
    });
    triggerBlobDownload(blob, filename);
    $("exportStatus").textContent = `Downloaded ${filename}`;
    showToast(`Downloaded ${filename}`);
  } catch (e) {
    $("exportStatus").textContent = "Export error: " + e.message;
  }
}

$("zipBtn").onclick = () => downloadExport("/api/export/zip", "shadowbox-bundle.zip");
$("combBtn").onclick = () => downloadExport("/api/export/combined", "combined.svg");
$("jsonBtn").onclick = () => {
  const payload = JSON.stringify({ version: 2, cfg: getCfg(), settings: state.settings, scene: state.scene }, null, 2);
  triggerBlobDownload(new Blob([payload], { type: "application/json" }), "design.json");
  $("exportStatus").textContent = "Downloaded design.json";
};

$("calibBtn").onclick = async () => {
  try {
    const blob = await api("/api/export/calibration");
    triggerBlobDownload(blob, "test-cut-6x5.svg");
    showToast("Downloaded 6×5 calibration test SVG");
  } catch (e) {
    $("savedStatus").textContent = e.message;
  }
};

$("addSizeBtn").onclick = async () => {
  const w = parseFloat($("nw").value);
  const h = parseFloat($("nh").value);
  const d = parseFloat($("nd").value);
  const lip = parseFloat($("nlip").value) || 0.25;
  if (!(w >= 4 && w <= 11.5 && h >= 4 && h <= 11.5 && d > 0)) {
    $("savedStatus").textContent = "Enter width & height between 4 and 11.5 in, plus usable depth.";
    return;
  }
  const name = `${w}x${h}x${d}`;
  if (!state.sizes.some((s) => s.name === name)) {
    state.sizes.push({ name, width_in: w, height_in: h, depth_in: d, lip_in: lip });
  }
  fillSizes(name);
  await persistConfig();
  runBuild();
  showToast(`Added box size ${name}`);
};

$("loadFile").onchange = async (e) => {
  const f = e.target.files[0];
  if (!f) return;
  try {
    const d = JSON.parse(await f.text());
    applyLoadedRecord(d);
    $("exportStatus").textContent = "Imported design file.";
    showToast("Design imported!");
  } catch (_) {
    $("exportStatus").textContent = "That file is not a valid design.json.";
  }
  e.target.value = "";
};

function applyLoadedRecord(d) {
  const c = d.cfg || d.fields || {};
  if (c.size && !state.sizes.some((s) => s.name === c.size) && c.W && c.H) {
    state.sizes.push({ name: c.size, width_in: c.W, height_in: c.H, depth_in: c.depth || 1, lip_in: 0.25 });
    fillSizes(c.size);
  } else if (c.size) {
    $("size").value = c.size;
  }
  if (c.layers) fillLayerSelects(c.layers, c.textLayer || c.layers);
  ["text", "font", "style", "textPos", "lineHeight", "winShape", "winW", "winH", "winY"].forEach((k) => {
    if (c[k] !== undefined && $(k)) $(k).value = c[k];
  });
  if (c.stepped !== undefined) $("stepped").checked = !!c.stepped;
  if (d.settings && d.settings.layer_number) {
    state.settings = d.settings;
    renderCalibrationFields();
  }
  state.scene = d.scene || null;
  state.sourceImageB64 = d.sourceImageB64 || null;
  state.interactionId = d.interactionId || null;
  updateSourceThumb();
  runBuild();
}

async function refreshGallery() {
  try {
    const res = await api("/api/designs");
    const list = $("galleryList");
    if (!res.designs.length) {
      list.innerHTML = `<div class="layer-stats">No saved designs yet. Save your current project above to access it from any device.</div>`;
      return;
    }
    list.replaceChildren(
      ...res.designs.map((item) => {
        const row = document.createElement("div");
        row.className = "gallery-item";
        const left = document.createElement("div");
        left.innerHTML = `<div class="gallery-title">${escapeHtml(item.name)}</div><div class="gallery-meta">${escapeHtml(item.size)} · ${item.layers} layers · ${escapeHtml(item.mode)}</div>`;
        const btns = document.createElement("div");
        btns.style.display = "flex";
        btns.style.gap = "6px";
        const openBtn = document.createElement("button");
        openBtn.type = "button";
        openBtn.className = "btn btn-sm";
        openBtn.textContent = "Open";
        openBtn.onclick = async () => {
          const rec = await api(`/api/designs/${item.id}`);
          applyLoadedRecord(rec);
          showToast(`Opened "${rec.name}"`);
        };
        const delBtn = document.createElement("button");
        delBtn.type = "button";
        delBtn.className = "btn btn-sm btn-danger";
        delBtn.textContent = "Delete";
        delBtn.onclick = async () => {
          await api(`/api/designs/${item.id}`, { method: "DELETE" });
          refreshGallery();
          showToast("Deleted saved design.");
        };
        btns.append(openBtn, delBtn);
        row.append(left, btns);
        return row;
      })
    );
  } catch (_) {}
}

$("saveServerBtn").onclick = async () => {
  const name = $("saveName").value.trim() || state.scene?.title || "Untitled Shadowbox";
  try {
    await api("/api/designs", {
      method: "POST",
      body: JSON.stringify({
        name,
        cfg: getCfg(),
        scene: state.scene,
        settings: state.settings,
        sourceImageB64: state.sourceImageB64,
        interactionId: state.interactionId,
      }),
    });
    $("saveName").value = "";
    refreshGallery();
    showToast(`Saved "${name}" to library`);
  } catch (e) {
    $("exportStatus").textContent = "Could not save: " + e.message;
  }
};
$("refreshGalleryBtn").onclick = refreshGallery;

// ---------------------------------------------------------------------------
// Input Event Wiring
// ---------------------------------------------------------------------------
$("text").addEventListener("input", () => scheduleBuild(220, true));
$("text").addEventListener("change", () => scheduleBuild(60, true));

["size", "font", "style", "textPos", "textLayer", "lineHeight", "winShape", "winW", "winH", "winY", "stepped"].forEach((id) => {
  $(id).addEventListener("input", () => scheduleBuild(220, false));
  $(id).addEventListener("change", () => scheduleBuild(60, false));
});

$("layers").addEventListener("change", () => {
  syncTextLayerOptions();
  scheduleBuild(60);
});

$("showZone").onchange = () => runBuild();
$("spellCheck").onchange = updateExportGate;
$("corner").onchange = async () => {
  state.settings.layer_number.corner = $("corner").value;
  await persistConfig();
  runBuild();
};

$("photo").onchange = (e) => {
  const f = e.target.files[0];
  if (!f) return;
  const rd = new FileReader();
  rd.onload = () => {
    state.photoDataUrl = String(rd.result || "");
    runBuild();
  };
  rd.readAsDataURL(f);
};

// ---------------------------------------------------------------------------
// Auth & Boot
// ---------------------------------------------------------------------------
$("loginForm").onsubmit = async (e) => {
  e.preventDefault();
  $("loginError").textContent = "";
  try {
    await api("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ password: $("loginPassword").value }),
    });
    $("loginPassword").value = "";
    $("loginModal").hidden = true;
    await bootApp();
  } catch (err) {
    $("loginError").textContent = err.message;
  }
};

$("logoutBtn").onclick = async () => {
  await api("/api/auth/logout", { method: "POST" });
  $("loginModal").hidden = false;
};

async function bootApp() {
  const cfg = await api("/api/config");
  state.settings = cfg.settings;
  state.sizes = cfg.sizes;
  state.geminiConfigured = cfg.geminiConfigured;

  const pill = $("geminiPill");
  if (cfg.geminiConfigured) {
    pill.classList.add("ready");
    $("geminiPillText").textContent = "Gemini Ready";
  } else {
    pill.classList.remove("ready");
    $("geminiPillText").textContent = "Add GEMINI_API_KEY in .env";
  }

  $("imageModel").replaceChildren(...cfg.models.image.map((m) => new Option(m.label, m.id)));
  $("imageModel").value = cfg.models.defaultImage;
  $("textModel").replaceChildren(...cfg.models.text.map((m) => new Option(m.label, m.id)));
  $("textModel").value = cfg.models.defaultText;
  $("presetSelect").replaceChildren(...cfg.presets.map((p) => new Option(p.title, p.id)));

  fillSizes();
  fillLayerSelects(state.settings.default_layers || 5);
  renderCalibrationFields();

  // Load first starter preset on initial open so the stage looks rich right away
  if (!state.scene && cfg.presets.length) {
    state.scene = await api(`/api/presets/${cfg.presets[0].id}`);
  }
  await runBuild();
  await refreshGallery();
}

(async () => {
  initTheme();
  try {
    const auth = await fetch("/api/auth/status", { credentials: "same-origin" }).then((r) => r.json());
    state.authRequired = auth.authRequired;
    $("logoutBtn").hidden = !auth.authRequired;
    if (auth.authRequired && !auth.authenticated) {
      $("loginModal").hidden = false;
      return;
    }
    await bootApp();
  } catch (e) {
    $("checksBox").innerHTML = `<div class="checks-banner bad">Failed to connect to server: ${escapeHtml(e.message)}</div>`;
  }
})();
