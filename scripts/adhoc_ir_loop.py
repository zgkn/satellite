#!/usr/bin/env python3
"""Colour-enhanced B13 (10.4 um) IR loop with fixed ECMWF IFS 925 hPa wind barbs (knots) from one analysis run.

Separate from the operational pipeline: himawari_truecolor.py, ecmwf_winds.py and animate_truecolor.py are only
imported, never modified. Defaults: the Serang (Banten) tornado of 19 Dec 2026, about 06:30 UTC.

    python scripts/adhoc_ir_loop.py --outdir output-irloop
"""
from __future__ import annotations

import argparse
import datetime as dt
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import animate_truecolor as a  # noqa: E402
import ecmwf_winds as ew  # noqa: E402
import himawari_truecolor as h  # noqa: E402

MS_TO_KT = 1.943844


def analysis_winds(s3, run: dt.datetime, level: int, bbox) -> ew.WindField:
    fields, lon, lat = ew._retry(f"analysis {run:%d %b %HZ}",
                                 lambda: ew._decode(ew._fetch_messages(s3, run, 0, level), bbox, 0.5))
    return ew.WindField(lon=lon, lat=lat, u=fields["u"], v=fields["v"],
                        below_ground=fields["sp"] < level * 100.0, level=level, init=run, step_lo=0, step_hi=0, note="")


