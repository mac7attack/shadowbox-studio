"""End-to-end smoke tests for the deployed Shadowbox Studio container."""
from __future__ import annotations

import base64
import io
import json
import sys
import urllib.request
import zipfile

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"


def req(method: str, path: str, body: dict | None = None) -> tuple[int, bytes, dict]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"} if data is not None else {}
    r = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(r, timeout=60) as resp:
        return resp.status, resp.read(), dict(resp.headers)


def main() -> None:
    # 1. Health & Config
    st, raw, _ = req("GET", "/api/health")
    assert st == 200
    health = json.loads(raw)
    print("HEALTH:", health)
    assert health["status"] == "ok"
    assert all(f["available"] == "True" for f in health["fonts"]), f"Missing fonts: {health['fonts']}"

    st, raw, _ = req("GET", "/api/config")
    assert st == 200
    cfg_resp = json.loads(raw)
    assert len(cfg_resp["sizes"]) >= 3
    assert len(cfg_resp["presets"]) >= 3

    # 2. Test all presets + all 5 fonts + raised & cut text + photo windows
    for preset_meta in cfg_resp["presets"]:
        _, praw, _ = req("GET", f"/api/presets/{preset_meta['id']}")
        preset = json.loads(praw)
        _, braw, _ = req(
            "POST",
            "/api/build",
            {
                "cfg": {
                    "W": 8,
                    "H": 8,
                    "depth": 1.0,
                    "size": "8x8x1",
                    "layers": 5,
                    "text": "Happy Holidays!",
                    "font": "script",
                    "style": "raised",
                    "textPos": "top",
                    "textLayer": 5,
                    "lineHeight": 0.9,
                    "winShape": "none",
                },
                "scene": preset,
                "showZone": True,
            },
        )
        built = json.loads(braw)
        assert built["errors"] == [], f"Preset {preset_meta['id']} had errors: {built['errors']}"
        assert len(built["thumbs"]) == 5
        print(f"PRESET {preset_meta['id']}: OK (warnings={len(built['warnings'])}, info={len(built['info'])})")

    # 3. Test all 5 fonts & stepped oval photo window
    for font_key in ("script", "pacifico", "serif", "sans", "stencil"):
        _, braw, _ = req(
            "POST",
            "/api/build",
            {
                "cfg": {
                    "W": 8,
                    "H": 10,
                    "depth": 1.0,
                    "size": "8x10x1 portrait",
                    "layers": 5,
                    "text": "Family 2026",
                    "font": font_key,
                    "style": "cut" if font_key == "stencil" else "raised",
                    "textPos": "top",
                    "textLayer": 5,
                    "lineHeight": 0.85,
                    "winShape": "oval",
                    "winW": 3.5,
                    "winH": 4.5,
                    "winY": 0.7,
                    "stepped": True,
                },
                "scene": None,
            },
        )
        built = json.loads(braw)
        assert built["errors"] == [], f"Font {font_key} + oval window failed: {built['errors']}"
    print("ALL 5 FONTS + STEPPED OVAL PHOTO WINDOW: OK")

    # 4. Test vtracer + K-means image-to-layer tracing via /api/retrace
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (400, 400), (235, 242, 250))
    draw = ImageDraw.Draw(img)
    draw.ellipse((240, 40, 340, 140), fill=(180, 200, 225))
    draw.polygon([(0, 240), (140, 150), (280, 220), (400, 160), (400, 400), (0, 400)], fill=(120, 155, 190))
    draw.polygon([(0, 300), (160, 250), (310, 285), (400, 260), (400, 400), (0, 400)], fill=(60, 95, 135))
    draw.polygon([(0, 340), (400, 340), (400, 400), (0, 400)], fill=(20, 35, 60))
    draw.polygon([(50, 350), (95, 210), (140, 350)], fill=(20, 35, 60))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("utf-8")

    _, rraw, _ = req(
        "POST",
        "/api/retrace",
        {
            "cfg": {"W": 8, "H": 8, "depth": 1.0, "size": "8x8x1", "layers": 5, "winShape": "none"},
            "imageB64": b64,
            "invertTones": False,
            "smoothing": 1,
            "cumulative": True,
            "title": "Synthetic Trace Test",
        },
    )
    retraced = json.loads(rraw)
    assert retraced["build"]["errors"] == [], f"Retrace errors: {retraced['build']['errors']}"
    assert len(retraced["scene"]["layers"]) == 5
    print("VTRACER + K-MEANS RETRACE: OK")

    # 5. Test ZIP export (including resvg-py PNG previews), Combined SVG, and Calibration SVG
    _, zraw, _ = req(
        "POST",
        "/api/export/zip",
        {
            "cfg": {"W": 8, "H": 8, "depth": 1.0, "size": "8x8x1", "layers": 5, "winShape": "none"},
            "scene": retraced["scene"],
        },
    )
    with zipfile.ZipFile(io.BytesIO(zraw)) as zf:
        names = set(zf.namelist())
        for expected in ("layer-1.svg", "layer-5.svg", "combined.svg", "preview.png", "check.png", "notes.md", "design.json"):
            assert expected in names, f"Missing {expected} in ZIP: {names}"
            assert zf.getinfo(expected).file_size > 100, f"Empty {expected} in ZIP"
    print("ZIP EXPORT + RESVG PNG PREVIEWS: OK")

    _, calraw, _ = req("GET", "/api/export/calibration")
    assert b"<svg" in calraw and b'width="6.0in"' in calraw
    print("CALIBRATION SVG: OK")

    # 6. Test Save / List / Load / Delete design gallery persistence
    _, sraw, _ = req(
        "POST",
        "/api/designs",
        {
            "name": "Smoke Test Design",
            "cfg": {"W": 8, "H": 8, "depth": 1.0, "size": "8x8x1", "layers": 5, "winShape": "none"},
            "scene": retraced["scene"],
        },
    )
    saved = json.loads(sraw)
    did = saved["id"]
    _, lraw, _ = req("GET", "/api/designs")
    assert any(d["id"] == did for d in json.loads(lraw)["designs"])
    _, graw, _ = req("GET", f"/api/designs/{did}")
    assert json.loads(graw)["name"] == "Smoke Test Design"
    req("DELETE", f"/api/designs/{did}")
    print("SAVED DESIGNS CRUD: OK")

    print("\nALL SMOKE TESTS PASSED!")


if __name__ == "__main__":
    main()
