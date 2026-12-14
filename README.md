# satellite

## Himawari-9 RGB: True Color, IR Enhanced and Day Fire (Sumatra-Borneo and Mekong regions)

A GitHub Actions workflow builds RGB images from Himawari-9 AHI full-disk data in the public NOAA NODD bucket
(`s3://noaa-himawari9/AHI-L1b-FLDK/`, anonymous access, no AWS account needed). Each channel is scaled between a
minimum and maximum (reflectance 0-100 %, or brightness temperature for the thermal band), clipped to 0-1, then
raised to `1/gamma`. The images are built by hand with Satpy, not with its built-in composites (which add extra
corrections). True Color, Day Fire and Smoke RGB are daytime only; IR Enhanced also runs at night.

| Product | R | G | B | Gamma (R/G/B) | Recipe | Use |
|---|---|---|---|---|---|---|
| `true_color` | B03 0.64 µm | B02 0.51 µm | B01 0.47 µm | 1.7 | JMA | Natural-looking picture |
| `ir_enhanced` | True Color + B13 10.4 µm IR overlay | | | 1.7 (True Color part) | JMA True Color + CIMSS Clean IR Window colours | Convection / cold cloud tops, day and night |
| `smoke` | B03 0.64 µm (0-45 %) | B04 0.86 µm (0-65 %) | B13 10.4 µm, inverted (305-220 K) | 1 / 1 / 1 | ASMC-style smoke/haze composite, stretch tuned here (see Smoke RGB) | Telling haze and low cloud from thick or high cloud |
| `day_fire` | B07 3.9 µm (27-60 °C) | B04 0.86 µm | B03 0.64 µm | 0.4 / 1 / 1 | NOAA/CIRA (VIIRS Day Fire RGB, on AHI bands; red minimum raised from 0 to 27 °C for the tropics; cold cloud shown grey) | Thermal hotspots |

### Regions

The same four products are built for three regions, chosen with the `region` input (`--region` locally). The workflow's default is **`all`**: it builds the three one after the other in a
single run (about 12-15 min) and publishes once; pick one region to build just that (about 6 min). Use `all` for scheduled runs:
the workflow lock lets only one run wait, so several runs dispatched at once cannot all run (one is cancelled). With `all`, `bbox` and `segments`
are ignored, a region that fails does not stop the others (the run only fails if every region failed), and the job summary has one block per region; the website has a tab per region (the choice is remembered in the browser).

| Region | Default box (`west,south,east,north`) | Segments | Image size | Caption box | Files on the output branch |
|---|---|---|---|---|---|
| `sumatra_borneo` | `94.5,-6.5,119.5,7.5` (Sumatra, Malay Peninsula, Singapore, Borneo) | 5-6 | 2500 × 1400 | bottom-right | top level, `dayfire/`, `ir/` |
| `mekong` | `92,6,110.5,29` (Myanmar, Thailand, Laos, Cambodia, Vietnam, Yunnan) | 3-5 | 1850 × 2300 | top-right | `mekong/`, `mekong/dayfire/`, `mekong/ir/` |
| `papua` | `132,-11,141,0` (western New Guinea and the Arafura Sea) | 6-7 | 900 × 1100 | bottom-right | `papua/`, `papua/dayfire/`, `papua/ir/` |

