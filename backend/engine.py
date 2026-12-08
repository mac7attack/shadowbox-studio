"""Deterministic Cricut shadowbox geometry engine, validator, previewer, and exporter."""
from __future__ import annotations

import io
import json
import math
import zipfile
from typing import Any

import resvg_py
from shapely.affinity import translate as shp_translate
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box as shp_box
from shapely.geometry.base import BaseGeometry
from shapely.ops import nearest_points, unary_union

from backend.fonts import text_to_geometry
from backend.tracer import _svg_path_to_shapely, geometry_to_svg_d

CORNERS = ["bottom-right", "bottom-left", "top-right", "top-left"]
DELICATE_IN = 0.08


def _clean_poly(g: BaseGeometry) -> BaseGeometry:
    if g is None or g.is_empty:
        return Polygon()
    if not g.is_valid:
        g = g.buffer(0)
    if isinstance(g, (Polygon, MultiPolygon)):
        return g
    if hasattr(g, "geoms"):
        polys = [p for p in g.geoms if isinstance(p, (Polygon, MultiPolygon)) and not p.is_empty]
        if not polys:
            return Polygon()
        return unary_union(polys)
    return Polygon()


def _polygons(g: BaseGeometry) -> list[Polygon]:
    g = _clean_poly(g)
    if g.is_empty:
        return []
    if isinstance(g, Polygon):
        return [g]
    if isinstance(g, MultiPolygon):
        return sorted(list(g.geoms), key=lambda p: p.area, reverse=True)
    return []


def _node_count(g: BaseGeometry) -> int:
    total = 0
    for p in _polygons(g):
        total += len(p.exterior.coords)
        for h in p.interiors:
            total += len(h.coords)
    return total


def _rect(x: float, y: float, w: float, h: float) -> Polygon:
    return shp_box(x, y, x + w, y + h)


def _ellipse(cx: float, cy: float, rx: float, ry: float, n: int = 72) -> Polygon:
    pts = [
        (cx + rx * math.cos(2 * math.pi * i / n), cy + ry * math.sin(2 * math.pi * i / n))
        for i in range(n)
    ]
    return Polygon(pts)


def _smooth_catmull(pts: list[tuple[float, float]], closed: bool) -> list[tuple[float, float]]:
    if len(pts) < 3:
        return pts
    out: list[tuple[float, float]] = []
    n = len(pts)

    def at(i: int) -> tuple[float, float]:
        if closed:
            return pts[i % n]
        return pts[max(0, min(n - 1, i))]

    count = n if closed else n - 1
    for i in range(count):
        a, b, c, d = at(i - 1), at(i), at(i + 1), at(i + 2)
        for k in range(8):
            t = k / 8.0
            t2, t3 = t * t, t * t * t
            x = 0.5 * (
                2 * b[0]
                + (-a[0] + c[0]) * t
                + (2 * a[0] - 5 * b[0] + 4 * c[0] - d[0]) * t2
                + (-a[0] + 3 * b[0] - 3 * c[0] + d[0]) * t3
            )
            y = 0.5 * (
                2 * b[1]
                + (-a[1] + c[1]) * t
                + (2 * a[1] - 5 * b[1] + 4 * c[1] - d[1]) * t2
                + (-a[1] + 3 * b[1] - 3 * c[1] + d[1]) * t3
            )
            out.append((x, y))
    if not closed:
        out.append(pts[-1])
    return out


def _deterministic_rng(seed: Any):
    try:
        a = int(float(seed)) & 0xFFFFFFFF
    except Exception:
        a = 1
    if a == 0:
        a = 1

    def next_f() -> float:
        nonlocal a
        a = (a + 0x6D2B79F5) & 0xFFFFFFFF
        t = ((a ^ (a >> 15)) * (1 | a)) & 0xFFFFFFFF
        t = (t + (((t ^ (t >> 7)) * (61 | t)) & 0xFFFFFFFF) ^ t) & 0xFFFFFFFF
        return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296.0

    return next_f


