import pandas as pd

from cycling_utopia.city_counts import own_street, two_way, words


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
