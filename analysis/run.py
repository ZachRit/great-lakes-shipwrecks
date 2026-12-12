"""Reproduce every table and figure: python analysis/run.py  (from the repository root)."""

from datetime import datetime
from pathlib import Path

import archive
import charts
import fetch
import figures
import geopandas as gpd
import navigation
import numpy as np
import pandas as pd
import rasterio
import seabed
from pyproj import Transformer
from shapely.geometry import Point
from shapely.ops import unary_union

RESULTS, FIGURES = Path("results"), Path("figures")
UTM15 = Transformer.from_crs(4326, 26915, always_xy=True)
OWEN_LOST = datetime(1905, 11, 28)
# Reported finds of Owen wreckage, as quoted in the Wisconsin Shipwrecks database entry.
OWEN_REPORTS = [("Michigan Island", 12), ("Outer Island", 10)]
# Thomas Wilson is in Minnesota waters, so it is not in the Wisconsin database.
# Position: Wikipedia, "SS Thomas Wilson" (NRHP-listed site).
EXTRA_CONTROLS = pd.DataFrame([dict(id=-1, name="Thomas Wilson (1892)", length_ft=308.0,
                                    lon=-92.06944, lat=46.78333)])
# The H14199 object we could not explain, by its isolation rank in results/candidates.csv.
LEAD = ("H14199 1 m", 1)
CONTROL_RADIUS_M = 75


def utm(lon, lat):
    return np.column_stack(UTM15.transform(np.asarray(lon), np.asarray(lat)))


def bluetopo_grids():
    """Masked copies of every 4 m Lake Superior BlueTopo tile that holds modern survey cells.

    The few 16 m tiles are skipped: a hull spans only a handful of their cells.
    """
    scheme = gpd.read_file(fetch.bluetopo_scheme())
    b = scheme.bounds
    w, s, e, n = charts.LAKE_SUPERIOR
    lake = scheme[((b.minx + b.maxx) / 2).between(w, e) & ((b.miny + b.maxy) / 2).between(s, n)
                  & (scheme.Resolution == "4m")]
    grids = []
    for link in lake.GeoTIFF_Link:
        name = link.rsplit("/", 1)[1]
        aux = fetch.get(name + ".aux.xml", link + ".aux.xml")
        if not seabed.modern_contributors(aux.read_text()):
            continue
        out = fetch.CACHE / "masked" / name.replace(".tiff", "_modern.tif")
        if not out.exists():
            out.parent.mkdir(exist_ok=True)
            seabed.mask_bluetopo(fetch.bluetopo_tile(link), out)
        grids.append(out)
    return grids


def detections(families):
    """Detect objects in every grid and score their isolation."""
    out = []
    for family, paths in families.items():
        parts = []
        for path in paths:
            d = seabed.detect(path)
            if len(d):
                d["isolation"] = seabed.isolation(path, d)
                d["grid"] = str(path)
                parts.append(d)
            print(family, path.name, len(d), flush=True)
        d = pd.concat(parts, ignore_index=True)
        d["family"] = family
        out.append(d)
    return pd.concat(out, ignore_index=True)


def covered(path, lon, lat):
    """True when the grid has valid data at the point."""
    with rasterio.open(path) as r:
        x, y = Transformer.from_crs(4326, seabed.horizontal_crs(r), always_xy=True).transform(lon, lat)
        b = r.bounds
        if not (b.left < x < b.right and b.bottom < y < b.top):
            return False
        v = next(r.sample([(x, y)]))[0]
        return bool(seabed.valid(np.array([v]), r.nodata)[0])


def controls(vessels, det):
    """Known, located wrecks that sit inside modern coverage: did the detector find them?"""
    rows = []
    for v in vessels.itertuples():
        for grid, g in det.groupby("grid"):
            if not covered(Path(grid), v.lon, v.lat):
                continue
            dist = np.hypot(*(utm(g.lon, g.lat) - utm([v.lon], [v.lat])).T)
            best = g.iloc[int(np.argmin(dist))]
            hit = dist.min() <= CONTROL_RADIUS_M
            rows.append(dict(det_index=best.name, vessel=v.name, length_ft=v.length_ft, grid=best.family,
                             detected=hit, offset_m=round(dist.min()),
                             length_m=round(best.len_m) if hit else None,
                             height_m=round(best.height_m, 1) if hit else None,
                             isolation_rank=best["rank"] if hit else None,
                             of=int(det[det.family == best.family].isolation.notna().sum())))
            break
    d = pd.DataFrame(rows)
    d["isolation_rank"] = d.isolation_rank.astype("Int64")
    return d


def owen(outlines, charted):
    """Reconstruct the Owen wreckage reports under each unit and bearing convention."""
    coverage = unary_union([
        gpd.read_file(p).to_crs(26915).geometry.union_all() for p in outlines])
    wrecks = utm(charted.lon, charted.lat)
    rows = []
    for light, miles in OWEN_REPORTS:
        for convention in ("true", "magnetic"):
            for unit in ("statute", "nautical"):
                lon, lat = navigation.project(light, miles, 90, OWEN_LOST, convention, unit)
                xy = utm([lon], [lat])[0]
                rows.append(dict(report=f"{miles} miles east of {light}", light=light,
                                 convention=convention, unit=unit,
                                 declination_deg=round(navigation.declination(
                                     *navigation.LIGHTS[light], OWEN_LOST), 2),
                                 lon=round(lon, 4), lat=round(lat, 4),
                                 km_to_modern_survey=round(coverage.distance(Point(xy)) / 1000, 1),
                                 km_to_charted_wreck=round(np.hypot(*(wrecks - xy).T).min() / 1000, 1)))
    return pd.DataFrame(rows)