def _procedural_shape(s: dict[str, Any], W: float, H: float) -> BaseGeometry:
    """Render one parametric shape dict (coordinates in 0-100% of box) to Shapely inches."""
    u = W / 100.0

    def num(key: str, default: float) -> float:
        v = s.get(key, default)
        try:
            f = float(v)
            return f if math.isfinite(f) else default
        except Exception:
            return default

    x = num("x", 50.0) * u
    y = num("y", 50.0) * H / 100.0
    w = num("w", 10.0) * u
    h = num("h", 15.0) * u
    r = num("r", 5.0) * u

    def pts() -> list[tuple[float, float]]:
        raw = s.get("points")
        if not isinstance(raw, list):
            return []
        out = []
        for p in raw[:200]:
            if isinstance(p, (list, tuple)) and len(p) >= 2:
                try:
                    out.append((float(p[0]) * u, float(p[1]) * H / 100.0))
                except Exception:
                    pass
        return out

    stype = str(s.get("type", "")).lower()
    if stype == "ground":
        p = sorted(pts(), key=lambda pt: pt[0])
        if len(p) < 2:
            return Polygon()
        p = _smooth_catmull(p, False)
        poly_pts = [(-0.1, p[0][1]), *p, (W + 0.1, p[-1][1]), (W + 0.1, H + 0.1), (-0.1, H + 0.1)]
        return _clean_poly(Polygon(poly_pts))

    if stype == "polygon":
        p = pts()
        if len(p) < 3:
            return Polygon()
        if s.get("smooth"):
            p = _smooth_catmull(p, True)
        return _clean_poly(Polygon(p))

    if stype == "line":
        p = pts()
        if len(p) < 2:
            return Polygon()
        if s.get("smooth"):
            p = _smooth_catmull(p, False)
        lw = max(0.04, num("width", 1.5) * u / 2.0)
        return _clean_poly(LineString(p).buffer(lw, cap_style=1, join_style=1))

    if stype == "circle":
        return _ellipse(x, y, max(0.02, r), max(0.02, r))

    if stype == "ellipse":
        return _ellipse(x, y, max(0.02, num("rx", 5.0) * u), max(0.02, num("ry", 3.0) * u))

    if stype == "rect":
        return _rect(x, y, max(0.02, w), max(0.02, h))

    if stype == "pine":
        n = max(3, min(7, int(round(num("tiers", 4)))))
        step = 0.85 / n
        geoms = [_rect(x - w * 0.07, y - h * 0.2, w * 0.14, h * 0.25)]
        for i in range(n):
            lo = 0.15 + i * step
            hi = 1.0 if i == n - 1 else min(1.0, lo + step * 1.9)
            k = 1.0 - 0.7 * i / n
            geoms.append(
                Polygon(
                    [
                        (x - w * k / 2, y - h * lo),
                        (x, y - h * (lo + step * 0.28)),
                        (x + w * k / 2, y - h * lo),
                        (x, y - h * hi),
                    ]
                )
            )
        return _clean_poly(unary_union(geoms))

    if stype == "tree":
        return _clean_poly(
            unary_union(
                [
                    _rect(x - w * 0.08, y - h * 0.5, w * 0.16, h * 0.52),
                    _ellipse(x, y - h * 0.7, w * 0.42, h * 0.3),
                    _ellipse(x - w * 0.25, y - h * 0.55, w * 0.25, h * 0.18),
                    _ellipse(x + w * 0.25, y - h * 0.55, w * 0.25, h * 0.18),
                ]
            )
        )

    if stype == "cabin":
        body = unary_union(
            [
                _rect(x - w / 2, y - h * 0.6, w, h * 0.62),
                Polygon([(x - w * 0.62, y - h * 0.56), (x, y - h), (x + w * 0.62, y - h * 0.56)]),
                _rect(x + w * 0.22, y - h * 0.98, w * 0.12, h * 0.3),
            ]
        )
        cutouts = unary_union(
            [
                _rect(x - w * 0.09, y - h * 0.32, w * 0.18, h * 0.27),
                _rect(x - w * 0.38, y - h * 0.42, w * 0.18, h * 0.18),
                _rect(x + w * 0.2, y - h * 0.42, w * 0.18, h * 0.18),
            ]
        )
        return _clean_poly(body.difference(cutouts))

    if stype == "star":
        n = max(4, min(12, int(round(num("n", 5)))))
        star_pts = []
        for i in range(n * 2):
            rad = r * 0.45 if i % 2 else r
            ang = math.pi * i / n - math.pi / 2
            star_pts.append((x + rad * math.cos(ang), y + rad * math.sin(ang)))
        return _clean_poly(Polygon(star_pts))

    if stype == "snowflake":
        lv = max(1, min(3, int(round(num("detail", 2)))))
        lines = []
        for i in range(6):
            ang = math.pi * i / 3.0
            ca, sa = math.cos(ang), math.sin(ang)
            lines.append(LineString([(x, y), (x + r * ca, y + r * sa)]))
            for j in range(lv):
                f = 0.34 + 0.22 * j
                ln = r * (0.4 - 0.08 * j)
                for d in (-0.9, 0.9):
                    bx, by = x + r * f * ca, y + r * f * sa
                    lines.append(LineString([(bx, by), (bx + ln * math.cos(ang + d), by + ln * math.sin(ang + d))]))
        hex_pts = [(x + r * 0.16 * math.cos(math.pi * i / 3), y + r * 0.16 * math.sin(math.pi * i / 3)) for i in range(6)]
        bw = max(0.035, r * 0.07)
        arms = unary_union([ln.buffer(bw, cap_style=1, join_style=1) for ln in lines])
        return _clean_poly(unary_union([arms, Polygon(hex_pts)]))

    if stype == "scallops":
        n = max(2, int(math.ceil(w / max(0.05, 1.7 * r))))
        sp = w / n
        geoms = [_rect(x, y - r * 2, w, r * 2)]
        for i in range(n):
            geoms.append(_ellipse(x + sp * (i + 0.5), y, r, r, 36))
        return _clean_poly(unary_union(geoms))

    if stype == "stipple":
        rng = _deterministic_rng(s.get("seed", 1))
        n = max(3, min(80, int(round(num("n", 20)))))
        lo = max(0.4, num("rmin", 0.8)) * u
        hi = max(lo, num("rmax", 2.0) * u)
        geoms = []
        for _ in range(n):
            rr = lo + rng() * (hi - lo)
            geoms.append(_ellipse(x + rng() * w, y + rng() * h, rr, rr, 20))
        return _clean_poly(unary_union(geoms))

    if stype == "holly":
        L = w * 0.5
        hw = L * 0.3
        geoms = []
        for deg in (-160, -90, -20):
            ang = math.radians(deg)
            ca, sa = math.cos(ang), math.sin(ang)
            top_pts, bot_pts = [], []
            for i in range(29):
                t = i / 28.0
                hh = hw * math.sin(math.pi * t) * (1.0 + 0.22 * math.cos(t * math.pi * 7))
                al = L * t
                top_pts.append((x + al * ca - hh * sa, y + al * sa + hh * ca))
                bot_pts.append((x + al * ca + hh * sa, y + al * sa - hh * ca))
            geoms.append(Polygon(top_pts + list(reversed(bot_pts))))
        br = w * 0.06
        geoms.extend(
            [
                _ellipse(x, y + br * 0.4, br, br, 24),
                _ellipse(x - br * 1.7, y + br * 1.5, br, br, 24),
                _ellipse(x + br * 1.7, y + br * 1.5, br, br, 24),
            ]
        )
        return _clean_poly(unary_union(geoms))

    if stype == "heart":
        hpts = []
        for i in range(64):
            t = 2 * math.pi * i / 64.0
            hx = x + r * (math.sin(t) ** 3)
            hy = y - r * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) / 16.0
            hpts.append((hx, hy))
        return _clean_poly(Polygon(hpts))

    if stype == "moon":
        return _clean_poly(_ellipse(x, y, r, r).difference(_ellipse(x + r * 0.5, y - r * 0.3, r * 0.85, r * 0.85)))

    if stype == "cloud":
        return _clean_poly(
            unary_union(
                [
                    _ellipse(x, y, w * 0.5, w * 0.17),
                    _ellipse(x - w * 0.15, y - w * 0.12, w * 0.22, w * 0.2),
                    _ellipse(x + w * 0.15, y - w * 0.08, w * 0.2, w * 0.16),
                ]
            )
        )

    if stype == "snowman":
        body = unary_union(
            [
                _ellipse(x, y - h * 0.2, h * 0.22, h * 0.21),
                _ellipse(x, y - h * 0.5, h * 0.16, h * 0.15),
                _ellipse(x, y - h * 0.74, h * 0.12, h * 0.12),
                _rect(x - h * 0.15, y - h * 0.87, h * 0.3, h * 0.05),
                _rect(x - h * 0.09, y - h, h * 0.18, h * 0.15),
            ]
        )
        eyes = unary_union(
            [
                _ellipse(x - h * 0.045, y - h * 0.76, 0.035, 0.035, 16),
                _ellipse(x + h * 0.045, y - h * 0.76, 0.035, 0.035, 16),
            ]
        )
        return _clean_poly(body.difference(eyes))

    return Polygon()


