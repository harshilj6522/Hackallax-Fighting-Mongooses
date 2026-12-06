import math

import pytest

cq = pytest.importorskip("cadquery")

from hackallax.cadgen.pelton_bucket import BucketParams, build_bucket, build_pair, mass_g  # noqa: E402


def test_bucket_solid_and_mass():
    p = BucketParams()
    b = build_bucket(p)
    assert b.isValid() and len(b.Solids()) == 1
    assert 1.0 < mass_g(b) < 4.0
    bb = b.BoundingBox()
    assert bb.zlen == pytest.approx(p.width, abs=0.15)
    assert bb.xmax == pytest.approx(p.tip_r, abs=0.15)


def test_lip_exit_angle():
    p = BucketParams()
    cv = p.cavity
    u = cv["u"]
    slope = (cv["b"] / cv["a"]) * u / math.sqrt(1 - u * u)
    assert math.degrees(math.atan(slope)) == pytest.approx(p.exit_angle_deg, abs=1e-6)
    assert cv["a"] - cv["x0"] == pytest.approx(p.depth)


def test_pair_is_one_solid():
    s = build_pair(BucketParams())
    assert s.isValid() and len(s.Solids()) == 1
