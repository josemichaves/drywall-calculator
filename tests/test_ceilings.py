from dataclasses import replace

from app.core import engine
from app.core.models import (
    Assumptions,
    CeilingConfig,
    CeilingType,
    IssueLevel,
    Manufacturer,
    RoomInput,
    WallPosition,
    WorkModel,
)


def _by_key(result, key):
    for line in result.lines:
        if line.key == key:
            return line
    raise AssertionError(f"No existe la partida {key}; hay: {[l.key for l in result.lines]}")


def test_placo_quicklock_coefficients():
    room = RoomInput(
        width=3.0,
        length=4.0,
        height=2.6,
        brand=Manufacturer.PLACO,
        ceiling=CeilingConfig(kind=CeilingType.REGISTRABLE_600),
    )
    result = engine.calculate(room)[0]
    # 12 m²: primario 0,83 m/m²; secundario 1200 1,66; secundario 600 0,83;
    # cuelgues 0,83 ud/m² (Manual Placo p. 111).
    prim = _by_key(result, "perfil_placo_ql_primario")
    assert abs(prim.theoretical - 9.96) < 1e-6
    assert prim.purchase_qty == 3  # ceil(9,96 / 3,6)

    sec12 = _by_key(result, "perfil_placo_ql_secundario_1200")
    assert abs(sec12.theoretical - 19.92) < 1e-6
    assert sec12.purchase_qty == 17  # ceil(19,92 / 1,2)

    sec6 = _by_key(result, "perfil_placo_ql_secundario_600")
    assert abs(sec6.theoretical - 9.96) < 1e-6
    assert sec6.purchase_qty == 17  # ceil(9,96 / 0,6)

    hangers = _by_key(result, "cuelgue_placo_ql")
    assert abs(hangers.theoretical - 9.96) < 1e-6
    assert hangers.purchase_qty == 10

    tiles = _by_key(result, "placa_registrable_placo")
    assert tiles.purchase_qty == 35  # 7x5 placas de 600x600 para 4x3 m

    errors = [c for c in result.checks if c.level is IssueLevel.ERROR]
    assert not errors, [f"{c.title}: {c.detail}" for c in errors]


def test_pladur_registrable_tr_grid():
    room = RoomInput(
        width=3.0,
        length=4.0,
        height=2.6,
        brand=Manufacturer.PLADUR,
        ceiling=CeilingConfig(kind=CeilingType.REGISTRABLE_600),
    )
    result = engine.calculate(room)[0]
    # Primarios: 3 líneas de 4 m -> 4 barras de 3,6 m (3 completas + resto)
    prim = _by_key(result, "perfil_pladur_tr_primario")
    assert prim.purchase_qty == 4
    assert abs(prim.theoretical - 12.0) < 1e-6

    # Secundarios: 7 líneas (cada 0,6 m en 4 m) x 3 tramos de 1 m en 3 m -> 21 barras de 1,2 m
    sec = _by_key(result, "perfil_pladur_tr_secundario_1200")
    assert sec.purchase_qty == 21

    hangers = _by_key(result, "cuelgue_pladur_tr")
    assert hangers.theoretical == 12  # 3 primarios x 4 cuelgues
    assert hangers.purchase_qty == 13  # 12 * 1,05 -> 12,6 -> 13

    union = _by_key(result, "union_techo_pladur")
    assert union.theoretical == 21  # 3 primarios x 7 secundarios
    assert union.purchase_qty == 23  # 21 * 1,05 -> 22,05 -> 23

    tiles = _by_key(result, "placa_registrable_pladur")
    assert tiles.purchase_qty == 35

    errors = [c for c in result.checks if c.level is IssueLevel.ERROR]
    assert not errors, [f"{c.title}: {c.detail}" for c in errors]