def _connect_islands(mat: BaseGeometry, bridge_width: float, avoid: BaseGeometry | None = None) -> tuple[BaseGeometry, int]:
    """Attach any disconnected floating islands to the main connected frame via shortest bridges."""
    bridges = 0
    for _ in range(30):
        comps = _polygons(mat)
        # Drop microscopic slivers (< 0.0008 in^2) that shouldn't be bridged
        kept = [c for i, c in enumerate(comps) if i == 0 or c.area > 0.0008]
        mat = _clean_poly(unary_union(kept)) if kept else Polygon()
        if len(kept) < 2:
            break

        main = kept[0]
        bars: list[BaseGeometry] = []
        for isl in kept[1:]:
            p_isl, p_main = nearest_points(isl, main)
            dx = p_main.x - p_isl.x
            dy = p_main.y - p_isl.y
            dist = math.hypot(dx, dy)
            if dist < 1e-6:
                continue
            ux, uy = dx / dist, dy / dist
            ext = bridge_width * 0.65
            wd = max(bridge_width, 0.20) if isl.area > 0.5 else bridge_width
            seg = LineString([(p_isl.x - ux * ext, p_isl.y - uy * ext), (p_main.x + ux * ext, p_main.y + uy * ext)])
            bars.append(seg.buffer(wd / 2.0, cap_style=1, join_style=1))
            bridges += 1

        if not bars:
            break
        mat = _clean_poly(unary_union([mat, *bars]))
        if avoid is not None and not avoid.is_empty:
            mat = _clean_poly(mat.difference(avoid))

    return mat, bridges