Notes on Papua: the box is small (9° × 11°), so the images are 900 × 1100 px at the default 0.01° (use `resolution` 0.005 for a larger, finer
picture); the graticule is drawn every 2° instead of 5° (`--grid-step` overrides the region's value), and the caption sits in the Arafura Sea.
It needs segments 6-7. The tab's anchors on the website are `#papua-truecolor`, `#papua-ir`, `#papua-dayfire`.

Notes on Mekong:
- The caption sits top-right (southern China) because bottom-right would cover the Mekong delta and bottom-left southern
  Thailand. The top-edge longitude labels under it (about 105°E and 110°E) are hidden.
- It downloads three segments, so a run takes a little longer than Sumatra-Borneo.
- The 925 hPa streamlines are left out where that level is below the ground, which is much of northern Thailand, Laos,
  northern Myanmar and Yunnan; they show mainly over the lowlands and the sea.
- The night rule is unchanged: True Color and Day Fire are skipped when the sun is below the horizon at the box centre
  (101.25°E, 17.5°N), IR Enhanced still runs. That centre is about 5.75° of longitude (23 min of solar time) west of
  Sumatra-Borneo's, so the cut-over falls at a slightly different UTC time.
- `bbox` and `segments` can still be given to override a region's box. Housekeeping (2 days) covers every folder.
- The Sumatra-Borneo links and website anchors (`#truecolor`, `#ir`, `#dayfire`) are unchanged; Mekong's are
  `#mekong-truecolor`, `#mekong-ir` and `#mekong-dayfire`.

### How to run it

**GitHub web / mobile app:** open the repo → **Actions** → **Himawari RGB** → **Run workflow**. Every input has a
default, so you can just tap *Run workflow*. It takes about 3-5 minutes for all products.

**Where the results go**

- Workflow artifact `himawari-rgb-<run id>` (all PNGs of the run).
- Orphan branch `himawari-output`, rewritten as a single commit on every run so it never accumulates history. Each run
  also does housekeeping (`scripts/housekeeping.py`): **images whose scan time is more than 2 days old are removed**
  (change `KEEP_DAYS` in the workflow), except the images just published and `latest.png`. Nothing newer than 2 days is
  ever removed, so the number of images depends on how often you run it. Layout:
  - True Color: `YYYYMMDD_HHMM.png` and `latest.png` at the top level, e.g.
    `https://github.com/<owner>/satellite/blob/himawari-output/latest.png` (works in the mobile app).
  - Day Fire: the same names inside `dayfire/`, e.g. `.../blob/himawari-output/dayfire/latest.png`.
  - IR Enhanced: the same names inside `ir/`, e.g. `.../blob/himawari-output/ir/latest.png`.
- The job summary shows the scan time, the image paths and links.

### Website (GitHub Pages)

Each run also regenerates `index.html` on the `himawari-output` branch via `scripts/build_site.py`: one section per
product with the latest image, download link and thumbnails of recent scans (works on phones), plus the colour key for
Day Fire. To serve it, enable Pages once:
**Settings → Pages → Build and deployment → Source: Deploy from a branch → Branch: `himawari-output`, folder `/ (root)` → Save.**
The site is then at `https://<owner>.github.io/satellite/` and updates after every run (allow a minute or two for Pages
to redeploy). Note that Pages sites are public, and on a private repository Pages needs a paid GitHub plan.

**Time viewer tab.** A third tab, *Time viewer*, steps or plays through the kept scans (last 2 days) for any region and product, with zoom and
pan. Pick the region and product from the dropdowns (the same time is kept when you change product, or the nearest earlier scan if that
product has none then). The slider goes oldest to newest by scan, not evenly in time; the label shows the exact SGT / UTC time. Use the ◀ ▶
buttons, the slider or the arrow keys, or **Play** (about 2.5 scans per second). **Zoom** 1× to 8× with the +/− buttons, Ctrl (⌘) + scroll, a
trackpad or two-finger pinch, or double-click; drag the picture to pan when zoomed (plain scrolling is not captured, so the page still
scrolls); past 4× the real satellite pixels are drawn as sharp squares. While you scrub or play it shows mid-size JPEG previews
(`previews/` next to each folder's PNGs, 1500 px, about 0.2-0.5 MB each, built by `build_site.py` like the thumbnails and removed with their
PNG); about half a second after you stop it loads the full-size PNG (5-7 MB) for the scan on screen and fetches its two neighbours in
advance, so stepping at full size takes a second or two on a slow connection. **Start and end anchors:** move to a scan and press *Set start*, move to another and press *Set end*; green and red markers and a shaded bar show the stretch on the
slider, and **Play** loops only between them (the slider and ◀ ▶ still reach every scan). *Clear* removes both. The anchors are kept as times, so they carry over
when you change product (to the nearest scans inside the same stretch); setting an end before the start drops the start. Zoom and pan stay when you change scan or product. Download PNG
always points at the scan on screen. The viewer loads nothing until its tab is opened. The product sections no longer have their own
sliders: they show the latest image plus thumbnails, as before.

**Compare slider.** Each region tab ends with a *Compare* section: a before/after slider for two products of the same
scan. Choose the left and right product (True Color, IR Enhanced, Day Fire; it starts as True Color vs IR Enhanced) and a scan
time from the dropdowns; the time list holds the scans that exist for both products (kept images, last 2 days; at night only
IR Enhanced exists, so no pair is offered then). Drag the round handle or use the arrow keys to move the divider. **Zoom** 1× to 8×
with the +/− buttons, Ctrl (⌘) + scroll, a trackpad or two-finger pinch, or double-click; both images zoom together and the divider
stays put. When zoomed, drag the picture to pan (the handle still moves the divider; at 1× dragging anywhere moves it). Past
4× the real satellite pixels are drawn as sharp squares. Plain scrolling is not captured, so the page still scrolls. The two
full-size PNGs (about 6 MB each) load only when the slider scrolls into view.

### Inputs

| Input | Default | Meaning |
|---|---|---|
| `datetime_utc` | blank | Scan time **in UTC**, `YYYYMMDDHHMM`, minute ending in 0 (scans are every 10 min). Blank = newest complete scan from the last ~3 h. Examples: 08:00 SGT = `0000` UTC, 10:00 SGT = `0200` UTC, so `202610210200`. |
| `product` | `all` | `true_color`, `ir_enhanced`, `day_fire`, `smoke` or `all`. With several, shared files (B03, B13) and the winds are fetched once. At night (sun below the horizon at the bbox centre) only `ir_enhanced` is made; the others are skipped with a notice. |
| `region` | `all` | `all`, `sumatra_borneo`, `mekong` or `papua` (see Regions). The script's own `--region` default is still `sumatra_borneo`. |
| `bbox` | blank | `west,south,east,north` in degrees. Blank = the region's box (default Sumatra-Borneo covers Sumatra, Peninsular Malaysia, Singapore and Borneo). A smaller box gives a smaller image at the same pixel size; add a finer `resolution` (e.g. `0.005`) to enlarge a fire area. B07 itself only has 2 km pixels. |
| `gamma` | blank | True Color gamma override. Blank = 1.7, as in the JMA guide. Try `2.0` for hazy scenes. `day_fire` ignores it (its recipe has different gammas per channel). |
| `segments` | blank | Full-disk segments to download (1 = north … 10 = south). Blank = the region's (5-6 cover roughly 10°N-10°S, 3-5 roughly 6°S-30°N). |
| `resolution` | `0.01` | Output pixel size in degrees (0.01° ≈ 1 km, giving about 2500 × 1400 px for the default bbox). |
| `winds` | **on** | Overlay thin streamlines (orange; white on IR Enhanced, where orange is lost against the red/yellow cloud colours) of ECMWF IFS 925 hPa wind (see below). If the ECMWF data cannot be fetched the run still publishes the images, without winds, and prints a warning. Locally: `--no-winds`, `--wind-level` (hPa), `--wind-spacing` (px). |
| `coastlines` | **on** | Draw coastlines from Natural Earth 1:10m (public domain, stored in `data/ne_10m_coastline.zip`) at 1.5 px width: green on True Color, magenta on Day Fire (green would be confused with the vegetation colour). Untick for clean images. Locally: `--no-coastlines`, `--coast-width`. |
| `borders` | **on** | Dashed cyan country land borders from Natural Earth 1:10m "Admin 0 - boundary lines land" (public domain, stored in `data/ne_10m_admin_0_boundary_lines_land.zip`), drawn just after the coastlines at the same width, on every product (cyan stays clear of the green and magenta coastlines and of the orange and white streamlines). The caption gets a line "Dashed cyan line: country land borders". The dataset has land borders only, so there are no maritime borders (nothing in the Gulf of Thailand, the Strait of Malacca or around Singapore). Untick for clean images. Locally: `--no-borders`. |
| `graticule` | **on** | Faint, labelled lat/lon lines every 5° (labels on the top and left edges, clear of the caption), drawn under the winds and coastlines. Untick for a clean image. Locally: `--no-graticule`, `--grid-step` (degrees). The strength is the constant `GRATICULE_LINE_ALPHA` in the script. |
| `fire` | **on** | **True Color and Smoke RGB.** Mark fire pixels in red (see Fire pixels on True Color). Locally: `--no-fire`. |
| `cloud_cue` | **on** | **Day Fire only.** Show cold cloud (10.4 µm below ~290 K) in grey so it stands apart from smoke (see Day Fire). Locally: `--no-cloud-cue`, `--cloud-bt`. |
| `sun_correction` | **on** | **Day Fire and Smoke RGB.** Divide the 0.86 and 0.64 µm channels by cos(sun zenith), capped at 80°, so brightness does not follow the sun (see Day Fire). Locally: `--no-sun-correction`. |
| `rayleigh` | **on** | **True Color and the True Color base of IR Enhanced.** Apply Satpy's Rayleigh correction, which removes the blue atmospheric haze. It also applies the sun-zenith correction the modifier requires. Untick it for the plain JMA recipe, which is a bit faster. The first run downloads look-up tables; later runs reuse the cache. Day Fire never uses it. |

Scan times are always UTC. Himawari data appear in the bucket roughly 20-30 min after the scan. The **0240 and 1440
UTC** full-disk scans are missing from the bucket every day (10:40 and 22:40 SGT; presumably satellite housekeeping),
so asking for those exact times fails with a "no files found" message; use the scan before or after. A blank
`datetime_utc` handles this automatically by walking back to the newest complete scan.

### Fire pixels on True Color

True Color has red marks where a hot 3.9 µm (B07) signal is detected, in both regions. It uses the band behind Day Fire's red
channel, with a simple test on the 1 km output grid: **B07 above 325 K (52 °C)**, **more than 8 K above the median of its
surroundings** (a 15 px ≈ 0.15° window, so warm bare ground is not marked), **B13 at least 280 K** and **B07 − B13 at least
15 K** (sunlit cold cloud tops reflect 3.9 µm and look hot). The thresholds are in `PRODUCTS["true_color"]["fire_overlay"]`.
Each detected 2 km pixel is drawn about 3 px wide, in red with a thin dark edge, above the coastlines. The caption has a red line with the
number of clusters.

- **Checked on one scan per region:** Sumatra 21 Oct 2026 08:00 UTC, 435 px in 53 clusters, almost all inside smoke plumes
  visible in True Color, 4 px over sea; Mekong 15 Mar 2026 06:00 UTC (burning season), 330 px in 29 clusters; Mekong 27 Oct 05:00 UTC,
  none, as expected out of season. (Without the surroundings test, 167 000 Mekong pixels in March are above 315 K from warm ground alone.)
- **Not an official product, and not complete:** pixels are 2 km, so small or cool fires are missed; thick cloud or smoke hides
  fires; sunlit hot ground, sun glint and the reflected-sunlight part of 3.9 µm can still give false marks. For official
  detections use e.g. NASA FIRMS (VIIRS/MODIS).
- It adds the B07 and B13 files to the download for True Color. It applies only to True Color (not Day Fire, which already shows
  hotspots, nor IR Enhanced).

### IR Enhanced

Day: the True Color picture with a **translucent colour overlay of the 10.4 µm infrared band (B13)**; night: infrared only.
Colours follow the CIMSS/SSEC GOES-16 *Clean IR Window* (10.3 µm) enhancement (sampled from its colour bar, stored in
`scripts/ir_scale.py`): cyan and blue at -20 to -34 °C, green about -40, yellow -50, orange to red -52 to -66, dark red/black
-70, a grey/white band to -80, then pink, purple and a yellow end cap at -92 °C. The legend is a colour bar at the bottom
of the caption box.

- **Daylight:** the overlay is invisible at -20 °C and warmer, and ramps to **70 % opaque from -40 °C and colder**
  (`DAY_ALPHA`, `DAY_FULL_C` in `ir_scale.py`), so thin or low cloud leaves True Color untouched while convective tops
  stand out and the surface still shows through.
- **Darkness:** the base is a grey IR ramp (black about +47 °C, light grey at -20 °C) and everything colder than -20 °C is
  opaque colour. The +47 °C black point is an estimate: the reference image does not say where its grey ramp starts.
- **Sunrise and sunset:** the two looks are blended **per pixel by sun angle** (True Color in full up to 60° zenith,
  fading to grey IR at 90°; `FULL_DAY_ZENITH` and `NIGHT_ZENITH` in `ir_scale.py`), so the terminator fades instead of
  showing a seam. The fade starts that early because beyond about 60° the sun-angle and Rayleigh corrections brighten
  and wash out True Color. The caption gives the True Color share of the area when it is partial.
- **Night behaviour:** the existing night check (sun below the horizon at the bbox centre) skips True Color and Day Fire
  as before, but IR Enhanced still runs, downloading only B13 (2 files) unless some part of the box is sunlit. With
  `product: all` at night you get just the IR image plus a notice and a "Night" line in the job summary; if only
  True Color or Day Fire is selected the run is skipped as before.
- **Details:** B13 has 2 km pixels, so it is lightly Gaussian-smoothed (sigma 0.9 px) on the 1 km grid. True Color uses
  the same Rayleigh setting and gamma as the True Color product. Streamlines are white and coastlines green.
  The green coastline can be confused with the green of the -40 °C band; switch coastlines off for a clean look.

### Smoke RGB

A composite modelled on the ASMC (ASEAN Specialised Meteorological Centre) smoke/haze image: **red = visible, green = near-infrared, blue = long-wave infrared**,
here B03 (0.64 µm), B04 (0.86 µm) and B13 (10.4 µm). Its purpose is to tell **low cloud, haze and smoke from thicker or higher cloud**.

| Colour | Meaning |
|---|---|
| Yellow | Haze, smoke and low (warm) cloud: bright in the visible and near-infrared, no infrared signal |
| White / blue-white | Thick or high (cold) cloud: bright in all three, the blue channel is the inverted 10.4 µm temperature |
| Green | Land and vegetation (strong near-infrared) |
| Very dark | Clear sea |
| Red marks | Fire pixels from the 3.9 µm band (the same marks as on True Color) |

- **Stretch:** the source gives no ranges, so they were tuned here on a smoky Sumatra scan (21 Oct 2026 08:00 UTC) and a Mekong burning-season scan
  (15 Mar 2026 06:00 UTC): red B03 0-45 %, green B04 0-65 %, blue B13 305 K (0) to 220 K (1), all gamma 1 (`PRODUCTS["smoke"]` in the script). A plain 0-100 %
  stretch came out dark with the haze barely visible. The inverted blue is done by giving the channel a minimum above its maximum.
- **Sun-angle correction:** B03 and B04 are divided by cos(sun zenith), capped at 80°, per pixel, as in Day Fire, with the same `sun_correction` switch and the same low-sun
  warning, so the haze keeps its colour as the sun gets low. It also brightens haze over the sea somewhat.
- **Limits:** the colour assignment is not unique. Warm, thick low cloud and fog also come out yellow (the large yellow area over Yunnan and Guizhou on the Mekong scan), so use
  the texture: smoke is smooth and streaky, cloud is lumpy. B13 has 2 km pixels, so the blue channel is a little blocky. Daytime only.
- Winds are drawn white (orange is lost on yellow), coastlines magenta, as on Day Fire.

### Day Fire

Recipe from the NOAA/CIRA *VIIRS Day Fire RGB Quick Guide*, run on Himawari bands: R = 3.9 µm brightness temperature
with gamma 0.4, G = 0.86 µm and B = 0.64 µm scaled 0-100 % with gamma 1. Gamma is applied as `value^(1/gamma)`, as
in the other products, so the red channel stays dark except over genuinely hot pixels.

**One deliberate change from the guide:** the red channel is scaled **27 to 60 °C**, not 0 to 60 °C. In the tropics
the sea and land are already about 27 °C and warmer at 3.9 µm, so with a 0 °C minimum every water pixel came out dark
red instead of the guide's "nearly black" (tested on the 08:00 UTC scan on 2026-10-21: sea red 35/255 → 0, the weak
red tint over land and sea dropped by ~98 %, and the saturated hotspots were unchanged). The caption on the image
shows the range (`R B07 27-60C`). To get the guide's exact scaling, set the minimum back to `273.15` in
`PRODUCTS["day_fire"]` in `scripts/himawari_truecolor.py`.

