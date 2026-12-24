"""Geometry for the Trúc Bạch graph. Points use (lat, lon) except in GeoJSON."""

from math import asin, cos, radians, sin, sqrt

EARTH_RADIUS_M = 6_371_009


def distance_m(start, end):
    """Great-circle distance between two OSM points, in metres."""
    lat1, lon1 = map(radians, start)
    lat2, lon2 = map(radians, end)
    a = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_M * asin(sqrt(min(1, a)))


def in_boundary(point, ring):
    """Ray casting for the closed outer ring, including points on its boundary."""
    lat, lon = point
    inside = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
        if min(x1, x2) <= lon <= max(x1, x2) and min(y1, y2) <= lat <= max(y1, y2):
            cross = (lon - x1) * (y2 - y1) - (lat - y1) * (x2 - x1)
            if abs(cross) < 1e-15:
                return True
        if (y1 > lat) != (y2 > lat):
            if lon < x1 + (lat - y1) * (x2 - x1) / (y2 - y1):
                inside = not inside
    return inside


def crosses_boundary(start, end, ring):
    """A line between two points inside a concave polygon can still leave it."""
    def side(a, b, c):
        cross = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        return 0 if abs(cross) < 1e-15 else (1 if cross > 0 else -1)

    a, b = start[::-1], end[::-1]  # GeoJSON order
    for c, d in zip(ring, ring[1:]):
        if side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0:
            return True
    return False


def normalized_xy(points):
    """Local projection for the existing A* and Greedy inputs, scaled by map height."""
    latitudes, longitudes = zip(*points)
    south, north = min(latitudes), max(latitudes)
    west = min(longitudes)
    lon_scale = cos(radians((north + south) / 2))
    scale = north - south or (max(longitudes) - west) * lon_scale or 1
    for lat, lon in points:
        yield round((lon - west) * lon_scale / scale, 12), round((lat - south) / scale, 12)