def main():
    RESULTS.mkdir(exist_ok=True)
    FIGURES.mkdir(exist_ok=True)

    vessels = archive.load()
    superior = vessels[vessels.body_of_water == "Lake Superior"]
    vessels[vessels.unfound][["id", "name", "body_of_water", "vessel_type", "length_ft",
                              "hull_material", "lat", "lon"]].rename(
        columns={"lat": "nominal_lat", "lon": "nominal_lon"}).to_csv(
        RESULTS / "unfound_screen.csv", index=False)

    grids = fetch.grids()
    families = {"BlueTopo 4 m": bluetopo_grids(),
                "H14199 1 m": [grids["H14199_1m"]], "H14200 1 m": [grids["H14200_1m"]]}
    # Detection takes most of the run, so keep it in the cache (it holds positions, so it
    # never goes in results/). Delete cache/detections.csv after changing seabed.py.
    saved = fetch.CACHE / "detections.csv"
    if saved.exists():
        det = pd.read_csv(saved)
    else:
        det = detections(families)
        det.to_csv(saved, index=False)
    # Rank by isolation within each family; objects that could not be scored get no rank.
    det["rank"] = det.groupby("family").isolation.rank(ascending=False, method="first")

    located = superior.dropna(subset=["lat", "lon"])[["id", "name", "length_ft", "lon", "lat"]]
    ctl = controls(pd.concat([EXTRA_CONTROLS, located], ignore_index=True), det)
    ctl.drop(columns="det_index").to_csv(RESULTS / "controls.csv", index=False)

    outlines = fetch.outlines()
    charted = charts.wrecks(fetch.charts())
    rec = owen(outlines, charted)
    rec.to_csv(RESULTS / "owen_reconstruction.csv", index=False)

    owen_row = vessels[vessels.name.str.startswith("Ira H. Owen")].iloc[0]
    nominal = utm([owen_row.lon], [owen_row.lat])[0]
    top = det[det["rank"] <= 30].sort_values(["family", "rank"])
    top["rank"] = top["rank"].astype(int)
    top["km_to_owen_nominal"] = (np.hypot(*(utm(top.lon, top.lat) - nominal).T) / 1000).round(1)
    top[["family", "rank", "len_m", "wid_m", "height_m", "isolation", "km_to_owen_nominal"]].round(
        2).to_csv(RESULTS / "candidates.csv", index=False)

    # Figures.
    items = []
    for c in ctl[ctl.detected].itertuples():
        d = det.loc[c.det_index]
        z, res = seabed.rise(Path(d.grid), d.lon, d.lat, 120)
        items.append((z, res, f"{c.vessel}: {c.length_m} m long, {c.height_m} m high"))
    figures.panels(items, FIGURES / "controls.png", cols=len(items))

    bt = det[det.family == "BlueTopo 4 m"]
    marks = {r.vessel.split(" (")[0]: int(r.isolation_rank) for r in ctl[ctl.detected].itertuples()
             if r.grid == "BlueTopo 4 m" and pd.notna(r.isolation_rank)}
    figures.isolation_curve(bt.isolation.dropna().to_numpy(), marks, FIGURES / "isolation_rank.png")

    figures.owen_map(outlines, navigation.LIGHTS, rec, (owen_row.lon, owen_row.lat), charted,
                     FIGURES / "owen_reconstruction.png")

    items = []
    for d in det[det.family.str.startswith("H14") & (det["rank"] <= 6)].itertuples():
        z, res = seabed.rise(Path(d.grid), d.lon, d.lat, 80)
        items.append((z, res, f"{d.family} #{d.rank:.0f}: {d.len_m:.0f} m, {d.height_m:.1f} m high"))
    figures.panels(items, FIGURES / "top_candidates.png", cols=4)

    d = det[(det.family == LEAD[0]) & (det["rank"] == LEAD[1])].iloc[0]
    z, res = seabed.rise(Path(d.grid), d.lon, d.lat, 60)
    bs, bs_res = seabed.crop(fetch.backscatter(), d.lon, d.lat, 60)
    figures.lead(z, res, bs, bs_res, FIGURES / "lead_h14199.png")
    ring = bs[np.hypot(*(np.indices(bs.shape) - bs.shape[0] // 2)) * bs_res > 30]
    print(f"lead backscatter: peak {np.nanmax(bs):.1f} dB, surrounding median {np.nanmedian(ring):.1f} dB")

    # Lead position is printed for the operator only; it is never written to the repository.
    print(f"LEAD (do not publish): {d.lat:.5f}, {d.lon:.5f}")

    with open(RESULTS / "sources.sha256", "w") as f:
        derived = {"masked", "detections.csv"}
        for p in sorted(q for q in fetch.CACHE.rglob("*") if q.is_file()
                        and not derived & set(q.relative_to(fetch.CACHE).parts)
                        and not q.name.endswith(".part")):
            f.write(f"{fetch.sha256(p)}  {p.relative_to(fetch.CACHE)}\n")


if __name__ == "__main__":
    main()
