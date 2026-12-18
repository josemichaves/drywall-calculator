from dataclasses import replace

from app.core import engine
from app.core.models import (
    Assumptions,
    CeilingConfig,
    CeilingType,
    IssueLevel,
    Manufacturer,
    Opening,
    OpeningKind,
    Origin,
    RoomInput,
    WallPosition,
    WallSolution,
    WorkModel,
)


def _by_key(result, key):
    for line in result.lines:
        if line.key == key:
            return line
    raise AssertionError(f"No existe la partida {key}; hay: {[l.key for l in result.lines]}")


def test_indiferente_calcula_ambos_por_separado():
    room = RoomInput(width=3.0, length=4.0, height=2.6, brand=Manufacturer.INDIFERENTE)
    results = engine.calculate(room)
    assert [r.brand for r in results] == [Manufacturer.PLACO, Manufacturer.PLADUR]
    for result in results:
        assert result.lines
        assert all(l.sources for l in result.lines)
        assert all(l.purchase_qty >= 0 for l in result.lines)
        errors = [c for c in result.checks if c.level is IssueLevel.ERROR]
        assert not errors, [f"{c.title}: {c.detail}" for c in errors]


def test_calculate_brand_rejects_indiferente():
    import pytest

    room = RoomInput(brand=Manufacturer.INDIFERENTE)
    with pytest.raises(ValueError):
        engine.calculate_brand(room, Manufacturer.INDIFERENTE)


def test_assumptions_edit_change_paste_quantity():
    base = RoomInput(width=3.0, length=4.0, height=2.6, brand=Manufacturer.PLACO)
    first = engine.calculate(base)[0]
    paste1 = _by_key(first, "pasta_juntas_placo")
    assert paste1.origin is Origin.ASSUMPTION
    assert paste1.theoretical > 0

    changed = replace(
        base,
        assumptions=replace(base.assumptions, joint_compound_kg_per_m=base.assumptions.joint_compound_kg_per_m * 2),
    )
    second = engine.calculate(changed)[0]
    paste2 = _by_key(second, "pasta_juntas_placo")
    assert abs(paste2.theoretical - 2 * paste1.theoretical) < 1e-6


def test_opening_reduces_board_area_and_adds_extra_profiles():
    base = RoomInput(width=3.0, length=4.0, height=2.6, brand=Manufacturer.PLACO)
    no_open = engine.calculate(base)[0]

    door = Opening(name="Puerta", kind=OpeningKind.DOOR, offset=1.0, width=0.8, height=2.0, sill=0.0)
    walls = dict(base.walls)
    walls[WallPosition.FRONT.value] = replace(walls[WallPosition.FRONT.value], openings=(door,))
    with_open = engine.calculate(replace(base, walls=walls))[0]

    # La puerta reduce la superficie neta en 1,6 m² (una cara).
    assert abs(no_open.areas["paredes_m2"] - with_open.areas["paredes_m2"] - 1.6) < 1e-6
    # Aparecen tornillos metal-metal y montantes de refuerzo (más longitud de perfiles).
    assert "tornillo_metal_placo" in {l.key for l in with_open.lines}
    no_metal_len = sum(l.theoretical for l in no_open.lines if l.category == "Perfiles")
    with_metal_len = sum(l.theoretical for l in with_open.lines if l.category == "Perfiles")
    assert with_metal_len > no_metal_len
    # La banda estanca inferior se interrumpe por la puerta: cambia su longitud.
    band_no = _by_key(no_open, "banda_estanca_placo").theoretical
    band_open = _by_key(with_open, "banda_estanca_placo").theoretical
    assert band_open < band_no