def test_placo_f530_continuous():
    room = RoomInput(width=3.0, length=4.0, height=2.6, brand=Manufacturer.PLACO)
    result = engine.calculate(room)[0]
    # Automático prioriza evitar empalmes: elige perfiles a lo ancho (3 m).
    # 8 líneas de 3 m -> 8 barras de 3 m sin empalmes, frente a 7 barras y 5 empalmes.
    assert result.ceiling is not None and result.ceiling.layout.profile_axis == "v"
    assert result.ceiling.profile_splices == 0
    f530 = _by_key(result, "perfil_placo_f530")
    assert f530.purchase_qty == 8
    assert abs(f530.theoretical - 24.0) < 1e-6
    assert "empalme_placo_f530" not in {l.key for l in result.lines}
    assert any(c.level is IssueLevel.OK and c.title == "Perfiles sin empalmes" for c in result.checks)

    hangers = _by_key(result, "cuelgue_placo_f530")
    assert hangers.theoretical == 32
    assert hangers.purchase_qty == 34  # 32 * 1,05 -> 33,6 -> 34

    boards = _by_key(result, "placa_placo_12_5_2_5_estandar")
    assert boards.purchase_qty == 5

    errors = [c for c in result.checks if c.level is IssueLevel.ERROR]
    assert not errors, [f"{c.title}: {c.detail}" for c in errors]

    # El selector manual por habitación sí fuerza la otra orientación.
    forced = engine.calculate(
        replace(room, ceiling=replace(room.ceiling, profile_orientation="u"))
    )[0]
    assert forced.ceiling is not None and forced.ceiling.layout.profile_axis == "u"
    assert _by_key(forced, "perfil_placo_f530").purchase_qty == 7
    assert abs(_by_key(forced, "perfil_placo_f530").theoretical - 20.0) < 1e-6
    assert _by_key(forced, "empalme_placo_f530").purchase_qty == 5
    assert _by_key(forced, "cuelgue_placo_f530").theoretical == 25


def test_placo_ceiling_two_layers_staggers_and_counts_boards():
    base = RoomInput(width=3.0, length=4.0, height=2.6, brand=Manufacturer.PLACO)
    room = replace(
        base,
        ceiling=replace(base.ceiling, boards_per_face=2, board_thickness_mm=12.5, modulation_m=0.6),
    )
    result = engine.calculate(room)[0]
    ceiling = result.ceiling
    assert ceiling.boards_per_face == 2
    assert len(ceiling.layout.layers) == 2
    p1, p2 = ceiling.layout.layers

    from app.core import geometry

    s1x, s2x = geometry.internal_seams(p1.columns), geometry.internal_seams(p2.columns)
    s1y, s2y = geometry.internal_seams(p1.rows), geometry.internal_seams(p2.rows)
    for sa, sb in ((s1x, s2x), (s1y, s2y)):
        if sa and sb:
            assert min(abs(a - b) for a in sa for b in sb) >= 0.4 - 1e-9

    # Dos capas: el doble de superficie de placa y de juntas
    boards = _by_key(result, "placa_placo_12_5_2_5_estandar")
    assert abs(boards.theoretical - 24.0) < 1e-6
    assert boards.purchase_qty == 9  # 24 * 1,10 / 3 = 8,8 -> 9

    checks = [c for c in result.checks if "techo contrapeadas" in c.title.lower()]
    assert checks and all(c.level is IssueLevel.OK for c in checks)
    assert not [c for c in result.checks if c.level is IssueLevel.ERROR]


def test_pladur_ceiling_two_layers_staggers():
    base = RoomInput(width=3.0, length=4.0, height=2.6, brand=Manufacturer.PLADUR)
    room = replace(
        base,
        ceiling=replace(base.ceiling, boards_per_face=2, board_thickness_mm=12.5, modulation_m=0.4),
    )
    result = engine.calculate(room)[0]
    assert len(result.ceiling.layout.layers) == 2
    from app.core import geometry

    p1, p2 = result.ceiling.layout.layers
    for sa, sb in (
        (geometry.internal_seams(p1.columns), geometry.internal_seams(p2.columns)),
        (geometry.internal_seams(p1.rows), geometry.internal_seams(p2.rows)),
    ):
        if sa and sb:
            assert min(abs(a - b) for a in sa for b in sb) >= 0.4 - 1e-9
    assert any("techo contrapeadas" in c.title.lower() and c.level is IssueLevel.OK for c in result.checks)
    assert not [c for c in result.checks if c.level is IssueLevel.ERROR]


