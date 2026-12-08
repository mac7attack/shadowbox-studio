"""Google Gemini API client using official google-genai Interactions API (Nano Banana + Gemini 4)."""
from __future__ import annotations

import base64
import json
from typing import Any

from google import genai

from backend.config import GEMINI_API_KEY, GEMINI_IMAGE_MODEL, GEMINI_TEXT_MODEL

SUPPORTED_ASPECTS: list[tuple[str, float]] = [
    ("1:1", 1.0),
    ("4:5", 0.8),
    ("5:4", 1.25),
    ("3:4", 0.75),
    ("4:3", 1.3333),
    ("2:3", 0.6667),
    ("3:2", 1.5),
]


def _closest_aspect_ratio(width: float, height: float) -> str:
    ratio = width / max(0.1, height)
    best = min(SUPPORTED_ASPECTS, key=lambda item: abs(item[1] - ratio))
    return best[0]


def _get_client() -> genai.Client:
    if not GEMINI_API_KEY:
        raise RuntimeError(
            "GEMINI_API_KEY is not configured. Add your key to the .env file and restart the container."
        )
    return genai.Client(api_key=GEMINI_API_KEY)


def _keep_out_notes(
    width: float,
    height: float,
    txt_box: dict[str, float] | None,
    win_box: dict[str, float] | None,
) -> str:
    notes = ["DO NOT render any letters, words, text, signatures, or watermarks anywhere in the image."]
    if txt_box:
        x1 = int(round(txt_box["x"] / width * 100))
        x2 = int(round(txt_box["x2"] / width * 100))
        y1 = int(round(txt_box["y"] / height * 100))
        y2 = int(round(txt_box["y2"] / height * 100))
        notes.append(
            f"Leave a clean, uncluttered background area around x={x1}%..{x2}%, y={y1}%..{y2}% "
            "where separate vector text will be overlaid later."
        )
    if win_box:
        x1 = int(round(win_box["x"] / width * 100))
        x2 = int(round(win_box["x2"] / width * 100))
        y1 = int(round(win_box["y"] / height * 100))
        y2 = int(round(win_box["y2"] / height * 100))
        notes.append(
            f"Compose the artwork nicely around a central photo window opening at x={x1}%..{x2}%, y={y1}%..{y2}%."
        )
    return " ".join(notes)


