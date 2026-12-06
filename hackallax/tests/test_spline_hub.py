import pytest

from hackallax.cad import spline_hub


def test_torque_check_low_stress():
    r = spline_hub.torque_check()
    assert r["spline flank pressure MPa"] < 10
    assert r["bolt bearing on plastic flange MPa"] < 10


def test_hub_builds():
    pytest.importorskip("cadquery")
    hub = spline_hub.build_hub()
    assert 40e3 < hub.val().Volume() < 100e3


def test_mount_plate_builds():
    pytest.importorskip("cadquery")
    from hackallax.cad import mount_plate
    plate = mount_plate.build_plate()
    bb = plate.val().BoundingBox()
    assert bb.xmin < -113 - 30 and bb.xmax > 75
