# data

`ne_10m_coastline.zip` - Natural Earth 1:10m physical vectors, "Coastline" (version 5.0.0-pre9, files dated 2021-11-14).
Source: https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-coastline/
(downloaded from `https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_coastline.zip`).
Public domain; see the `ne_10m_coastline.README.html` inside the zip. Read directly by `scripts/himawari_truecolor.py`
with `pyshp`.

`ne_10m_admin_0_boundary_lines_land.zip` - Natural Earth 1:10m cultural vectors, "Admin 0 - Boundary Lines" (land boundaries only; no maritime borders).
Downloaded from `https://naturalearth.s3.amazonaws.com/10m_cultural/ne_10m_admin_0_boundary_lines_land.zip`. Public domain. Only the
ad-hoc wrapper `scripts/adhoc_products.py` (option `--borders`) reads it so far; the operational script does not.
