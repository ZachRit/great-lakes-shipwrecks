"""Historical magnetic declination for reconstructing compass directions.

IGRF-14 (via ppigrf) covers 1900 onward. Before 1900 we use gufm1
(Jackson, Jonkers & Walker 2000) as distributed with PmagPy.
"""

from datetime import datetime

import numpy as np
import ppigrf
from pmagpy import gufm, pmag


def igrf(lon, lat, when):
    east, north, _ = ppigrf.igrf(lon, lat, 0, when)
    return float(np.degrees(np.arctan2(east, north)).ravel()[0])


def gufm1(lon, lat, year):
    """Declination in degrees east from gufm1, linear between 5-year model epochs."""
    epoch = year - year % 5
    a = np.asarray(gufm.coeffs(epoch), float)
    b = np.asarray(gufm.coeffs(epoch + 5), float)
    x, y, _, _ = pmag.magsyn(a, (b - a) / 5, epoch, year, 1, 0, 90 - lat, lon % 360)
    return float(np.degrees(np.arctan2(y, x)))


def declination(lon, lat, when: datetime):
    if when.year >= 1900:
        return igrf(lon, lat, when)
    start = datetime(when.year, 1, 1)
    year = when.year + (when - start).days / 365.25
    return gufm1(lon, lat, year)
