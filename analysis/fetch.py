"""Fetch public source files serially into the cache and record SHA-256 digests."""

import hashlib
import os
import time
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

CACHE = Path(os.getenv("WRECK_CACHE", "cache"))
NCEI = "https://data.ngdc.noaa.gov/platforms/ocean/nos/coast/H14001-H16000"
BLUETOPO = "https://noaa-ocs-nationalbathymetry-pds.s3.amazonaws.com/BlueTopo"
SCHEME = "BlueTopo_Tile_Scheme_20261211_191830.gpkg"
ENC = "https://charts.noaa.gov/ENCs"

# NOAA 2025 multibeam surveys around the Apostle Islands (Office of Coast Survey).
SURVEYS = ["H14197", "H14198", "H14199", "H14200", "H14201", "H14006"]
GRIDS = {
    "H14199_1m": f"{NCEI}/H14199/BAG/H14199_MB_1m_LWD_1of3.bag",
    "H14200_1m": f"{NCEI}/H14200/BAG/H14200_MB_1m_LWD_1of2.bag",
}
BACKSCATTER = f"{NCEI}/H14199/MBAB/H14199_MBAB_2m_Chinook_300kHz_1of1.tif"

session = requests.Session()
session.headers["User-Agent"] = "great-lakes-shipwrecks research script"
session.mount("https://", HTTPAdapter(max_retries=Retry(
    total=4, backoff_factor=3, status_forcelist=[429, 500, 502, 503, 504])))


def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def get(name, url):
    """Download once, resuming an interrupted transfer, then return the cached path."""
    CACHE.mkdir(parents=True, exist_ok=True)
    out = CACHE / name
    if out.is_file():
        return out
    part = out.with_name(out.name + ".part")
    print("Fetching", name, flush=True)
    for attempt in range(5):
        offset = part.stat().st_size if part.exists() else 0
        headers = {"Range": f"bytes={offset}-"} if offset else {}
        try:
            with session.get(url, stream=True, timeout=(30, 300), headers=headers) as r:
                r.raise_for_status()
                if offset and r.status_code != 206:
                    offset = 0
                with part.open("ab" if offset else "wb") as f:
                    for chunk in r.iter_content(1 << 20):
                        f.write(chunk)
            break
        except (requests.exceptions.ConnectionError, requests.exceptions.ChunkedEncodingError):
            if attempt == 4:
                raise
            time.sleep(10 * (attempt + 1))
    part.rename(out)
    time.sleep(1)
    return out


def bluetopo_scheme():
    return get(SCHEME, f"{BLUETOPO}/_BlueTopo_Tile_Scheme/{SCHEME}")


def bluetopo_tile(link):
    """Fetch one BlueTopo GeoTIFF and its raster attribute table."""
    name = link.rsplit("/", 1)[1]
    get(name + ".aux.xml", link + ".aux.xml")
    return get(name, link)


def outlines():
    return [get(f"{s}_Outline.geojson", f"{NCEI}/{s}/geojson/{s}_Outline.geojson") for s in SURVEYS]


def grids():
    return {k: get(v.rsplit("/", 1)[1], v) for k, v in GRIDS.items()}


def backscatter():
    return get(BACKSCATTER.rsplit("/", 1)[1], BACKSCATTER)


def charts(states=("WI", "MN", "MI")):
    return [get(f"{s}_ENCs.zip", f"{ENC}/{s}_ENCs.zip") for s in states]
