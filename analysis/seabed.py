"""Find compact raised objects in bathymetric grids and score how much they stand out.

A wreck on a flat lakebed is a small, sharp rise. A white top-hat (the grid minus its
morphological opening) keeps rises narrower than the opening window and removes the
broad seabed shape, so one threshold works at any depth.
"""

import re

import numpy as np
import pandas as pd
import rasterio
from pyproj import CRS, Transformer
from rasterio.windows import Window
from scipy import ndimage as ndi

OPENING_M = 45.0   # wider than any expected hull beam, narrower than most natural relief
MIN_RISE_M = 0.6
AREA_M2 = (40, 6000)
TILE, PAD = 2048, 160
# BlueTopo contributors from 2023-2025 multibeam surveys; older lead-line soundings
# and interpolated cells are too coarse to resolve a hull.
MODERN = ("H141", "E0006", "H14006", "H13807")


def horizontal_crs(r):
    crs = CRS.from_wkt(r.crs.to_wkt())
    return crs.sub_crs_list[0] if crs.is_compound else crs


def valid(z, nodata):
    return np.isfinite(z) & (z != nodata) & (np.abs(z) < 1e5)


def top_hat(z, ok, res):
    """Rise above the local seabed, zeroed where a data gap could fake a step."""
    k = max(3, int(round(OPENING_M / res)) | 1)
    idx = ndi.distance_transform_edt(~ok, return_distances=False, return_indices=True)
    zf = z[tuple(idx)]
    top = zf - ndi.grey_opening(zf, size=(k, k))
    top[ndi.distance_transform_edt(ok) <= k // 2] = 0
    return top


def modern_contributors(aux_xml):
    """Contributor codes in a BlueTopo raster attribute table that come from modern surveys."""
    keep = []
    for row in re.findall(r"<Row index=\"\d+\">(.*?)</Row>", aux_xml, flags=re.S):
        f = re.findall(r"<F>(.*?)</F>", row, flags=re.S)
        if any(v.startswith(MODERN) and not v.endswith("interpolated") for v in f):
            keep.append(int(float(f[0])))
    return keep


def mask_bluetopo(src, out):
    """Write the BlueTopo elevation band with every non-modern cell set to NaN."""
    keep = modern_contributors(src.with_name(src.name + ".aux.xml").read_text())
    with rasterio.open(src) as r:
        z, c, profile = r.read(1), r.read(3), r.profile
    z[~np.isin(c, keep)] = np.nan
    profile.update(count=1, nodata=np.nan, compress="deflate")
    with rasterio.open(out, "w", **profile) as w:
        w.write(z, 1)
    return int(np.isfinite(z).sum())


def shape(ii, jj, res):
    """Length, width and long-axis azimuth of a blob from its principal axes."""
    xy = np.column_stack([jj, -ii]).astype(float) * res
    xy -= xy.mean(0)
    _, v = np.linalg.eigh(np.cov(xy.T) + 1e-9 * np.eye(2))
    length = np.ptp(xy @ v[:, 1]) + res
    width = np.ptp(xy @ v[:, 0]) + res
    return length, width, float(np.degrees(np.arctan2(v[0, 1], v[1, 1])) % 180)


def detect(path):
    """One row per raised object, in grid coordinates and lon/lat."""
    rows = []
    with rasterio.open(path) as r:
        res = abs(r.transform.a)
        to_ll = Transformer.from_crs(horizontal_crs(r), 4326, always_xy=True)
        for i0 in range(0, r.height, TILE):
            for j0 in range(0, r.width, TILE):
                win = Window(j0 - PAD, i0 - PAD, TILE + 2 * PAD, TILE + 2 * PAD)
                z = r.read(1, window=win, boundless=True, fill_value=r.nodata).astype("float32")
                ok = valid(z, r.nodata)
                if not ok.any():
                    continue
                top = top_hat(z, ok, res)
                lab, n = ndi.label(ndi.binary_opening(top > MIN_RISE_M))
                for k, sl in enumerate(ndi.find_objects(lab), 1):
                    ii, jj = np.nonzero(lab[sl] == k)
                    area = len(ii) * res * res
                    if not AREA_M2[0] <= area <= AREA_M2[1]:
                        continue
                    ii, jj = ii + sl[0].start, jj + sl[1].start
                    ci, cj = ii.mean(), jj.mean()
                    # Count each object once: in the tile whose unpadded core holds its centre.
                    if not (PAD <= ci < PAD + TILE and PAD <= cj < PAD + TILE):
                        continue
                    length, width, axis = shape(ii, jj, res)
                    x, y = r.xy(i0 - PAD + ci, j0 - PAD + cj)
                    lon, lat = to_ll.transform(x, y)
                    rows.append(dict(x=x, y=y, lon=lon, lat=lat, area_m2=area, len_m=length,
                                     wid_m=width, height_m=float(top[ii, jj].max()), axis_deg=axis,
                                     res_m=res))
    return pd.DataFrame(rows)


def isolation(path, d):
    """Object height over the 95th-percentile rise in a ring around it.

    A hull on mud scores high; a boulder in a boulder field or a crest on a ridge scores low.
    Objects whose ring is less than 80% surveyed get NaN: at a survey edge or around a shoal
    the surroundings are unknown, so isolation cannot be judged.
    """
    scores = []
    with rasterio.open(path) as r:
        res = abs(r.transform.a)
        k = int(160 / res)
        for row in d.itertuples():
            a, b = r.index(row.x, row.y)
            z = r.read(1, window=Window(b - k, a - k, 2 * k + 1, 2 * k + 1), boundless=True,
                       fill_value=r.nodata).astype(float)
            ok = valid(z, r.nodata)
            top = top_hat(z, ok, res)
            rr = np.hypot(*(np.indices(z.shape) - k)) * res
            annulus = (rr > row.len_m / 2 + 15) & (rr < row.len_m / 2 + 120)
            ring = ok & annulus
            p95 = np.percentile(top[ring], 95) if ring.sum() >= 0.8 * annulus.sum() else np.nan
            scores.append(row.height_m / (p95 + 0.2))
    return np.asarray(scores)


def crop(path, lon, lat, half_m):
    """Square window of a raster centred on a point, with invalid cells set to NaN."""
    with rasterio.open(path) as r:
        x0, y0 = Transformer.from_crs(4326, horizontal_crs(r), always_xy=True).transform(lon, lat)
        res = abs(r.transform.a)
        a, b = r.index(x0, y0)
        k = int(half_m / res)
        z = r.read(1, window=Window(b - k, a - k, 2 * k + 1, 2 * k + 1), boundless=True,
                   fill_value=r.nodata).astype(float)
        z[~valid(z, r.nodata)] = np.nan
    return z, res


def rise(path, lon, lat, half_m):
    """Height above the local seabed around a point, as the detector sees it (NaN off-survey).

    The window is read with an opening-width margin and trimmed, so its edges are not biased.
    """
    z, res = crop(path, lon, lat, half_m + OPENING_M)
    ok = np.isfinite(z)
    top = top_hat(np.where(ok, z, 0), ok, res)
    top[~ok] = np.nan
    m = int(OPENING_M / res)
    return top[m:-m, m:-m], res
