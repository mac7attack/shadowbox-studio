"""FastAPI server for Shadowbox Studio (Gemini Nano Banana + Cricut SVG Engine)."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import Cookie, Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.config import (
    APP_PASSWORD,
    DESIGNS_DIR,
    GEMINI_API_KEY,
    GEMINI_IMAGE_MODEL,
    GEMINI_TEXT_MODEL,
    ROOT_DIR,
    SESSION_SECRET,
    load_settings,
    load_sizes,
    save_settings,
    save_sizes,
)
from backend.engine import (
    build_calibration_svg,
    build_design,
    build_notes_md,
    build_zip_bytes,
    combined_svg,
    layer_svg,
    preview_svg,
    render_svg_to_png,
)
from backend.fonts import list_fonts
from backend.gemini_client import critique_preview, generate_papercut_image, generate_procedural_scene
from backend.tracer import trace_image_to_layers

FRONTEND_DIR = ROOT_DIR / "frontend"
SESSION_COOKIE = "sbx_session"

app = FastAPI(title="Shadowbox Studio", version="2.0.0")

# Built-in sample presets so users can test full SVG pipeline immediately even before adding an API key
SAMPLE_PRESETS: dict[str, dict[str, Any]] = {
    "winter-cabin": {
        "title": "Winter Cabin & Pines",
        "mode": "procedural",
        "layers": [
            {"layer": 1, "colorName": "Midnight Sky", "hex": "#162a47", "shapes": []},
            {
                "layer": 2,
                "colorName": "Distant Ridge",
                "hex": "#284c75",
                "shapes": [
                    {"type": "ground", "points": [[0, 56], [22, 42], [44, 52], [68, 38], [88, 48], [100, 54]]},
                    {"type": "moon", "x": 76, "y": 24, "r": 8},
                    {"type": "stipple", "x": 14, "y": 14, "w": 72, "h": 28, "n": 18, "rmin": 0.6, "rmax": 1.2, "seed": 7, "cut": True},
                ],
            },
            {
                "layer": 3,
                "colorName": "Pine Valley",
                "hex": "#4a789e",
                "shapes": [
                    {"type": "ground", "points": [[0, 68], [28, 60], [54, 66], [78, 58], [100, 66]]},
                    {"type": "pine", "x": 20, "y": 64, "w": 16, "h": 34, "tiers": 5},
                    {"type": "pine", "x": 34, "y": 66, "w": 13, "h": 26, "tiers": 4},
                    {"type": "pine", "x": 76, "y": 62, "w": 18, "h": 36, "tiers": 5},
                    {"type": "pine", "x": 86, "y": 67, "w": 14, "h": 28, "tiers": 4},
                ],
            },
            {
                "layer": 4,
                "colorName": "Snowy Meadow",
                "hex": "#9cc1d9",
                "shapes": [
                    {"type": "ground", "points": [[0, 78], [26, 72], [52, 76], [78, 71], [100, 77]]},
                    {"type": "cabin", "x": 50, "y": 77, "w": 22, "h": 22},
                    {"type": "snowman", "x": 28, "y": 76, "h": 14},
                    {"type": "pine", "x": 15, "y": 78, "w": 14, "h": 26, "tiers": 4},
                ],
            },
            {
                "layer": 5,
                "colorName": "Crisp Snow Frame",
                "hex": "#f2f5f8",
                "shapes": [
                    {"type": "ground", "points": [[0, 86], [24, 83], [52, 87], [78, 82], [100, 86]]},
                    {"type": "pine", "x": 14, "y": 89, "w": 18, "h": 32, "tiers": 4},
                    {"type": "pine", "x": 86, "y": 89, "w": 18, "h": 32, "tiers": 4},
                    {"type": "snowflake", "x": 20, "y": 36, "r": 5.2, "detail": 2},
                    {"type": "snowflake", "x": 80, "y": 38, "r": 4.6, "detail": 2},
                ],
            },
        ],
    },
    "mountain-moon": {
        "title": "Moonlit Mountain Forest",
        "mode": "procedural",
        "layers": [
            {"layer": 1, "colorName": "Warm Sunset", "hex": "#e8a87c", "shapes": []},
            {
                "layer": 2,
                "colorName": "Amber Peaks",
                "hex": "#c97a63",
                "shapes": [
                    {"type": "ground", "points": [[0, 52], [18, 36], [38, 48], [62, 30], [84, 46], [100, 50]]},
                    {"type": "circle", "x": 50, "y": 26, "r": 9},
                ],
            },
            {
                "layer": 3,
                "colorName": "Dusk Foothills",
                "hex": "#7c5268",
                "shapes": [
                    {"type": "ground", "points": [[0, 66], [25, 55], [50, 63], [75, 52], [100, 65]]},
                    {"type": "pine", "x": 24, "y": 60, "w": 12, "h": 24, "tiers": 4},
                    {"type": "pine", "x": 74, "y": 58, "w": 14, "h": 28, "tiers": 5},
                ],
            },
            {
                "layer": 4,
                "colorName": "Deep Twilight",
                "hex": "#3d3352",
                "shapes": [
                    {"type": "ground", "points": [[0, 77], [30, 71], [62, 76], [85, 70], [100, 76]]},
                    {"type": "pine", "x": 18, "y": 77, "w": 16, "h": 32, "tiers": 5},
                    {"type": "pine", "x": 34, "y": 76, "w": 13, "h": 26, "tiers": 4},
                    {"type": "pine", "x": 82, "y": 76, "w": 17, "h": 34, "tiers": 5},
                ],
            },
            {
                "layer": 5,
                "colorName": "Obsidian Foreground",
                "hex": "#181826",
                "shapes": [
                    {"type": "ground", "points": [[0, 86], [28, 82], [54, 87], [80, 81], [100, 86]]},
                    {"type": "pine", "x": 12, "y": 89, "w": 18, "h": 38, "tiers": 5},
                    {"type": "pine", "x": 88, "y": 89, "w": 18, "h": 38, "tiers": 5},
                    {"type": "star", "x": 26, "y": 22, "r": 3.2, "n": 5},
                    {"type": "star", "x": 74, "y": 24, "r": 2.8, "n": 5},
                ],
            },
        ],
    },
    "floral-heart": {
        "title": "Botanical Keepsake",
        "mode": "procedural",
        "layers": [
            {"layer": 1, "colorName": "Blush Cream", "hex": "#f9ebe2", "shapes": []},
            {
                "layer": 2,
                "colorName": "Soft Rose",
                "hex": "#e8b4b8",
                "shapes": [
                    {"type": "scallops", "x": 10, "y": 20, "w": 80, "r": 7},
                    {"type": "ground", "points": [[0, 80], [25, 74], [50, 78], [75, 73], [100, 80]]},
                ],
            },
            {
                "layer": 3,
                "colorName": "Dusty Mauve",
                "hex": "#b87687",
                "shapes": [
                    {"type": "ground", "points": [[0, 84], [25, 79], [50, 83], [75, 78], [100, 84]]},
                    {"type": "holly", "x": 20, "y": 78, "w": 24},
                    {"type": "holly", "x": 80, "y": 78, "w": 24},
                ],
            },
            {
                "layer": 4,
                "colorName": "Deep Berry",
                "hex": "#6d3b4d",
                "shapes": [
                    {"type": "heart", "x": 50, "y": 54, "r": 18},
                    {"type": "heart", "x": 50, "y": 54, "r": 11, "cut": True},
                    {"type": "ground", "points": [[0, 88], [30, 85], [70, 85], [100, 88]]},
                ],
            },
            {
                "layer": 5,
                "colorName": "Ivory Frame",
                "hex": "#fcfaf8",
                "shapes": [
                    {"type": "holly", "x": 18, "y": 22, "w": 20},
                    {"type": "holly", "x": 82, "y": 22, "w": 20},
                    {"type": "ground", "points": [[0, 91], [50, 89], [100, 91]]},
                ],
            },
        ],
    },
}


# ---------------------------------------------------------------------------
# Auth helpers (active whenever APP_PASSWORD is set in .env)
# ---------------------------------------------------------------------------
def _make_session_token() -> str:
    ts = str(int(time.time()))
    sig = hmac.new(SESSION_SECRET.encode(), f"ok:{ts}".encode(), hashlib.sha256).hexdigest()
    return f"{ts}.{sig}"


def _verify_session_token(token: str | None) -> bool:
    if not APP_PASSWORD:
        return True
    if not token or "." not in token:
        return False
    ts, sig = token.split(".", 1)
    expected = hmac.new(SESSION_SECRET.encode(), f"ok:{ts}".encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return False
    try:
        # 14-day sliding session
        return (time.time() - int(ts)) < 14 * 86400
    except Exception:
        return False


def require_auth(sbx_session: str | None = Cookie(default=None)) -> None:
    if APP_PASSWORD and not _verify_session_token(sbx_session):
        raise HTTPException(status_code=401, detail="Authentication required.")


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------
class LoginPayload(BaseModel):
    password: str


class BuildPayload(BaseModel):
    cfg: dict[str, Any]
    scene: dict[str, Any] | None = None
    settings: dict[str, Any] | None = None
    showZone: bool = False
    photoDataUrl: str = ""


class GenerateImagePayload(BaseModel):
    cfg: dict[str, Any]
    settings: dict[str, Any] | None = None
    description: str = ""
    stylePreset: str = "papercut"
    paletteHint: str = ""
    model: str | None = None
    invertTones: bool = False
    smoothing: int = Field(default=1, ge=0, le=3)
    cumulative: bool = True
    previousInteractionId: str | None = None
    referenceImageB64: str | None = None
    referenceMime: str = "image/png"
    changeRequest: str | None = None
    photoToPapercut: bool = False
    showZone: bool = False
    photoDataUrl: str = ""


class RetracePayload(BaseModel):
    cfg: dict[str, Any]
    settings: dict[str, Any] | None = None
    imageB64: str
    invertTones: bool = False
    smoothing: int = Field(default=1, ge=0, le=3)
    cumulative: bool = True
    title: str = "AI Papercut Design"
    showZone: bool = False
    photoDataUrl: str = ""


class GenerateProceduralPayload(BaseModel):
    cfg: dict[str, Any]
    settings: dict[str, Any] | None = None
    description: str
    currentScene: dict[str, Any] | None = None
    changeRequest: str | None = None
    model: str | None = None
    showZone: bool = False
    photoDataUrl: str = ""


class QAPayload(BaseModel):
    cfg: dict[str, Any]
    scene: dict[str, Any] | None = None
    settings: dict[str, Any] | None = None
    description: str = ""


class SaveDesignPayload(BaseModel):
    name: str
    cfg: dict[str, Any]
    scene: dict[str, Any] | None = None
    settings: dict[str, Any] | None = None
    sourceImageB64: str | None = None
    interactionId: str | None = None


class ConfigUpdatePayload(BaseModel):
    settings: dict[str, Any] | None = None
    sizes: list[dict[str, Any]] | None = None


# ---------------------------------------------------------------------------
# Health & Auth endpoints
# ---------------------------------------------------------------------------
@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "geminiConfigured": bool(GEMINI_API_KEY),
        "authRequired": bool(APP_PASSWORD),
        "imageModel": GEMINI_IMAGE_MODEL,
        "textModel": GEMINI_TEXT_MODEL,
        "fonts": list_fonts(),
    }


@app.get("/api/auth/status")
def auth_status(sbx_session: str | None = Cookie(default=None)):
    return {
        "authRequired": bool(APP_PASSWORD),
        "authenticated": _verify_session_token(sbx_session),
    }


@app.post("/api/auth/login")
def auth_login(payload: LoginPayload, response: Response):
    if not APP_PASSWORD:
        return {"authenticated": True}
    if not hmac.compare_digest(payload.password, APP_PASSWORD):
        raise HTTPException(status_code=401, detail="Incorrect password.")
    token = _make_session_token()
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=14 * 86400,
    )
    return {"authenticated": True}


@app.post("/api/auth/logout")
def auth_logout(response: Response):
    response.delete_cookie(SESSION_COOKIE)
    return {"authenticated": False}


# ---------------------------------------------------------------------------
# Config, Presets, and Build
# ---------------------------------------------------------------------------
@app.get("/api/config", dependencies=[Depends(require_auth)])
def get_config():
    return {
        "settings": load_settings(),
        "sizes": load_sizes(),
        "fonts": list_fonts(),
        "presets": [{"id": k, "title": v["title"]} for k, v in SAMPLE_PRESETS.items()],
        "models": {
            "image": [
                {"id": "gemini-nano-banana-2.1", "label": "Nano Banana 2.1 (Recommended)"},
                {"id": "gemini-3-pro-image", "label": "Nano Banana Pro (High Fidelity)"},
                {"id": "gemini-3.1-flash-lite-image", "label": "Nano Banana 2 Lite (Fastest)"},
            ],
            "text": [
                {"id": "gemini-4-hydrogen", "label": "Gemini 4 Hydrogen (Balanced)"},
                {"id": "gemini-4-argon", "label": "Gemini 4 Argon (Fast Reasoning)"},
                {"id": "gemini-4-neon", "label": "Gemini 4 Neon (High Intelligence)"},
            ],
            "defaultImage": GEMINI_IMAGE_MODEL,
            "defaultText": GEMINI_TEXT_MODEL,
        },
        "geminiConfigured": bool(GEMINI_API_KEY),
    }


@app.put("/api/config", dependencies=[Depends(require_auth)])
def update_config(payload: ConfigUpdatePayload):
    out: dict[str, Any] = {}
    if payload.settings is not None:
        out["settings"] = save_settings(payload.settings)
    else:
        out["settings"] = load_settings()
    if payload.sizes is not None:
        out["sizes"] = save_sizes(payload.sizes)
    else:
        out["sizes"] = load_sizes()
    return out


@app.get("/api/presets/{preset_id}", dependencies=[Depends(require_auth)])
def get_preset(preset_id: str):
    if preset_id not in SAMPLE_PRESETS:
        raise HTTPException(status_code=404, detail="Preset not found.")
    return SAMPLE_PRESETS[preset_id]


def _build_response(cfg: dict[str, Any], scene: dict[str, Any] | None, st: dict[str, Any], show_zone: bool, photo_url: str) -> dict[str, Any]:
    built = build_design(cfg, scene, st)
    stack_svg = preview_svg(built, st, show_zone=show_zone, photo_data_url=photo_url)
    thumbs = [
        {
            "n": l["n"],
            "color": l["color"],
            "hex": l["hex"],
            "nodes": l["nodes"],
            "bridges": l["bridges"],
            "pieces": l["pieces"],
            "svg": layer_svg(built, l),
        }
        for l in built["layers"]
    ]
    return {
        "W": built["W"],
        "H": built["H"],
        "N": built["N"],
        "depth": built["depth"],
        "boxDepth": built["boxDepth"],
        "title": built["title"],
        "errors": built["errors"],
        "warnings": built["warnings"],
        "info": built["info"],
        "zone": built["zone"],
        "txt": built["txt"],
        "win": built["win"],
        "round": built["round"],
        "stackSvg": stack_svg,
        "thumbs": thumbs,
    }


@app.post("/api/build", dependencies=[Depends(require_auth)])
def api_build(payload: BuildPayload):
    st = payload.settings or load_settings()
    try:
        return _build_response(payload.cfg, payload.scene, st, payload.showZone, payload.photoDataUrl)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Build failed: {exc}") from exc


# ---------------------------------------------------------------------------
# AI Generation (Nano Banana Image + Gemini 4 Procedural + Vision QA)
# ---------------------------------------------------------------------------
@app.post("/api/generate/image", dependencies=[Depends(require_auth)])
def api_generate_image(payload: GenerateImagePayload):
    st = payload.settings or load_settings()
    if not payload.description.strip() and not payload.photoToPapercut and not payload.changeRequest:
        raise HTTPException(status_code=400, detail="Please enter a scene description first.")

    # Pre-build frame/text/window to get exact keep-out coordinates
    base_built = build_design(payload.cfg, None, st)
    try:
        gen = generate_papercut_image(
            description=payload.description.strip(),
            width_in=base_built["W"],
            height_in=base_built["H"],
            num_layers=base_built["N"],
            style_preset=payload.stylePreset,
            palette_hint=payload.paletteHint.strip(),
            txt_box=(base_built["txt"] or {}).get("box"),
            win_box=base_built.get("win"),
            model=payload.model,
            previous_interaction_id=payload.previousInteractionId,
            reference_image_b64=payload.referenceImageB64,
            reference_mime=payload.referenceMime,
            change_request=payload.changeRequest,
            photo_to_papercut=payload.photoToPapercut,
        )
        scene = trace_image_to_layers(
            gen["image_bytes"],
            width_in=base_built["W"],
            height_in=base_built["H"],
            num_layers=base_built["N"],
            invert_tones=payload.invertTones,
            smoothing=payload.smoothing,
            cumulative=payload.cumulative,
        )
        scene["title"] = (payload.description.strip()[:48] or "AI Papercut Design")
        built_resp = _build_response(payload.cfg, scene, st, payload.showZone, payload.photoDataUrl)
        return {
            "scene": scene,
            "sourceImageB64": gen["image_b64"],
            "sourceMime": gen["mime_type"],
            "interactionId": gen["interaction_id"],
            "model": gen["model"],
            "build": built_resp,
        }
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Gemini Nano Banana generation failed: {exc}") from exc


@app.post("/api/retrace", dependencies=[Depends(require_auth)])
def api_retrace(payload: RetracePayload):
    """Re-quantize and re-trace an existing generated or uploaded image without calling Gemini."""
    st = payload.settings or load_settings()
    try:
        raw_b64 = payload.imageB64
        if "," in raw_b64:
            raw_b64 = raw_b64.split(",", 1)[1]
        img_bytes = base64.b64decode(raw_b64)
        W = float(payload.cfg.get("W", 8.0))
        H = float(payload.cfg.get("H", 8.0))
        N = max(3, min(8, int(payload.cfg.get("layers", 5))))
        scene = trace_image_to_layers(
            img_bytes,
            width_in=W,
            height_in=H,
            num_layers=N,
            invert_tones=payload.invertTones,
            smoothing=payload.smoothing,
            cumulative=payload.cumulative,
        )
        scene["title"] = payload.title or "Traced Shadowbox"
        built_resp = _build_response(payload.cfg, scene, st, payload.showZone, payload.photoDataUrl)
        return {"scene": scene, "build": built_resp}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Image tracing failed: {exc}") from exc


@app.post("/api/generate/procedural", dependencies=[Depends(require_auth)])
def api_generate_procedural(payload: GenerateProceduralPayload):
    st = payload.settings or load_settings()
    if not payload.description.strip():
        raise HTTPException(status_code=400, detail="Please enter a scene description first.")

    base_built = build_design(payload.cfg, None, st)
    try:
        scene = generate_procedural_scene(
            description=payload.description.strip(),
            width_in=base_built["W"],
            height_in=base_built["H"],
            num_layers=base_built["N"],
            top_border_in=float(st.get("top_border_in", 0.9)),
            border_step_in=float(st.get("border_step_in", 0.1)),
            txt_box=(base_built["txt"] or {}).get("box"),
            win_box=base_built.get("win"),
            current_scene=payload.currentScene,
            change_request=payload.changeRequest,
            model=payload.model,
        )
        built_resp = _build_response(payload.cfg, scene, st, payload.showZone, payload.photoDataUrl)
        return {"scene": scene, "build": built_resp}
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Gemini procedural generation failed: {exc}") from exc


@app.post("/api/qa", dependencies=[Depends(require_auth)])
def api_qa(payload: QAPayload):
    st = payload.settings or load_settings()
    try:
        built = build_design(payload.cfg, payload.scene, st)
        prev_svg = preview_svg(built, st, show_zone=False)
        png_bytes = render_svg_to_png(prev_svg, 1024)
        report = critique_preview(
            png_bytes,
            description=payload.description,
            num_layers=built["N"],
            errors=built["errors"],
            warnings=built["warnings"],
        )
        return report
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Vision QA failed: {exc}") from exc


# ---------------------------------------------------------------------------
# Export endpoints
# ---------------------------------------------------------------------------
@app.post("/api/export/zip", dependencies=[Depends(require_auth)])
def api_export_zip(payload: BuildPayload):
    st = payload.settings or load_settings()
    built = build_design(payload.cfg, payload.scene, st)
    if built["errors"]:
        raise HTTPException(status_code=400, detail="Fix all validation errors before exporting.")
    data = build_zip_bytes(built, payload.cfg, payload.scene, st)
    slug = re.sub(r"[^a-z0-9]+", "-", (built.get("title") or "shadowbox").lower()).strip("-") or "shadowbox"
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{slug}-shadowbox.zip"'},
    )


@app.post("/api/export/combined", dependencies=[Depends(require_auth)])
def api_export_combined(payload: BuildPayload):
    st = payload.settings or load_settings()
    built = build_design(payload.cfg, payload.scene, st)
    if built["errors"]:
        raise HTTPException(status_code=400, detail="Fix all validation errors before exporting.")
    return Response(
        content=combined_svg(built).encode("utf-8"),
        media_type="image/svg+xml",
        headers={"Content-Disposition": 'attachment; filename="combined.svg"'},
    )


@app.post("/api/export/layer/{layer_num}", dependencies=[Depends(require_auth)])
def api_export_layer(layer_num: int, payload: BuildPayload):
    st = payload.settings or load_settings()
    built = build_design(payload.cfg, payload.scene, st)
    if built["errors"]:
        raise HTTPException(status_code=400, detail="Fix all validation errors before exporting.")
    target = next((l for l in built["layers"] if l["n"] == layer_num), None)
    if not target:
        raise HTTPException(status_code=404, detail="Layer not found.")
    return Response(
        content=layer_svg(built, target).encode("utf-8"),
        media_type="image/svg+xml",
        headers={"Content-Disposition": f'attachment; filename="layer-{layer_num}.svg"'},
    )


@app.get("/api/export/calibration", dependencies=[Depends(require_auth)])
def api_export_calibration():
    st = load_settings()
    svg = build_calibration_svg(st)
    return Response(
        content=svg.encode("utf-8"),
        media_type="image/svg+xml",
        headers={"Content-Disposition": 'attachment; filename="test-cut-6x5.svg"'},
    )


# ---------------------------------------------------------------------------
# Saved designs gallery (/app/data/designs)
# ---------------------------------------------------------------------------
def _safe_id(name: str) -> str:
    slug = re.sub(r"[^a-z0-9_-]+", "-", name.lower()).strip("-")[:48] or "design"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return f"{stamp}-{slug}"


@app.get("/api/designs", dependencies=[Depends(require_auth)])
def list_designs():
    items = []
    for f in sorted(DESIGNS_DIR.glob("*.json"), reverse=True):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            items.append(
                {
                    "id": f.stem,
                    "name": d.get("name") or f.stem,
                    "savedAt": d.get("savedAt"),
                    "size": (d.get("cfg") or {}).get("size", ""),
                    "layers": (d.get("cfg") or {}).get("layers", 5),
                    "mode": (d.get("scene") or {}).get("mode", "plain"),
                }
            )
        except Exception:
            pass
    return {"designs": items}


@app.post("/api/designs", dependencies=[Depends(require_auth)])
def save_design(payload: SaveDesignPayload):
    did = _safe_id(payload.name)
    record = {
        "id": did,
        "name": payload.name.strip() or "Untitled Design",
        "savedAt": datetime.now(timezone.utc).isoformat(),
        "cfg": payload.cfg,
        "scene": payload.scene,
        "settings": payload.settings or load_settings(),
        "sourceImageB64": payload.sourceImageB64,
        "interactionId": payload.interactionId,
    }
    (DESIGNS_DIR / f"{did}.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    return {"id": did, "name": record["name"], "savedAt": record["savedAt"]}


@app.get("/api/designs/{design_id}", dependencies=[Depends(require_auth)])
def load_design(design_id: str):
    if not re.match(r"^[a-zA-Z0-9_-]+$", design_id):
        raise HTTPException(status_code=400, detail="Invalid design id.")
    p = DESIGNS_DIR / f"{design_id}.json"
    if not p.exists():
        raise HTTPException(status_code=404, detail="Design not found.")
    return json.loads(p.read_text(encoding="utf-8"))


@app.delete("/api/designs/{design_id}", dependencies=[Depends(require_auth)])
def delete_design(design_id: str):
    if not re.match(r"^[a-zA-Z0-9_-]+$", design_id):
        raise HTTPException(status_code=400, detail="Invalid design id.")
    p = DESIGNS_DIR / f"{design_id}.json"
    if p.exists():
        p.unlink()
    return {"deleted": design_id}


# ---------------------------------------------------------------------------
# Frontend Static Files
# ---------------------------------------------------------------------------
if FRONTEND_DIR.exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIR)), name="assets")


@app.get("/")
def serve_index():
    index_path = FRONTEND_DIR / "index.html"
    if not index_path.exists():
        return JSONResponse({"message": "Frontend not built yet."})
    return FileResponse(str(index_path))
