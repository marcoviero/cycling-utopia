import pytest

from cycling_utopia import areas
from cycling_utopia.areas import HeldOutError, get_area


def test_held_out_places_stay_locked_until_frozen(monkeypatch):
    place = areas.Area("somewhere", 40, -100, "kansas", 32614, "R5_C10")
    monkeypatch.setitem(areas.HELD_OUT, "somewhere", place)
    monkeypatch.setattr(areas, "model_is_frozen", lambda: False)
    with pytest.raises(HeldOutError):
        get_area("somewhere")
    monkeypatch.setattr(areas, "model_is_frozen", lambda: True)
    assert get_area("somewhere") == place


def test_bbox_is_centred_and_about_80_km_wide():
    west, south, east, north = get_area("woodside").bbox()
    assert (north - south) * 110.9 == pytest.approx(80, rel=0.01)
    assert (west + east) / 2 == pytest.approx(-122.245)
