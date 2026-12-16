# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "opencv-python-headless", "pillow", "scipy"]
# ///
"""Frame-exact 2.5D effects for `comfyui_video.py composite`, and the still-image tools behind them.

Every effect is a pure function of the frame index over a loop of `total` frames, so the last frame
runs straight into frame 0 and frames can be rendered in any order:

  - `parallax`:  a camera drifting over a depth map; near things move more than far ones
  - `chains`:    a hanging cord, chain or ribbon swinging as a chain of segments, over a clean plate
  - `particles`: embers, dust or snow in depth layers, hidden behind nearer scenery
  - `relight`:   lights moving over flat art, shaded from a normal map (or one derived from depth)
  - `film`:      gate weave, grain, halation and a `.cube` LUT

Still-image tools: `normals_from_depth`, `inpaint` (fill a mask from its surroundings, or confine an
image provider's repaint to the mask), `parse_cube`.

Depth maps are 8-bit greyscale with near = white (255) and far = black (0).

A library for `comfyui_video.py`, which imports it; it has no command line. Network: none.
"""

from __future__ import annotations

import math
import random
from pathlib import Path
from typing import Any


def _whole(cfg: dict[str, Any], key: str, default: int, what: str) -> int:
    value = int(cfg.get(key, default))
    if value < 1:
        raise ValueError(f"{what} `{key}` is a whole number per loop, 1 or more.")
    return value


def load_gray(path: Path, size: tuple[int, int], label: str) -> Any:
    """A greyscale image the cover's size as float32 0..1."""
    import numpy as np
    from PIL import Image

    im = Image.open(path).convert("L")
    if im.size != size:
        raise ValueError(f"{label} {Path(path).name} is {im.size[0]}x{im.size[1]}; the cover is {size[0]}x{size[1]}.")
    return np.asarray(im, dtype=np.float32) / 255.0


def load_depth(path: Path, size: tuple[int, int], invert: bool = False, blur: float = 0.0) -> Any:
    """Depth 0..1 with near = 1. `invert` for a map drawn far = white; `blur` px smooths edges so a
    parallax stretches across them instead of tearing."""
    from scipy.ndimage import gaussian_filter

    d = load_gray(path, size, "Depth map")
    if invert:
        d = 1.0 - d
    if blur > 0:
        d = gaussian_filter(d, blur)
    return d


# --- parallax -----------------------------------------------------------------------------------


def parallax_offsets(cfg: dict[str, Any], frame_idx: int, total: int) -> tuple[float, float, float]:
    """Camera offset (dx, dy) in px for the nearest depth and dolly zoom at this frame; (0, 0, 0) at frame 0.

    `motion: "orbit"` (default) circles: dx = ax·sin, dy = ay·(cos - 1); `"sway"` slides along one
    line, dx = ax·sin, dy = ay·sin; `"dolly"` holds still and only zooms. `zoom` (a fraction, 0.02 is
    2 %) eases in and out on every motion. Whole `cycles` per loop.
    """
    cycles = _whole(cfg, "cycles", 1, "Parallax")
    ax, ay = (float(v) for v in cfg.get("amount", [8.0, 4.0]))
    th = 2.0 * math.pi * cycles * frame_idx / float(total)
    motion = cfg.get("motion", "orbit")
    if motion == "orbit":
        dx, dy = ax * math.sin(th), ay * (math.cos(th) - 1.0)
    elif motion == "sway":
        dx, dy = ax * math.sin(th), ay * math.sin(th)
    elif motion == "dolly":
        dx = dy = 0.0
    else:
        raise ValueError(f"Unknown parallax motion `{motion}` (orbit, sway, dolly).")
    zoom = float(cfg.get("zoom", 0.0 if motion != "dolly" else 0.03)) * 0.5 * (1.0 - math.cos(th))
    return dx, dy, zoom


