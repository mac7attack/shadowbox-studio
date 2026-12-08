"""Quantize raster artwork (Nano Banana or photos) into N tonal bands and trace to vector polygons."""
from __future__ import annotations

import io
import re
from typing import Any
from xml.etree import ElementTree as ET

import numpy as np
import vtracer
from PIL import Image, ImageFilter, ImageOps
from shapely.geometry import MultiPolygon, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union
from svgpathtools import CubicBezier, Line, QuadraticBezier, parse_path


def _kmeans_colors(pixels: np.ndarray, k: int, iters: int = 18) -> tuple[np.ndarray, np.ndarray]:
    """Fast deterministic K-means++ clustering in RGB space using pure NumPy."""
    rng = np.random.default_rng(42)
    n = pixels.shape[0]
    sample_idx = rng.choice(n, size=min(n, 24000), replace=False)
    sample = pixels[sample_idx].astype(np.float32)

    # K-means++ initialization
    centers = np.empty((k, 3), dtype=np.float32)
    lum = 0.299 * sample[:, 0] + 0.587 * sample[:, 1] + 0.114 * sample[:, 2]
    # Seed deterministically across luminance quantiles so bands always spread evenly
    quantiles = np.linspace(0.05, 0.95, k)
    order = np.argsort(lum)
    for i, q in enumerate(quantiles):
        centers[i] = sample[order[int(q * (len(order) - 1))]]

    for _ in range(iters):
        dists = np.sum((sample[:, None, :] - centers[None, :, :]) ** 2, axis=2)
        labels = np.argmin(dists, axis=1)
        new_centers = centers.copy()
        for i in range(k):
            mask = labels == i
            if np.any(mask):
                new_centers[i] = sample[mask].mean(axis=0)
        if np.allclose(new_centers, centers, atol=0.5):
            break
        centers = new_centers

    # Assign all pixels in chunks to keep memory modest
    full_labels = np.empty(n, dtype=np.int32)
    chunk = 65536
    for start in range(0, n, chunk):
        end = min(start + chunk, n)
        blk = pixels[start:end].astype(np.float32)
        dists = np.sum((blk[:, None, :] - centers[None, :, :]) ** 2, axis=2)
        full_labels[start:end] = np.argmin(dists, axis=1)

    return centers, full_labels


def _rgb_to_hex(rgb: np.ndarray) -> str:
    r, g, b = [max(0, min(255, int(round(float(v))))) for v in rgb]
    return f"#{r:02x}{g:02x}{b:02x}"


def _svg_path_to_shapely(d_str: str, sx: float, sy: float, tx: float = 0.0, ty: float = 0.0) -> BaseGeometry:
    """Parse an SVG path d string (including multi-subpath holes) into a Shapely geometry."""
    try:
        path = parse_path(d_str)
    except Exception:
        return Polygon()

    rings: list[list[tuple[float, float]]] = []
    for sub in path.continuous_subpaths():
        pts: list[tuple[float, float]] = []
        for seg in sub:
            if isinstance(seg, Line):
                steps = 1
            elif isinstance(seg, (QuadraticBezier, CubicBezier)):
                length = seg.length()
                steps = max(4, min(20, int(length / 6.0) + 4))
            else:
                steps = 8
            for i in range(steps):
                t = i / steps
                c = seg.point(t)
                pts.append(((c.real + tx) * sx, (c.imag + ty) * sy))
        if len(pts) >= 3:
            rings.append(pts)

    if not rings:
        return Polygon()

    polys: list[Polygon] = []
    for r in rings:
        p = Polygon(r)
        if not p.is_valid:
            p = p.buffer(0)
        if not p.is_empty and p.area > 1e-6:
            polys.append(p)
    if not polys:
        return Polygon()

    polys.sort(key=lambda g: g.area, reverse=True)
    geom: BaseGeometry = Polygon()
    for p in polys:
        geom = geom.symmetric_difference(p)
    if not geom.is_valid:
        geom = geom.buffer(0)
    return geom


