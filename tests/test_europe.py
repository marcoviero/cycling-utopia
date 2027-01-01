import numpy as np
import pandas as pd
import pytest
import shapely
from rasterio.transform import from_origin

from cycling_utopia import europe
from cycling_utopia.conditions import good_days
from cycling_utopia.french_counts import spread


def test_land_gets_the_american_code_that_means_the_same():
    sealed = np.array([90.0, 80, 60, 20, 0.5, 0.5, np.nan, 0])
    natural = np.array([1.0, 0, 1, 1, 1, 0, 1, np.nan])
    assert europe.land_codes(sealed, natural).tolist() == [24, 24, 23, 82, 71, 82, 250, 250]


def test_a_hole_in_a_density_stays_a_hole_when_averaged():
    data = np.full((3, 6), 10.0)
    data[0, 0] = np.nan
    assert np.isnan(europe.averaged(data, 3)[0, 0]) and europe.averaged(data, 3)[0, 1] == 10


def test_portuguese_heights_keep_their_place(tmp_path, monkeypatch):
    data = np.arange(12, dtype="float32").reshape(3, 4)
    data[0, 0] = europe.NO_HEIGHT
    (tmp_path / "portugal").mkdir()
    grid = from_origin(-100, 50, 10, 10)
    europe.saved(tmp_path / "portugal/heights-10m.tif", data, grid, 3763, europe.NO_HEIGHT)
    monkeypatch.setattr(europe, "RAW", tmp_path)
    got = europe.portuguese_heights((-110, 20, -70, 50))  # starts one column west of the data
    assert got.shape == (3, 4)
    assert np.isnan(got[:, 0]).all() and np.isnan(got[0, 1])
    assert got[1, 1:].tolist() == [4, 5, 6]


def test_spanish_text_grids_are_read_with_their_decimals():
    text = b"--wcs\r\nContent-ID: a\r\n\r\nncols 2\r\nnrows 2\r\nxllcorner 100\r\nyllcorner 50\r\n"
    text += b"cellsize 10\r\nNODATA_value -9999\r\n1.25 2.5\r\n-9999 4.0\r\n--wcs--"
    data, left, top, step = europe.read_text_grid(text)
    assert (left, top, step) == (100, 70, 10)
    np.testing.assert_allclose(data, [[1.25, 2.5], [-9_999, 4]])


def weather(height: float) -> dict:
    days = 3653
    season = -10 * np.cos(np.arange(days) * 2 * np.pi / 365.25)[:, None, None]
    grid = {"lat": np.array([45.0]), "lon": np.array([5.0])}
    return {
        "pr": grid | {"values": np.zeros((days, 1, 1))},
        "tmmx": grid | {"values": 288 + season},
        "tmmn": grid | {"values": 278 + season},
        "wind": grid | {"values": np.full((days, 1, 1), 2.0)},
        "height": np.array([[height]]),
    }


def test_weather_at_the_cells_own_height_is_not_changed():
    data = weather(1_000)
    found = europe.weather_at_height([9e5], [6.4e6], [1_000], 2154, data, "2016-01-01")
    own = good_days(*(data[v]["values"] for v in ("pr", "tmmx", "tmmn")), "2016-01-01")
    assert found[0] == pytest.approx(own[0, 0])


def test_a_windy_day_is_not_a_good_day():
    data = weather(1_000)
    data["wind"]["values"][::3] = 6.0
    calm, windy = (
        europe.weather_at_height([9e5], [6.4e6], [1_000], 2154, d, "2016-01-01")[0]
        for d in (weather(1_000), data)
    )
    data["wind"]["values"][::3] = 5.9
    breezy = europe.weather_at_height([9e5], [6.4e6], [1_000], 2154, data, "2016-01-01")[0]
    assert windy < 0.8 * calm and breezy == calm


def test_a_valley_home_is_warmer_than_its_mountain_cell():
    low, high = europe.weather_at_height(
        [9e5] * 2, [6.4e6] * 2, [300, 1_800], 2154, weather(1_000), "2016-01-01"
    )
    assert low > high


