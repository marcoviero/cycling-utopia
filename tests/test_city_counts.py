import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

from cycling_utopia.city_counts import (
    middle_of_range,
    on_named_streets,
    own_street,
    two_way,
    words,
)


def test_a_sensor_goes_by_its_own_street_and_not_the_crossing():
    assert own_street("Talence Cours Gambetta après Roustaing") == {"talence", "gambetta"}
    assert own_street("Bordeaux Rue Mouneyra après Dupeux") == {"mouneyra"}


def test_street_names_match_without_accents_or_common_words():
    assert words("Avenue Georges Clémenceau") & words("Avenue Georges Clemenceau")
    assert not words("Rue de la Marne") & words("Rue de la Somme")


def test_a_single_direction_is_doubled_and_two_are_added():
    table = pd.DataFrame(
        [("a", "Sens cumulés", 900), ("a", "Nord-Sud", 500), ("a", "Sud-Nord", 400),
         ("b", "Nord-Sud", 300), ("b", "Sud-Nord", 200), ("c", "Nord-Sud", 700)],
        columns=["code_rm", "sens", "tmja_tv"],
    )  # fmt: skip
    assert two_way(table).to_dict() == {"a": 900, "b": 500, "c": 1_400}


def test_a_sensor_goes_to_the_street_with_its_name():
    streets = pd.DataFrame({
        "is_road": True, "car_ok": True, "name": ["Via Toscana", "Via Emilia Levante", ""],
        "geometry": [shapely.LineString([(0, y), (100, y)]) for y in (0, 5, 8)],
    })  # fmt: skip
    sensors = gpd.GeoDataFrame(
        {"street": ["VIA EMILIA LEVANTE", "VIA TOSCANA", "VIA PO"]},
        geometry=[shapely.Point(50, 1), shapely.Point(50, 4), shapely.Point(50, 0)],
    )
    assert on_named_streets(sensors, streets).tolist() == [1, 0, -1]


def test_a_range_of_cars_becomes_its_middle():
    assert middle_of_range("4 000 à 5 000 véh/j") == 4_500
    assert middle_of_range("Inférieur à 500 véh/j") == 250
    assert np.isnan(middle_of_range("inconnu"))