def _layout_text(cfg: dict[str, Any], W: float, H: float, border: float) -> dict[str, Any] | None:
    raw = str(cfg.get("text", "") or "")
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    if not lines:
        return None

    font_key = str(cfg.get("font", "script") or "script")
    style = str(cfg.get("style", "raised") or "raised")
    pos = str(cfg.get("textPos", "top") or "top")
    max_h = max(0.3, float(cfg.get("lineHeight", 1.2) or 1.2))
    max_w = max(1.0, W - 2 * border - 0.3)

    items = []
    for ln in lines:
        g1 = text_to_geometry(font_key, ln, 1.0)
        if g1.is_empty:
            continue
        minx, miny, maxx, maxy = g1.bounds
        bw, bh = max(1e-4, maxx - minx), max(1e-4, maxy - miny)
        k = min(max_w / bw, max_h / bh)
        gk = text_to_geometry(font_key, ln, k)
        b = gk.bounds
        items.append({"str": ln, "geom": gk, "b": b, "w": b[2] - b[0], "h": b[3] - b[1]})

    if not items:
        return None

    gap = 0.18 if style == "raised" else 0.12
    total_h = sum(i["h"] for i in items) + gap * (len(items) - 1)
    if pos == "top":
        y = border + 0.2
    elif pos == "bottom":
        y = H - border - 0.25 - total_h
    else:
        y = (H - total_h) / 2.0

    shapes = []
    bars = []
    for item in items:
        b = item["b"]
        dx = (W - item["w"]) / 2.0 - b[0]
        base = y - b[1]
        placed = shp_translate(item["geom"], xoff=dx, yoff=base)
        shapes.append(placed)
        # Support bar runs across opening near baseline for raised text
        bars.append(_rect(border - 0.05, y + item["h"] * 0.78, W - 2 * border + 0.1, 0.13))
        y += item["h"] + gap

    welded = _clean_poly(unary_union(shapes))
    bar_union = _clean_poly(unary_union(bars))
    box_geom = welded if style == "raised" else welded.buffer(0.2)
    b = box_geom.bounds
    return {
        "shape": welded,
        "bars": bar_union,
        "box": {"x": b[0], "y": b[1], "x2": b[2], "y2": b[3], "w": b[2] - b[0], "h": b[3] - b[1]},
        "minSize": min(i["h"] for i in items),
        "lines": [i["str"] for i in items],
    }


def _zone_for(corner: str, W: float, H: float, max_n: int, st: dict[str, Any]) -> dict[str, Any]:
    ln = st["layer_number"]
    num_h = float(ln["height_in"])
    num_clear = float(ln["clearance_in"])
    num_inset = float(ln["inset_in"])

    ref = text_to_geometry("stencil", "0", 1.0)
    ref_h = max(1e-4, ref.bounds[3] - ref.bounds[1]) if not ref.is_empty else 0.7
    k = num_h / ref_h
    widest_g = text_to_geometry("stencil", str(max_n), k)
    widest = (widest_g.bounds[2] - widest_g.bounds[0]) if not widest_g.is_empty else num_h * 0.7

    zw = num_inset + widest + num_clear
    zh = num_inset + num_h + num_clear
    right = corner.endswith("right")
    bottom = corner.startswith("bottom")
    zx = W - zw if right else 0.0
    zy = H - zh if bottom else 0.0
    zbox = {"x": zx, "y": zy, "w": zw, "h": zh, "x2": zx + zw, "y2": zy + zh}

    def digit(i: int) -> BaseGeometry:
        g = text_to_geometry("stencil", str(i), k)
        if g.is_empty:
            return Polygon()
        gb = g.bounds
        gw = gb[2] - gb[0]
        dx = (W - num_inset - gw if right else num_inset) - gb[0]
        dy = (H - num_inset - num_h if bottom else num_inset) - gb[1]
        return shp_translate(g, xoff=dx, yoff=dy)

    return {"box": zbox, "shape": _rect(zx, zy, zw, zh), "digit": digit, "corner": corner}


def _window_shape(cfg: dict[str, Any], W: float, H: float, grow: float) -> BaseGeometry:
    shape = str(cfg.get("winShape", "none") or "none")
    win_w = max(0.5, float(cfg.get("winW", 3.5) or 3.5))
    win_h = win_w if shape in ("square", "circle") else max(0.5, float(cfg.get("winH", 4.5) or 4.5))
    win_y = float(cfg.get("winY", 0.0) or 0.0)
    cx = W / 2.0
    cy = H / 2.0 + win_y
    gw = win_w / 2.0 + grow
    gh = win_h / 2.0 + grow
    if shape in ("oval", "circle"):
        return _ellipse(cx, cy, gw, gh, 96)
    return _rect(cx - gw, cy - gh, 2 * gw, 2 * gh)


def _overlaps(a: dict[str, float], b: dict[str, float]) -> bool:
    return a["x"] < b["x2"] and b["x"] < a["x2"] and a["y"] < b["y2"] and b["y"] < a["y2"]


