"""Turn 'N miles <direction> of <light>' reports into positions on the WGS84 ellipsoid."""

from datetime import datetime

from magnetic import declination
from pyproj import Geod

GEOD = Geod(ellps="WGS84")
MILES = {"statute": 1609.344, "nautical": 1852.0}
# Light positions from the US Coast Guard Light List, as cited by Wikipedia.
LIGHTS = {
    "Michigan Island": (-(90 + 29 / 60 + 49.545 / 3600), 46 + 52 / 60 + 17.154 / 3600),
    "Outer Island": (-(90 + 25 / 60 + 0.11 / 3600), 47 + 4 / 60 + 35.5 / 3600),
}


def project(light, miles, bearing, when: datetime, convention, unit):
    """Return (lon, lat) for a reported range and compass direction from a light."""
    lon, lat = LIGHTS[light]
    offset = declination(lon, lat, when) if convention == "magnetic" else 0.0
    x, y, _ = GEOD.fwd(lon, lat, bearing + offset, miles * MILES[unit])
    return x, y


def km(a, b):
    return GEOD.inv(*a, *b)[2] / 1000
