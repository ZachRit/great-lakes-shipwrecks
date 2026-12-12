# Reproducing the analysis

Python 3.14. From the repository root:

```sh
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
pip install --no-deps pmagpy==4.6.0   # only the gufm1 field model is used; its plotting deps are not needed
pytest -q tests
python analysis/run.py
```

`run.py` downloads everything it needs into `cache/` (about 1.5 GB; set `WRECK_CACHE` to move it),
then writes `results/` and `figures/`. A first run takes about an hour, mostly downloads and the
1 m grids. Later runs reuse the cache. `results/sources.sha256` lists the digest of every input
file, so you can check that you analysed the same data.

The run prints the position of the unexplained object (`LEAD`) to the terminal. It is never written
to `results/` or `figures/`.

| Module | Purpose |
| --- | --- |
| `fetch.py` | Serial, resumable downloads into the cache; SHA-256 digests |
| `archive.py` | Crawl and parse the Wisconsin Shipwrecks database (1 request per second) |
| `charts.py` | Charted wrecks from NOAA ENC cells |
| `magnetic.py` | Declination: IGRF-14 from 1900, gufm1 before 1900 |
| `navigation.py` | "N miles east of a light" → position, true or magnetic, statute or nautical |
| `seabed.py` | Mask BlueTopo to modern surveys, detect raised objects, isolation score, local relief |
| `figures.py` | Plots; seabed panels are in metres relative to the object |
| `run.py` | Runs every step in order |

## Sources

- NOAA BlueTopo, `s3://noaa-ocs-nationalbathymetry-pds/BlueTopo/` (tile scheme 2026-12-11).
- NOAA multibeam surveys H14199 and H14200 (2025), 1 m BAGs and the H14199 backscatter mosaic,
  and the H14197–H14201 and H14006 survey outlines, all from NCEI:
  `https://data.ngdc.noaa.gov/platforms/ocean/nos/coast/H14001-H16000/`.
- NOAA Electronic Navigational Charts, `https://charts.noaa.gov/ENCs/{WI,MN,MI}_ENCs.zip`.
- Wisconsin Shipwrecks database (Wisconsin Historical Society and Wisconsin Sea Grant),
  `https://www.wisconsinshipwrecks.org/`.
- IGRF-14 via `ppigrf`; gufm1 (Jackson, Jonkers & Walker 2000) via PmagPy.
- Light positions: Michigan Island Light and Outer Island Light, Wikipedia (from the USCG Light List).
  Thomas Wilson position: Wikipedia, "SS Thomas Wilson".
