import numpy as np
import pandas as pd
import pytest

from cycling_utopia.italian_counts import FILE_NAME, along, yearly


def test_only_days_counted_both_ways_make_the_mean():
    table = pd.DataFrame(
        {"Totale_ascendente": [100, 0, 300, 0], "Totale_discendente": [200, 50, 100, 0]}
    )
    assert yearly(table) == (2, 350.0)


def test_a_station_file_gives_its_road_post_and_year():
    names = ["sr445-p065-km67_2025_56b4d06b.csv", "sr65-p010-km-13_2024_0a1b2c3d.csv"]
    assert [FILE_NAME.fullmatch(name).groups() for name in names] == [
        ("sr445", "065", "2025"),
        ("sr65", "010", "2024"),
    ]


def test_the_middle_along_a_road_counts_length():
    estimate, length = np.array([900.0, 100.0, 200.0]), np.array([10.0, 60.0, 20.0])
    assert along(estimate, length) == pytest.approx(100)
