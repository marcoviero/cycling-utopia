import pytest

from cycling_utopia.score import (
    WEIGHTS,
    climbing_score,
    misery_factor,
    quiet_riding_score,
    rides_score,
    scenery_score,
    total_score,
)

PERFECT = dict.fromkeys(WEIGHTS, 1.0)


def test_weights_and_perfect_score():
    assert sum(WEIGHTS.values()) == 100
    assert total_score(PERFECT) == pytest.approx(1)


@pytest.mark.parametrize("climbing, loss", [(0.6, 0.07), (0.1, 0.29)])
def test_losses_quoted_in_the_plan(climbing, loss):
    assert 1 - total_score(PERFECT | {"climbing": climbing}) == pytest.approx(loss, abs=0.005)


def test_zero_is_floored_not_fatal():
    assert 0 < total_score(PERFECT | {"quiet_riding": 0.0}) < 0.3


def test_missing_values_are_an_error():
    with pytest.raises(ValueError):
        total_score(PERFECT | {"flow": float("nan")})
    with pytest.raises(ValueError):
        total_score({"flow": 1.0})


def test_anchors():
    assert climbing_score(12, 0) == pytest.approx(0.6)  # rollers only
    assert climbing_score(20, 1_000) == 1  # nothing extra for Alpine climbs
    assert scenery_score(0.0, 0.8) == 1  # open coast needs no trees
    assert quiet_riding_score(0.5) == 0
    assert quiet_riding_score(1.0) == 1


def test_poor_extra_rides_have_no_effect():
    assert rides_score([0.9]) == rides_score([0.9, 0.69]) == rides_score([0.9, 0.5, 0.1])
    assert rides_score([0.9, 0.8]) == pytest.approx(0.9 * 0.90)
    assert rides_score([0.9, 0.8, 0.7]) == pytest.approx(0.9)
    assert rides_score([]) == 0


def test_misery():
    assert misery_factor(0.15) == 1
    assert misery_factor(0.55) == pytest.approx(0.6)
    assert misery_factor(1.0) == pytest.approx(0.15)
