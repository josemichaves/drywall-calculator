import math

from app.core import geometry
from app.core.models import Opening, OpeningKind


def test_fit_columns_respects_max_and_min():
    cols = geometry.fit_columns(4.0, 1.2, 0.35)
    assert math.isclose(sum(cols), 4.0)
    assert max(cols) <= 1.2 + 1e-9
    assert len(cols) == 4
    assert cols[-1] >= 0.35 - 1e-9


def test_fit_columns_small():
    assert geometry.fit_columns(0.7, 1.2, 0.35) == (0.7,)
    assert geometry.fit_columns(0.0, 1.2) == ()


def test_stud_positions_span_wall_and_respect_modulation():
    pos = geometry.stud_positions(4.0, 0.6)
    assert pos[0] == 0.0
    assert abs(pos[-1] - 4.0) < 1e-9
    gaps = [b - a for a, b in zip(pos, pos[1:])]
    assert max(gaps) <= 0.6 + 1e-9
    assert len(pos) >= 8  # 4 m / 0,6 => 7 vanos => 8 líneas


def test_line_positions_inside_bounds():
    pos = geometry.line_positions(3.0, 0.6)
    assert 0 < pos[0] < pos[-1] < 3.0
    gaps = [b - a for a, b in zip(pos, pos[1:])]
    assert max(gaps) <= 0.6 + 1e-9
    assert abs(pos[0] - (3.0 - pos[-1])) < 1e-9


def test_hanger_positions_edge_and_spacing():
    pos = geometry.hanger_positions(3.0, 1.2, 0.1)
    assert abs(pos[0] - 0.1) < 1e-9
    assert abs(pos[-1] - 2.9) < 1e-9
    gaps = [b - a for a, b in zip(pos, pos[1:])]
    assert max(gaps) <= 1.2 + 1e-9


def test_hanger_positions_short_ceiling():
    assert geometry.hanger_positions(0.15, 1.2, 0.1) == (0.075,)


def test_wall_areas_subtract_openings():
    door = Opening(name="Puerta", kind=OpeningKind.DOOR, offset=1.0, width=0.8, height=2.0, sill=0.0)
    totals = geometry.wall_areas(4.0, 2.6, (door,))
    assert math.isclose(totals.gross_area, 10.4)
    assert math.isclose(totals.opening_area, 1.6)
    assert math.isclose(totals.net_area, 8.8)


def test_opening_rects_clamp_and_skip_zero():
    out = Opening(name="Fuera", kind=OpeningKind.WINDOW, offset=5.0, width=1.0, height=1.0, sill=1.0)
    inside = Opening(name="Ventana", kind=OpeningKind.WINDOW, offset=0.5, width=1.0, height=1.0, sill=0.9)
    rects = geometry.opening_rects(4.0, 2.6, (out, inside))
    assert len(rects) == 1
    assert rects[0].name == "Ventana"


def test_build_rails_door_and_window():
    door = Opening(name="Puerta", kind=OpeningKind.DOOR, offset=1.0, width=0.8, height=2.0, sill=0.0)
    window = Opening(name="Ventana", kind=OpeningKind.WINDOW, offset=2.5, width=0.7, height=1.0, sill=0.9)
    rects = geometry.opening_rects(4.0, 2.6, (door, window))
    rails = geometry.build_rails(4.0, 2.6, rects)

    top = [r for r in rails if r.label == "canal superior"]
    bottom = sorted((r for r in rails if r.label == "canal inferior"), key=lambda r: r.x1)
    assert len(top) == 1 and top[0].x1 == 0 and top[0].x2 == 4.0
    assert [(r.x1, r.x2) for r in bottom] == [(0.0, 1.0), (1.8, 4.0)]

    lintels = [r for r in rails if r.label == "canal dintel"]
    assert len(lintels) == 2
    assert any(abs(r.y - 2.0) < 1e-9 and abs((r.x2 - r.x1) - 0.8) < 1e-9 for r in lintels)
    antepechos = [r for r in rails if r.label == "canal antepecho"]
    assert len(antepechos) == 1
    assert abs(antepechos[0].y - 0.9) < 1e-9


def test_aligned_columns_joints_on_studs():
    studs = geometry.stud_positions(4.0, 0.6)
    cols = geometry.aligned_columns(4.0, studs, 1.2, 0.35)
    assert abs(sum(cols) - 4.0) < 1e-9
    assert max(cols) <= 1.2 + 1e-9
    assert cols[-1] >= 0.35 - 1e-9
    boundaries = []
    acc = 0.0
    for c in cols[:-1]:
        acc += c
        boundaries.append(acc)
    for b in boundaries:
        assert any(abs(b - s) < 1e-6 for s in studs), f"junta en {b} no coincide con montante"