def parallax_overscan(cfg: dict[str, Any], size: tuple[int, int]) -> float:
    """Px to crop in from each edge so the drift never shows past the frame: `overscan`, else the largest move."""
    if cfg.get("overscan") is not None:
        return float(cfg["overscan"])
    w, h = size
    focus = float(cfg.get("focus", 0.0))
    reach = max(focus, 1.0 - focus)
    ax, ay = (abs(float(v)) for v in cfg.get("amount", [8.0, 4.0]))
    zoom = float(cfg.get("zoom", 0.0 if cfg.get("motion", "orbit") != "dolly" else 0.03))
    return math.ceil((max(ax, 2.0 * ay) + zoom * max(w, h) / 2.0) * reach) + 1.0


def apply_parallax(frame: Any, depth: Any, cfg: dict[str, Any], frame_idx: int, total: int) -> Any:
    """Move the frame as a camera would over its depth: a pixel shifts by the camera offset times its
    depth's distance from `focus` (0 = the far plane holds still, 0.5 = the middle holds and far
    things move the other way). The frame is scaled in by the overscan so the edges never smear."""
    import numpy as np
    from scipy.ndimage import map_coordinates

    h, w, _ = frame.shape
    dx, dy, zoom = parallax_offsets(cfg, frame_idx, total)
    focus = float(cfg.get("focus", 0.0))
    ov = parallax_overscan(cfg, (w, h))
    scale = 1.0 - 2.0 * ov / float(min(w, h))
    cx, cy = (w - 1) / 2.0, (h - 1) / 2.0
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rel = depth - focus
    sx = cx + (xx - cx) * scale - dx * rel - (xx - cx) * scale * zoom * rel
    sy = cy + (yy - cy) * scale - dy * rel - (yy - cy) * scale * zoom * rel
    coords = [np.clip(sy, 0, h - 1), np.clip(sx, 0, w - 1)]
    return np.stack([map_coordinates(frame[..., c], coords, order=1, mode="nearest") for c in range(3)], axis=-1)


# --- chains -------------------------------------------------------------------------------------


def resample_polyline(points: list[list[float]], segments: int) -> Any:
    """`segments` equal-length pieces along the polyline, from its first point (the anchor) to its last."""
    import numpy as np

    pts = np.asarray(points, dtype=np.float32)
    if len(pts) < 2:
        raise ValueError("A chain's `points` need at least two points, anchor first.")
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    if cum[-1] <= 0:
        raise ValueError("A chain's `points` must not all sit on one spot.")
    targets = np.linspace(0.0, cum[-1], segments + 1)
    return np.stack([np.interp(targets, cum, pts[:, 0]), np.interp(targets, cum, pts[:, 1])], axis=1)


def chain_pose(rest: Any, cfg: dict[str, Any], frame_idx: int, total: int) -> Any:
    """The chain's joints at this frame. Each joint bends `degrees / segments` on a sine that runs
    `lag` radians later down the chain, so the tip follows through after the anchor; the bends add
    up, so the tip swings about `degrees` either side. Whole `cycles` per loop."""
    import numpy as np

    cycles = _whole(cfg, "cycles", 1, "Chain")
    n = len(rest) - 1
    amp = math.radians(float(cfg.get("degrees", 12.0)))
    lag = float(cfg.get("lag", 0.35))
    th = 2.0 * math.pi * cycles * frame_idx / float(total)
    vec = np.diff(rest, axis=0)
    length = np.linalg.norm(vec, axis=1)
    angle = np.arctan2(vec[:, 1], vec[:, 0])
    bend = np.cumsum([amp / n * math.sin(th - k * lag) for k in range(n)])
    pts = [rest[0]]
    for k in range(n):
        a = angle[k] + bend[k]
        pts.append(pts[-1] + length[k] * np.array([math.cos(a), math.sin(a)], dtype=np.float32))
    return np.stack(pts)