def test_placo_ceiling_uses_non_rectangular_shape():
    base = RoomInput(width=3.0, length=4.0, height=2.6, brand=Manufacturer.PLACO)
    walls = dict(base.walls)
    # Orden frontal, derecha, fondo, izquierda (las paredes no forman un rectángulo)
    for pos, length in (
        (WallPosition.FRONT, 3.9),
        (WallPosition.RIGHT, 1.5),
        (WallPosition.BACK, 2.6),
        (WallPosition.LEFT, 4.0),
    ):
        walls[pos.value] = replace(walls[pos.value], length_m=length, height_m=2.6)
    room = replace(base, walls=walls)
    result = engine.calculate(room)[0]
    assert result.shape is not None and result.ceiling is not None
    assert result.ceiling.shape is result.shape or result.ceiling.shape == result.shape
    # El área del techo es la del cuadrilátero, no la del rectángulo medio
    assert abs(result.ceiling.area - result.shape.area) < 1e-6
    mean_rect = ((3.9 + 2.6) / 2) * ((1.5 + 4.0) / 2)
    assert abs(result.ceiling.area - mean_rect) > 0.05
    # La planta del techo tiene 4 lados, no una caja de 2,05 m
    assert len(result.ceiling.layout.outline) == 4
    assert not [c for c in result.checks if c.level is IssueLevel.ERROR]


def test_ceiling_whole_boards_and_stagger_example():
    # Ejemplo: placas de 2,00 × 1,20 m en habitación de 4 × 3 m
    assumptions = replace(Assumptions(), board_width_m=1.2, board_length_m=2.0)
    room = RoomInput(
        width=3.0,
        length=4.0,
        height=2.6,
        brand=Manufacturer.PLACO,
        model=WorkModel.TECHO,
        assumptions=assumptions,
    )
    result = engine.calculate(room)[0]
    assert result.ceiling is not None
    # Ambas orientaciones usan 7 barras; se elige v porque no necesita empalmes.
    assert result.ceiling.layout.profile_axis == "v"
    options = {o.axis: o for o in result.ceiling.orientations}
    assert options["u"].profile_bars == options["v"].profile_bars == 7
    assert options["v"].profile_splices == 0 < options["u"].profile_splices
    panel = result.ceiling.layout.layers[0]
    rows = tuple(round(r, 6) for r in panel.rows)
    assert rows == (1.2, 1.2, 0.6)
    cols = [tuple(round(c, 6) for c in row) for row in panel.row_columns]
    assert cols[0] == (2.0, 2.0)
    assert cols[1] == (1.0, 2.0, 1.0)
    assert cols[2] == (2.0, 2.0)
    assert not [c for c in result.checks if c.level is IssueLevel.ERROR]


def test_wall_whole_boards_first():
    assumptions = replace(Assumptions(), board_width_m=1.2, board_length_m=2.0)
    base = RoomInput(width=4.0, length=4.0, height=3.0, brand=Manufacturer.PLACO, model=WorkModel.PAREDES, assumptions=assumptions)
    walls = {
        pos.value: replace(base.walls[pos.value], length_m=4.0, height_m=3.0)
        for pos in WallPosition
    }
    result = engine.calculate(replace(base, walls=walls))[0]
    panel = result.walls[0].layout.panels[0]
    assert tuple(round(r, 6) for r in panel.rows) == (2.0, 1.0)
    assert tuple(round(c, 6) for c in panel.row_columns[0]) == (1.2, 1.2, 1.2, 0.4)
    assert not [c for c in result.checks if c.level is IssueLevel.ERROR]


def test_placo_f530_wet_zone_requires_400():
    base = RoomInput(width=3.0, length=4.0, height=2.6, brand=Manufacturer.PLACO)
    room = replace(base, ceiling=replace(base.ceiling, wet_zone=True, modulation_m=0.6))
    result = engine.calculate(room)[0]
    errors = [c for c in result.checks if c.level is IssueLevel.ERROR]
    assert any("húmedo" in c.title.lower() for c in errors)

    room_ok = replace(base, ceiling=replace(base.ceiling, wet_zone=True, modulation_m=0.4))
    result_ok = engine.calculate(room_ok)[0]
    assert not [c for c in result_ok.checks if c.level is IssueLevel.ERROR]