def default_hex(k: int, N: int) -> str:
    t = (k - 1) / max(1, N - 1)
    a = (28, 52, 84)
    b = (238, 241, 244)
    return "#" + "".join(f"{int(round(a[i] + (b[i] - a[i]) * t)):02x}" for i in range(3))


def build_design(cfg: dict[str, Any], scene: dict[str, Any] | None, st: dict[str, Any]) -> dict[str, Any]:
    """Build all N shadowbox layers, validate every Cricut cutting rule, and return SVG strings & checks."""
    W = float(cfg.get("W", 8.0))
    H = float(cfg.get("H", 8.0))
    box_depth = float(cfg.get("depth", 1.0))
    N = max(3, min(8, int(cfg.get("layers", 5))))
    top_border = float(st.get("top_border_in", 0.9))
    border_step = float(st.get("border_step_in", 0.1))
    min_stroke = float(st.get("min_stroke_in", 0.06))
    min_gap = float(st.get("min_gap_in", 0.06))
    paper = float(st.get("paper_thickness_in", 0.01))
    spacer = float(st.get("spacer_thickness_in", 0.0625))
    win_overlap = float(st["photo_window"]["overlap_in"])
    win_border = float(st["photo_window"]["min_border_in"])
    win_step = float(st["photo_window"]["step_in"])
    pref_corner = str(st["layer_number"].get("corner", "bottom-right"))

    errors: list[str] = []
    warnings: list[str] = []
    info: list[str] = []

    full = _rect(0.0, 0.0, W, H)
    txt = _layout_text(cfg, W, H, top_border)
    text_layer = max(2, min(N, int(cfg.get("textLayer", N) or N)))

    win_shape_name = str(cfg.get("winShape", "none") or "none")
    has_win = win_shape_name != "none"
    stepped = bool(cfg.get("stepped", False))

    def win_at(k: int) -> BaseGeometry:
        return _window_shape(cfg, W, H, (k - 2) * win_step if stepped else 0.0)

    def ring_at(k: int) -> BaseGeometry:
        return win_at(k).buffer(win_border)

    win_box = None
    if has_win:
        wb = win_at(2).bounds
        rb = ring_at(N).bounds
        win_box = {"x": wb[0], "y": wb[1], "x2": wb[2], "y2": wb[3], "w": wb[2] - wb[0], "h": wb[3] - wb[1]}
        if rb[0] < -0.001 or rb[1] < -0.001 or rb[2] > W + 0.001 or rb[3] > H + 0.001:
            errors.append(
                f"Photo window is too large or too close to the edge. It needs {win_border:.2f} in of solid border."
            )
        if txt and _overlaps(txt["box"], {"x": rb[0], "y": rb[1], "x2": rb[2], "y2": rb[3]}):
            errors.append("Text overlaps the photo window border. Shrink the window or text, or move one of them.")
        if win_shape_name in ("oval", "circle"):
            info.append(f"Trim the photo to a matching {win_shape_name}, {win_overlap:.2f} in larger on every side.")
        info.append(
            f"Photo print: at least {win_box['w'] + 2 * win_overlap:.2f} x {win_box['h'] + 2 * win_overlap:.2f} in. "
            f"Visible window: {win_box['w']:.2f} x {win_box['h']:.2f} in."
        )

    wanted_corners = [pref_corner, *[c for c in CORNERS if c != pref_corner]]
    zone = None
    for c in wanted_corners:
        z = _zone_for(c, W, H, N - 1, st)
        txt_ok = not txt or not _overlaps(txt["box"], z["box"])
        win_ok = not has_win or ring_at(N).intersection(z["shape"]).area < 1e-4
        if txt_ok and win_ok:
            zone = z
            break
    if zone is None:
        zone = _zone_for(pref_corner, W, H, N - 1, st)
        errors.append("Every corner conflicts with the text or photo window. Make one of them smaller.")
    elif zone["corner"] != pref_corner:
        warnings.append(f"Layer numbers moved to {zone['corner']} on all layers to avoid a conflict.")

    if zone["box"]["w"] > top_border + 0.001 or zone["box"]["h"] > top_border + 0.001:
        warnings.append("The number zone is wider than the top frame, so a solid corner tab will show on the top layer.")

    scene_layers = (scene or {}).get("layers", []) if isinstance(scene, dict) else []
    layers_out: list[dict[str, Any]] = []
    prev_art: BaseGeometry | None = None
    prev_art_a = 0.0

    for k in range(1, N + 1):
        meta = next((l for l in scene_layers if int(l.get("layer", -1)) == k), {})
        mat: BaseGeometry = full
        ring: BaseGeometry = Polygon()
        bridges = 0

        if k > 1:
            b = top_border + (N - k) * border_step
            inner_w = max(0.5, W - 2 * b)
            inner_h = max(0.5, H - 2 * b)
            ring = _clean_poly(full.difference(_rect(b, b, inner_w, inner_h)))
            mat = ring

            art: BaseGeometry = Polygon()
            traced_d = meta.get("tracedPath") or ""
            if traced_d:
                art = _clean_poly(_svg_path_to_shapely(traced_d, 1.0, 1.0))

            shapes = meta.get("shapes") or []
            for s in shapes[:150]:
                g = _procedural_shape(s or {}, W, H)
                if not g.is_empty:
                    if s.get("cut"):
                        art = _clean_poly(art.difference(g))
                    else:
                        art = _clean_poly(unary_union([art, g]))

            if not art.is_empty:
                # Enforce min_stroke and min_gap via morphological open/close
                art = _clean_poly(art.buffer(-min_stroke / 2.0).buffer(min_stroke / 2.0))
                art = _clean_poly(art.buffer(min_gap / 2.0).buffer(-min_gap / 2.0))
                mat = _clean_poly(unary_union([mat, art.intersection(full)]))

            if txt and k == text_layer:
                if str(cfg.get("style", "raised")) == "raised":
                    mat = _clean_poly(unary_union([mat, txt["shape"].buffer(0.018), txt["bars"]]))
                else:
                    banner = _rect(b - 0.05, txt["box"]["y"], W - 2 * b + 0.1, txt["box"]["h"])
                    mat = _clean_poly(unary_union([mat, banner]).difference(txt["shape"]))

            if has_win:
                mat = _clean_poly(unary_union([mat, ring_at(k).intersection(full)]).difference(win_at(k)))

            # Round very sharp inner corners (~0.02 in) so fine-point blade doesn't drag
            mat = _clean_poly(mat.buffer(0.02, join_style=1).buffer(-0.02, join_style=1))

        # Reserve clear solid number zone
        mat = _clean_poly(unary_union([mat, zone["shape"]]))
        avoid = win_at(k) if (has_win and k > 1) else Polygon()

        mat, b1 = _connect_islands(mat, max(min_stroke * 1.2, 0.075), avoid)
        bridges += b1

        digit = zone["digit"](k) if k < N else Polygon()
        if not digit.is_empty:
            mat = _clean_poly(mat.difference(digit))
            mat, b2 = _connect_islands(mat, max(min_stroke, 0.06), avoid)
            bridges += b2

        mat = _clean_poly(mat.intersection(full))
        mat = _clean_poly(mat.simplify(0.0015, preserve_topology=True))

        # Validate layer
        pieces = len(_polygons(mat))
        if pieces != 1:
            errors.append(f"Layer {k} is in {pieces} disconnected pieces.")

        missing = zone["shape"].difference(mat).area
        expect = digit.intersection(zone["shape"]).area if not digit.is_empty else 0.0
        if abs(missing - expect) > 0.006:
            errors.append(f"Layer {k}: the number zone is not clear.")

        if has_win and k > 1 and mat.intersection(win_at(k)).area > 0.003:
            errors.append(f"Layer {k}: the photo window is partially blocked.")
        if has_win and k == 1 and win_at(2).difference(mat).area > 0.003:
            errors.append("Layer 1 must remain solid behind the photo window.")

        opened = _clean_poly(mat.buffer(-min_stroke * 0.45).buffer(min_stroke * 0.45))
        thin_polys = [p for p in _polygons(mat.difference(opened.buffer(0.004))) if p.area > 0.0025]
        if thin_polys:
            warnings.append(f"Layer {k}: {len(thin_polys)} thin spot(s) under {min_stroke:.2f} in. Check before cutting.")
        else:
            soft = _clean_poly(mat.buffer(-DELICATE_IN / 2.0).buffer(DELICATE_IN / 2.0))
            delicate_polys = [p for p in _polygons(mat.difference(soft.buffer(0.004))) if p.area > 0.004]
            if delicate_polys:
                info.append(f"Layer {k}: {len(delicate_polys)} delicate spot(s) under {DELICATE_IN:.2f} in.")

        nodes = _node_count(mat)
        if nodes > 30000:
            warnings.append(f"Layer {k}: {nodes} nodes. May feel slow in Design Space; increase smoothing.")

        art_only = _clean_poly(mat.difference(unary_union([ring, zone["shape"], ring_at(k) if has_win else Polygon()]))) if k > 1 else Polygon()
        art_a = art_only.area
        if 1 < k < N and k != text_layer and art_a < 0.015 * W * H and scene:
            warnings.append(f"Layer {k} has very little artwork. Try adjusting tone order or revising the scene.")
        if k > 2 and prev_art is not None and max(art_a, prev_art_a) > 0.015 * W * H:
            sym_diff = art_only.symmetric_difference(prev_art).area
            if sym_diff < 0.12 * max(art_a, prev_art_a):
                warnings.append(f"Layers {k - 1} and {k} have very similar silhouettes.")
        prev_art, prev_art_a = art_only, art_a

        if bridges:
            info.append(f"Layer {k}: auto-added {bridges} bridge(s) so it cuts as one piece.")

        raw_hex = str(meta.get("hex") or "")
        hex_col = raw_hex if (len(raw_hex) == 7 and raw_hex.startswith("#")) else default_hex(k, N)
        d_str = geometry_to_svg_d(mat)
        layers_out.append(
            {
                "n": k,
                "color": str(meta.get("colorName") or f"Layer {k}"),
                "hex": hex_col,
                "d": d_str,
                "nodes": nodes,
                "bridges": bridges,
                "pieces": pieces,
            }
        )

    if W > 11.5 or H > 11.5:
        errors.append("Design exceeds the 11.5 x 11.5 in maximum cut area for a 12 x 12 mat.")

    total_depth = N * paper + (N - 1) * spacer
    info.append(f"Estimated stack depth: {total_depth:.2f} in of {box_depth:.2f} in box depth.")
    if total_depth > box_depth + 1e-4:
        errors.append("Stack depth exceeds box depth. Use fewer layers or thinner spacers.")

    if txt and txt["minSize"] < 0.45:
        warnings.append("Some text is under 0.45 in tall and may be fragile on 65 lb cardstock.")

    return {
        "W": W,
        "H": H,
        "N": N,
        "depth": total_depth,
        "boxDepth": box_depth,
        "layers": layers_out,
        "errors": errors,
        "warnings": warnings,
        "info": info,
        "zone": {"corner": zone["corner"], "box": zone["box"]},
        "txt": {"box": txt["box"], "lines": txt["lines"], "minSize": txt["minSize"]} if txt else None,
        "win": win_box,
        "round": win_shape_name in ("oval", "circle"),
        "title": (scene or {}).get("title") or "Untitled Design",
    }