def chain_sample_coords(rest: Any, pose: Any, size: tuple[int, int], reach: float) -> tuple[Any, Any, Any]:
    """For each output pixel near the posed chain, where it sits on the chain at rest.

    A pixel takes the nearest posed segment; its distance along that segment and its signed offset
    from it map to the same place on the rest segment. Past the last joint the last segment runs
    on, so whatever hangs off the end (a handset, a lantern) rides with it. Returns rest x, rest y,
    and 1 where the pixel is within `reach` of the chain.
    """
    import numpy as np

    w, h = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    best = np.full((h, w), np.inf, dtype=np.float32)
    rx = np.zeros((h, w), dtype=np.float32)
    ry = np.zeros((h, w), dtype=np.float32)
    n = len(pose) - 1
    for k in range(n):
        a, b = pose[k], pose[k + 1]
        d = b - a
        seg_len = float(np.hypot(d[0], d[1])) or 1e-6
        ux, uy = d[0] / seg_len, d[1] / seg_len
        px, py = xx - a[0], yy - a[1]
        along = px * ux + py * uy
        hi = np.inf if k == n - 1 else seg_len
        along_c = np.clip(along, 0.0, hi)
        off = px * (-uy) + py * ux
        dist = np.hypot(px - along_c * ux, py - along_c * uy)
        ra, rb = rest[k], rest[k + 1]
        rd = rb - ra
        r_len = float(np.hypot(rd[0], rd[1])) or 1e-6
        rux, ruy = rd[0] / r_len, rd[1] / r_len
        s = along_c * (r_len / seg_len)
        cand_x = ra[0] + s * rux - off * ruy
        cand_y = ra[1] + s * ruy + off * rux
        take = dist < best
        best = np.where(take, dist, best)
        rx = np.where(take, cand_x, rx)
        ry = np.where(take, cand_y, ry)
    return rx, ry, (best <= reach).astype(np.float32)


def apply_chain(canvas: Any, still: Any, plate: Any, key: Any, rest: Any, cfg: dict[str, Any],
                frame_idx: int, total: int) -> Any:
    """Swing the keyed chain (and what hangs from it) over its clean plate."""
    import numpy as np
    from scipy.ndimage import map_coordinates

    h, w, _ = canvas.shape
    pose = chain_pose(rest, cfg, frame_idx, total)
    rx, ry, near = chain_sample_coords(rest, pose, (w, h), float(cfg.get("reach", 40.0)))
    coords = [ry, rx]
    layer = np.stack([map_coordinates(still[..., c], coords, order=1, mode="nearest") for c in range(3)], axis=-1)
    alpha = map_coordinates(key[..., 0], coords, order=1, mode="constant", cval=0.0) * near
    base = canvas * (1.0 - key) + plate * key
    return base * (1.0 - alpha[..., None]) + layer * alpha[..., None]


# --- particles ----------------------------------------------------------------------------------

PARTICLE_KINDS: dict[str, dict[str, Any]] = {
    "embers": {"direction": "up", "color": [255, 140, 40], "size": [1.5, 3.5], "opacity": 0.95,
               "sway": 10.0, "flicker": 0.5, "glow": 2.5, "blend": "over", "count": 60},
    "dust": {"direction": "drift", "color": [255, 244, 220], "size": [1.0, 2.2], "opacity": 0.45,
             "sway": 14.0, "flicker": 0.3, "glow": 1.2, "blend": "add", "count": 90},
    "snow": {"direction": "down", "color": [250, 250, 255], "size": [1.5, 3.5], "opacity": 0.85,
             "sway": 12.0, "flicker": 0.0, "glow": 0.8, "blend": "over", "count": 220},
}


def anchored_layers(depth: Any, anchor: list[float], spread: float = 0.06) -> list[float]:
    """Particle layers around the depth at `anchor` (x, y): one behind it, two in front, so the
    particles rise in front of the thing at the anchor and pass behind anything nearer still."""
    import numpy as np

    h, w = depth.shape
    x, y = int(round(anchor[0])), int(round(anchor[1]))
    if not (0 <= x < w and 0 <= y < h):
        raise ValueError(f"Particle `anchor` {anchor} is outside the {w}x{h} cover.")
    d0 = float(np.median(depth[max(0, y - 3) : y + 4, max(0, x - 3) : x + 4]))
    return [min(1.0, max(0.0, d0 + spread * k)) for k in (-1.0, 0.5, 1.0)]


