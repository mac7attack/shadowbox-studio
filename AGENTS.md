# Shadowbox Studio

AI-powered web application that creates layered, single-color SVG files for Cricut Design Space to make shadow box gifts.
Powered by Google Gemini (**Nano Banana** image generation & conversational editing + **Gemini Vision** automated quality inspection) and a deterministic Python SVG geometry engine (`shapely`, `vtracer`, `fonttools`, `resvg-py`).

## Architecture & Deployment
- **Containerized Web App**: Python 3.12 + FastAPI backend serving a modern, responsive web frontend on a single container (`Dockerfile`, `compose.yaml` with `name: shadowbox-studio`).
- **Network Access**: Accessible from any browser on the local network (`http://<host-ip>:8085`) or remotely via a reverse proxy / tunnel with optional password authentication (`APP_PASSWORD`).
- **Configuration & Secrets**:
  - `.env` (never committed; template in `.env.example`):
    - `GEMINI_API_KEY` — Google Gemini API key (required for AI generation, photo-to-papercut stylization, and Vision QA).
    - `APP_PASSWORD` — Optional password protecting the web app (leave blank to allow open LAN access).
    - `GEMINI_IMAGE_MODEL` — Default `gemini-nano-banana-2.1` (also supports `gemini-3-pro-image` and `gemini-3.1-flash-lite-image`).
    - `GEMINI_TEXT_MODEL` — Default `gemini-4-hydrogen` (used for structured procedural layouts and Vision QA).
    - `PORT` — Host port mapped to container port `8000` (default `8085`).
- **Persistence**: Mounted Docker volume (`/app/data`) stores user-calibrated `settings.json`, custom `sizes.json`, and saved designs (`data/designs/`).
- **Fonts**: Open-licensed Google Fonts (Great Vibes, Pacifico, Playfair Display, Montserrat, Allerta Stencil) are downloaded into `/app/fonts` with their OFL license files during Docker build.
- **Deploy**: `docker compose up -d --build`, then verify with `docker compose ps` and `docker compose logs`.

## Defaults
- Machine: Cricut Maker 5, fine point blade
- Material: 65 lb cardstock, 12 x 12 in sheets
- Layers: 5 (configurable 3–8)
- Sizes: see `sizes.json` (`8x8x1`, `8x10x1 portrait`, `8x10x1 landscape`, plus custom sizes persisted in `/app/data`)
- Cut settings and limits: see `settings.json`

## SVG Rules (Enforced by `backend/engine.py`)
- One color per layer file. Filled, closed paths only (`fill-rule="evenodd"`).
- No strokes, live text, pattern fills, linked or embedded images, clipping paths, masks, or gradients in exported cut files.
- Set `width` and `height` in inches with a matching `viewBox`.
- Maximum cut area on a 12 x 12 mat: `11.5 x 11.5 in`.
- Every layer shares the same outer rectangle and alignment.
- Each layer cuts as one connected piece. No floating islands.
- Respect minimum stroke (`min_stroke_in`) and gap (`min_gap_in`) widths in `settings.json`.

## AI & Design Quality Pipeline
1. **Nano Banana Papercut Art (`gemini-nano-banana-2.1` / `gemini-3-pro-image`)** — Primary artwork mode:
   - Uses `google-genai` Interactions API (`client.interactions.create`) with aspect ratio matched to the shadow box (`1:1`, `4:5`, `5:4`, `3:4`, `4:3`).
   - Prompted for flat, posterized, high-contrast papercut layers with bold connected silhouettes, clear depth separation, and **no baked-in text**.
   - **Conversational revisions**: Uses `previous_interaction_id` (or reference image input) so follow-up edits refine the existing artwork naturally.
   - **Photo-to-Shadowbox mode**: Passes an uploaded photo to Nano Banana to restyle into clean flat papercut tonal bands before vectorization.
2. **Tonal Separation & Vector Tracing (`backend/tracer.py`)**:
   - Reduces generated/uploaded images into *N* distinct tonal bands ordered back-to-front using luminance-ordered color quantization.
   - Traces each band with `vtracer`, filters tiny dust specks (`< 0.005 in²`) before bridging, simplifies curves to keep Cricut Design Space responsive (`< 30,000` points/layer), and enforces cumulative overlap (`>= 0.05 in`) so stacked cardstock looks solid.
3. **Procedural Vector Mode (`gemini-4-hydrogen`)**:
   - Fast structured-JSON mode using Gemini Interactions API structured output (`response_format={"type": "text", "mime_type": "application/json", "schema": ...}`) driving parametric motifs (hills, tiered pines, trees, cabins, snowmen, 6-fold snowflakes, holly, scallops, stipple snow/stars, moons, hearts, clouds).
4. **Deterministic Geometry & Validation (`shapely` + `fonttools`)**:
   - Builds frames, applies morphological cleanup for `min_stroke_in` / `min_gap_in`, rounds sharp inner corners (`0.02 in`), welds and bridges text, cuts photo windows, places stencil layer numbers, auto-bridges floating islands, and validates every rule before allowing export.
5. **Automated Vision QA (`gemini-4-hydrogen`)**:
   - Renders `preview.png` and `check.png` via `resvg-py` and optionally evaluates composition, empty space, silhouette separation, and readability using Gemini Vision.

## Text Rules
- Use fonts from `fonts/` only (`fonttools` outlines converted to `shapely` polygons).
- Weld overlapping letters.
- Cut-out text: add bridges so letter counters/centers do not fall out.
- Raised text: connect letters, dots, and punctuation to a base bar, banner, or frame.
- Never alter the user's exact wording; require spelling approval checkbox before export.

## Layer Numbers
- Number layers from back to front; backmost is `1`.
- Cut the number out of every layer except the top layer (`N`).
- Same corner and position on every numbered layer (default: `bottom-right`).
- Use stencil digits (`Allerta Stencil`) so centers do not fall out.
- Reserve a clear zone (`inset_in + digit + clearance_in`) with no design cuts, text, or photo windows entering it.
- The top layer is solid over that zone so numbers are hidden after assembly.
- On conflict, automatically relocate to a clear corner on ALL layers and warn the user.

## Photo Window (Optional)
- Shapes: `none`, `square`, `rectangle`, `oval`, `circle` (default centered, adjustable vertical offset).
- Cut through every layer above layer 1; layer 1 stays solid behind the window.
- Optional stepped mode widens each higher layer's window by `photo_window.step_in`.
- Enforces `photo_window.min_border_in` of solid cardstock around the window and reports minimum photo print size (`+ 2 * overlap_in`).

## Depth Check
- `total_depth = layers * paper_thickness_in + (layers - 1) * spacer_thickness_in`.
- Must fit within box usable depth; blocks export with an error if exceeded.

## Export Bundle (`.zip`)
- `layer-1.svg` ... `layer-N.svg` (1 = back, ready for Cricut Design Space)
- `combined.svg` (distinct color per layer + `1 in` magenta scale check square)
- `preview.png`, `check.png` (high-res rendered previews via `resvg-py`)
- `notes.md` (cardstock colors, exact Design Space dimensions, spacers, assembly steps)
- `design.json` (complete repeatable design state)

## Calibration
- Built-in test-cut generator (`6 x 5 in` SVG with `1 in` square, thin bars/gaps from `0.03` to `0.10 in`, sample script lettering, and stencil digits `1–8`).
- Record measured box opening, usable depth, lip coverage, and cut tolerances in the web UI's Calibration panel (persisted to `/app/data/settings.json` and `/app/data/sizes.json`).

## Original Artwork Only
- Never copy copyrighted characters or logos.
