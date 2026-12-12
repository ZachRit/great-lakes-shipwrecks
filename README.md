# Great Lakes shipwrecks: the Vetamore method in western Lake Superior

This project applies the method from [Vetamore](https://github.com/byrohan/Vetamore) to the Great Lakes:

1. Find historical losses whose wrecks have never been found.
2. Rebuild each loss position from the historical account, correcting compass directions for the magnetic declination on the date of loss.
3. Search modern multibeam bathymetry for objects that stand out from the lakebed.
4. Rank those objects against the rebuilt positions.

**Result: no new wreck was identified.**

- The detector finds known wrecks reliably. It found *Thomas Wilson* and *Pretoria*, the two large wrecks inside modern survey coverage.
- The strongest unfound target, the steel steamer *Ira H. Owen* (lost 1905, all 19 crew), was rebuilt to positions **15–20 km outside** the nearest modern survey. It cannot be tested with public data today.
- One unexplained object was found in NOAA survey H14199. It is small, narrow and acoustically hard. It does not match any recorded loss, and needs a closer look by people with the authority to do so.

Site positions are withheld to protect archaeological sites, as in Vetamore. Seabed figures use metres relative to the object.

## 1. What data exists

| Need | Source | Great Lakes reality |
| --- | --- | --- |
| Named losses with accounts | [Wisconsin Shipwrecks database](https://www.wisconsinshipwrecks.org/) | 791 vessels; 75 in Lake Superior |
| Charted, unnamed wrecks | NOAA ENC cells (WI, MN, MI) | Positions only; no length or width. Vetamore's size-matching score cannot be used |
| Modern high-resolution bathymetry | NOAA BlueTopo plus the 2025 surveys H14197–H14201 and H14006 | **Western Lake Superior only.** 46 BlueTopo 4 m tiles contain modern multibeam cells. No comparable public data exists offshore in Lake Michigan |

BlueTopo mixes old lead-line soundings with modern multibeam. Using the raster attribute table, every cell not from a 2023–2025 multibeam survey is masked out (`seabed.mask_bluetopo`). Some tiles store elevation above IGLD 85 rather than depth below low water. The detector uses only height relative to the surrounding lakebed, so this does not affect it, but absolute depths from BlueTopo are not reported.

## 2. Screening the historical record

The database has no "undiscovered" field. `archive.py` flags accounts that describe the vessel as vanished or the wreck as not located, and drops accounts that describe a dive site. This flags 27 vessels ([`results/unfound_screen.csv`](results/unfound_screen.csv)). It is a screen, not a verdict: *Lucerne*, for example, is a known site.

Years in vessel names are build years, as the database gives them. Lake Superior candidates large enough to resolve:

| Vessel | Lost | Hull | Account |
| --- | --- | --- | --- |
| *Ira H. Owen* | 28 Nov 1905 | steel, 262 ft | Wreckage and life rings found "twelve miles east of Michigan Island" by *Sir William Siemens*; another account says "ten miles east of Outer Island" |
| *Manistee* | 16 Nov 1883 | wood, 184 ft | "Never seen again"; wreckage strewn from the Apostle Islands to the Keweenaw. No usable position |

Most of the Lake Michigan losses (*Polynesia*, *Northwest*, *R.G. Peters*, *Lem Ellsworth* and others) are reported miles offshore, where no public modern multibeam data exists.

## 3. Rebuilding the *Ira H. Owen* position

Each report is projected from the light station along a geodesic (`navigation.py`) under four readings:

- "east" as true east or as magnetic east;
- "miles" as statute miles or as nautical miles.

Declination on 28 Nov 1905 comes from IGRF-14 (`magnetic.py`): **4.69° E at Michigan Island and 4.56° E at Outer Island**. As a cross-check, the historical field model gufm1 agrees with IGRF to within 0.1° for 1905. It also covers pre-1900 losses.

![Owen reconstruction](figures/owen_reconstruction.png)

| Report | Readings | Distance outside modern survey | Nearest charted wreck |
| --- | --- | --- | --- |
| 12 mi east of Michigan Island | 4 | 15.6–18.9 km | 24–26 km |
| 10 mi east of Outer Island | 4 | 17.1–19.9 km | 14–17 km |

All eight readings lie east of the 2025 surveys ([`results/owen_reconstruction.csv`](results/owen_reconstruction.csv)). The database's nominal position falls between the two clusters.

The wreckage was found two days after the storm and had drifted, so the hull may lie some distance from these points. No charted wreck lies within 14 km of any reading. **The Owen search area has no public high-resolution bathymetry.**

## 4. Seabed search

`seabed.py` finds compact raised objects in each grid:

1. **Rise above the lakebed:** subtract the grid's 45 m morphological opening (a white top-hat). This removes the large-scale lakebed shape and keeps rises narrower than 45 m.
2. **Detection:** keep rises over 0.6 m covering 40–6000 m², and measure their length, width and height.
3. **Isolation score:** height ÷ (95th-percentile rise in a ring 15–120 m beyond the object + 0.2 m). A hull on mud scores high; a boulder in a boulder field scores low.
4. **Survey edges:** objects whose ring is less than 80% surveyed are not scored, because their surroundings are unknown. Without this rule, the top of the list was filled with survey edges and shoal margins.

| Grid | Objects | Scored |
| --- | --- | --- |
| BlueTopo, 46 tiles at 4 m | 5,074 | 4,397 |
| H14199, 1 m | 1,721 | 1,248 |
| H14200, 1 m | 1,022 | 773 |

### Controls

These are every located wreck (Wisconsin database, plus *Thomas Wilson* from Minnesota waters) that lies inside the modern data ([`results/controls.csv`](results/controls.csv)).

| Wreck | Length | Detected? | Offset | Measured | Isolation rank |
| --- | --- | --- | --- | --- | --- |
| *Thomas Wilson* (1892) | 308 ft | yes | 12 m | 72 m long, 5.9 m high | **1 of 4,397** |
| *Pretoria* (1900) | 338 ft | yes | 37 m | 98 m long, 2.6 m high | not scored: only 41% of its ring is surveyed |
| *Josephine* (1864) | 42 ft | no | — | — | too small for a 4 m grid |

![Controls](figures/controls.png)

Both large wrecks are detected. The measured length covers the highest connected section, which for *Wilson* is shorter than the hull. A 262 ft steel steamer like *Owen* would be found if it lay inside the data.

![Isolation ranking](figures/isolation_rank.png)

### Candidates

[`results/candidates.csv`](results/candidates.csv) lists the 30 most isolated objects per grid, with their distance to the *Owen* nominal position. The top six in each 1 m survey were reviewed by eye:

![Top candidates](figures/top_candidates.png)

Most are natural: ridge crests, sediment tails behind shoals, boulder groups and survey seams. The two exceptions are both narrow, sharp-edged and linear: **H14199 #1** and H14200 #4.

### The unexplained object (H14199 #1)

![Lead](figures/lead_h14199.png)

- **Shape:** a north–south object with crisp edges. The main section is about 13 m long and 1.6 m high, and is under 5 m wide. Smaller aligned pieces extend about 45 m in total.
- **Setting:** it lies in about 33 m of water on an otherwise smooth lakebed. It ranks first by isolation in the survey.
- **Backscatter:** the 300 kHz mosaic peaks at −14.3 dB against a −20.9 dB median for the surrounding lakebed. It also shows acoustic shadows beside the object. Both point to a hard, raised target rather than a sediment ridge.
- **No historical match:** it is 30 km from the *Owen* nominal position and far smaller than any steamer loss in the screen. Possibilities include part of a small wooden vessel, a timber raft or crib, or modern debris.

H14200 #4 is similar: 16 m long and 1.8 m high, with pieces along a line of about 60 m.

The positions are withheld here. The repository owner can share them on request for referral to the Wisconsin Historical Society maritime program and the National Park Service (Apostle Islands National Lakeshore). Wisconsin and federal law protect submerged sites, so please do not dive or disturb either target.

## 5. Limitations

- **Coverage is the binding constraint.** Public modern multibeam covers only part of the Apostle Islands and the Duluth approaches. Every strong unfound-loss lead in the Wisconsin record lies outside it.
- **No sizes in the chart record.** ENC wrecks have no length or width, so Vetamore's pairing score (length, width and distance) cannot be applied. Here, candidates are ranked by isolation and by distance from the rebuilt position.
- **The unfound screen is a text heuristic.** Some flagged vessels have since been found.
- **The detector misses small wrecks on 4 m grids.** It missed the 42 ft *Josephine*. It also cannot rank wrecks at survey edges.
- **The 2025 surveys have no published feature reports yet.** NOAA may already have classified both objects.

## Reproduce

See [`analysis/README.md`](analysis/README.md). `results/sources.sha256` lists the SHA-256 digest of every input file.

## Sources

- NOAA Office of Coast Survey: BlueTopo; hydrographic surveys H14197–H14201 and H14006 (bathymetry and backscatter via NCEI); Electronic Navigational Charts.
- Wisconsin Historical Society and Wisconsin Sea Grant, Wisconsin Shipwrecks database: vessel pages for *Ira H. Owen*, *Manistee*, *Pretoria*, *Josephine* and others.
- Wikipedia: "SS Thomas Wilson", "Michigan Island Light", "Outer Island Light".
- IAGA, IGRF-14, via `ppigrf`; Jackson, Jonkers & Walker (2000), gufm1, via PmagPy.
- Method: [byrohan/Vetamore](https://github.com/byrohan/Vetamore).