| Colour | Meaning |
|---|---|
| Red | Fire / hot spot |
| Reddish brown | New burn scar |
| Blue | Smoke |
| Cyan | Clouds |
| Green | Healthy vegetation |
| Brown | Bare ground, old burn scar, urban |
| Nearly black | Water |

**Cold cloud shown grey (an addition, not in the guide).** Over vegetation, smoke and cloud both come out the same
teal (measured on the 08:00 UTC scan: hue ~170° for both, only brightness differs), because the 0.86 µm channel is
already high over forest. So pixels whose 10.4 µm brightness temperature (B13) is below **290 K** are blended to grey,
fully grey by 280 K. Thick or high cloud is that cold; thin low-level smoke is about as warm as the ground and keeps
its colour. Checked on that scan: bright clouds (median 212 K) went fully grey, smoke patches over land were unchanged,
and 290 K was the best of 285/290/295 K (295 K started to grey hazy sea, 285 K left cloud tinted). Limits: low,
warm cloud (shallow cumulus) is still teal and can still look like smoke. Hot 3.9 µm pixels (above about 49 °C) are
never greyed, so a fire under cloud keeps its red. The caption says when the cue is on. Switch it off with the
`cloud_cue` input (`--no-cloud-cue` locally) or move the threshold with `--cloud-bt` (K). It needs one more small
band (B13, 2 km).

