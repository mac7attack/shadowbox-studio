from __future__ import annotations

import json
import os
import secrets
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

DATA_DIR = Path(os.environ.get("DATA_DIR", ROOT_DIR / "data"))
FONTS_DIR = Path(os.environ.get("FONTS_DIR", ROOT_DIR / "fonts"))
DESIGNS_DIR = DATA_DIR / "designs"

DATA_DIR.mkdir(parents=True, exist_ok=True)
DESIGNS_DIR.mkdir(parents=True, exist_ok=True)

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
APP_PASSWORD = os.environ.get("APP_PASSWORD", "").strip()
SESSION_SECRET = os.environ.get("SESSION_SECRET", "").strip() or secrets.token_hex(32)
GEMINI_IMAGE_MODEL = os.environ.get("GEMINI_IMAGE_MODEL", "gemini-nano-banana-2.1").strip() or "gemini-nano-banana-2.1"
GEMINI_TEXT_MODEL = os.environ.get("GEMINI_TEXT_MODEL", "gemini-4-hydrogen").strip() or "gemini-4-hydrogen"

DEFAULT_SETTINGS: dict[str, Any] = {
    "calibrated": False,
    "default_layers": 5,
    "top_border_in": 0.9,
    "border_step_in": 0.1,
    "paper_thickness_in": 0.01,
    "spacer_thickness_in": 0.0625,
    "min_stroke_in": 0.06,
    "min_gap_in": 0.06,
    "layer_number": {
        "corner": "bottom-right",
        "height_in": 0.35,
        "clearance_in": 0.15,
        "inset_in": 0.25,
    },
    "photo_window": {
        "overlap_in": 0.25,
        "min_border_in": 0.5,
        "step_in": 0.125,
    },
}

DEFAULT_SIZES: list[dict[str, Any]] = [
    {"name": "8x8x1", "width_in": 8.0, "height_in": 8.0, "depth_in": 1.0, "lip_in": 0.25},
    {"name": "8x10x1 portrait", "width_in": 8.0, "height_in": 10.0, "depth_in": 1.0, "lip_in": 0.25},
    {"name": "8x10x1 landscape", "width_in": 10.0, "height_in": 8.0, "depth_in": 1.0, "lip_in": 0.25},
]


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def _settings_path() -> Path:
    return DATA_DIR / "settings.json"


def _sizes_path() -> Path:
    return DATA_DIR / "sizes.json"


def load_settings() -> dict[str, Any]:
    p = _settings_path()
    if p.exists():
        try:
            return _deep_merge(DEFAULT_SETTINGS, json.loads(p.read_text(encoding="utf-8")))
        except Exception:
            pass
    root_p = ROOT_DIR / "settings.json"
    if root_p.exists():
        try:
            merged = _deep_merge(DEFAULT_SETTINGS, json.loads(root_p.read_text(encoding="utf-8")))
            save_settings(merged)
            return merged
        except Exception:
            pass
    save_settings(DEFAULT_SETTINGS)
    return dict(DEFAULT_SETTINGS)


def save_settings(data: dict[str, Any]) -> dict[str, Any]:
    merged = _deep_merge(DEFAULT_SETTINGS, data)
    _settings_path().write_text(json.dumps(merged, indent=2), encoding="utf-8")
    return merged


def load_sizes() -> list[dict[str, Any]]:
    p = _sizes_path()
    if p.exists():
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(raw, list) and raw:
                return raw
        except Exception:
            pass
    save_sizes(DEFAULT_SIZES)
    return list(DEFAULT_SIZES)


def save_sizes(sizes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cleaned: list[dict[str, Any]] = []
    seen = set()
    for s in sizes:
        name = str(s.get("name", "")).strip()
        w = float(s.get("width_in", 0))
        h = float(s.get("height_in", 0))
        d = float(s.get("depth_in", 0))
        lip = float(s.get("lip_in", 0.25))
        if not name or name in seen or not (4.0 <= w <= 11.5 and 4.0 <= h <= 11.5 and d > 0):
            continue
        seen.add(name)
        cleaned.append({"name": name, "width_in": w, "height_in": h, "depth_in": d, "lip_in": lip})
    if not cleaned:
        cleaned = list(DEFAULT_SIZES)
    _sizes_path().write_text(json.dumps(cleaned, indent=2), encoding="utf-8")
    return cleaned
