from dataclasses import replace

from app.core import engine
from app.core.models import (
    CeilingConfig,
    CeilingType,
    IssueLevel,
    Manufacturer,
    Opening,
    OpeningKind,
    RoomInput,
    WallConfig,
    WallPosition,
    WallSolution,
)


def _errors(result):
    return [c for c in result.checks if c.level is IssueLevel.ERROR]


def test_valid_default_room_has_no_errors():
    for brand in (Manufacturer.PLACO, Manufacturer.PLADUR):
        result = engine.calculate(RoomInput(brand=brand))[0]
        assert not _errors(result), [f"{c.title}: {c.detail}" for c in _errors(result)]
        assert any(c.level is IssueLevel.OK for c in result.checks)


def test_opening_out_of_wall_reports_error():
    base = RoomInput(width=3.0, length=4.0, height=2.6, brand=Manufacturer.PLACO)
    bad = Opening(name="Ventana", kind=OpeningKind.WINDOW, offset=2.5, width=1.0, height=1.0, sill=1.0)
    walls = dict(base.walls)
    walls[WallPosition.FRONT.value] = replace(walls[WallPosition.FRONT.value], openings=(bad,))
    result = engine.calculate(replace(base, walls=walls))[0]
    assert any("Hueco fuera" in c.title for c in _errors(result))


def test_overlapping_openings_reports_error():
    base = RoomInput(width=4.0, length=4.0, height=2.6, brand=Manufacturer.PLACO)
    a = Opening(name="A", kind=OpeningKind.WINDOW, offset=0.5, width=1.2, height=1.0, sill=0.9)
    b = Opening(name="B", kind=OpeningKind.WINDOW, offset=1.0, width=1.0, height=1.0, sill=0.9)
    walls = dict(base.walls)
    walls[WallPosition.FRONT.value] = replace(walls[WallPosition.FRONT.value], openings=(a, b))
    result = engine.calculate(replace(base, walls=walls))[0]
    assert any("solapados" in c.title for c in _errors(result))


def test_modulation_over_600_is_error_even_if_table_lookup_fails():
    base = RoomInput(width=3.0, length=4.0, height=2.6, brand=Manufacturer.PLACO)
    walls = {
        pos.value: WallConfig(
            solution=WallSolution.TABIQUE_AUTOPORTANTE,
            profile="70",
            modulation_m=0.8,
            boards_per_face=1,
            board_thickness_mm=15.0,
        )
        for pos in WallPosition
    }
    result = engine.calculate(replace(base, walls=walls))[0]
    titles = [c.title for c in _errors(result)]
    assert any("Sistema no recogido" in t for t in titles)
    assert any("600 mm" in t for t in titles)


def test_t45_invalid_modulation_is_error():
    base = RoomInput(width=3.0, length=4.0, height=2.6, brand=Manufacturer.PLADUR)
    room = replace(
        base,
        ceiling=CeilingConfig(
            kind=CeilingType.CONTINUO_SIMPLE,
            boards_per_face=1,
            board_thickness_mm=12.5,
            modulation_m=0.6,
            board_finish="estandar",
        ),
    )
    result = engine.calculate(room)[0]
    assert any("T-45" in c.title for c in _errors(result))
    assert any("189" in c.source_refs for c in _errors(result))
