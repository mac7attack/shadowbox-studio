"""Convert TrueType/OpenType font text into welded Shapely polygons."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Iterable

from fontTools.pens.recordingPen import RecordingPen
from fontTools.ttLib import TTFont
from shapely.affinity import scale as shp_scale, translate as shp_translate
from shapely.geometry import Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from backend.config import FONTS_DIR

FONT_FILES: dict[str, tuple[str, str]] = {
    "script": ("Great Vibes (script)", "GreatVibes-Regular.ttf"),
    "pacifico": ("Pacifico (script)", "Pacifico-Regular.ttf"),
    "serif": ("Playfair Display (serif)", "PlayfairDisplay-Bold.ttf"),
    "sans": ("Montserrat (sans)", "Montserrat-Bold.ttf"),
    "stencil": ("Allerta Stencil (stencil)", "AllertaStencil-Regular.ttf"),
}


def list_fonts() -> list[dict[str, str]]:
    out = []
    for key, (label, filename) in FONT_FILES.items():
        path = FONTS_DIR / filename
        out.append({"id": key, "label": label, "available": str(path.exists())})
    return out


@lru_cache(maxsize=8)
def _load_font(font_key: str) -> TTFont:
    if font_key not in FONT_FILES:
        font_key = "sans"
    filename = FONT_FILES[font_key][1]
    path = FONTS_DIR / filename
    if not path.exists():
        # Try any available font in FONTS_DIR
        candidates = sorted(FONTS_DIR.glob("*.ttf")) + sorted(FONTS_DIR.glob("*.otf"))
        if not candidates:
            raise FileNotFoundError(f"Font file missing: {path}. Run scripts/download_fonts.py")
        path = candidates[0]
    return TTFont(str(path))


def _sample_quad(p0, p1, p2, steps: int = 10) -> list[tuple[float, float]]:
    pts = []
    for i in range(1, steps + 1):
        t = i / steps
        u = 1.0 - t
        x = u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0]
        y = u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]
        pts.append((x, y))
    return pts


def _sample_cubic(p0, p1, p2, p3, steps: int = 12) -> list[tuple[float, float]]:
    pts = []
    for i in range(1, steps + 1):
        t = i / steps
        u = 1.0 - t
        x = (u**3) * p0[0] + 3 * (u**2) * t * p1[0] + 3 * u * (t**2) * p2[0] + (t**3) * p3[0]
        y = (u**3) * p0[1] + 3 * (u**2) * t * p1[1] + 3 * u * (t**2) * p2[1] + (t**3) * p3[1]
        pts.append((x, y))
    return pts


def _recording_to_rings(commands: Iterable) -> list[list[tuple[float, float]]]:
    rings: list[list[tuple[float, float]]] = []
    cur: list[tuple[float, float]] = []
    last = (0.0, 0.0)

    for op, pts in commands:
        if op == "moveTo":
            if len(cur) >= 3:
                rings.append(cur)
            last = pts[0]
            cur = [last]
        elif op == "lineTo":
            last = pts[0]
            cur.append(last)
        elif op == "qCurveTo":
            # TrueType quadratic splines may have multiple off-curve points with implied midpoints
            if not pts:
                continue
            off_pts = list(pts)
            if off_pts[-1] is None:
                # Closed all-off-curve contour
                start_mid = (
                    (off_pts[-2][0] + off_pts[0][0]) / 2.0,
                    (off_pts[-2][1] + off_pts[0][1]) / 2.0,
                )
                cur = [start_mid]
                last = start_mid
                seq = off_pts[:-1]
                for i in range(len(seq)):
                    p1 = seq[i]
                    p_next = seq[(i + 1) % len(seq)]
                    p2 = ((p1[0] + p_next[0]) / 2.0, (p1[1] + p_next[1]) / 2.0)
                    cur.extend(_sample_quad(last, p1, p2))
                    last = p2
            else:
                for i in range(len(off_pts) - 1):
                    p1 = off_pts[i]
                    if i == len(off_pts) - 2:
                        p2 = off_pts[i + 1]
                    else:
                        nxt = off_pts[i + 1]
                        p2 = ((p1[0] + nxt[0]) / 2.0, (p1[1] + nxt[1]) / 2.0)
                    cur.extend(_sample_quad(last, p1, p2))
                    last = p2
        elif op == "curveTo":
            if len(pts) == 3:
                cur.extend(_sample_cubic(last, pts[0], pts[1], pts[2]))
                last = pts[2]
        elif op in ("closePath", "endPath"):
            if len(cur) >= 3:
                rings.append(cur)
            cur = []

    if len(cur) >= 3:
        rings.append(cur)
    return rings


def _rings_to_geom(rings: list[list[tuple[float, float]]]) -> BaseGeometry:
    """Combine contours using even-odd parity (works for both TTF and OTF winding)."""
    polys: list[Polygon] = []
    for r in rings:
        if len(r) < 3:
            continue
        p = Polygon(r)
        if not p.is_valid:
            p = p.buffer(0)
        if not p.is_empty and p.area > 0:
            polys.append(p)
    if not polys:
        return Polygon()

    # Sort largest first; subtract holes contained in larger polygons (even-odd nesting)
    polys.sort(key=lambda g: g.area, reverse=True)
    result = Polygon()
    for p in polys:
        result = result.symmetric_difference(p)
    if not result.is_valid:
        result = result.buffer(0)
    return result


def text_to_geometry(font_key: str, text: str, size_in: float) -> BaseGeometry:
    """Render a single line of text to welded Shapely geometry in inches (Y-down SVG coords)."""
    if not text:
        return Polygon()
    tt = _load_font(font_key)
    upem = float(tt["head"].unitsPerEm)
    cmap = tt.getBestCmap() or {}
    glyph_set = tt.getGlyphSet()
    hmtx = tt["hmtx"]

    kern_pairs: dict[tuple[str, str], float] = {}
    if "kern" in tt:
        for table in tt["kern"].kernTables:
            for pair, val in getattr(table, "kernTable", {}).items():
                kern_pairs[pair] = float(val)

    scale_f = size_in / upem
    x_cursor = 0.0
    prev_glyph: str | None = None
    geoms: list[BaseGeometry] = []

    for ch in text:
        gname = cmap.get(ord(ch))
        if not gname or gname not in glyph_set:
            x_cursor += upem * 0.3
            prev_glyph = None
            continue

        if prev_glyph and (prev_glyph, gname) in kern_pairs:
            x_cursor += kern_pairs[(prev_glyph, gname)]

        pen = RecordingPen()
        glyph_set[gname].draw(pen)
        rings = _recording_to_rings(pen.value)
        g = _rings_to_geom(rings)
        if not g.is_empty:
            # Font coordinates are Y-up; flip to Y-down for SVG inches
            g = shp_translate(g, xoff=x_cursor, yoff=0.0)
            g = shp_scale(g, xfact=scale_f, yfact=-scale_f, origin=(0.0, 0.0))
            geoms.append(g)

        adv_width, _ = hmtx[gname]
        x_cursor += float(adv_width)
        prev_glyph = gname

    if not geoms:
        return Polygon()
    welded = unary_union(geoms)
    if not welded.is_valid:
        welded = welded.buffer(0)
    return welded