def test_varilla_separada_y_longitud_segun_bajada():
    base = RoomInput(width=3.0, length=4.0, height=2.6, brand=Manufacturer.PLACO)
    result = engine.calculate(base)[0]
    hanger = _by_key(result, "cuelgue_placo_f530")
    rod = _by_key(result, "varilla_placo_f530")
    anchor = _by_key(result, "anclaje_techo_placo")
    assert rod.theoretical == hanger.theoretical
    assert anchor.theoretical == hanger.theoretical
    assert "Horquilla" in hanger.name and "Varilla" in rod.name
    # 50 mm de anclaje + 10 cm de bajada = 150 mm
    assert "L = 150 mm" in rod.name
    assert "M6" in anchor.name

    room = replace(base, ceiling=replace(base.ceiling, drop_cm=25.0))
    result2 = engine.calculate(room)[0]
    rod2 = _by_key(result2, "varilla_placo_f530")
    assert "L = 300 mm" in rod2.name
    assert rod2.purchase_qty == rod.purchase_qty

    room_anchor = replace(
        base,
        assumptions=replace(base.assumptions, anchor_embedment_mm=80.0),
        ceiling=replace(base.ceiling, drop_cm=15.0),
    )
    result3 = engine.calculate(room_anchor)[0]
    rod3 = _by_key(result3, "varilla_placo_f530")
    assert "L = 230 mm" in rod3.name


def test_tornillos_placa_por_longitud_exacta():
    base = RoomInput(width=3.0, length=4.0, height=2.6, brand=Manufacturer.PLACO)
    one = engine.calculate(base)[0]
    screws_one = [l for l in one.lines if l.key.startswith("tornillo_placa_placo_")]
    assert screws_one and all("TTPC" in l.name and "mm" in l.name for l in screws_one)
    assert "tornillo_placa_placo_25" in {l.key for l in screws_one}

    room = replace(
        base,
        ceiling=replace(base.ceiling, boards_per_face=2, board_thickness_mm=12.5),
    )
    two = engine.calculate(room)[0]
    screws_two = {l.key: l for l in two.lines if l.key.startswith("tornillo_placa_placo_")}
    assert "tornillo_placa_placo_25" in screws_two  # capa 1: 12,5 + 10 <= 25
    assert "tornillo_placa_placo_35" in screws_two  # capa 2: 25 + 10 = 35
    assert all("TTPC" in l.name for l in screws_two.values())

    pladur = engine.calculate(replace(base, brand=Manufacturer.PLADUR))[0]
    pm = [l for l in pladur.lines if l.key.startswith("tornillo_placa_pladur_")]
    assert pm and all("PM" in l.name and "Ø" in l.name for l in pm)


def test_bajada_minima_practica_por_tipo_de_techo():
    base = RoomInput(width=3.0, length=4.0, height=2.6, brand=Manufacturer.PLACO)
    # Continuo: 3 cm por debajo del mínimo práctico (5 cm)
    low = replace(base, ceiling=replace(base.ceiling, drop_cm=3.0))
    low_result = engine.calculate(low)[0]
    assert any("Bajada de techo insuficiente" in c.title for c in low_result.checks if c.level is IssueLevel.ERROR)

    ok = replace(base, ceiling=replace(base.ceiling, drop_cm=5.0))
    ok_result = engine.calculate(ok)[0]
    assert not [c for c in ok_result.checks if c.level is IssueLevel.ERROR]
    assert any("Bajada de techo suficiente" in c.title for c in ok_result.checks if c.level is IssueLevel.OK)

    # Registrable: 5 cm es insuficiente; 8 cm es el mínimo por defecto
    reg_low = replace(
        base,
        ceiling=replace(base.ceiling, kind=CeilingType.REGISTRABLE_600, drop_cm=5.0),
    )
    reg_low_result = engine.calculate(reg_low)[0]
    assert any("Bajada de techo insuficiente" in c.title for c in reg_low_result.checks if c.level is IssueLevel.ERROR)
    reg_ok = replace(
        base,
        ceiling=replace(base.ceiling, kind=CeilingType.REGISTRABLE_600, drop_cm=8.0),
    )
    assert not [c for c in engine.calculate(reg_ok)[0].checks if c.level is IssueLevel.ERROR]

    # El mínimo es editable en supuestos
    relaxed = replace(
        base,
        ceiling=replace(base.ceiling, drop_cm=3.0),
        assumptions=replace(base.assumptions, min_ceiling_drop_continuous_cm=2.0),
    )
    assert not [c for c in engine.calculate(relaxed)[0].checks if c.level is IssueLevel.ERROR]