def _parse_translate(transform: str | None) -> tuple[float, float]:
    if not transform:
        return 0.0, 0.0
    m = re.search(r"translate\(\s*([-\d.]+)(?:[\s,]+([-\d.]+))?\s*\)", transform)
    if not m:
        return 0.0, 0.0
    tx = float(m.group(1))
    ty = float(m.group(2)) if m.group(2) is not None else 0.0
    return tx, ty


def _trace_mask_to_geometry(
    mask_bool: np.ndarray,
    width_in: float,
    height_in: float,
    smoothing: int = 1,
) -> BaseGeometry:
    """Trace a binary boolean mask (True = foreground) using vtracer into Shapely inches."""
    h, w = mask_bool.shape
    if not np.any(mask_bool):
        return Polygon()

    # Black foreground (0) on white background (255) for vtracer binary mode
    img_arr = np.where(mask_bool, 0, 255).astype(np.uint8)
    img = Image.fromarray(img_arr, mode="L")
    if smoothing >= 1:
        k = 3 if smoothing == 1 else 5
        img = img.filter(ImageFilter.MedianFilter(size=k))
        img = img.point(lambda v: 0 if v < 128 else 255)

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    png_bytes = buf.getvalue()

    speckle = max(8, 12 * (smoothing + 1))
    if hasattr(vtracer, "Config"):
        vcfg = vtracer.Config.bw()
        vcfg.mode = "spline"
        vcfg.filter_speckle = speckle
        vcfg.corner_threshold = 60
        vcfg.length_threshold = 4.0
        vcfg.splice_threshold = 45
        vcfg.path_precision = 3
        svg_str = vcfg.convert_bytes(png_bytes, format="png")
    else:
        svg_str = vtracer.convert_raw_bytes_to_svg(
            png_bytes,
            img_format="png",
            colormode="binary",
            hierarchical="stacked",
            mode="spline",
            filter_speckle=speckle,
            corner_threshold=60,
            length_threshold=4.0,
            splice_threshold=45,
            path_precision=3,
        )

    sx = width_in / float(w)
    sy = height_in / float(h)
    geoms: list[BaseGeometry] = []
    try:
        root = ET.fromstring(svg_str)
    except Exception:
        return Polygon()

    for elem in root.iter():
        if elem.tag.endswith("path"):
            fill = (elem.attrib.get("fill") or "").strip().lower()
            # Keep dark traced shapes, skip white background rects if any
            if fill in ("#ffffff", "#fff", "white", "none"):
                continue
            d = elem.attrib.get("d", "")
            if not d:
                continue
            tx, ty = _parse_translate(elem.attrib.get("transform"))
            g = _svg_path_to_shapely(d, sx, sy, tx, ty)
            if not g.is_empty:
                geoms.append(g)

    if not geoms:
        return Polygon()

    merged = unary_union(geoms)
    if not merged.is_valid:
        merged = merged.buffer(0)

    # Filter tiny dust specks (< 0.005 in^2) before bridging so Cricut doesn't shred cardstock
    kept: list[Polygon] = []
    if isinstance(merged, Polygon):
        if merged.area >= 0.005:
            kept.append(merged)
    elif isinstance(merged, MultiPolygon):
        for p in merged.geoms:
            if p.area >= 0.005:
                kept.append(p)
    elif hasattr(merged, "geoms"):
        for g in merged.geoms:
            if isinstance(g, Polygon) and g.area >= 0.005:
                kept.append(g)

    if not kept:
        return Polygon()

    cleaned = unary_union(kept)
    tol = 0.003 + 0.0015 * max(0, smoothing)
    cleaned = cleaned.simplify(tol, preserve_topology=True)
    if not cleaned.is_valid:
        cleaned = cleaned.buffer(0)
    return cleaned