def svg_doc(w: float, h: float, body: str) -> str:
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}in" height="{h}in" viewBox="0 0 {w} {h}">{body}</svg>\n'


def layer_path_markup(layer: dict[str, Any], fill: str | None = None) -> str:
    return f'<path fill="{fill or layer["hex"]}" fill-rule="evenodd" d="{layer["d"]}"/>'


def layer_svg(built: dict[str, Any], layer: dict[str, Any]) -> str:
    return svg_doc(built["W"], built["H"], layer_path_markup(layer))


def combined_svg(built: dict[str, Any]) -> str:
    used: set[str] = set()
    fills: list[str] = []
    for l in built["layers"]:
        h = l["hex"].lower()
        while h in used:
            n = (int(h[1:], 16) + 1) % 16777216
            h = f"#{n:06x}"
        used.add(h)
        fills.append(h)
    groups = "".join(
        f'<g id="layer-{l["n"]}">{layer_path_markup(l, fills[i])}</g>'
        for i, l in enumerate(built["layers"])
    )
    scale_sq = f'<rect id="scale-check-1in" x="{built["W"] + 0.5}" y="0" width="1" height="1" fill="#ff00ff"/>'
    return svg_doc(built["W"] + 1.5, built["H"], groups + scale_sq)


def preview_svg(built: dict[str, Any], st: dict[str, Any], show_zone: bool = False, photo_data_url: str = "") -> str:
    W, H = built["W"], built["H"]
    s = (
        '<defs><filter id="sh" x="-20%" y="-20%" width="140%" height="140%">'
        '<feDropShadow dx="0.03" dy="0.05" stdDeviation="0.05" flood-opacity="0.45"/>'
        "</filter></defs>"
    )
    win = built.get("win")
    overlap = float(st["photo_window"]["overlap_in"])
    for l in built["layers"]:
        s += f'<g filter="url(#sh)">{layer_path_markup(l)}</g>'
        if l["n"] == 1 and win:
            x = win["x"] - overlap
            y = win["y"] - overlap
            w = win["w"] + 2 * overlap
            h = win["h"] + 2 * overlap
            if built.get("round"):
                s += f'<clipPath id="pc"><ellipse cx="{x + w / 2}" cy="{y + h / 2}" rx="{w / 2}" ry="{h / 2}"/></clipPath>'
            clip_attr = ' clip-path="url(#pc)"' if built.get("round") else ""
            if photo_data_url:
                inner = f'<image href="{photo_data_url}" x="{x}" y="{y}" width="{w}" height="{h}" preserveAspectRatio="xMidYMid slice"/>'
            else:
                inner = (
                    f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#c8b8a2"/>'
                    f'<text x="{W / 2}" y="{win["y"] + win["h"] / 2 + 0.12}" font-size="0.38" '
                    f'font-family="sans-serif" text-anchor="middle" fill="#2b2118">PHOTO</text>'
                )
            s += f"<g{clip_attr}>{inner}</g>"
    if show_zone:
        b = built["zone"]["box"]
        s += (
            f'<rect x="{b["x"]}" y="{b["y"]}" width="{b["w"]}" height="{b["h"]}" '
            'fill="rgba(255,0,170,0.12)" stroke="#ff00aa" stroke-width="0.04" stroke-dasharray="0.1 0.06"/>'
        )
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-0.1 -0.1 {W + 0.2} {H + 0.2}">{s}</svg>'


