"""Check that the geospatial stack works together."""

import geopandas as gpd
import osmnx as ox
from shapely.geometry import Point


def test_projection_and_distance():
    # Woodside, CA to San Gregorio State Beach: roughly 16 km in a straight line.
    points = gpd.GeoSeries([Point(-122.2539, 37.4299), Point(-122.4036, 37.3236)], crs="EPSG:4326")
    projected = ox.projection.project_gdf(points.to_frame("geometry")).geometry
    distance_km = projected.iloc[0].distance(projected.iloc[1]) / 1000
    assert 14 < distance_km < 20