def test_techo_4x2_compara_orientaciones_y_empalmes():
    assumptions = replace(Assumptions(), board_width_m=1.2, board_length_m=2.0)
    base = RoomInput(
        width=2.0,
        length=4.0,
        height=2.6,
        brand=Manufacturer.PLACO,
        model=WorkModel.TECHO,
        assumptions=assumptions,
    )
    auto = engine.calculate(base)[0]
    assert auto.ceiling is not None
    assert auto.ceiling.layout.profile_axis == "v"  # 2 m: sin empalmes
    options = {o.axis: o for o in auto.ceiling.orientations}
    assert set(options) == {"u", "v"}
    # A lo largo (4 m): 3 perfiles -> 4 barras y 3 empalmes.
    assert options["u"].profile_splices == 3
    assert options["u"].profile_bars == 4
    assert options["u"].full_boards == 3
    assert options["u"].board_pieces == 4
    # A lo ancho (2 m): 7 perfiles -> 7 barras y 0 empalmes.
    assert options["v"].profile_splices == 0
    assert options["v"].profile_bars == 7
    assert options["v"].full_boards == 2
    assert options["v"].board_pieces == 5
    assert auto.ceiling.profile_splices == 0
    assert "empalme_placo_f530" not in {l.key for l in auto.lines}
    assert any(c.level is IssueLevel.OK and c.title == "Perfiles sin empalmes" for c in auto.checks)

    # El selector manual por habitación fuerza perfiles a lo largo.
    forced = engine.calculate(
        replace(base, ceiling=replace(base.ceiling, profile_orientation="u"))
    )[0]
    assert forced.ceiling is not None and forced.ceiling.layout.profile_axis == "u"
    assert _by_key(forced, "empalme_placo_f530").purchase_qty == 3
    assert any(c.level is IssueLevel.WARNING and c.title == "Perfiles con empalmes" for c in forced.checks)

    pladur = engine.calculate(
        replace(base, brand=Manufacturer.PLADUR, ceiling=replace(base.ceiling, profile_orientation="u"))
    )[0]
    assert pladur.ceiling is not None and pladur.ceiling.layout.profile_axis == "u"
    pladur_union = _by_key(pladur, "empalme_pladur_t45")
    assert pladur_union.name == "Pieza de empalme Pladur® T-45"
    assert pladur_union.purchase_qty == 4

    pladur_auto = engine.calculate(replace(base, brand=Manufacturer.PLADUR))[0]
    assert pladur_auto.ceiling is not None and pladur_auto.ceiling.layout.profile_axis == "v"
    assert "empalme_pladur_t45" not in {l.key for l in pladur_auto.lines}



def test_techo_1_10x12_evita_perfil_unico_y_corta_placas_completas():
    assumptions = replace(Assumptions(), board_width_m=1.2, board_length_m=2.0)
    room = RoomInput(
        width=12.0,
        length=1.10,
        height=2.6,
        brand=Manufacturer.PLACO,
        model=WorkModel.TECHO,
        assumptions=assumptions,
    )
    result = engine.calculate(room)[0]
    ceiling = result.ceiling
    assert ceiling is not None
    # Evita el perfil único de 12 m; usa perfiles de 1,10 m a lo ancho.
    assert ceiling.layout.profile_axis == "u"
    assert ceiling.profile_splices == 0
    positions = ceiling.layout.primary_positions
    assert len(positions) == 23
    assert abs(positions[0] - 0.5) < 1e-6
    assert abs(positions[-1] - 11.5) < 1e-6
    # Las testas de las placas (cada 2 m) caen sobre perfil.
    for seam in (2.0, 4.0, 6.0, 8.0, 10.0):
        assert any(abs(seam - pos) < 1e-6 for pos in positions)

    f530 = _by_key(result, "perfil_placo_f530")
    assert f530.purchase_qty == 12
    assert abs(f530.theoretical - 25.3) < 1e-6
    assert "empalme_placo_f530" not in {l.key for l in result.lines}
    assert any(c.level is IssueLevel.OK and c.title == "Perfiles sin empalmes" for c in result.checks)

    options = {o.axis: o for o in ceiling.orientations}
    assert options["u"].profile_splices == 0
    assert options["u"].board_pieces == 6
    assert options["u"].profile_bars == 12
    assert options["v"].profile_splices == 3
    assert options["v"].board_pieces == 10
    assert options["v"].profile_bars == 4

    panel = ceiling.layout.layers[0]
    rows = tuple(round(r, 6) for r in panel.rows)
    assert rows == (2.0,) * 6
    cols = [tuple(round(c, 6) for c in row) for row in panel.row_columns]
    assert cols == [(1.1,)] * 6