def render_svg_to_png(svg_markup: str, width_px: int = 1200) -> bytes:
    return bytes(resvg_py.svg_to_bytes(svg_string=svg_markup, width=width_px))


def build_notes_md(built: dict[str, Any], cfg: dict[str, Any], st: dict[str, Any]) -> str:
    spacer = float(st.get("spacer_thickness_in", 0.0625))
    size_label = cfg.get("size") or f"{built['W']}x{built['H']}"
    lines = [
        f"# Shadowbox Design: {built.get('title') or 'Untitled'}",
        "",
        f"- **Box size:** {size_label} ({built['W']} in × {built['H']} in)",
        "- **Material:** 65 lb cardstock (12 × 12 in sheets)",
        "- **Machine:** Cricut Maker 5 (Fine-Point Blade)",
        "",
        "## Cricut Design Space Import",
        "- Upload individual `layer-1.svg` … `layer-N.svg` files, or `combined.svg`.",
        f"- Confirm each layer is sized to **{built['W']} in wide × {built['H']} in tall**.",
        "- Do not cut `preview.png` or `check.png` — they are visual references only.",
        "- If using `combined.svg`, confirm the magenta square is exactly `1 in × 1 in`, then delete it.",
        "",
        "## Layers (Back to Front)",
    ]
    for l in built["layers"]:
        suffix = " (top layer, solid over number zone)" if l["n"] == built["N"] else ""
        lines.append(f"- **Layer {l['n']}:** {l['color']} (`{l['hex']}`){suffix}")

    lines.extend(
        [
            "",
            "## Assembly",
            f"- Stencil layer numbers are cut in the **{built['zone']['corner']}** corner on layers 1–{built['N'] - 1}.",
            f"- Place **{spacer} in** foam/cardstock spacers between consecutive layers.",
        ]
    )
    if built.get("win"):
        lines.append("- Tape the printed photo to the front of Layer 1 behind the window, keeping tape clear of the Layer 1 number.")
    for item in built["info"]:
        lines.append(f"- {item}")
    for warn in built["warnings"]:
        lines.append(f"- **Warning:** {warn}")
    return "\n".join(lines) + "\n"


