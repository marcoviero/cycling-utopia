import numpy as np

from cycling_utopia.areas import CORE_RADIUS_M
from cycling_utopia.hexes import HEX_RADIUS_M, connected, hexagons


def test_a_street_you_can_enter_but_not_leave_is_not_connected():
    # 0, 1 and 2 form a one-way loop; 3 can only be entered; 4 and 5 are cut off.
    tail, head = np.array([0, 1, 2, 2, 4, 5]), np.array([1, 2, 0, 3, 5, 4])
    assert connected(tail, head, 6).tolist() == [True, True, True, False, False, False]


def test_hexagons_cover_the_core_without_overlapping():
    table = hexagons(1000, 2000)
    xy = table[["x", "y"]].to_numpy()
    gaps = np.hypot(*(xy[:, None] - xy[None]).transpose(2, 0, 1))
    assert np.isclose(gaps[gaps > 0].min(), np.sqrt(3) * HEX_RADIUS_M)
    assert np.hypot(*(xy - [1000, 2000]).T).max() <= CORE_RADIUS_M