def particle_field(size: tuple[int, int], cfg: dict[str, Any],
                   bounds: tuple[float, float, float, float] | None = None) -> dict[str, Any]:
    """The particles' fixed parameters for a `particles` block: preset by `kind`, any key overridable.

    `bounds` (x0, y0, x1, y1), the box round the block's `areas`, is where they are born and wrap,
    so all of `count` lands in the area instead of across the frame.
    """
    kind = cfg.get("kind", "dust")
    if kind not in PARTICLE_KINDS:
        raise ValueError(f"Unknown particle kind `{kind}` ({', '.join(PARTICLE_KINDS)}).")
    p = {**PARTICLE_KINDS[kind], **cfg}
    p["cycles"] = _whole(p, "cycles", 1, "Particle")
    layers = [float(v) for v in p.get("layers", [0.25, 0.55, 0.85])]
    if not layers or any(not 0.0 <= v <= 1.0 for v in layers):
        raise ValueError("Particle `layers` are depths 0..1 (far to near), at least one.")
    w, h = size
    bx0, by0, bx1, by1 = bounds if bounds else (0.0, 0.0, float(w), float(h))
    rng = random.Random(int(p.get("seed", 7)))
    lo, hi = (float(v) for v in p["size"])
    parts = []
    for _ in range(int(p["count"])):
        li = rng.randrange(len(layers))
        parts.append({
            "layer": li, "x0": rng.uniform(bx0, bx1), "y0": rng.uniform(0, by1 - by0),
            "size": rng.uniform(lo, hi) * (0.6 + 0.8 * layers[li]),
            "sway_k": rng.choice([1, 2]), "sway_ph": rng.uniform(0, 2 * math.pi),
            "flick_k": rng.choice([2, 3, 5]), "flick_ph": rng.uniform(0, 2 * math.pi),
            "level": rng.uniform(0.6, 1.0),
        })
    p["_layers"], p["_parts"], p["_bounds"] = layers, parts, (bx0, by0, bx1, by1)
    return p


def particle_frame(size: tuple[int, int], field: dict[str, Any], frame_idx: int, total: int,
                   depth: Any = None) -> list[tuple[Any, float]]:
    """One alpha mask (H, W, 1) per depth layer at this frame, with the layer's depth.

    Nearer layers drift whole multiples faster (layer i makes `cycles·(i+1)` passes per loop), so
    the field keeps its parallax and still closes the loop. With a depth map a layer shows only
    where the scenery is farther than it, so particles pass behind nearer things.
    """
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter

    w, h = size
    t = frame_idx / float(total)
    cycles = int(field["cycles"])
    direction = field["direction"]
    _, by0, _, by1 = field["_bounds"]
    margin = 12.0
    span = (by1 - by0) + 2 * margin
    sway = float(field["sway"])
    flicker = float(field["flicker"])
    out = []
    for li, ldepth in enumerate(field["_layers"]):
        img = Image.new("L", size, 0)
        draw = ImageDraw.Draw(img)
        passes = cycles * (li + 1)
        for p in field["_parts"]:
            if p["layer"] != li:
                continue
            if direction == "up":
                y = by0 + (p["y0"] - passes * span * t) % span - margin
            elif direction == "down":
                y = by0 + (p["y0"] + passes * span * t) % span - margin
            else:  # drift: a slow vertical bob instead of a fall
                y = by0 + p["y0"] + sway * 0.6 * math.sin(2 * math.pi * cycles * t + p["flick_ph"])
            x = p["x0"] + sway * math.sin(2 * math.pi * p["sway_k"] * cycles * t + p["sway_ph"])
            lvl = p["level"] * (1.0 - flicker * 0.5 * (1.0 + math.sin(2 * math.pi * p["flick_k"] * t + p["flick_ph"])))
            r = p["size"]
            draw.ellipse([x - r, y - r, x + r, y + r], fill=int(255 * max(0.0, min(1.0, lvl))))
        a = np.asarray(img, dtype=np.float32) / 255.0
        glow = float(field["glow"])
        if glow > 0:  # a halo round a full-strength core; blurring the core alone would fade it
            halo = np.asarray(img.filter(ImageFilter.GaussianBlur(radius=glow)), dtype=np.float32) / 255.0
            a = np.maximum(a, np.minimum(halo * 1.6, 1.0))
        if depth is not None:
            soft = float(field.get("softness", 0.05))
            a = a * np.clip((ldepth - depth) / max(soft, 1e-3) + 0.5, 0.0, 1.0)
        out.append((a[..., None], ldepth))
    return out


