"""Charted wrecks from NOAA Electronic Navigational Charts (S-57)."""

import os
import tempfile
import zipfile
from pathlib import Path

import pandas as pd
import pyogrio

os.environ["OGR_S57_OPTIONS"] = "RETURN_PRIMITIVES=OFF,SPLIT_MULTIPOINT=ON,UPDATES=APPLY,LIST_AS_STRING=ON"
LAKE_SUPERIOR = (-92.3, 46.3, -84.3, 49.1)


def wrecks(zips, bbox=LAKE_SUPERIOR):
    """Every WRECKS feature in the chart bundles, one row per cell feature, inside bbox."""
    rows, seen = [], set()
    with tempfile.TemporaryDirectory() as tmp:
        for z in zips:
            zipfile.ZipFile(z).extractall(tmp)
        for cell in sorted(Path(tmp).rglob("*.000")):
            if cell.name in seen or "WRECKS" not in pyogrio.list_layers(cell)[:, 0]:
                continue
            seen.add(cell.name)
            g = pyogrio.read_dataframe(cell, layer="WRECKS")
            g = g[g.geometry.notna()]
            p = g.geometry.representative_point()
            rows.append(pd.DataFrame({"cell": cell.stem, "lon": p.x, "lat": p.y,
                                      "name": g.get("OBJNAM"), "catwrk": g.get("CATWRK")}))
    d = pd.concat(rows, ignore_index=True)
    w, s, e, n = bbox
    return d[d.lon.between(w, e) & d.lat.between(s, n)].drop_duplicates(["lon", "lat"])