def build_zip_bytes(built: dict[str, Any], cfg: dict[str, Any], scene: dict[str, Any] | None, st: dict[str, Any]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for l in built["layers"]:
            zf.writestr(f"layer-{l['n']}.svg", layer_svg(built, l))
        zf.writestr("combined.svg", combined_svg(built))
        prev_svg = preview_svg(built, st, show_zone=False)
        chk_svg = preview_svg(built, st, show_zone=True)
        zf.writestr("preview.svg", prev_svg)
        zf.writestr("check.svg", chk_svg)
        try:
            zf.writestr("preview.png", render_svg_to_png(prev_svg, 1200))
            zf.writestr("check.png", render_svg_to_png(chk_svg, 1200))
        except Exception:
            pass
        zf.writestr("notes.md", build_notes_md(built, cfg, st))
        design_payload = {"version": 2, "cfg": cfg, "settings": st, "scene": scene}
        zf.writestr("design.json", json.dumps(design_payload, indent=2))
    return buf.getvalue()


def build_calibration_svg(st: dict[str, Any]) -> str:
    """Create a 6 x 5 in calibration test-cut SVG with 1 in square, thin bars/gaps, script text, and stencil digits."""
    W, H = 6.0, 5.0
    m: BaseGeometry = _rect(0, 0, W, H)
    m = m.difference(_rect(0.4, 0.4, 1.0, 1.0))

    for i, w in enumerate([0.03, 0.045, 0.06, 0.08, 0.1]):
        x = 1.8 + i * 0.5
        m = m.difference(_rect(x, 0.4, 0.4, 1.0))
        m = unary_union([m, _rect(x + 0.2 - w / 2.0, 0.35, w, 1.1)])
        m = m.difference(_rect(x + 0.2, 1.7, w, 0.6))

    sample_txt = text_to_geometry("script", "Happy Holidays", 0.72)
    if not sample_txt.is_empty:
        tb = sample_txt.bounds
        m = m.difference(shp_translate(sample_txt, xoff=0.4 - tb[0], yoff=2.7 - tb[1]))

    num_h = float(st["layer_number"]["height_in"])
    ref = text_to_geometry("stencil", "0", 1.0)
    k = num_h / max(1e-4, ref.bounds[3] - ref.bounds[1]) if not ref.is_empty else num_h
    for i, n in enumerate(range(1, 9)):
        g = text_to_geometry("stencil", str(n), k)
        if not g.is_empty:
            gb = g.bounds
            m = m.difference(shp_translate(g, xoff=0.4 + i * 0.55 - gb[0], yoff=4.15 - gb[1]))

    m, _ = _connect_islands(_clean_poly(m), float(st.get("min_stroke_in", 0.06)))
    d_str = geometry_to_svg_d(m)
    return svg_doc(W, H, f'<path fill="#33566f" fill-rule="evenodd" d="{d_str}"/>')
