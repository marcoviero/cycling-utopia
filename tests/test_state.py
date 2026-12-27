import numpy as np
import pandas as pd
import pytest
import rasterio
import shapely
from pyproj import Transformer
from rasterio.transform import from_origin

from cycling_utopia import state
from cycling_utopia.network import Network


def test_a_hole_in_a_land_layer_stops_the_build(monkeypatch, tmp_path):
    monkeypatch.setattr(state, "RAW", tmp_path)
    folder = tmp_path / "oregon/0_0"
    folder.mkdir(parents=True)
    x, y = np.meshgrid(np.arange(50) * 100 + 1_000.0, np.arange(50) * 100 + 1_000.0)
    nodes = pd.DataFrame({"x": x.ravel(), "y": y.ravel()})
    network = Network.__new__(Network)
    network.nodes, network.streets = nodes, pd.DataFrame({"u": range(2_500), "v": range(2_500)})
    land = np.ones((100, 100), "uint8")

    def save(name, data):
        with rasterio.open(
            folder / f"{name}.tif", "w", driver="GTiff", dtype="uint8", count=1, nodata=250,
            width=100, height=100, crs=2991, transform=from_origin(0, 10_000, 100, 100),
        ) as out:  # fmt: skip
            out.write(data, 1)

    for name in ("canopy", "land_cover", "elevation"):
        save(name, land)
    outside = np.zeros(2_500, bool)
    state.check_land("oregon", network, outside)

    holed = land.copy()
    holed[:, :30] = 250  # everything west of x = 3,000
    save("land_cover", holed)
    with pytest.raises(SystemExit, match="land_cover.tif: 1,000 of 2,500"):
        state.check_land("oregon", network, outside)
    state.check_land("oregon", network, nodes["x"].to_numpy() < 3_000)  # not in the state


def test_abroad_a_winding_street_is_checked_where_it_runs(monkeypatch, tmp_path):
    monkeypatch.setattr(state, "RAW", tmp_path)
    folder = tmp_path / "liguria/0_0"
    folder.mkdir(parents=True)
    data = np.ones((100, 100), "uint8")
    data[60:, :] = 250  # nothing known south of y = 4,000
    for name in ("canopy", "land_cover", "elevation"):
        with rasterio.open(
            folder / f"{name}.tif", "w", driver="GTiff", dtype="uint8", count=1, nodata=250,
            width=100, height=100, crs=32632, transform=from_origin(0, 10_000, 100, 100),
        ) as out:  # fmt: skip
            out.write(data, 1)

    def network(top):
        # Both ends are at y = 1,000, and the street runs up to `top` and back.
        line = shapely.LineString([(1_000, 1_000), (1_000, top), (3_000, top), (3_000, 1_000)])
        result = Network.__new__(Network)
        result.nodes = pd.DataFrame({"x": [1_000.0, 3_000.0], "y": [1_000.0, 1_000.0]})
        result.streets = pd.DataFrame({"u": [0] * 10, "v": [1] * 10, "geometry": [line] * 10})
        return result

    state.check_land("liguria", network(8_000), np.zeros(10, bool))
    with pytest.raises(SystemExit, match="10 of 10"):
        state.check_land("liguria", network(2_000), np.zeros(10, bool))


@pytest.mark.skipif(not (state.RAW / "census/tracts06.zip").exists(), reason="needs census tracts")
def test_places_across_the_border_are_abroad():
    places = {  # longitude, latitude, in Mexico
        "Tecate, Mexico": (-116.63, 32.565, True), "Tecate, California": (-116.62, 32.59, False),
        "Mexicali": (-115.47, 32.64, True), "Calexico": (-115.50, 32.68, False),
        "Avenida Colón, Mexicali": (-115.4546, 32.6679, True),
        "Los Angeles": (-118.24, 34.05, False),
    }  # fmt: skip
    lon, lat, expected = (np.array(v) for v in zip(*places.values(), strict=True))
    x, y = Transformer.from_crs(4326, 3310, always_xy=True).transform(lon, lat)
    assert state.abroad("california", x, y).tolist() == expected.tolist()


@pytest.mark.skipif(not (state.RAW / "census/tracts53.zip").exists(), reason="needs census tracts")
def test_places_across_the_canadian_border_are_abroad():
    places = {  # longitude, latitude, in Canada
        "White Rock": (-122.80, 49.02, True), "Abbotsford": (-122.33, 49.05, True),
        "Blaine": (-122.747, 48.993, False), "Point Roberts": (-123.06, 48.985, False),
        "Seattle": (-122.33, 47.61, False),
    }  # fmt: skip
    lon, lat, expected = (np.array(v) for v in zip(*places.values(), strict=True))
    x, y = Transformer.from_crs(4326, 32149, always_xy=True).transform(lon, lat)
    assert state.abroad("washington", x, y).tolist() == expected.tolist()
