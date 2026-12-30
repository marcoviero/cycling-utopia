from cycling_utopia.bordeaux import own_street, words


def test_a_sensor_goes_by_its_own_street_and_not_the_crossing():
    assert own_street("Talence Cours Gambetta après Roustaing") == {"talence", "gambetta"}
    assert own_street("Bordeaux Rue Mouneyra après Dupeux") == {"mouneyra"}


def test_street_names_match_without_accents_or_common_words():
    assert words("Avenue Georges Clémenceau") & words("Avenue Georges Clemenceau")
    assert not words("Rue de la Marne") & words("Rue de la Somme")
