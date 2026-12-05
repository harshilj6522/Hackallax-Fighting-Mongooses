import math

import pytest

from hackallax import materials as mat
from hackallax.config import load_config

REQUIRED = [
    "bambu_paht_cf", "bambu_pa6_cf", "bambu_pa6_gf", "bambu_pla_basic", "bambu_petg_hf",
    "bambu_pc", "hp_mjf_pa12", "eos_pa2200", "al_6061_t6", "brass_c360", "bronze_sae660",
    "pom_delrin", "ptfe", "steel_1018",
]


def test_required_materials_present():
    keys = mat.list_materials()
    for k in REQUIRED:
        assert k in keys


def test_every_entry_has_provenance_and_sane_values():
    for k in mat.list_materials():
        m = mat.get_material(k)
        assert m.source.startswith("http"), k
        assert m.evidence in ("tds-excerpt", "typical"), k
        assert isinstance(m.verified, bool)
        assert 800 < m.density < 9000, k
        assert 0.2 < m.poisson < 0.5, k
        assert m.process in mat.PROCESS_KNOCKDOWN, k
        assert 0 < m.conditioned_strength_factor <= 1.0


def test_fdm_anisotropy_z_not_stronger_than_xy():
    for k in mat.list_materials("fdm"):
        m = mat.get_material(k)
        assert m.tensile_z <= m.tensile_xy, k


def test_paht_cf_values_in_si():
    m = mat.get_material("bambu_paht_cf")
    assert m.tensile_xy == pytest.approx(88e6)
    assert m.tensile_z == pytest.approx(64e6)
    assert m.modulus_xy == pytest.approx(3.86e9)


def test_design_allowable_knockdowns():
    m = mat.get_material("bambu_pa6_cf")
    dry = mat.design_allowable(m, "xy", "dry", safety_factor=1.0)
    assert dry == pytest.approx(102e6 * 0.70)
    cond = mat.design_allowable(m, "xy", "conditioned", safety_factor=1.0)
    assert cond == pytest.approx(dry * m.conditioned_strength_factor)
    z = mat.design_allowable(m, "z", "dry", safety_factor=2.0)
    assert z == pytest.approx(48e6 * 0.70 / 2.0)


def test_metal_uses_yield():
    assert mat.design_allowable("al_6061_t6", safety_factor=1.0) == pytest.approx(276e6)


def test_bad_arguments():
    with pytest.raises(ValueError):
        mat.design_allowable("bambu_pc", direction="y")
    with pytest.raises(ValueError):
        mat.design_allowable("bambu_pc", condition="wet")
    with pytest.raises(KeyError):
        mat.get_material("unobtainium")


def test_max_rim_speed():
    m = mat.get_material("hp_mjf_pa12")
    U = mat.max_rim_speed(m, safety_factor=1.0)
    assert U == pytest.approx(math.sqrt(48e6 * 0.85 / 1010))


def test_printers():
    x1c = mat.get_printer("bambu_x1c")
    assert x1c.build_x == pytest.approx(0.256)
    assert mat.get_printer("bambu_a1_mini").build_x == pytest.approx(0.180)
    assert mat.get_printer("bambu_h2d").build_x > 0.3
    for k in ("bambu_p1s", "bambu_p1p", "bambu_a1"):
        assert mat.get_printer(k).build_y == pytest.approx(0.256)


def test_baseline_config_keys_resolve():
    cfg = load_config()
    assert mat.get_material(cfg.material).process in ("fdm", "sls")
    assert mat.get_printer(cfg.printer).key == cfg.printer


def test_ppa_cf_entry():
    m = mat.get_material("bambu_ppa_cf")
    assert m.process == "fdm"
    assert m.evidence == "tds-excerpt" and not m.verified
    assert m.density == pytest.approx(1250.0)
    assert m.tensile_xy == pytest.approx(168e6)
    assert m.tensile_z == pytest.approx(57e6)
    assert m.modulus_xy == pytest.approx(11.8e9)
    assert m.tensile_z < m.tensile_xy and m.modulus_z < m.modulus_xy
    assert m.hdt_045 > 200.0
    # Guessed fields must be flagged.
    for f in ("conditioned_strength_factor", "conditioned_modulus_factor", "poisson"):
        assert f in m.unverified_fields
    # Highest in-plane allowable rim speed of the printable options on hand.
    for other in ("bambu_pa6_cf", "hp_mjf_pa12", "bambu_pla_basic"):
        assert mat.max_rim_speed(m, condition="conditioned") > mat.max_rim_speed(other, condition="conditioned")