- **Not VIIRS resolution:** the guide's 3.7 µm channel is 375 m on VIIRS. Himawari's closest band, B07 (3.9 µm), has 2 km
  pixels, so only larger fires show. Himawari does cover the area every 10 minutes.
- **Limits (from the guide):** thick cloud hides fires; warm ground can look red like a small fire. At 3.9 µm the
  daytime signal also includes reflected sunlight, so sunlit, warm land can be redder than in the guide's examples.
- **Small dots:** a hotspot is a block of about 2 output pixels, a small red dot on a phone screen. Open the
  full-size image, or use a smaller `bbox`.
- **Reflectance:** Satpy's reflectance for these files is plain albedo (radiance × the file's albedo coefficient, no
  division by the cosine of the sun angle), which is what the guide uses; see the next paragraph for what we do about it.

**Sun-angle correction (an addition, not in the guide).** Plain albedo scales with cos(sun zenith), so the picture
dims through the afternoon and morning, and one side of an image can be much darker than the other. On 21 Oct, at the
centre of the default box, cos(zenith) is 0.97 at 12:00 SGT, 0.62 at 16:00 and 0.15 at 18:00; at the east edge it is
0.45 at 16:00. The 0.86 and 0.64 µm channels are therefore divided by cos(zenith) **per pixel** (the sun angle at each
output pixel at the scan time), with the zenith capped at **80°** (largest factor ×5.8) so noise near the horizon is
not blown up. The 3.9 µm temperature channel is not touched: its reflected-sunlight part fades with the sun, which
removes false reds late in the day. Satpy's own `sunz_corrected` modifier was not used because its default cap is 88°
(factor ×29), too much amplification. Switch the correction off with the `sun_correction` input
(`--no-sun-correction` locally). True Color with Rayleigh on (the default) already uses Satpy's sun-angle correction;
with Rayleigh off it is plain albedo.

