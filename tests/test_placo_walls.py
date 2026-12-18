from dataclasses import replace

from app.core import engine
from app.core.models import (
    CeilingConfig,
    IssueLevel,
    Manufacturer,
    Opening,
    OpeningKind,
    RoomInput,
    WallConfig,
    WallPosition,
    WallSolution,
)
from app.data import placo


def _by_key(result, key):
    for line in result.lines:
        if line.key == key:
            return line
    raise AssertionError(f"No existe la partida {key}; hay: {[l.key for l in result.lines]}")


def test_placo_tabique_height_table():
    rule = placo.wall_height_rule(WallSolution.TABIQUE_AUTOPORTANTE, "48", "simple", 0.6, 1, 12.5, False)
    assert rule.found and rule.max_height == 2.60
    assert rule.source is not None and "81" in rule.source.page

    rule = placo.wall_height_rule(WallSolution.TABIQUE_AUTOPORTANTE, "48", "simple", 0.6, 2, 15.0, False)
    assert rule.found and rule.max_height == 3.05  # 2 placas de 12,5/15

    rule = placo.wall_height_rule(WallSolution.TABIQUE_AUTOPORTANTE, "70", "simple", 0.4, 2, 12.5, False)
    assert rule.found and rule.max_height == 4.25
    assert "82" in rule.source.page

    rule = placo.wall_height_rule(WallSolution.TABIQUE_AUTOPORTANTE, "48", "doble", 0.6, 1, 18.0, False)
    assert rule.found and rule.max_height == 3.40


def test_placo_trasdosado_height_and_braced():
    rule = placo.wall_height_rule(WallSolution.TRASDOSADO_AUTOPORTANTE, "48", "simple", 0.6, 1, 15.0, False)
    assert rule.found and rule.max_height == 2.15
    assert "100" in rule.source.page

    rule_h = placo.wall_height_rule(WallSolution.TRASDOSADO_AUTOPORTANTE, "48", "doble", 0.6, 1, 15.0, False)
    assert rule_h.found and rule_h.max_height == 2.55  # estructura en H

    braced = placo.wall_height_rule(WallSolution.TRASDOSADO_AUTOPORTANTE, "48", "simple", 0.6, 1, 15.0, True)
    assert braced.found and braced.max_height is None

    missing = placo.wall_height_rule(WallSolution.TRASDOSADO_AUTOPORTANTE, "48", "simple", 0.6, 1, 12.5, False)
    assert not missing.found


def test_placo_default_room():
    room = RoomInput(width=3.0, length=4.0, height=2.6, brand=Manufacturer.PLACO)
    results = engine.calculate(room)
    assert len(results) == 1
    result = results[0]
    assert result.brand is Manufacturer.PLACO
    assert len(result.walls) == 4
    # Trasdosado 1x15 a 600 mm: el perfil automático debe ser M70 (máx. 2,70 m)
    assert all(w.profile == "70" for w in result.walls)
    assert all(w.height_ok for w in result.walls)
    assert all(w.faces == 1 for w in result.walls)

    assert abs(result.areas["paredes_m2"] - (2 * 3.0 * 2.6 + 2 * 4.0 * 2.6)) < 1e-6
    assert abs(result.areas["techo_m2"] - 12.0) < 1e-6

    # Partidas clave
    assert _by_key(result, "perfil_placo_montante_70").purchase_qty > 0
    assert _by_key(result, "perfil_placo_canal_70").purchase_qty > 0
    assert _by_key(result, "perfil_placo_f530").purchase_qty > 0
    assert any(l.category == "Pastas y cintas" and "Pasta" in l.name for l in result.lines)
    assert any(l.category == "Pastas y cintas" and "Cinta" in l.name for l in result.lines)
    assert any(l.name == "Placa Placo® BA 15 mm" for l in result.lines)

    errors = [c for c in result.checks if c.level is IssueLevel.ERROR]
    assert not errors, [f"{c.title}: {c.detail}" for c in errors]


def test_placo_opening_in_wall():
    base = RoomInput(width=3.0, length=4.0, height=2.6, brand=Manufacturer.PLACO)
    door = Opening(name="Puerta", kind=OpeningKind.DOOR, offset=1.0, width=0.8, height=2.0, sill=0.0)
    walls = dict(base.walls)
    walls[WallPosition.FRONT.value] = replace(walls[WallPosition.FRONT.value], openings=(door,))
    room = replace(base, walls=walls)
    result = engine.calculate(room)[0]

    front = next(w for w in result.walls if w.position is WallPosition.FRONT)
    assert abs(front.net_area - (3.0 * 2.6 - 1.6)) < 1e-6
    assert len(front.layout.openings) == 1
    assert "tornillo_metal_placo" in {l.key for l in result.lines}
    assert any(l.key == "anclajes_paredes_placo" for l in result.lines)

    errors = [c for c in result.checks if c.level is IssueLevel.ERROR]
    assert not errors, [f"{c.title}: {c.detail}" for c in errors]


def test_placo_tabique_two_faces_and_invalid_height():
    # Tabique con placa de 12,5 mm a 600 mm: M48 válido hasta 2,60 m.
    base = RoomInput(width=3.0, length=4.0, height=2.6, brand=Manufacturer.PLACO)
    walls = {
        pos.value: WallConfig(
            solution=WallSolution.TABIQUE_AUTOPORTANTE,
            profile="48",
            modulation_m=0.6,
            boards_per_face=1,
            board_thickness_mm=12.5,
        )
        for pos in WallPosition
    }
    room = replace(base, walls=walls)
    result = engine.calculate(room)[0]
    assert all(w.faces == 2 for w in result.walls)
    assert all(w.height_ok for w in result.walls)
    assert not [c for c in result.checks if c.level is IssueLevel.ERROR]

    # Altura 3,2 m: ningún perfil de trasdosado 1x15 a 600 salva la altura.
    tall = replace(base, height=3.2)
    result_tall = engine.calculate(tall)[0]
    assert not all(w.height_ok for w in result_tall.walls)
    errors = [c for c in result_tall.checks if c.level is IssueLevel.ERROR]
    assert any("Altura supera" in c.title or "no recogido" in c.title for c in errors)


def test_pladur_not_called_for_placo():
    room = RoomInput(brand=Manufacturer.INDIFERENTE)
    results = engine.calculate(room)
    assert {r.brand for r in results} == {Manufacturer.PLACO, Manufacturer.PLADUR}