def barb_layer(wind, bbox, width: int, height: int, spacing_px: float, color="white"):
    """Transparent RGBA layer of white wind barbs (knots) with a dark edge; flags flipped south of the equator."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.patheffects as pe
    import matplotlib.pyplot as plt
    import numpy as np
    from PIL import Image

    w, s, e, n = bbox
    res = (e - w) / width
    stride = max(1, round(spacing_px * res / abs(wind.lon[1] - wind.lon[0])))
    lon, lat = np.meshgrid(wind.lon[::stride], wind.lat[::stride])
    u, v = wind.u[::stride, ::stride] * MS_TO_KT, wind.v[::stride, ::stride] * MS_TO_KT
    keep = ((lon > w) & (lon < e) & (lat > s) & (lat < n) & ~wind.below_ground[::stride, ::stride])
    fig = plt.figure(figsize=(width / 100, height / 100), dpi=100)
    try:
        fig.patch.set_alpha(0)
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_axis_off()
        ax.set_xlim(w, e)
        ax.set_ylim(s, n)
        ax.barbs(lon[keep], lat[keep], u[keep], v[keep], length=6.2, linewidth=1.1, color=color,
                 flip_barb=lat[keep] < 0, path_effects=[pe.withStroke(linewidth=2.8, foreground="black")])
        fig.canvas.draw()
        layer = np.asarray(fig.canvas.buffer_rgba()).copy()
    finally:
        plt.close(fig)
    return Image.fromarray(layer, "RGBA")


def compose(rgb, scan, bbox, res, barbs, args):
    """IR picture + graticule, coastlines, borders, barbs and marker, with the caption in a strip underneath."""
    import numpy as np
    from PIL import Image, ImageDraw

    img = h.draw_graticule(Image.fromarray(rgb, "RGB").convert("RGBA"), bbox, res, 1.0)
    h.draw_coastline(img, bbox, res, 1.5, (40, 255, 70, 255))
    h.draw_borders(img, bbox, res, 1.2)
    img = Image.alpha_composite(img, barbs)
    d = ImageDraw.Draw(img)
    if args.mark:
        lon, lat = (float(x) for x in args.mark.split(","))
        x, y = (lon - bbox[0]) / res, (bbox[3] - lat) / res
        d.ellipse([x - 9, y - 9, x + 9, y + 9], outline=(0, 0, 0, 255), width=5)
        d.ellipse([x - 8, y - 8, x + 8, y + 8], outline=(255, 0, 255, 255), width=3)
        d.text((x + 12, y - 8), args.mark_label, font=h._font(15), fill=(255, 255, 255, 255),
               stroke_width=2, stroke_fill=(0, 0, 0, 255))

    true_colour = args.product == "true_color"
    strip = 54 if true_colour else 112
    out = Image.new("RGB", (img.width, img.height + strip), (0, 0, 0))
    out.paste(img.convert("RGB"), (0, 0))
    d = ImageDraw.Draw(out)
    wib, sgt = scan + dt.timedelta(hours=7), scan.astimezone(h.SGT)
    d.text((8, img.height + 5), f"{scan:%d %b %Y  %H:%M} UTC  /  {wib:%H:%M} WIB  /  {sgt:%H:%M} SGT",
           font=h._font(18), fill=(255, 255, 255))
    d.text((8, img.height + 30), f"Himawari-9 {'True Colour' if true_colour else 'B13 10.4 um'}  |  925 hPa barbs (kt): ECMWF IFS analysis "
           f"{args.run:%d %b %HZ}, fixed", font=h._font(13), fill=(200, 200, 200))
    if true_colour:
        return out
    x0, x1, y0 = 8, img.width - 8, img.height + 54
    warm, cold = h.ir_scale.WARM_C, h.ir_scale.COLD_C
    temps = np.linspace(warm, cold, x1 - x0)
    bar = np.round(h.ir_colours(temps) * 255).astype("uint8")
    out.paste(Image.fromarray(np.repeat(bar[None], 16, axis=0), "RGB"), (x0, y0))
    for t in h.ir_scale.LEGEND_TICKS_C:
        x = x0 + (warm - t) / (warm - cold) * (x1 - x0 - 1)
        d.text((min(x, x1 - 24), y0 + 19), str(t), font=h._font(12), fill=(255, 255, 255))
    d.text((8, y0 + 37), "Cloud-top temperature (C); warmer than -20 shown grey. Source: JMA / NOAA NODD, ECMWF",
           font=h._font(11), fill=(170, 170, 170))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--product", choices=("ir", "true_color"), default="ir")
    ap.add_argument("--start", default="202612190400", help="first scan YYYYMMDDHHMM UTC")
    ap.add_argument("--end", default="202612190900", help="last scan, included")
    ap.add_argument("--wind-run", default="2026121906", help="ECMWF IFS analysis YYYYMMDDHH (00/06/12/18)")
    ap.add_argument("--wind-level", type=int, default=925)
    ap.add_argument("--bbox", default="104.5,-7.8,108,-4.5", help="west,south,east,north")
    ap.add_argument("--resolution", type=float, default=0.005)
    ap.add_argument("--mark", default="106.27,-6.03", help="lon,lat to circle; empty = none")
    ap.add_argument("--mark-label", default="Pontang (approx.)")
    ap.add_argument("--barb-spacing", type=float, default=55.0, help="approximate pixels between barbs")
    ap.add_argument("--fps", type=float, default=4.0)
    ap.add_argument("--outdir", default="output-irloop")
    args = ap.parse_args(argv)

    import numpy as np

    bbox = h.parse_bbox(args.bbox)
    res = args.resolution
    segments = h.needed_segments(bbox)
    args.run = dt.datetime.strptime(args.wind_run, "%Y%m%d%H").replace(tzinfo=dt.timezone.utc)
    scan, end = h.parse_scan_time(args.start), h.parse_scan_time(args.end)
    scans = []
    while scan <= end:
        scans.append(scan)
        scan += dt.timedelta(minutes=10)
    if not 2 <= len(scans) <= 60:
        raise h.UserError(f"{len(scans)} frames requested; need between 2 and 60")

    s3 = h.s3_client()
    wind = analysis_winds(s3, args.run, args.wind_level, bbox)  # fail early: the winds are required
    out = Path(args.outdir)
    out.mkdir(parents=True, exist_ok=True)
    frames = Path(tempfile.mkdtemp(prefix="irframes_"))
    barbs, done = None, 0
    prod = h.PRODUCTS["true_color"]
    true_colour = args.product == "true_color"
    bands = list(prod["bands"]) if true_colour else ["B13"]
    try:
        for scan in scans:
            work = Path(tempfile.mkdtemp(prefix="irscan_"))
            try:
                try:
                    _, keys = h.select_scan(s3, segments, scan, 3, bands)
                except h.UserError as exc:
                    h.annotate("warning", f"{scan:%H:%M} UTC skipped: {str(exc).splitlines()[0]}")
                    continue
                files = h.download(s3, keys, work)
                if true_colour:  # JMA recipe with Rayleigh correction, as the operational True Color
                    gammas = tuple(c[4] for c in prod["channels"])
                    rgb = h.make_rgb(files, bbox, res, prod, gammas, True)
                else:
                    bt = h.make_bt(files, bbox, res, "B13")
                    rgb, _ = h.make_ir_enhanced(None, bt, np.full(bt.shape, 180.0))  # night look at all hours
                if barbs is None:
                    barbs = barb_layer(wind, bbox, rgb.shape[1], rgb.shape[0], args.barb_spacing,
                                       "#ffaa1e" if true_colour else "white")
                compose(rgb, scan, bbox, res, barbs, args).save(frames / f"frame_{done:03d}.png", compress_level=1)
                done += 1
            finally:
                shutil.rmtree(work, ignore_errors=True)
        if done < 2:
            h.annotate("error", f"only {done} usable frame(s)")
            return 2
        stem = f"{'truecolour' if true_colour else 'ir'}_loop_{scans[0]:%Y%m%d_%H%M}-{end:%H%M}_w{args.run:%d%HZ}"
        a.make_mp4(frames, args.fps, out / f"{stem}.mp4")
        a.make_gif(frames, args.fps, out / f"{stem}.gif", int(19e6))
        h.log(f"Wrote {stem}.mp4 / .gif ({done} frames)")
    finally:
        shutil.rmtree(frames, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