*How well it works (measured on 21 Oct, median B04 reflectance of clear-sky land, %):* at 04:00 UTC (zenith 11-14°)
Borneo interior / South Sumatra read 33.7 / 31.8 with the correction. At 08:00 UTC (zenith 58° / 48°) they read
20.0 / 25.9 without it and 37.6 / 38.8 with it. At 09:00 UTC (zenith 63°, South Sumatra) 22.0 without and 47.8 with it.
So the correction removes most of the dimming (up to 40 % at 08:00 UTC without it) and lands within about 10-20 % of
the midday value up to roughly 55-60° zenith, but it **overshoots beyond that** (about +50 % at 63° over smoky South
Sumatra): haze adds a glow that does not scale with cos(zenith), and dividing by cos amplifies it. This is one day and
a few clear-sky patches, so treat the numbers as indicative. Past about 60° expect over-bright, cyan-tinted land.

**Low-sun warning.** If the sun zenith at the centre or at the west/east edge of the box (at the centre latitude)
exceeds **65°** (where the correction was measured to start overshooting), the run prints a warning (a GitHub
annotation and a line in the job summary) and the image gets an amber caption line, e.g.
`LOW SUN: zenith 82° on the west side - unreliable brightness there`. The image is still made, since the sun is above
the horizon; pick a scan nearer local noon for a clean picture. Change the limit with `--low-sun-zenith`. (The existing night check, sun below the horizon at the centre, still skips the run.)
- Brightness temperature is Satpy's calibration of B07. Each run logs each channel's 1st/50th/99th percentile so the
  scaling can be checked.