def test_a_count_follows_its_road_and_stops_at_a_big_junction():
    # D1 runs 0-1-2-3 with the count on its first street. A lane joins at 1, D2 crosses at 2.
    streets = pd.DataFrame({
        "way": [1, 1, 2, 3, 4], "u": [0, 1, 2, 1, 2], "v": [1, 2, 3, 4, 5],
        "highway": ["tertiary", "tertiary", "tertiary", "unclassified", "secondary"],
        "length": 500.0, "car_ok": True, "is_road": True,
        "geometry": [shapely.LineString([(0, 0), (1, 0)])] * 5,
    })  # fmt: skip
    refs = pd.Series({1: "D 1", 2: "D 1", 4: "D 2"})
    cars, owner = spread(streets, np.array([0]), np.array([800.0]), refs)
    np.testing.assert_allclose(cars, [800, 800, np.nan, np.nan, np.nan])
    assert owner.tolist() == [0, 0, -1, -1, -1]


def test_only_a_gap_in_corine_near_andorra_is_andorra(tmp_path, monkeypatch):
    from rasterio.transform import from_origin

    # Class 23 in the west half of a map around Andorra, and nothing in the east half.
    codes = np.zeros((400, 400), "uint8")
    codes[:, :200] = 23
    path = tmp_path / "copernicus/corine/X_CLC2018.tif"
    x, y = 3_620_000, 2_220_000
    europe.saved(path, codes, from_origin(x - 40_000, y + 40_000, 200, 200), 3035, 0)
    monkeypatch.setattr(europe, "RAW", tmp_path)
    to_french = europe.Transformer.from_crs(4326, 2154, always_xy=True)
    px, py = to_french.transform(np.array([1.45, 1.6, 0.6]), np.array([42.5, 42.55, 42.8]))
    col = [
        int((v - (x - 40_000)) / 200)
        for v in europe.Transformer.from_crs(2154, 3035, always_xy=True).transform(px, py)[0]
    ]
    expected = [0 <= c < 400 and codes[0, c] == 0 for c in col[:2]] + [False]
    assert europe.in_andorra(px, py, 2154).tolist() == expected and any(expected)


def test_heights_beside_the_edge_of_the_data_are_not_trusted():
    heights = np.full((20, 20), 1_000.0, "float32")
    heights[:, :5] = -99_999
    heights[:, 5] = -200  # a blend that is plainly wrong
    heights[:, 6] = 900  # and one that isn't
    cleaned = europe.without_blends(heights)
    assert np.isnan(cleaned[:, :8]).all() and (cleaned[:, 8:] == 1_000).all()


def test_small_gaps_are_closed_and_large_ones_are_not():
    heights = np.full((60, 60), 500.0, "float32")
    heights[10, 10] = np.nan
    heights[:, 30:] = np.nan
    closed = europe.close_small_gaps(heights)
    assert closed[10, 10] == pytest.approx(500) and np.isnan(closed[:, 40:]).all()


def test_a_causeway_in_a_lagoon_gets_sea_level_and_a_gap_in_the_hills_stays():
    heights = np.array([[0.4, np.nan, np.nan, 300.0]])
    europe.fill_lagoons(heights, np.array([[False, True, True, False]]))
    assert heights[0, 1] == 0.4 and np.isnan(heights[0, 2])


def test_worldcover_squares_are_named_after_their_southwest_corner():
    assert europe.worldcover_squares(-9.5, 38.2, -8.1, 39.4) == [
        "N36W012", "N36W009", "N39W012", "N39W009",
    ]  # fmt: skip
    assert europe.worldcover_squares(12.1, 41.5, 12.9, 41.9) == ["N39E012"]


def test_built_up_land_gets_the_codes_of_paved_land():
    built, natural = np.zeros((9, 9), "float32"), np.ones((9, 9))
    built[:5, :5] = 100
    built[7, 7], natural[8, 0] = 2, np.nan
    codes = europe.built_up_codes(built, natural)
    assert codes[1, 1] == 24  # built-up all around
    assert codes[4, 4] == 23  # at the edge of the town
    assert codes[7, 7] == 82  # a house in the woods
    assert codes[2, 8] == 71 and codes[8, 0] == 250
