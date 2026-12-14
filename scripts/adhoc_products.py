#!/usr/bin/env python3
"""Run the operational image script unchanged, optionally with a minimal caption (ad-hoc use only).

himawari_truecolor.py is imported as it is and its ``main()`` does all the work; with --minimal-caption the function that draws
the text box is swapped, in this process only, for one that writes just the satellite name and the timestamp. Graticule,
coastlines and fire marks are drawn as usual (and so are streamlines if --winds is given); the recipe line, notes (fire
count, low-sun warning, ...) and colour legend are left out.

With --borders, dashed country land borders (Natural Earth 1:10m "Admin 0 - boundary lines land", data/) are drawn just
after the coastlines, in a colour that stands out from the coast colour of the product (orange where the coast is green, cyan where it
is magenta). Maritime borders are not in that dataset.

With --smoke-stretch RED_MAX,GREEN_MAX,GAMMA (for example 25,40,1.3) the Smoke RGB red and green channels are scaled 0..RED_MAX %
and 0..GREEN_MAX % (operational: 45 and 65) and get that gamma (operational: 1), which lifts the dark sea and thin haze; the blue
(10.4 um, inverted) channel is as operational. Only this process is changed. All other arguments are the operational script's.

    python scripts/adhoc_products.py --minimal-caption --region papua --bbox 123,-11,141.5,1 --segments 5-7 \
        --datetime-utc 202610160600 --product smoke --outdir out
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import himawari_truecolor as h  # noqa: E402


BORDERS_ZIP = Path(__file__).resolve().parent.parent / "data" / "ne_10m_admin_0_boundary_lines_land.zip"
BORDER_RGBA = {(40, 255, 70, 255): (255, 165, 0, 255),    # coast green (True Color, IR Enhanced) -> orange borders
               (255, 60, 255, 255): (0, 225, 255, 255)}   # coast magenta (Smoke, Day Fire) -> cyan borders


def draw_borders(img, bbox, resolution: float, width_px: float, rgba, dash: float = 10.0, gap: float = 6.0):
    """Dashed country land borders in ``rgba`` on ``img`` (RGBA lat/lon-grid image), anti-aliased like the coastlines."""
    import math

    import shapefile  # pyshp
    from PIL import Image, ImageDraw

    w, s, e, n = bbox
    ss = 2
    mask = Image.new("L", (img.width * ss, img.height * ss), 0)
    draw = ImageDraw.Draw(mask)
    lw = max(1, round(width_px * ss))
    on, off = dash * ss, gap * ss
    n_lines = 0
    with shapefile.Reader(str(BORDERS_ZIP)) as reader:
        for shp in reader.iterShapes():
            x0, y0, x1, y1 = shp.bbox
            if x1 < w or x0 > e or y1 < s or y0 > n:
                continue
            parts = list(shp.parts) + [len(shp.points)]
            for a, b in zip(parts[:-1], parts[1:]):
                xy = [((lon - w) / resolution * ss - 0.5, (n - lat) / resolution * ss - 0.5) for lon, lat in shp.points[a:b]]
                if len(xy) < 2:
                    continue
                n_lines += 1
                drawing, left = True, on  # inside a dash; distance left in the current dash or gap
                for (xa, ya), (xb, yb) in zip(xy[:-1], xy[1:]):
                    seg = math.hypot(xb - xa, yb - ya)
                    t = 0.0
                    while seg - t > 1e-9:
                        step = min(left, seg - t)
                        if drawing:
                            draw.line([(xa + (xb - xa) * t / seg, ya + (yb - ya) * t / seg),
                                       (xa + (xb - xa) * (t + step) / seg, ya + (yb - ya) * (t + step) / seg)], fill=255, width=lw)
                        t += step
                        left -= step
                        if left <= 1e-9:
                            drawing = not drawing
                            left = on if drawing else off
    mask = mask.resize(img.size, Image.LANCZOS)
    img.paste(Image.new("RGBA", img.size, tuple(rgba)), mask=mask)
    h.log(f"Drew {n_lines} border lines (Natural Earth 1:10m land boundaries, dashed)")
    return img


def enable_borders() -> None:
    """After every coastline drawing, draw the borders too (this process only)."""
    original = h.draw_coastline

    def with_borders(img, bbox, resolution, width_px, rgba):
        original(img, bbox, resolution, width_px, rgba)
        return draw_borders(img, bbox, resolution, width_px, BORDER_RGBA.get(tuple(rgba), (255, 255, 255, 255)))

    h.draw_coastline = with_borders


def overlay_minimal(rgb, scan, product, gammas, rayleigh, out, bbox=None, resolution=None, coast_width=0.0,
                    wind=None, wind_spacing=45.0, notes=(), corner="bottom-right", grid_step=0.0,
                    recipe_line=None, legend=None, fire_mask=None) -> None:
    """Same layers as ``h.overlay_and_save`` (graticule, streamlines, coastlines, fire) but the caption is two lines."""
    from PIL import Image, ImageDraw

    img = Image.fromarray(rgb, "RGB").convert("RGBA")
    if grid_step > 0:
        img = h.draw_graticule(img, bbox, resolution, grid_step)
    if wind is not None:
        img = h.ecmwf_winds.draw_streamlines(img, wind, bbox, resolution, wind_spacing, product.get("wind_rgb"))
    if coast_width > 0:
        h.draw_coastline(img, bbox, resolution, coast_width, product["coast_rgba"])
    if fire_mask is not None and fire_mask.any():
        img = h.draw_fire(img, fire_mask, resolution)
    size = max(12, round(min(rgb.shape[0], 0.56 * rgb.shape[1]) / 48))
    font = h._font(size)
    sgt = scan.astimezone(h.SGT)
    lines = ["Himawari-9 AHI", f"{scan:%Y-%m-%d %H:%M} UTC  /  {sgt:%Y-%m-%d %H:%M} SGT"]
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    pad, gap = size // 2, size // 4
    boxes = [d.textbbox((0, 0), t, font=font) for t in lines]
    bw = max(b[2] - b[0] for b in boxes) + 2 * pad
    bh = sum(b[3] - b[1] for b in boxes) + gap * (len(lines) - 1) + 2 * pad
    x0 = pad if corner.endswith("left") else img.width - bw - pad
    y0 = pad if corner.startswith("top") else img.height - bh - pad
    d.rectangle([x0, y0, x0 + bw, y0 + bh], fill=(0, 0, 0, 140))
    y = y0 + pad
    for text, b in zip(lines, boxes):
        d.text((x0 + pad - b[0], y - b[1]), text, font=font, fill=(255, 255, 255, 255))
        y += b[3] - b[1] + gap
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.alpha_composite(img, layer).convert("RGB").save(out, optimize=True)


def brighten_smoke(spec: str) -> None:
    """Replace the Smoke RGB red/green stretch and gamma in this process (see the module docstring)."""
    try:
        red_max, green_max, gamma = (float(v) for v in spec.split(","))
        if not (red_max > 0 and green_max > 0 and gamma > 0):
            raise ValueError
    except ValueError:
        raise SystemExit(f"--smoke-stretch needs RED_MAX,GREEN_MAX,GAMMA as positive numbers, got {spec!r}")
    prod = h.PRODUCTS["smoke"]
    (rb, rc, _, _, _), (gb, gc, _, _, _), blue = prod["channels"]
    h.PRODUCTS["smoke"] = {**prod, "channels": ((rb, rc, 0, red_max, gamma), (gb, gc, 0, green_max, gamma), blue)}
    h.log(f"Smoke RGB stretch changed for this run: R 0-{red_max:g}%  G 0-{green_max:g}%  gamma {gamma:g}")


def main(argv: list[str]) -> int:
    argv = list(argv)
    if "--minimal-caption" in argv:
        argv.remove("--minimal-caption")
        h.overlay_and_save = overlay_minimal
    if "--borders" in argv:
        argv.remove("--borders")
        enable_borders()
    if "--smoke-stretch" in argv:
        i = argv.index("--smoke-stretch")
        brighten_smoke(argv[i + 1] if i + 1 < len(argv) else "")
        del argv[i:i + 2]
    return h.main(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
