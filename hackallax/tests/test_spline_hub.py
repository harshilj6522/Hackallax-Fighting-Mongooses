import pytest

from hackallax.cadgen import spline_hub


def test_torque_check_low_stress():
    r = spline_hub.torque_check()
    assert r["spline flank pressure MPa"] < 10
    assert r["bolt bearing on plastic flange MPa"] < 10


def test_hub_builds():
    pytest.importorskip("cadquery")
    hub = spline_hub.build_hub()
    assert 40e3 < hub.val().Volume() < 100e3


def test_frame_clears_hub_and_gear():
    from hackallax.cadgen import frame
    f = frame.Frame()
    c = f.checks()
    assert f.bucket_in > f.hub_end + 10          # wheel starts past the hub
    assert f.wall_in > f.hub_end                 # housing wall clears the hub end
    assert f.pinion_faces[0] > f.plate           # pinion clears the mount plate
    for k, v in c.items():
        if "to gear rim" in k or "to pinion rim" in k:
            assert v > 8


def test_frame_plates_build():
    pytest.importorskip("cadquery")
    from hackallax.cadgen import frame
    f = frame.Frame()
    for fn in (frame.mount_plate, frame.gear_wall, frame.far_wall):
        assert fn(f).val().Volume() > 0
