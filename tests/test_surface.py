import numpy as np
import pytest

from cycling_utopia.surface import lowest_cut, nearby, wear


def test_the_cut_is_the_lowest_that_keeps_enough_paved():
    chance = np.array([0.95, 0.9, 0.8, 0.6, 0.2])
    paved = np.array([True, True, True, False, True])
    assert lowest_cut(chance, paved, np.array([5.0, 3, 1, 1, 0.1])) == 0.0
    assert lowest_cut(chance, paved, np.array([1.0, 1, 1, 1, 0.1])) == pytest.approx(0.8)
    assert lowest_cut(chance, ~paved, np.ones(5)) == 1.0


def test_a_road_is_not_its_own_neighbor():
    at = np.column_stack([np.arange(40.0), np.zeros(40)])
    way = np.r_[0, 0, np.arange(1, 39)]
    paved = np.r_[True, True, np.zeros(38, bool)]
    share, far = nearby(at, way, np.ones(40, bool), paved, np.array([0]))
    assert share[0] == 0 and far[0] == 2


def test_broken_pavement_counts_as_gravel_and_ruined_roads_as_neither():
    smoothness = ["good", None, "bad", "very_bad", "bad", "horrible"]
    paved = np.array([True, True, True, True, False, False])
    gravel = np.array([False, False, False, False, True, True])
    paved, gravel = wear(paved, gravel, smoothness)
    assert paved.tolist() == [True, True, False, False, False, False]
    assert gravel.tolist() == [False, False, True, False, True, False]