def apply_particles(canvas: Any, field: dict[str, Any], frame_idx: int, total: int,
                    depth: Any = None, area: Any = None) -> Any:
    import numpy as np

    h, w, _ = canvas.shape
    colour = np.asarray(field["color"], dtype=np.float32)
    opacity = float(field["opacity"])
    for a, _ in particle_frame((w, h), field, frame_idx, total, depth):
        a = a * opacity
        if area is not None:
            a = a * area
        if field["blend"] == "add":
            canvas = np.minimum(canvas + colour * a, 255.0)
        else:
            canvas = canvas * (1.0 - a) + colour * a
    return canvas


# --- relight ------------------------------------------------------------------------------------


def normals_from_depth(depth: Any, strength: float = 2.4, blur: float = 2.0, detail: Any = None,
                       detail_strength: float = 0.45) -> Any:
    """Surface normals (H, W, 3) in image axes (x right, y down, z toward the viewer) from depth.

    Slopes of the (blurred) depth tilt the normal; `detail` (the cover's own luminance, 0..1) adds
    fine relief so brush strokes and fabric catch the light, not just the big shapes.
    """
    import numpy as np
    from scipy.ndimage import gaussian_filter

    d = gaussian_filter(depth, blur) if blur > 0 else depth
    scale = float(max(depth.shape)) / 100.0
    gy, gx = np.gradient(d * scale * strength)
    if detail is not None:
        fy, fx = np.gradient(gaussian_filter(detail, 1.0) * detail_strength * 4.0)
        gx, gy = gx + fx, gy + fy
    n = np.stack([-gx, -gy, np.ones_like(d)], axis=-1)
    return (n / np.linalg.norm(n, axis=-1, keepdims=True)).astype(np.float32)


def normals_to_image(normals: Any) -> Any:
    """Encode image-axis normals as an RGB normal map in the usual OpenGL convention (green = up)."""
    import numpy as np

    enc = np.stack([normals[..., 0], -normals[..., 1], normals[..., 2]], axis=-1)
    return np.clip((enc * 0.5 + 0.5) * 255.0 + 0.5, 0, 255).astype(np.uint8)


def normals_from_image(rgb: Any, green_up: bool = True) -> Any:
    """Decode an RGB normal map (0..255) to image-axis normals."""
    import numpy as np

    n = rgb.astype(np.float32) / 127.5 - 1.0
    if green_up:
        n[..., 1] = -n[..., 1]
    return (n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)).astype(np.float32)


def light_position(cfg: dict[str, Any], frame_idx: int, total: int) -> tuple[float, float]:
    """Where a relight light is: `orbit` an ellipse, `path` a closed loop of points walked at an even
    speed, `sway` back and forth between two points on an ease, or a fixed `position`. Whole `cycles`."""
    import numpy as np

    cycles = _whole(cfg, "cycles", 1, "Relight light")
    t = (cycles * frame_idx / float(total)) % 1.0
    if "orbit" in cfg:
        cx, cy, rx, ry = (float(v) for v in cfg["orbit"])
        th = 2 * math.pi * t + float(cfg.get("phase", 0.0))
        return cx + rx * math.cos(th), cy + ry * math.sin(th)
    if "sway" in cfg:
        (x0, y0), (x1, y1) = cfg["sway"]
        u = 0.5 * (1.0 - math.cos(2 * math.pi * t))
        return x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
    if "path" in cfg:
        pts = np.asarray(cfg["path"] + [cfg["path"][0]], dtype=np.float32)
        seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
        cum = np.concatenate([[0.0], np.cumsum(seg)])
        s = t * cum[-1]
        return float(np.interp(s, cum, pts[:, 0])), float(np.interp(s, cum, pts[:, 1]))
    if "position" in cfg:
        x, y = cfg["position"]
        return float(x), float(y)
    raise ValueError("A relight light needs an `orbit`, `sway`, `path` or `position`.")