def test_board_formats_2m_x_60_and_120():
    counts = {}
    for bw in (0.6, 1.2):
        room = RoomInput(
            width=3.0,
            length=4.0,
            height=2.6,
            brand=Manufacturer.PLACO,
            model=WorkModel.PAREDES,
            assumptions=replace(Assumptions(), board_width_m=bw, board_length_m=2.0),
        )
        result = engine.calculate(room)[0]
        errors = [c for c in result.checks if c.level is IssueLevel.ERROR]
        assert not errors, [f"{c.title}: {c.detail}" for c in errors]
        board_line = _by_key(result, "placa_placo_15_2_estandar")
        assert board_line.purchase_unit == f"placas {bw:g}×2 m"
        assert abs(board_line.theoretical - 36.4) < 1e-6
        counts[bw] = board_line.purchase_qty
    assert counts[0.6] > counts[1.2]


def test_model_techo_only():
    room = RoomInput(width=3.0, length=4.0, height=2.6, brand=Manufacturer.PLACO, model=WorkModel.TECHO)
    result = engine.calculate(room)[0]
    assert result.walls == ()
    assert result.ceiling is not None
    assert abs(result.ceiling.area - 12.0) < 1e-6
    assert result.areas["paredes_m2"] == 0.0
    assert abs(result.areas["techo_m2"] - 12.0) < 1e-6
    keys = {l.key for l in result.lines}
    assert not any(k.startswith("perfil_placo_montante") or k.startswith("perfil_placo_canal") for k in keys)
    assert any(k.startswith("perfil_placo_f530") for k in keys)
    assert not [c for c in result.checks if c.level is IssueLevel.ERROR]


def test_model_pared_only():
    room = RoomInput(width=3.0, length=4.0, height=2.6, brand=Manufacturer.PLACO, model=WorkModel.PAREDES)
    result = engine.calculate(room)[0]
    assert result.ceiling is None
    assert len(result.walls) == 4
    assert result.areas["techo_m2"] == 0.0
    assert abs(result.areas["paredes_m2"] - 36.4) < 1e-6
    keys = {l.key for l in result.lines}
    assert not any(k.startswith("perfil_placo_f530") for k in keys)
    assert "placa_placo_12_5_2_5_estandar" not in keys
    assert "placa_placo_15_2_5_estandar" in keys
    assert not [c for c in result.checks if c.level is IssueLevel.ERROR]


