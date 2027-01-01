"""Unit tests for Klipper bed mesh parser, interpolator, and file reload API."""

from pathlib import Path
import pytest

from parser import parse_bed_mesh_text, compute_mesh_diff
from app import BedMeshAPI


SAMPLE_CFG = """
[bed_mesh]
mesh_min: -105, -105
mesh_max: 105, 105

#*# <---------------------- SAVE_CONFIG ---------------------->
#*# [bed_mesh default]
#*# version = 1
#*# points =
#*# \t  -1.600000, -1.607500, -1.597500, -1.612500, -1.655000
#*# \t  -1.672500, -1.547500, -1.555000, -1.547500, -1.612500
#*# \t  -1.660000, -1.585000, -1.525000, -1.522500, -1.587500
#*# \t  -1.642500, -1.645000, -1.520000, -1.590000, -1.637500
#*# \t  -1.705000, -1.697500, -1.642500, -1.705000, -1.755000
#*# x_count = 5
#*# y_count = 5
#*# min_x = -105.0
#*# max_x = 105.0
#*# min_y = -105.0
#*# max_y = 105.0
"""


def test_parse_full_printer_cfg():
    profiles = parse_bed_mesh_text(SAMPLE_CFG)
    assert len(profiles) == 1
    p = profiles[0]
    assert p.name == "default"
    assert p.x_count == 5
    assert p.y_count == 5
    assert pytest.approx(p.min_z, abs=1e-6) == -1.755
    assert pytest.approx(p.max_z, abs=1e-6) == -1.520
    assert pytest.approx(p.delta, abs=1e-6) == 0.235

    data = p.to_dict()
    # 5x5 interpolates to 17x17 (matching printer-hub.ru)
    assert data["interpolated"]["x_count"] == 17
    assert data["interpolated"]["y_count"] == 17
    # Original nodes must be preserved at stride 4
    assert pytest.approx(data["interpolated"]["points"][0][0], abs=1e-6) == -1.600
    assert pytest.approx(data["interpolated"]["points"][16][16], abs=1e-6) == -1.755


def test_parse_multiple_profiles_picks_last_default():
    multi = SAMPLE_CFG + """
[bed_mesh MESH_DATA]
version = 1
points =
    0.10, 0.20, 0.30
    0.15, 0.25, 0.35
    0.20, 0.30, 0.40
x_count = 3
y_count = 3
min_x = 0.0
max_x = 200.0
min_y = 0.0
max_y = 200.0
"""
    profiles = parse_bed_mesh_text(multi)
    assert len(profiles) == 2
    assert profiles[0].name == "default"
    assert profiles[1].name == "MESH_DATA"
    assert profiles[1].x_count == 3
    assert pytest.approx(profiles[1].delta, abs=1e-6) == 0.30


def test_parse_raw_console_output():
    raw = """
    // -0.100, -0.050, 0.000
    // -0.080, -0.020, 0.040
    // -0.060,  0.010, 0.080
    """
    profiles = parse_bed_mesh_text(raw)
    assert len(profiles) == 1
    assert profiles[0].x_count == 3
    assert profiles[0].y_count == 3
    assert pytest.approx(profiles[0].delta, abs=1e-6) == 0.18


def test_parse_marlin_grid():
    marlin = """
    Recv: Bilinear Leveling Grid:
    Recv:       0      1      2
    Recv:  0 -0.050 +0.010 +0.045
    Recv:  1 -0.030 +0.000 +0.020
    Recv:  2 -0.010 -0.025 +0.015
    """
    profiles = parse_bed_mesh_text(marlin)
    assert len(profiles) == 1
    p = profiles[0]
    assert p.x_count == 3
    assert p.y_count == 3
    assert pytest.approx(p.min_z, abs=1e-6) == -0.050
    assert pytest.approx(p.max_z, abs=1e-6) == 0.045
    assert pytest.approx(p.delta, abs=1e-6) == 0.095


def test_parse_prusa_g81():
    prusa = """
    Measured points:
      -0.01234  +0.00512  +0.01890
      -0.00450  +0.00000  +0.01120
      +0.00890  +0.01230  +0.02450
    """
    profiles = parse_bed_mesh_text(prusa)
    assert len(profiles) == 1
    p = profiles[0]
    assert p.x_count == 3
    assert p.y_count == 3
    assert pytest.approx(p.min_z, abs=1e-6) == -0.01234
    assert pytest.approx(p.max_z, abs=1e-6) == 0.02450


def test_invalid_input_raises():
    with pytest.raises(ValueError):
        parse_bed_mesh_text("just some random text without numbers")


def test_api_file_load_and_background_refresh(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("app.SETTINGS_FILE", tmp_path / "settings.json")
    cfg_file = tmp_path / "printer.cfg"
    cfg_file.write_text(SAMPLE_CFG, encoding="utf-8")

    api = BedMeshAPI()
    first = api.load_file(str(cfg_file))
    assert first["ok"] is True
    assert first["changed"] is True
    assert pytest.approx(first["profiles"][0]["delta"], abs=1e-6) == 0.235

    # Second load without modification -> changed is False
    second = api.load_file(str(cfg_file))
    assert second["ok"] is True
    assert second["changed"] is False

    # Background update to printer.cfg -> changed is True and new delta reflected
    updated_cfg = SAMPLE_CFG.replace("-1.755000", "-1.855000")
    cfg_file.write_text(updated_cfg, encoding="utf-8")

    third = api.load_file(str(cfg_file))
    assert third["ok"] is True
    assert third["changed"] is True
    assert pytest.approx(third["profiles"][0]["delta"], abs=1e-6) == 0.335
    assert str(cfg_file) in third["recent_files"]


def test_tilt_warpage_rating_and_diff():
    # Pure linear tilt along X: 0.0 -> 0.2 -> 0.4 (zero warpage!)
    tilted = """
    0.000, 0.200, 0.400
    0.000, 0.200, 0.400
    0.000, 0.200, 0.400
    """
    p = parse_bed_mesh_text(tilted)[0].to_dict()
    assert pytest.approx(p["delta"], abs=1e-6) == 0.400
    assert pytest.approx(p["tilt_x"], abs=1e-6) == 0.400
    assert pytest.approx(p["tilt_y"], abs=1e-6) == 0.0
    assert pytest.approx(p["plane_rms"], abs=1e-6) == 0.0
    assert p["rating"] == "fair"
    assert pytest.approx(p["corners"]["front_left"], abs=1e-6) == 0.0
    assert pytest.approx(p["corners"]["back_right"], abs=1e-6) == 0.4

    # Improved mesh (flatter) -> negative delta_change
    flatter = """
    0.050, 0.100, 0.150
    0.050, 0.100, 0.150
    0.050, 0.100, 0.150
    """
    p2 = parse_bed_mesh_text(flatter)[0].to_dict()
    assert p2["rating"] == "excellent"
    diff = compute_mesh_diff(p2, p)
    assert diff is not None
    assert pytest.approx(diff["delta_change"], abs=1e-6) == -0.300


def test_check_file_changed_for_auto_watch(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("app.SETTINGS_FILE", tmp_path / "settings.json")
    cfg = tmp_path / "printer.cfg"
    cfg.write_text(SAMPLE_CFG, encoding="utf-8")

    api = BedMeshAPI()
    api.load_file(str(cfg))
    assert api.check_file_changed(str(cfg))["changed"] is False

    cfg.write_text(SAMPLE_CFG + "\n# updated\n", encoding="utf-8")
    assert api.check_file_changed(str(cfg))["changed"] is True