### Wind streamlines

Source: ECMWF open data (IFS, 0.25° ≈ 28 km) from the public bucket `s3://ecmwf-forecasts` (anonymous; only the
u, v and surface-pressure messages are fetched with byte-range requests, ~2 MB per forecast step).

- **Which forecast:** the newest published run (00/06/12/18 UTC) that started at or before the scan time. For a live
  scan that is a run from roughly 6-12 h earlier (publication lag); for an older scan it is a run just before it, so the
  forecast step is short. Winds are linearly interpolated in time between the two 3-hourly steps that bracket the
  scan time. The caption line shows the run and steps used, e.g. `run 21 Oct 00Z, +0/+3 h`.
- **Throttling and fallback:** the ECMWF bucket sometimes answers `SlowDown` (it throttles in bursts, most often around the
  times new runs appear, and it can hit every run at once). Each download is retried after 10, 30 and 60 s; if the newest
  run still fails, the previous run is tried; the whole attempt is limited to about 4 min. If winds still cannot be fetched
  the images are published without streamlines, as before, and the job summary says so with a warning line (plus a
  warning when an older run had to be used, with the reason on the Winds line).
- **Mountains:** where 925 hPa (~750 m) is below the ground (parts of the Barisan range, Borneo highlands) the model
  values are extrapolated, so streamlines are left out there instead of showing made-up winds.