def generate_papercut_image(
    description: str,
    width_in: float,
    height_in: float,
    num_layers: int,
    style_preset: str = "papercut",
    palette_hint: str = "",
    txt_box: dict[str, float] | None = None,
    win_box: dict[str, float] | None = None,
    model: str | None = None,
    previous_interaction_id: str | None = None,
    reference_image_b64: str | None = None,
    reference_mime: str = "image/png",
    change_request: str | None = None,
    photo_to_papercut: bool = False,
) -> dict[str, Any]:
    """Generate or revise a flat N-tone papercut illustration via Nano Banana."""
    client = _get_client()
    chosen_model = (model or GEMINI_IMAGE_MODEL).strip() or GEMINI_IMAGE_MODEL
    aspect = _closest_aspect_ratio(width_in, height_in)
    keep_out = _keep_out_notes(width_in, height_in, txt_box, win_box)

    style_desc = {
        "papercut": "layered flat cardstock papercut shadowbox art with crisp bold silhouettes",
        "storybook": "whimsical flat vector storybook papercut silhouette art with graceful organic curves",
        "minimal": "clean modern minimalist layered silhouette art with bold architectural shapes",
        "botanical": "ornate botanical and floral layered papercut silhouette art with bold connected vines and leaves",
    }.get(style_preset, "layered flat cardstock papercut shadowbox art")

    palette_text = f" Use a cohesive {palette_hint} color palette." if palette_hint else ""

    if change_request and previous_interaction_id:
        prompt = (
            f"Update this {num_layers}-tone flat papercut shadowbox illustration: {change_request}. "
            f"Keep strictly {num_layers} flat solid colors with zero gradients, zero drop shadows, zero fine grain, "
            f"bold connected cuttable silhouettes suitable for a Cricut cardstock cutter. {keep_out}"
        )
        interaction = client.interactions.create(
            model=chosen_model,
            input=prompt,
            previous_interaction_id=previous_interaction_id,
            response_format={"type": "image", "aspect_ratio": aspect, "image_size": "1K"},
        )
    elif photo_to_papercut and reference_image_b64:
        prompt = (
            f"Transform this reference photograph into {style_desc} designed for a {num_layers}-layer Cricut cardstock shadow box. "
            f"Simplify the entire scene into EXACTLY {num_layers} flat, solid, unshaded color bands ordered from background (lightest) to foreground (darkest). "
            f"No gradients, no photographic texture, no drop shadows, no tiny speckles, no thin fragile hairlines. "
            f"Connect foreground elements solidly to the edges or bottom so every layer cuts as one sturdy cardstock piece.{palette_text} "
            f"{('Additional direction: ' + description + '. ') if description else ''}{keep_out}"
        )
        interaction = client.interactions.create(
            model=chosen_model,
            input=[
                {"type": "text", "text": prompt},
                {"type": "image", "data": reference_image_b64, "mime_type": reference_mime},
            ],
            response_format={"type": "image", "aspect_ratio": aspect, "image_size": "1K"},
        )
    elif change_request and reference_image_b64:
        prompt = (
            f"Edit this {num_layers}-tone flat papercut illustration: {change_request}. "
            f"Preserve strictly {num_layers} flat solid color bands with zero gradients, zero drop shadows, "
            f"and bold connected silhouettes suitable for cardstock cutting. {keep_out}"
        )
        interaction = client.interactions.create(
            model=chosen_model,
            input=[
                {"type": "text", "text": prompt},
                {"type": "image", "data": reference_image_b64, "mime_type": reference_mime},
            ],
            response_format={"type": "image", "aspect_ratio": aspect, "image_size": "1K"},
        )
    else:
        prompt = (
            f"Create an original {style_desc} illustration for a {num_layers}-layer Cricut cardstock shadow box: {description}. "
            f"CRITICAL TECHNICAL STYLE REQUIREMENTS: "
            f"1) Use EXACTLY {num_layers} flat, solid, uniform color tones representing depth from back (lightest sky/backdrop) to front (darkest foreground frame/silhouette). "
            f"2) ZERO gradients, ZERO drop shadows, ZERO paper grain texture, ZERO glowing halo blur, ZERO tiny floating dots. "
            f"3) Every shape must be bold, smooth, high-contrast, and connected to the outer border or ground so it can be cut from 65 lb cardstock on a Cricut without fragile slivers. "
            f"4) Frame the edges nicely with depth overlap between layers and rich silhouette variety.{palette_text} "
            f"5) Original artwork only, no copyrighted characters or logos. {keep_out}"
        )
        interaction = client.interactions.create(
            model=chosen_model,
            input=prompt,
            response_format={"type": "image", "aspect_ratio": aspect, "image_size": "1K"},
        )

    out_img = getattr(interaction, "output_image", None)
    if not out_img or not getattr(out_img, "data", None):
        raise RuntimeError("Nano Banana did not return an image. Try simplifying or rephrasing the prompt.")

    raw_bytes = base64.b64decode(out_img.data)
    mime = getattr(out_img, "mime_type", None) or "image/png"
    return {
        "image_bytes": raw_bytes,
        "image_b64": out_img.data,
        "mime_type": mime,
        "interaction_id": getattr(interaction, "id", None),
        "model": chosen_model,
    }


PROCEDURAL_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "layers": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "layer": {"type": "integer"},
                    "colorName": {"type": "string"},
                    "hex": {"type": "string"},
                    "shapes": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "type": {
                                    "type": "string",
                                    "enum": [
                                        "ground",
                                        "polygon",
                                        "line",
                                        "circle",
                                        "ellipse",
                                        "rect",
                                        "pine",
                                        "tree",
                                        "cabin",
                                        "snowman",
                                        "star",
                                        "snowflake",
                                        "holly",
                                        "scallops",
                                        "stipple",
                                        "heart",
                                        "moon",
                                        "cloud",
                                    ],
                                },
                                "cut": {"type": "boolean"},
                                "smooth": {"type": "boolean"},
                                "x": {"type": "number"},
                                "y": {"type": "number"},
                                "w": {"type": "number"},
                                "h": {"type": "number"},
                                "r": {"type": "number"},
                                "rx": {"type": "number"},
                                "ry": {"type": "number"},
                                "width": {"type": "number"},
                                "tiers": {"type": "integer"},
                                "detail": {"type": "integer"},
                                "n": {"type": "integer"},
                                "rmin": {"type": "number"},
                                "rmax": {"type": "number"},
                                "seed": {"type": "integer"},
                                "points": {
                                    "type": "array",
                                    "items": {"type": "array", "items": {"type": "number"}},
                                },
                            },
                            "required": ["type"],
                        },
                    },
                },
                "required": ["layer", "colorName", "hex", "shapes"],
            },
        },
    },
    "required": ["title", "layers"],
}


