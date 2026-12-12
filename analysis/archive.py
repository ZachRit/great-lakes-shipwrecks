"""Read the Wisconsin Shipwrecks database (Wisconsin Historical Society / Sea Grant).

Pages are fetched one per second and cached, then parsed into one row per vessel.
"""

import html
import re
import time

import pandas as pd
import requests
from fetch import CACHE, session

URL = "https://www.wisconsinshipwrecks.org/vessel/Details/{}"
FIELDS = ["Vessel Type", "Length", "Beam", "Depth of Hold", "Hull Material", "Body of Water",
          "County", "Latitude", "Longitude", "Year Built"]
# A screening heuristic, not a verdict: the database has no "undiscovered" field, so we
# flag narratives that describe the vessel as missing or the wreck as not yet located.
UNFOUND = re.compile(
    r"(?:not|never) (?:yet )?(?:been )?(?:conclusively )?(?:located|found|discovered)"
    r"|undiscovered|has yet to be (?:located|found|discovered)|remains unknown"
    r"|vanished|never (?:seen|heard from) again", re.I)
DIVE_SITE = re.compile(r"\b(?:site|divers?|diving)\b", re.I)


def crawl(last_gap=60, limit=3000):
    """Fetch vessel pages until `last_gap` consecutive identifiers are missing.

    The site answers unused identifiers with HTTP 500, so those are expected misses, not
    errors. Misses are remembered in missing.txt so a rerun does not ask for them again.
    """
    folder = CACHE / "wisconsin"
    folder.mkdir(parents=True, exist_ok=True)
    known_missing = folder / "missing.txt"
    missing = set(known_missing.read_text().split()) if known_missing.exists() else set()
    miss = 0
    for i in range(1, limit):
        page = folder / f"{i}.html"
        if page.exists():
            miss = 0
            continue
        if str(i) not in missing:
            r = requests.get(URL.format(i), timeout=60, headers=session.headers)
            if r.status_code == 200 and "By The Numbers" in r.text:
                page.write_text(r.text)
                miss = 0
                time.sleep(1)
                continue
            missing.add(str(i))
            known_missing.write_text("\n".join(sorted(missing, key=int)) + "\n")
            time.sleep(1)
        miss += 1
        if miss >= last_gap:
            break
    return folder


def text(raw):
    raw = re.sub(r"<script.*?</script>|<style.*?</style>", "", raw, flags=re.S)
    return re.sub(r"[ \t]*\n\s*", "\n", html.unescape(re.sub(r"<[^>]+>", "\n", raw)))


def degrees(value, sign):
    m = re.match(r"[NSWE]?\s*-?(\d+)°\s*(\d+(?:\.\d+)?)", value or "")
    return sign * (int(m.group(1)) + float(m.group(2)) / 60) if m else None


def parse(folder):
    rows = []
    for page in sorted(folder.glob("*.html"), key=lambda p: int(p.stem)):
        raw = page.read_text(errors="ignore")
        t = text(raw)
        title = re.search(r"<title>(.*?)</title>", raw, flags=re.S)
        row = {"id": int(page.stem),
               "name": html.unescape(title.group(1)).replace(" - WI Shipwrecks", "").strip() if title else ""}
        for f in FIELDS:
            m = re.search(rf"\n{re.escape(f)}:\s*\n([^\n]*)", t)
            row[f.lower().replace(" ", "_")] = m.group(1).strip() if m else ""
        row["lat"] = degrees(row["latitude"], 1)
        row["lon"] = degrees(row["longitude"], -1)
        m = re.search(r"\nFinal Voyage\n(.*?)(\nVessel\n|\nMap\n|\nNearby\n|$)", t, flags=re.S)
        row["account"] = re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
        rows.append(row)
    d = pd.DataFrame(rows)
    d["length_ft"] = pd.to_numeric(d.length, errors="coerce")
    d["beam_ft"] = pd.to_numeric(d.beam, errors="coerce")
    d["unfound"] = d.account.str.contains(UNFOUND) & ~d.account.str.contains(DIVE_SITE)
    return d


def load():
    return parse(crawl())