def geometry_to_svg_d(geom: BaseGeometry) -> str:
    """Serialize Shapely Polygon/MultiPolygon to compact SVG path d string in inches."""
    if geom is None or geom.is_empty:
        return ""
    polys: list[Polygon] = []
    if isinstance(geom, Polygon):
        polys = [geom]
    elif isinstance(geom, MultiPolygon):
        polys = list(geom.geoms)
    elif hasattr(geom, "geoms"):
        for g in geom.geoms:
            if isinstance(g, Polygon):
                polys.append(g)
            elif isinstance(g, MultiPolygon):
                polys.extend(g.geoms)

    parts: list[str] = []

    def ring_d(coords) -> str:
        pts = list(coords)
        if len(pts) > 1 and pts[0] == pts[-1]:
            pts = pts[:-1]
        if len(pts) < 3:
            return ""
        segs = [f"{x:.4f} {y:.4f}" for x, y in pts]
        return "M" + "L".join(segs) + "Z"

    for p in polys:
        ext = ring_d(p.exterior.coords)
        if ext:
            parts.append(ext)
        for hole in p.interiors:
            hd = ring_d(hole.coords)
            if hd:
                parts.append(hd)
    return "".join(parts)


def trace_image_to_layers(
    image_bytes: bytes,
    width_in: float,
    height_in: float,
    num_layers: int,
    invert_tones: bool = False,
    smoothing: int = 1,
    cumulative: bool = True,
) -> dict[str, Any]:
    """
    Convert a raster image (Nano Banana output or uploaded photo) into N layered vector bands.
    Returns a scene dict compatible with backend/engine.py:
      {
        "mode": "traced",
        "title": ...,
        "layers": [{"layer": 1..N, "colorName": ..., "hex": "#rrggbb", "tracedPath": "..."}]
      }
    """
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    # Center-crop & resize cleanly to match shadowbox aspect ratio
    target_max = 900
    if width_in >= height_in:
        tw = target_max
        th = max(200, int(round(target_max * (height_in / width_in))))
    else:
        th = target_max
        tw = max(200, int(round(target_max * (width_in / height_in))))

    img = ImageOps.fit(img, (tw, th), method=Image.Resampling.LANCZOS)
    if smoothing >= 1:
        img = img.filter(ImageFilter.MedianFilter(size=3 if smoothing == 1 else 5))

    arr = np.asarray(img, dtype=np.uint8)
    flat = arr.reshape(-1, 3)
    centers, labels = _kmeans_colors(flat, num_layers)
    lum = 0.299 * centers[:, 0] + 0.587 * centers[:, 1] + 0.114 * centers[:, 2]

    # Default: brightest tone = back (layer 1, sky/glow), darkest tone = front (layer N)
    # Inverted: darkest tone = back (layer 1, night sky), brightest tone = front (layer N, snow)
    if invert_tones:
        order = np.argsort(lum)  # dark -> light
    else:
        order = np.argsort(-lum)  # light -> dark

    # Remap labels so 0 = back (layer 1) ... num_layers-1 = front (layer N)
    remap = np.zeros(num_layers, dtype=np.int32)
    for new_idx, old_idx in enumerate(order):
        remap[old_idx] = new_idx
    ordered_labels = remap[labels].reshape(th, tw)
    ordered_centers = centers[order]

    layers_out: list[dict[str, Any]] = []
    # Layer 1 is always solid back in shadowboxes
    layers_out.append(
        {
            "layer": 1,
            "colorName": "Back tone",
            "hex": _rgb_to_hex(ordered_centers[0]),
            "tracedPath": "",
            "shapes": [],
        }
    )

    for k in range(2, num_layers + 1):
        band_idx = k - 1
        if cumulative:
            # Cumulative stacking: layer k covers its own tone + all tones in front of it
            mask = ordered_labels >= band_idx
        else:
            mask = ordered_labels == band_idx

        geom = _trace_mask_to_geometry(mask, width_in, height_in, smoothing=smoothing)
        layers_out.append(
            {
                "layer": k,
                "colorName": f"Tone {k}",
                "hex": _rgb_to_hex(ordered_centers[band_idx]),
                "tracedPath": geometry_to_svg_d(geom),
                "shapes": [],
            }
        )

    return {
        "mode": "traced",
        "title": "AI Papercut Design",
        "layers": layers_out,
        "traceOptions": {
            "invertTones": invert_tones,
            "smoothing": smoothing,
            "cumulative": cumulative,
        },
    }