def generate_procedural_scene(
    description: str,
    width_in: float,
    height_in: float,
    num_layers: int,
    top_border_in: float,
    border_step_in: float,
    txt_box: dict[str, float] | None = None,
    win_box: dict[str, float] | None = None,
    current_scene: dict[str, Any] | None = None,
    change_request: str | None = None,
    model: str | None = None,
) -> dict[str, Any]:
    """Generate or revise structured parametric shapes JSON using Gemini 4."""
    client = _get_client()
    chosen_model = (model or GEMINI_TEXT_MODEL).strip() or GEMINI_TEXT_MODEL
    keep_out = _keep_out_notes(width_in, height_in, txt_box, win_box)

    b_min = int(round(top_border_in / width_in * 100))
    b_max = int(round((top_border_in + (num_layers - 2) * border_step_in) / width_in * 100))

    prompt = (
        f"You design layered cardstock shadow box art. Box face {width_in} x {height_in} inches, {num_layers} layers. "
        f"Layer 1 is the solid back (sky or backdrop; give it a colorName and hex, empty shapes array). "
        f"Layer {num_layers} is the front. Layers 2..{num_layers} already have a rectangular frame ({b_min}-{b_max}% wide). "
        f"Add 4 to 10 rich shapes per layer growing from the frame/ground so each layer stays one connected piece: "
        f"front layers hold lower foreground/framing elements, back layers rise higher for clear depth separation. "
        f"Coordinates: x is 0-100 (% width), y is 0-100 (% height, 0 at top). Sizes (r, w, h, rx, ry, width) are % of width. "
        f"Use smooth:true on hills/polygons with 6+ points, mix large focal shapes with small accents (stars, snowflakes, holly, stipple with cut:true), "
        f"and vary sizes naturally. Keep details >= 1.5% wide. Original artwork only. {keep_out}\n"
        f"Scene requested: {description}\n"
    )
    if change_request and current_scene:
        # Strip tracedPath if present to keep prompt compact
        slim = {
            "title": current_scene.get("title", ""),
            "layers": [
                {k: v for k, v in l.items() if k != "tracedPath"}
                for l in current_scene.get("layers", [])
            ],
        }
        prompt += f"Current design JSON: {json.dumps(slim)}\nApply this change and return the complete updated JSON: {change_request}"

    interaction = client.interactions.create(
        model=chosen_model,
        input=prompt,
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": PROCEDURAL_SCHEMA,
        },
    )
    text = getattr(interaction, "output_text", None)
    if not text:
        raise RuntimeError("Gemini returned an empty procedural response.")
    data = json.loads(text)
    data["mode"] = "procedural"
    return data


QA_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "score": {"type": "integer"},
        "verdict": {"type": "string", "enum": ["ready", "needs_polish", "redo"]},
        "summary": {"type": "string"},
        "strengths": {"type": "array", "items": {"type": "string"}},
        "issues": {"type": "array", "items": {"type": "string"}},
        "suggested_revision": {"type": "string"},
    },
    "required": ["score", "verdict", "summary", "strengths", "issues", "suggested_revision"],
}


def critique_preview(
    preview_png_bytes: bytes,
    description: str,
    num_layers: int,
    errors: list[str],
    warnings: list[str],
    model: str | None = None,
) -> dict[str, Any]:
    """Use Gemini 4 Vision to inspect the rendered stacked shadowbox preview for craft & visual quality."""
    client = _get_client()
    chosen_model = (model or GEMINI_TEXT_MODEL).strip() or GEMINI_TEXT_MODEL
    b64 = base64.b64encode(preview_png_bytes).decode("utf-8")

    prompt = (
        f"You are an expert Cricut cardstock shadow box designer reviewing a rendered {num_layers}-layer preview.\n"
        f"Requested scene: {description or '(custom framed design)'}\n"
        f"Geometry validator errors: {errors}\n"
        f"Geometry validator warnings: {warnings}\n\n"
        "Inspect the image critically for: rough/jagged edges, awkward empty areas, flat composition lacking depth "
        "between layers, fragile thin bridges, cluttered silhouettes, or unreadable text. "
        "Give a score from 1 to 10, verdict ('ready', 'needs_polish', or 'redo'), concise summary, "
        "2-3 strengths, concrete visual issues (if any), and a single actionable suggested_revision prompt "
        "the user can click to refine the artwork."
    )

    interaction = client.interactions.create(
        model=chosen_model,
        input=[
            {"type": "text", "text": prompt},
            {"type": "image", "data": b64, "mime_type": "image/png"},
        ],
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": QA_SCHEMA,
        },
    )
    text = getattr(interaction, "output_text", None)
    if not text:
        raise RuntimeError("Gemini Vision returned an empty QA report.")
    return json.loads(text)
