from dataclasses import replace

from app.core import engine
from app.core.models import (
    CeilingConfig,
    CeilingType,
    IssueLevel,
    Manufacturer,
    RoomInput,
    WallPosition,
    WallSolution,
)
from app.data import pladur


def _by_key(result, key):
    for line in result.lines:
        if line.key == key:
            return line
    raise AssertionError(f"No existe la partida {key}; hay: {[l.key for l in result.lines]}")


def test_pladur_tabique_height_table():
    rule = pladur.wall_height_rule(WallSolution.TABIQUE_AUTOPORTANTE, "48", "simple", 0.6, 1, 15.0, False)
    assert rule.found and rule.max_height == 2.60

    rule_400 = pladur.wall_height_rule(WallSolution.TABIQUE_AUTOPORTANTE, "48", "simple", 0.4, 1, 15.0, False)
    assert rule_400.found and rule_400.max_height == 2.80

    rule_multi = pladur.wall_height_rule(WallSolution.TABIQUE_AUTOPORTANTE, "70", "simple", 0.6, 2, 15.0, False)
    assert rule_multi.found and rule_multi.max_height == 3.85

    braced = pladur.wall_height_rule(WallSolution.TABIQUE_AUTOPORTANTE, "48", "simple", 0.6, 1, 15.0, True)
    assert braced.found and braced.max_height == 3.05


def test_pladur_trasdosado_height_table():
    rule = pladur.wall_height_rule(WallSolution.TRASDOSADO_AUTOPORTANTE, "48", "simple", 0.6, 1, 15.0, False)
    assert rule.found and rule.max_height == 2.15
    assert "141" in rule.source.page

    rule70 = pladur.wall_height_rule(WallSolution.TRASDOSADO_AUTOPORTANTE, "70", "simple", 0.6, 1, 15.0, False)
    assert rule70.found and rule70.max_height == 2.70

    braced = pladur.wall_height_rule(WallSolution.TRASDOSADO_AUTOPORTANTE, "48", "simple", 0.4, 1, 15.0, True)
    assert braced.found and braced.max_height == 2.80

    missing = pladur.wall_height_rule(WallSolution.TRASDOSADO_AUTOPORTANTE, "48", "simple", 0.6, 1, 12.5, False)
    assert not missing.found

    double = pladur.wall_height_rule(WallSolution.TABIQUE_AUTOPORTANTE, "48", "doble", 0.6, 1, 15.0, False)
    assert not double.found


def test_pladur_default_room_and_t45():
    room = RoomInput(width=3.0, length=4.0, height=2.6, brand=Manufacturer.PLADUR)
    result = engine.calculate(room)[0]
    assert result.brand is Manufacturer.PLADUR
    assert len(result.walls) == 4
    # Trasdosado 1x15 a 600 mm: perfil automático M70 (máx. 2,70 m)
    assert all(w.profile == "70" for w in result.walls)
    assert all(w.height_ok for w in result.walls)

    assert _by_key(result, "perfil_pladur_montante_70").purchase_qty > 0
    assert _by_key(result, "perfil_pladur_t45").purchase_qty > 0
    assert _by_key(result, "cuelgue_pladur_t45").purchase_qty > 0
    assert any(l.name == "Placa Pladur® N 15 mm" for l in result.lines)

    errors = [c for c in result.checks if c.level is IssueLevel.ERROR]
    assert not errors, [f"{c.title}: {c.detail}" for c in errors]


def test_pladur_t45_invalid_combination_reports_error():
    base = RoomInput(width=3.0, length=4.0, height=2.6, brand=Manufacturer.PLADUR)
    ceiling = CeilingConfig(
        kind=CeilingType.CONTINUO_SIMPLE,
        boards_per_face=1,
        board_thickness_mm=12.5,
        modulation_m=0.6,
        board_finish="estandar",
    )
    room = replace(base, ceiling=ceiling)
    result = engine.calculate(room)[0]
    assert "no admitida" in result.ceiling.note
    errors = [c for c in result.checks if c.level is IssueLevel.ERROR]
    assert any("T-45" in c.title for c in errors)
    assert any("189" in c.source_refs for c in errors)


def test_pladur_ceiling_board_and_t45_lines():
    room = RoomInput(width=3.0, length=4.0, height=2.6, brand=Manufacturer.PLADUR)
    result = engine.calculate(room)[0]
    # Techo por defecto: T-45 1x13 a 400 mm, cuelgues cada 1,10 m.
    # Automático prioriza evitar empalmes: 11 líneas de 3 m -> 11 barras de 3,6 m.
    assert result.ceiling is not None and result.ceiling.layout.profile_axis == "v"
    t45 = _by_key(result, "perfil_pladur_t45")
    assert t45.purchase_qty == 11
    assert abs(t45.theoretical - 33.0) < 1e-6
    assert result.ceiling.profile_splices == 0
    assert "empalme_pladur_t45" not in {l.key for l in result.lines}
    assert any(c.level is IssueLevel.OK and c.title == "Perfiles sin empalmes" for c in result.checks)
    hangers = _by_key(result, "cuelgue_pladur_t45")
    assert hangers.theoretical == 44
    assert hangers.purchase_qty == 47  # 44 * 1,05 = 46,2 -> 47
    boards = _by_key(result, "placa_pladur_12_5_2_5_estandar")
    assert boards.purchase_qty == 5  # 12 m² * 1,10 / (1,2*2,5) = 4,4 -> 5

    errors = [c for c in result.checks if c.level is IssueLevel.ERROR]
    assert not errors, [f"{c.title}: {c.detail}" for c in errors]

    # El selector manual por habitación fuerza la otra orientación.
    forced = engine.calculate(
        replace(room, ceiling=replace(room.ceiling, profile_orientation="u"))
    )[0]
    assert forced.ceiling is not None and forced.ceiling.layout.profile_axis == "u"
    assert _by_key(forced, "perfil_pladur_t45").purchase_qty == 9
    assert abs(_by_key(forced, "perfil_pladur_t45").theoretical - 32.0) < 1e-6
    assert _by_key(forced, "empalme_pladur_t45").purchase_qty == 8
    assert _by_key(forced, "cuelgue_pladur_t45").theoretical == 40