- **Look:** orange lines with a faint dark edge, about 1-2 px wide (stronger wind = slightly thicker), about 45 px
  apart, with arrowheads showing direction. Layer order: image, graticule, streamlines, coastlines, country borders, fire marks, caption.
- ECMWF data are CC-BY-4.0. It is a model field, not an observation, so streamlines can disagree with what the
  clouds show.

### What it checks

1. Lists the bucket first and fails with a clear message naming any missing band/segment (the bands of the chosen
   products × the requested segments: 6 files for True Color, 8 for Day Fire including the cloud-cue band, 8 for IR Enhanced, 12 for
   all). With a blank time it walks back from now and picks the newest scan in which all of those files exist.
2. Checks that the bbox lies inside the requested segments and, if not, fails telling you which segments are needed
   (e.g. a bbox reaching 15°N needs `4-6`) instead of producing a cropped or blank image.
3. Night check: if the sun is below the horizon at the bbox centre (`pyorbital` solar zenith ≥ 90°), True Color and
   Day Fire are skipped with a notice (job stays green); IR Enhanced still runs, and if it is the only product
   requested nothing is skipped. If nothing at all is left the run ends with a notice and no image. Near sunrise/sunset the east or west edge of the bbox can still be
   dark; a warning is printed then. Borneo and Sumatra are ~1.7 h of local time apart. A separate low-sun warning
   (zenith above 65° anywhere along the centre line) is described under Day Fire.

Downloaded HSD files are deleted after processing.

### Notes on image quality

- Aceh and the west coast of Sumatra are viewed at a much steeper angle than Borneo (they are ~45° of longitude
  from the sub-satellite point at 140.7°E), so detail there is a little coarser. This is geometry, not a bug.
- True Color: Rayleigh correction is on by default. With it off (the plain JMA recipe) the image has a bluish/grey
  veil, especially toward the edges and over haze. `gamma: 2.0` can help with smoke haze either way.
- The caption box is in the **bottom-right** corner, which for the default box is open sea (Java Sea) and leaves
  southern Sumatra and Kalimantan visible. For another `bbox` it may cover land: locally use
  `--caption-corner bottom-left|bottom-right|top-left|top-right` (the workflow always uses the default).
- Output is nearest-neighbour resampled to a lat/lon grid. Coastlines are Natural Earth 1:10m, which matches the
  ~1 km pixels; very small islets and reefs may be missing, and lines are drawn over clouds.

### Run locally

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt          # needs the `bzip2` command (Satpy uses it to read .bz2 files)
python scripts/himawari_truecolor.py --datetime-utc 202610210200 --outdir output
python scripts/himawari_truecolor.py --product day_fire --no-winds --help
```

Exit status: `0` success or deliberate night skip (see `status` in `--json-out`), `2` expected failure (missing data,
bbox outside segments, bad input), `1` unexpected error. `--check-only` lists the bucket and runs the checks without
downloading anything. `--json-out` lists every image in `outputs`.
