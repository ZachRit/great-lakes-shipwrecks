import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

sys.path.insert(0, str(Path(__file__).parents[1] / "analysis"))
import magnetic  # noqa: E402
import navigation  # noqa: E402
import seabed  # noqa: E402


def write_grid(path, z, res=1.0):
    with rasterio.open(path, "w", driver="GTiff", width=z.shape[1], height=z.shape[0], count=1,
                       dtype="float32", crs="EPSG:26915", nodata=-9999,
                       transform=from_origin(690000, 5200000, res, res)) as w:
        w.write(z.astype("float32"), 1)


def test_detects_synthetic_hull_on_sloping_seabed(tmp_path):
    rng = np.random.default_rng(0)
    yy, xx = np.indices((400, 400))
    z = -30 - 0.02 * xx + 0.05 * rng.standard_normal(xx.shape)
    z[180:190, 150:210] += 2.0  # 60 m x 10 m hull, 2 m high, east-west
    z[0:20, 0:400] = -9999       # a data gap must not create a false object
    write_grid(tmp_path / "g.tif", z)
    d = seabed.detect(tmp_path / "g.tif")
    assert len(d) == 1
    hull = d.iloc[0]
    assert hull.len_m == pytest.approx(60, abs=2)
    assert hull.wid_m == pytest.approx(10, abs=2)
    assert hull.height_m == pytest.approx(2, abs=0.3)
    assert hull.axis_deg == pytest.approx(90, abs=3)
    assert seabed.isolation(tmp_path / "g.tif", d)[0] > 5


def test_modern_contributors_reads_raster_attribute_table():
    xml = """<Row index="0"><F>1</F><F>H11234</F></Row>
             <Row index="1"><F>2</F><F>H14199</F></Row>
             <Row index="2"><F>3</F><F>H14199_interpolated</F></Row>"""
    assert seabed.modern_contributors(xml) == [2]


def test_igrf_and_gufm1_agree_where_they_overlap():
    lon, lat = navigation.LIGHTS["Michigan Island"]
    assert magnetic.gufm1(lon, lat, 1905.0) == pytest.approx(
        magnetic.igrf(lon, lat, datetime(1905, 1, 1)), abs=0.2)


def test_owen_declination_and_projection():
    when = datetime(1905, 11, 28)
    assert magnetic.declination(*navigation.LIGHTS["Michigan Island"], when) == pytest.approx(4.69, abs=0.05)
    true = navigation.project("Michigan Island", 12, 90, when, "true", "statute")
    mag = navigation.project("Michigan Island", 12, 90, when, "magnetic", "statute")
    assert navigation.km(navigation.LIGHTS["Michigan Island"], true) == pytest.approx(19.31, abs=0.01)
    assert mag[1] < true[1]  # east declination turns magnetic east south of true east
