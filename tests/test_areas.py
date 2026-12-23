import pytest

from cycling_utopia import areas
from cycling_utopia.areas import HELD_OUT, HeldOutError, get_area


@pytest.mark.parametrize("name", HELD_OUT)
def test_held_out_places_are_locked(name, monkeypatch):
    monkeypatch.setattr(areas, "model_is_frozen", lambda: False)
    with pytest.raises(HeldOutError):
        get_area(name)


def test_bbox_is_centred_and_about_80_km_wide():
    west, south, east, north = get_area("woodside").bbox()
    assert (north - south) * 110.9 == pytest.approx(80, rel=0.01)
    assert (west + east) / 2 == pytest.approx(-122.245)


def test_held_out_places_open_once_frozen(monkeypatch):
    monkeypatch.setattr(areas, "model_is_frozen", lambda: True)
    assert get_area("portland").osm == "oregon"