def apply_relight(canvas: Any, normals: Any, cfg: dict[str, Any], levels: list[list[float]],
                  frame_idx: int, total: int, area: Any = None) -> Any:
    """Multiply the frame by `ambient` plus each light's wrapped diffuse term, so lights wrap round
    the painted forms. `ambient` near 0.75–0.88 keeps dark paint from crushing to black."""
    import numpy as np

    h, w, _ = canvas.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    gain = np.full((h, w, 3), float(cfg.get("ambient", 0.82)), dtype=np.float32)
    wrap = float(cfg.get("wrap", 0.3))
    for light, curve in zip(cfg["lights"], levels):
        lx, ly = light_position(light, frame_idx, total)
        lz = float(light.get("height", 0.25 * max(w, h)))
        vx, vy, vz = lx - xx, ly - yy, np.full_like(xx, lz)
        dist = np.sqrt(vx * vx + vy * vy + vz * vz)
        ndl = (normals[..., 0] * vx + normals[..., 1] * vy + normals[..., 2] * vz) / dist
        diffuse = np.clip((ndl + wrap) / (1.0 + wrap), 0.0, 1.0)
        falloff = float(light.get("radius", 0.6 * max(w, h)))
        atten = 1.0 / (1.0 + (np.hypot(vx, vy) / falloff) ** 2)
        colour = np.asarray(light.get("color", [255, 214, 160]), dtype=np.float32) / 255.0
        gain += (float(light.get("intensity", 0.5)) * curve[frame_idx] * diffuse * atten)[..., None] * colour
    lit = np.minimum(canvas * gain, 255.0)
    if area is None:
        return lit
    return canvas * (1.0 - area) + lit * area


# --- film ---------------------------------------------------------------------------------------


def parse_cube(text: str) -> Any:
    """A `.cube` 3D LUT as an (N, N, N, 3) table indexed [blue][green][red], values 0..1."""
    import numpy as np

    size, rows = None, []
    dmin, dmax = np.zeros(3), np.ones(3)
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or line.upper().startswith("TITLE"):
            continue
        head = line.split()
        key = head[0].upper()
        if key == "LUT_3D_SIZE":
            size = int(head[1])
        elif key == "DOMAIN_MIN":
            dmin = np.asarray([float(v) for v in head[1:4]])
        elif key == "DOMAIN_MAX":
            dmax = np.asarray([float(v) for v in head[1:4]])
        elif key == "LUT_1D_SIZE":
            raise ValueError("A 1D `.cube` LUT is not supported; use a 3D one.")
        elif key[0].isdigit() or key[0] in "-.":
            rows.append([float(v) for v in head[:3]])
    if not size:
        raise ValueError("No LUT_3D_SIZE in the `.cube` file.")
    if len(rows) != size ** 3:
        raise ValueError(f"The `.cube` file has {len(rows)} rows; LUT_3D_SIZE {size} needs {size ** 3}.")
    lut = np.asarray(rows, dtype=np.float32).reshape(size, size, size, 3)
    return (lut - dmin) / np.maximum(dmax - dmin, 1e-6)


def apply_cube(frame: Any, lut: Any, strength: float = 0.8) -> Any:
    import numpy as np
    from scipy.ndimage import map_coordinates

    n = lut.shape[0]
    rgb = np.clip(frame / 255.0, 0.0, 1.0) * (n - 1)
    coords = [rgb[..., 2], rgb[..., 1], rgb[..., 0]]
    graded = np.stack([map_coordinates(lut[..., c], coords, order=1, mode="nearest") for c in range(3)], axis=-1) * 255.0
    return frame * (1.0 - strength) + graded * strength