def test_panel_layouts_stagger_layers_and_faces():
    studs = geometry.stud_positions(4.0, 0.6)
    cols = geometry.aligned_columns(4.0, studs, 1.2, 0.35)
    rows = geometry.fit_columns(2.6, 2.5)
    panels = geometry.build_panel_layouts(
        length=4.0,
        height=2.6,
        base_columns=cols,
        base_rows=rows,
        studs=studs,
        faces=2,
        layers=2,
        board_width=1.2,
        board_length=2.5,
        min_piece=0.35,
    )
    assert len(panels) == 4
    by = {(p.face, p.layer): p for p in panels}

    def min_dist(a, b):
        return min(abs(x - y) for x in a for y in b)

    pairs = [((1, 1), (1, 2)), ((2, 1), (2, 2)), ((1, 1), (2, 1)), ((1, 2), (2, 2))]
    for ka, kb in pairs:
        pa, pb = by[ka], by[kb]
        for sa, sb in (
            (geometry.internal_seams(pa.columns), geometry.internal_seams(pb.columns)),
            (geometry.internal_seams(pa.rows), geometry.internal_seams(pb.rows)),
        ):
            if sa and sb:
                assert min_dist(sa, sb) >= 0.4 - 1e-9, (ka, kb, sa, sb)
        assert abs(sum(pa.columns) - 4.0) < 1e-9
        assert abs(sum(pa.rows) - 2.6) < 1e-9
        assert max(pa.columns) <= 1.2 + 1e-9
        assert max(pa.rows) <= 2.5 + 1e-9
        assert min(pa.columns) >= 0.35 - 1e-9
        assert min(pa.rows) >= 0.35 - 1e-9


def test_running_bond_120_120_then_60_120_60_ceiling():
    # 2,4 m de largo x 5 m de ancho, placas de 1,2 x 2,5 m -> dos filas de 2,5 m
    rows = geometry.fit_columns(5.0, 2.5)
    panels = geometry.build_ceiling_panel_layouts(
        length=2.4,
        width=5.0,
        base_columns=(),
        base_rows=rows,
        layers=1,
        board_width=1.2,
        board_length=2.5,
        min_piece=0.35,
    )
    assert len(panels) == 1
    p = panels[0]
    assert len(p.rows) == 2
    assert tuple(round(x, 6) for x in p.columns_for_row(0)) == (1.2, 1.2)
    assert tuple(round(x, 6) for x in p.columns_for_row(1)) == (0.6, 1.2, 0.6)


def test_running_bond_120_120_then_60_120_60_wall():
    studs = geometry.stud_positions(2.4, 0.6)
    cols = geometry.aligned_columns(2.4, studs, 1.2, 0.35)
    rows = geometry.fit_columns(5.0, 2.5)
    panels = geometry.build_panel_layouts(
        length=2.4,
        height=5.0,
        base_columns=cols,
        base_rows=rows,
        studs=studs,
        faces=1,
        layers=1,
        board_width=1.2,
        board_length=2.5,
        min_piece=0.35,
    )
    p = panels[0]
    assert len(p.rows) == 2
    assert tuple(round(x, 6) for x in p.columns_for_row(0)) == (1.2, 1.2)
    assert tuple(round(x, 6) for x in p.columns_for_row(1)) == (0.6, 1.2, 0.6)


def test_room_shape_rectangle_from_walls():
    shape = geometry.room_shape_from_walls(3.0, 4.0, 3.0, 4.0)
    assert shape.valid
    assert abs(shape.area - 12.0) < 1e-6
    corners = shape.corners
    # lados en orden frontal, derecha, fondo, izquierda
    expected = (3.0, 4.0, 3.0, 4.0)
    for i in range(4):
        x1, y1 = corners[i]
        x2, y2 = corners[(i + 1) % 4]
        assert abs(math.hypot(x2 - x1, y2 - y1) - expected[i]) < 1e-6


def test_room_shape_non_rectangular_closes_with_wall_lengths():
    shape = geometry.room_shape_from_walls(2.4, 4.4, 2.8, 4.0)
    assert shape.valid
    assert shape.area > 0
    expected = (2.4, 4.4, 2.8, 4.0)
    for i in range(4):
        x1, y1 = shape.corners[i]
        x2, y2 = shape.corners[(i + 1) % 4]
        assert abs(math.hypot(x2 - x1, y2 - y1) - expected[i]) < 1e-6


def test_room_shape_invalid_sides_fallback():
    shape = geometry.room_shape_from_walls(10.0, 1.0, 1.0, 1.0)
    assert not shape.valid
    assert "rectángulo equivalente" in shape.note
    assert shape.area > 0


def test_staggered_single_board_has_no_joints():
    studs = geometry.stud_positions(1.0, 0.6)
    cols = geometry.fit_columns(1.0, 1.2, 0.35)
    rows = geometry.fit_columns(2.4, 2.5)
    panels = geometry.build_panel_layouts(1.0, 2.4, cols, rows, studs, 2, 2, 1.2, 2.5, 0.35)
    assert len(panels) == 4
    for p in panels:
        assert abs(sum(p.columns) - 1.0) < 1e-9
        assert abs(sum(p.rows) - 2.4) < 1e-9