def test_ceiling_dimensions_derived_from_walls():
    base = RoomInput(width=3.0, length=4.0, height=2.6, brand=Manufacturer.PLACO, model=WorkModel.TECHO)
    walls = dict(base.walls)
    walls[WallPosition.FRONT.value] = replace(walls[WallPosition.FRONT.value], length_m=2.4, height_m=2.6)
    walls[WallPosition.BACK.value] = replace(walls[WallPosition.BACK.value], length_m=2.8, height_m=2.6)
    walls[WallPosition.LEFT.value] = replace(walls[WallPosition.LEFT.value], length_m=4.0, height_m=2.6)
    walls[WallPosition.RIGHT.value] = replace(walls[WallPosition.RIGHT.value], length_m=4.4, height_m=2.6)
    room = replace(base, walls=walls)
    result = engine.calculate(room)[0]
    assert result.ceiling is not None
    assert result.shape is not None and result.shape.valid
    # El techo tiene la misma planta (4 lados) que las paredes
    assert result.ceiling.shape is not None
    expected_sides = (2.4, 4.4, 2.8, 4.0)
    corners = result.shape.corners
    for i in range(4):
        x1, y1 = corners[i]
        x2, y2 = corners[(i + 1) % 4]
        assert abs(((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5 - expected_sides[i]) < 1e-6
    assert abs(result.ceiling.area - result.shape.area) < 1e-6
    assert abs(result.ceiling.area - 10.875) < 1e-3  # cuadrilátero cíclico de esos lados
    # Cambiar una pared cambia la superficie del techo
    walls2 = dict(walls)
    walls2[WallPosition.RIGHT.value] = replace(walls2[WallPosition.RIGHT.value], length_m=5.0)
    result2 = engine.calculate(replace(base, walls=walls2))[0]
    assert abs(result2.ceiling.area - result.ceiling.area) > 1e-3


def test_per_wall_dimensions_and_ceiling_from_shape():
    base = RoomInput(width=3.0, length=4.0, height=2.6, brand=Manufacturer.PLACO)
    walls = dict(base.walls)
    walls[WallPosition.FRONT.value] = replace(walls[WallPosition.FRONT.value], length_m=2.5, height_m=2.4)
    walls[WallPosition.RIGHT.value] = replace(walls[WallPosition.RIGHT.value], length_m=4.5, height_m=2.7)
    walls[WallPosition.LEFT.value] = replace(walls[WallPosition.LEFT.value], length_m=3.5, height_m=2.5)
    room = replace(base, walls=walls)
    result = engine.calculate(room)[0]

    by_pos = {w.position: w for w in result.walls}
    assert by_pos[WallPosition.FRONT].length == 2.5
    assert by_pos[WallPosition.FRONT].height == 2.4
    assert by_pos[WallPosition.RIGHT].length == 4.5
    assert by_pos[WallPosition.RIGHT].height == 2.7
    assert by_pos[WallPosition.LEFT].length == 3.5
    assert by_pos[WallPosition.LEFT].height == 2.5
    # La pared del fondo no tiene override: usa las medidas de la habitación.
    assert by_pos[WallPosition.BACK].length == 3.0
    assert by_pos[WallPosition.BACK].height == 2.6
    assert result.ceiling is not None and result.shape is not None
    assert abs(result.ceiling.area - result.shape.area) < 1e-6

    expected_walls = 2.5 * 2.4 + 4.5 * 2.7 + 3.0 * 2.6 + 3.5 * 2.5
    assert abs(result.areas["paredes_m2"] - expected_walls) < 1e-6
    assert abs(result.areas["techo_m2"] - result.shape.area) < 1e-6
    errors = [c for c in result.checks if c.level is IssueLevel.ERROR]
    assert not errors, [f"{c.title}: {c.detail}" for c in errors]


def test_multilayer_tabique_staggers_joints_and_verifies():
    base = RoomInput(width=3.0, length=4.0, height=2.6, brand=Manufacturer.PLACO)
    walls = {
        pos.value: replace(
            base.walls[pos.value],
            solution=WallSolution.TABIQUE_AUTOPORTANTE,
            profile="70",
            modulation_m=0.6,
            boards_per_face=2,
            board_thickness_mm=15.0,
        )
        for pos in WallPosition
    }
    room = replace(base, walls=walls)
    result = engine.calculate(room)[0]
    for wall in result.walls:
        assert wall.faces == 2
        assert wall.boards_per_face == 2
        assert len(wall.layout.panels) == 4
        # capa base y capa contrapeada no coinciden
        p11 = next(p for p in wall.layout.panels if p.face == 1 and p.layer == 1)
        p12 = next(p for p in wall.layout.panels if p.face == 1 and p.layer == 2)
        seams_a = {round(x, 6) for x in _cumulative(p11.columns)}
        seams_b = {round(x, 6) for x in _cumulative(p12.columns)}
        assert not seams_a.intersection(seams_b)

    checks = [c for c in result.checks if "contrapeadas" in c.title]
    assert checks
    assert all(c.level is IssueLevel.OK for c in checks)
    assert not [c for c in result.checks if c.level is IssueLevel.ERROR]


def _cumulative(parts):
    acc = 0.0
    out = []
    for p in parts[:-1]:
        acc += p
        out.append(acc)
    return out


def test_sale_units_are_rounded_up():
    room = RoomInput(
        width=3.0,
        length=4.0,
        height=2.6,
        brand=Manufacturer.PLACO,
        ceiling=CeilingConfig(kind=CeilingType.REGISTRABLE_600),
    )
    result = engine.calculate(room)[0]
    paste = _by_key(result, "pasta_juntas_placo")
    sack_kg = room.assumptions.joint_compound_sack_kg
    assert paste.purchase_qty == int((paste.theoretical + sack_kg - 1e-9) // sack_kg) or paste.purchase_qty == __import__("math").ceil(
        paste.theoretical / sack_kg
    )
    tiles = _by_key(result, "placa_registrable_placo")
    assert tiles.purchase_qty == 35
    assert tiles.unit == "m²"
    assert tiles.purchase_unit == "placas 600×600"