def apply_film(frame: Any, cfg: dict[str, Any], step_idx: int, lut: Any = None) -> Any:
    """Film texture for one frame. `step_idx` is the frame shown (held frames share it), so weave
    and grain step on the same beat as the picture.

    `gate_weave` px: a seeded per-step jitter of the whole picture. `grain`: noise std in levels.
    `halation` 0..1: a warm glow bleeding from highlights brighter than `halation_threshold`.
    `lut`: a `.cube` grade at `lut_strength`.
    """
    import numpy as np
    from scipy.ndimage import gaussian_filter, shift

    seed = int(cfg.get("seed", 11))
    out = frame
    if lut is not None:
        out = apply_cube(out, lut, float(cfg.get("lut_strength", 0.8)))
    halation = float(cfg.get("halation", 0.0))
    if halation > 0:
        lum = out.mean(axis=-1)
        thr = float(cfg.get("halation_threshold", 200.0))
        bright = np.clip((lum - thr) / max(255.0 - thr, 1.0), 0.0, 1.0)
        glow = gaussian_filter(bright, float(cfg.get("halation_radius", 12.0)))
        tint = np.asarray(cfg.get("halation_color", [255, 110, 60]), dtype=np.float32)
        out = np.minimum(out + halation * glow[..., None] * tint, 255.0)
    weave = float(cfg.get("gate_weave", 0.0))
    rng = np.random.default_rng(seed * 100003 + step_idx)
    if weave > 0:
        dx, dy = rng.normal(0.0, weave * 0.5, 2)
        out = np.stack([shift(out[..., c], (dy, dx), order=1, mode="nearest") for c in range(3)], axis=-1)
    grain = float(cfg.get("grain", 0.0))
    if grain > 0:
        out = out + rng.normal(0.0, grain, out.shape[:2])[..., None]
    return np.clip(out, 0.0, 255.0)


# --- clean plates -------------------------------------------------------------------------------


def borrowed_texture(image: Any, hole: Any, sigma: float = 2.0) -> Any:
    """The fine detail (image minus its blur) of the nearest same-size patch that lies wholly
    outside the hole, placed over the hole and clamped to its typical strength, so the texture
    comes across without any one mark in it. Zero where no such patch fits."""
    import numpy as np
    from scipy.ndimage import gaussian_filter

    detail = image - gaussian_filter(image, (sigma, sigma, 0))
    ys, xs = np.nonzero(hole)
    h, w = hole.shape
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    bh, bw = y1 - y0, x1 - x0
    gap = 6
    out = np.zeros_like(image)
    for dy, dx in ((0, -(bw + gap)), (0, bw + gap), (-(bh + gap), 0), (bh + gap, 0),
                   (-(bh + gap), -(bw + gap)), (bh + gap, bw + gap), (-(bh + gap), bw + gap), (bh + gap, -(bw + gap))):
        sy0, sx0 = y0 + dy, x0 + dx
        if sy0 < 0 or sx0 < 0 or sy0 + bh > h or sx0 + bw > w:
            continue
        if hole[sy0 : sy0 + bh, sx0 : sx0 + bw].any():
            continue
        patch = detail[sy0 : sy0 + bh, sx0 : sx0 + bw]
        limit = 2.5 * float(np.median(np.abs(patch))) + 1e-3  # keep the weave, drop a star or an edge
        out[y0:y1, x0:x1] = np.clip(patch, -limit, limit)
        return out
    return out


def inpaint(image: Any, mask: Any, method: str = "telea", radius: float = 6.0, fill: Any = None,
            feather: float = 5.0, grain: bool = True) -> Any:
    """Erase the masked area (white = erase) and change nothing outside it.

    With `fill` (an image provider's repaint of the cover, same size) the masked area takes the
    repaint and the rest stays the original, so the provider's drift outside the part never lands.
    Without it, OpenCV fills the hole from its surroundings (`telea` or `ns`), which suits a small
    part on an even background; `grain` lays the fine texture of a patch beside the hole (the
    canvas weave, the brushwork) over the fill, so it doesn't read as a smooth smear.
    """
    import numpy as np
    from scipy.ndimage import gaussian_filter

    hard = mask > 0.5
    if fill is not None:
        body = fill.astype(np.float32)
    else:
        import cv2

        flag = {"telea": cv2.INPAINT_TELEA, "ns": cv2.INPAINT_NS}.get(method)
        if flag is None:
            raise ValueError(f"Unknown inpaint method `{method}` (telea, ns).")
        u8 = np.clip(image, 0, 255).astype(np.uint8)
        body = cv2.inpaint(u8, hard.astype(np.uint8) * 255, float(radius), flag).astype(np.float32)
        if grain and hard.any():
            body = body + borrowed_texture(image.astype(np.float32), hard) * hard[..., None]
    soft = gaussian_filter(hard.astype(np.float32), feather) if feather > 0 else hard.astype(np.float32)
    soft = np.maximum(soft, hard.astype(np.float32))[..., None]
    return np.clip(image.astype(np.float32) * (1.0 - soft) + body * soft, 0, 255)
