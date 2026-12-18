"""Motor de cálculo: geometría + reglas de manual -> partidas y comprobaciones."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from itertools import combinations

from . import catalogs, fasteners, geometry
from .compounds import compound_need, rolls_for_length
from .models import (
    Assumptions,
    BrandResult,
    CeilingConfig,
    CeilingLayout,
    CeilingOrientationOption,
    CeilingResult,
    CeilingType,
    CutPiece,
    IssueLevel,
    Manufacturer,
    MaterialLine,
    OpeningKind,
    OpeningRect,
    Origin,
    RoomInput,
    Source,
    VerificationIssue,
    WallConfig,
    WallLayout,
    WallPosition,
    WallResult,
    WallSolution,
    merge_material_lines,
)
from .sources import placo, pladur
from .waste import bin_pack_cut_plan, boards_needed, ceil_qty

EPS = 1e-9
PLADUR_TILE_M = 0.6
PLACO_TILE_M = 0.6
DEFAULT_CEILING_THICKNESS_MM = 12.5
DEFAULT_WALL_THICKNESS_MM = 15.0


@dataclass
class _WallTotals:
    board_groups: dict[tuple[float, float, str], float] = field(default_factory=dict)
    profile_pieces: dict[str, list[CutPiece]] = field(default_factory=dict)
    joint_length_m: float = 0.0
    seal_band_m: float = 0.0
    board_screws: int = 0
    board_screws_by_length: dict[float, int] = field(default_factory=dict)
    metal_screws: int = 0
    wall_anchors: int = 0
    insulation_area_m2: float = 0.0
    board_screw_sources: tuple[Source, ...] = ()


@dataclass
class _CeilingTotals:
    board_groups: dict[tuple[float, float, str], float] = field(default_factory=dict)
    profile_pieces: dict[str, list[CutPiece]] = field(default_factory=dict)
    joint_length_m: float = 0.0
    board_screws: int = 0
    board_screws_by_length: dict[float, int] = field(default_factory=dict)
    extra_lines: list[MaterialLine] = field(default_factory=list)
    insulation_area_m2: float = 0.0
    board_screw_sources: tuple[Source, ...] = ()


def _height_rule(brand: Manufacturer, config: WallConfig, profile: str, modulation_m: float, boards: int, thickness: float):
    from ..data import placo as placo_data
    from ..data import pladur as pladur_data

    if brand is Manufacturer.PLACO:
        return placo_data.wall_height_rule(
            config.solution, profile, config.structure, modulation_m, boards, thickness, config.braced
        )
    return pladur_data.wall_height_rule(
        config.solution, profile, config.structure, modulation_m, boards, thickness, config.braced
    )


def _wall_profile_auto(brand: Manufacturer, config: WallConfig, height: float, modulation_m: float, boards: int, thickness: float) -> str:
    for profile in ("48", "70", "90"):
        rule = _height_rule(brand, config, profile, modulation_m, boards, thickness)
        if rule.found and (rule.max_height is None or height <= rule.max_height + EPS):
            return profile
    return "90"


def _joint_length_from_layout(layout: WallLayout, length: float, height: float) -> float:
    internal = max(0, len(layout.columns) - 1) * height + max(0, len(layout.rows) - 1) * length
    return internal + 2 * (length + height)


def _resolve_wall(
    brand: Manufacturer,
    position: WallPosition,
    length: float,
    height: float,
    config: WallConfig,
    assumptions: Assumptions,
    profile: str | None = None,
) -> WallResult:
    thickness = config.board_thickness_mm or DEFAULT_WALL_THICKNESS_MM
    boards = config.boards_per_face or 1
    modulation = config.modulation_m if config.modulation_m is not None else 0.6
    resolved_profile = profile or config.profile or _wall_profile_auto(brand, config, height, modulation, boards, thickness)
    rule = _height_rule(brand, config, resolved_profile, modulation, boards, thickness)
    height_ok = rule.found and (rule.max_height is None or height <= rule.max_height + EPS)
    board_length = config.board_length_m or assumptions.board_length_m
    areas = geometry.wall_areas(length, height, config.openings)
    studs = geometry.stud_positions(length, modulation)
    min_piece = assumptions.min_last_board_piece_m
    full_columns = geometry.full_board_columns(length, assumptions.board_width_m, min_piece, 0.0)
    full_seams = geometry.internal_seams(full_columns)
    seams_on_studs = all(any(abs(seam - stud) < 1e-6 for stud in studs) for seam in full_seams)
    if full_columns and seams_on_studs and max(full_columns) <= assumptions.board_width_m + 1e-9:
        # Primero placas completas; si sus juntas caen en montantes, es preferible.
        columns = full_columns
    else:
        columns = geometry.aligned_columns(length, studs, assumptions.board_width_m, min_piece)
    rows = geometry.full_board_columns(height, board_length, min_piece, 0.0)
    panels = geometry.build_panel_layouts(
        length=length,
        height=height,
        base_columns=columns,
        base_rows=rows,
        studs=studs,
        faces=config.solution.faces,
        layers=boards,
        board_width=assumptions.board_width_m,
        board_length=board_length,
        min_piece=assumptions.min_last_board_piece_m,
    )
    base_cols = panels[0].columns if panels else columns
    base_rows = panels[0].rows if panels else rows
    layout = geometry.build_wall_layout(
        length,
        height,
        geometry.layout_from_parts(length, height, base_cols, base_rows),
        config,
        studs,
        areas.rects,
        panels=panels,
    )
    return WallResult(
        position=position,
        length=length,
        height=height,
        config=config,
        solution=config.solution,
        profile=resolved_profile,
        modulation_m=modulation,
        boards_per_face=boards,
        board_thickness_mm=thickness,
        board_length_m=board_length,
        faces=config.solution.faces,
        net_area=areas.net_area,
        gross_area=areas.gross_area,
        max_height=rule.max_height,
        height_ok=height_ok,
        layout=layout,
        profile_stud_key=f"montante_{resolved_profile}",
        profile_rail_key=f"canal_{resolved_profile}",
        stud_shortening_m=0.009 if brand is Manufacturer.PLACO else 0.010,
    )


def _add_piece(store: dict[str, list[CutPiece]], key: str, length: float, label: str) -> None:
    if length > EPS:
        store.setdefault(key, []).append(CutPiece(key, length, label))


def _compute_walls(room: RoomInput, brand: Manufacturer) -> tuple[list[WallResult], _WallTotals]:
    from ..data import placo as placo_data

    totals = _WallTotals()
    results: list[WallResult] = []
    screw_sources: list[Source] = []

    for position in WallPosition:
        config = room.wall_config(position)
        length, height = room.wall_dimensions(position)
        result = _resolve_wall(brand, position, length, height, config, room.assumptions)
        results.append(result)
        layout = result.layout
        faces = result.faces
        layers = result.boards_per_face

        # Placas: se agrupan por espesor, longitud y acabado; el área es neta por cara.
        key = (result.board_thickness_mm, result.board_length_m, config.board_finish)
        totals.board_groups[key] = totals.board_groups.get(key, 0.0) + result.net_area * faces * layers

        # Perfiles verticales de modulación.
        stud_len = max(0.0, height - result.stud_shortening_m)
        for _ in layout.stud_positions:
            _add_piece(totals.profile_pieces, result.profile_stud_key, stud_len, "montante")
        # Montantes de jamba y refuerzo (4 por hueco, manual Placo/Pladur pp. 64-76).
        for _ in layout.openings:
            for _i in range(4):
                _add_piece(totals.profile_pieces, result.profile_stud_key, stud_len, "montante de hueco")

        # Canales horizontales.
        for rail in layout.rails:
            rail_len = rail.x2 - rail.x1
            if rail_len <= EPS:
                continue
            cut_len = rail_len
            label = rail.label
            if label in ("canal dintel", "canal antepecho"):
                cut_len += 2 * room.assumptions.open_return_m
            _add_piece(totals.profile_pieces, result.profile_rail_key, cut_len, label)
            if label in ("canal inferior", "canal superior"):
                totals.wall_anchors += fasteners.anchors_for_piece(rail_len, room.assumptions)

        # Banda estanca en canales perimetrales y montantes de extremo.
        top_len = sum(r.x2 - r.x1 for r in layout.rails if r.label == "canal superior")
        bottom_len = sum(r.x2 - r.x1 for r in layout.rails if r.label == "canal inferior")
        totals.seal_band_m += top_len + bottom_len + 2 * height

        # Juntas de placa: una por cada cara y capa, con su reparto contrapeado.
        panels = layout.panels or (
            geometry.PanelLayout(1, 1, layout.columns, layout.rows),
        )
        for panel in panels:
            totals.joint_length_m += geometry.panel_joint_length(panel, length, height)

        # Tornillos placa-perfil, por longitud comercial según espesor acumulado.
        stud_lines = len(layout.stud_positions) + 4 * len(layout.openings)
        horizontal_seams = max(0, len(layout.rows) - 1)
        first_spacing = 0.70 if brand is Manufacturer.PLACO and layers > 1 else None
        layer_counts = fasteners.wall_board_screws_by_layer(
            stud_lines=stud_lines,
            height=height,
            horizontal_seams=horizontal_seams,
            layers=layers,
            faces=faces,
            assumptions=room.assumptions,
            first_layer_spacing_m=first_spacing,
        )
        totals.board_screws += sum(layer_counts)
        for layer_index, count in enumerate(layer_counts, start=1):
            if count <= 0:
                continue
            screw_length = catalogs.board_screw_length_mm(
                brand, result.board_thickness_mm * layer_index
            )
            totals.board_screws_by_length[screw_length] = (
                totals.board_screws_by_length.get(screw_length, 0) + count
            )
        screw_sources.append(catalogs.board_screw_source(brand))
        if brand is Manufacturer.PLACO:
            screw_sources.append(placo_data.SOURCE_BOARD_SCREWS)
        else:
            from ..data import pladur as pladur_data

            screw_sources.append(pladur_data.SOURCE_BOARD_INSTALL)
        totals.metal_screws += fasteners.wall_metal_screws(layout.openings)

        if config.insulation:
            totals.insulation_area_m2 += result.net_area

    totals.board_screw_sources = tuple(dict.fromkeys(screw_sources))
    return results, totals


# ---------------------------------------------------------------------------
# Techos
# ---------------------------------------------------------------------------


def _angular_pieces_and_fixings(
    store: dict[str, list[CutPiece]],
    angular_key: str,
    length: float,
    width: float,
    assumptions: Assumptions,
    side_lengths: tuple[float, ...] | None = None,
) -> int:
    sides = side_lengths if side_lengths else (length, width, length, width)
    for value in sides:
        _add_piece(store, angular_key, value, "angular perimetral")
    return sum(
        fasteners.angular_fixings_for_side(value, assumptions.angular_fixing_spacing_m) for value in sides
    )


def _unit_line(
    key: str,
    name: str,
    category: str,
    count: float,
    waste_pct: float,
    origin: Origin,
    sources: tuple[Source, ...],
    assumptions: tuple[str, ...] = (),
    notes: str = "",
    scope: str = "Techo",
    purchase_unit: str = "ud",
) -> MaterialLine:
    purchase = ceil_qty(count * (1.0 + waste_pct))
    return MaterialLine(
        key=key,
        name=name,
        category=category,
        unit="ud",
        theoretical=count,
        waste_pct=waste_pct,
        purchase_qty=purchase,
        purchase_unit=purchase_unit,
        origin=origin,
        sources=sources,
        assumptions=assumptions,
        notes=notes,
        scope=scope,
    )


def _rod_line(
    brand: Manufacturer,
    system: str,
    count: float,
    assumptions: Assumptions,
    config: CeilingConfig,
    sources: tuple[Source, ...],
    extra_assumptions: tuple[str, ...] = (),
    notes: str = "",
) -> MaterialLine:
    """Varilla roscada M6 como partida independiente de la horquilla.

    Longitud indicada por el usuario: tramo dentro del anclaje al forjado
    (supuesto editable) + bajada del techo. Los manuales piden cortar la
    varilla a la dimensión necesaria (Placo p. 121; Pladur p. 192).
    """

    length_mm = assumptions.anchor_embedment_mm + max(0.0, config.drop_cm) * 10.0
    return _unit_line(
        f"varilla_{brand.value}_{system}",
        catalogs.rod_name(length_mm),
        "Cuelgues",
        count * assumptions.varillas_por_cuelgue,
        assumptions.fixing_waste,
        Origin.DERIVED,
        sources,
        (
            f"Varillas por cuelgue: {assumptions.varillas_por_cuelgue:g} (supuesto editable).",
            f"Desperdicio de varillas {assumptions.fixing_waste * 100:g} % (supuesto).",
            f"Longitud = anclaje al forjado {assumptions.anchor_embedment_mm:g} mm + bajada del techo "
            f"{config.drop_cm:g} cm = {length_mm:g} mm (supuesto editable).",
            "Los manuales indican cortar las varillas roscadas a la dimensión necesaria "
            "(Placo p. 121; Pladur p. 192).",
            *extra_assumptions,
        ),
        notes,
        "Techo",
    )


def _tiles_line(
    brand: Manufacturer,
    area: float,
    length: float,
    width: float,
    ceiling_source: Source,
    tile_m: float,
    outline: tuple[tuple[float, float], ...] = (),
) -> MaterialLine | None:
    if area <= EPS:
        return None
    nx = max(1, math.ceil(length / tile_m - EPS))
    ny = max(1, math.ceil(width / tile_m - EPS))
    if outline:
        # Contar las losetas cuyo centro cae dentro del polígono del techo.
        tiles = 0
        for ix in range(nx):
            cx = (ix + 0.5) * tile_m
            if cx > length + EPS:
                continue
            for iy in range(ny):
                cy = (iy + 0.5) * tile_m
                if cy <= width + EPS and geometry.point_in_polygon(cx, cy, outline):
                    tiles += 1
        tiles = max(tiles, 1, math.ceil(area / (tile_m * tile_m) - EPS))
    else:
        tiles = nx * ny
    tile_area = tiles * tile_m * tile_m
    waste = max(0.0, (tile_area - area) / area) if area > EPS else 0.0
    name = catalogs.board_name(brand, DEFAULT_CEILING_THICKNESS_MM, "registrable")
    return MaterialLine(
        key=f"placa_registrable_{brand.value}",
        name=name,
        category="Placas",
        unit="m²",
        theoretical=area,
        waste_pct=waste,
        purchase_qty=tiles,
        purchase_unit="placas 600×600",
        origin=Origin.DERIVED,
        sources=(catalogs.board_source(brand), ceiling_source),
        assumptions=(
            "Rejilla de placas de 600×600 mm; las placas de remate se cortan (derivado).",
        ),
        notes=f"Rejilla {nx}×{ny} sobre la planta; {tiles} placas con centro dentro del techo.",
        scope="Techo",
    )


def _continuous_ceiling_common(
    brand: Manufacturer,
    config: CeilingConfig,
    length: float,
    width: float,
    room_assumptions: Assumptions,
    board_screws: int,
    screw_source: Source,
    screw_note: str,
) -> tuple[geometry.SurfaceLayout, float, float, float, int]:
    thickness = config.board_thickness_mm or DEFAULT_CEILING_THICKNESS_MM
    board_length = config.board_length_m or room_assumptions.board_length_m
    surface = geometry.ceiling_surface_layout(
        length, width, config, room_assumptions.board_width_m, board_length, room_assumptions.min_last_board_piece_m
    )
    return surface, thickness, board_length, float(config.boards_per_face or 1), board_screws


def _ceiling_panels_for_axis(
    length: float,
    width: float,
    layers: int,
    board_width: float,
    board_length: float,
    min_piece: float,
    axis: str,
):
    """Placas perpendiculares a los perfiles para el eje indicado."""

    if axis == "u":
        piece_u, piece_v = board_width, board_length
    else:
        piece_u, piece_v = board_length, board_width
    panels = geometry.build_ceiling_panels(
        length, width, layers, piece_u, piece_v, min_piece
    )
    return panels, piece_u, piece_v


def _board_panels_score(panels, piece_u: float, piece_v: float) -> tuple[int, int]:
    full = 0
    pieces = 0
    for panel in panels:
        row_cols = panel.row_columns or (panel.columns,) * len(panel.rows)
        for row_h, cols in zip(panel.rows, row_cols):
            for col_w in cols:
                pieces += 1
                if abs(col_w - piece_u) < 1e-6 and abs(row_h - piece_v) < 1e-6:
                    full += 1
    return full, pieces


def _profile_lines_for_panels(
    profile_axis: str,
    outline: tuple[tuple[float, float], ...],
    length: float,
    width: float,
    mod: float,
    panels,
) -> tuple[tuple[float, ...], list[tuple[float, float, float]]]:
    """Posiciones y segmentos (coordenada, inicio, fin) de cada línea de perfil."""

    segments: list[tuple[float, float, float]] = []
    if profile_axis == "u":
        breaks: set[float] = set()
        for panel in panels:
            breaks.update(geometry.internal_seams(panel.rows))
        positions = geometry.profile_positions_with_breaks(width, mod, tuple(breaks))
        for v in positions:
            chord = geometry.polygon_chord_x(outline, v)
            if not chord:
                continue
            x0, x1 = chord
            if x1 - x0 <= EPS:
                continue
            segments.append((v, x0, x1))
        return positions, segments

    breaks = set()
    for panel in panels:
        row_cols = panel.row_columns or (panel.columns,) * len(panel.rows)
        for cols in row_cols:
            breaks.update(geometry.internal_seams(cols))
    positions = geometry.profile_positions_with_breaks(length, mod, tuple(breaks))
    for u in positions:
        chord_y = geometry.polygon_chord_y(outline, u)
        if not chord_y:
            continue
        v0, v1 = chord_y
        if v1 - v0 <= EPS:
            continue
        segments.append((u, v0, v1))
    return positions, segments


def _ceiling_orientation_auto(
    outline: tuple[tuple[float, float], ...],
    length: float,
    width: float,
    layers: int,
    board_width: float,
    board_length: float,
    min_piece: float,
    mod: float,
    hanger_spacing: float,
    hanger_edge: float,
    profile_key: str,
    stock_length_m: float,
    requested: str,
):
    """Evalúa ambas orientaciones y respeta la solicitada o elige la automática.

    Si ``requested`` es "u" o "v" se respeta la orientación manual de la
    habitación. En automático se prioriza: menos empalmes -> menos piezas de
    placa -> menos barras de perfil -> menos piezas/longitud de perfil -> más
    placas enteras. Las dos alternativas se devuelven siempre para compararlas.
    """

    candidates: list[tuple[object, str, CeilingOrientationOption]] = []
    for axis in ("u", "v"):
        panels, piece_u, piece_v = _ceiling_panels_for_axis(
            length, width, layers, board_width, board_length, min_piece, axis
        )
        if not panels:
            continue
        full_boards, board_pieces = _board_panels_score(panels, piece_u, piece_v)
        _, segments = _profile_lines_for_panels(
            axis, outline, length, width, mod, panels
        )
        pieces = [CutPiece(profile_key, end - start) for _, start, end in segments]
        plan = bin_pack_cut_plan(pieces, stock_length_m)
        hanger_count = sum(
            len(geometry.hanger_positions(end - start, hanger_spacing, hanger_edge))
            for _, start, end in segments
        )
        option = CeilingOrientationOption(
            axis=axis,
            label="Perfiles a lo largo (u)" if axis == "u" else "Perfiles a lo ancho (v)",
            stock_length_m=stock_length_m,
            profile_pieces=len(pieces),
            profile_bars=plan.bars,
            profile_splices=plan.splices,
            union_pieces=plan.splices,
            profile_length_m=plan.theoretical_length_m,
            full_boards=full_boards,
            board_pieces=board_pieces,
            hanger_count=hanger_count,
        )
        candidates.append((panels, axis, option))

    if not candidates:
        return (), "u", (), None

    chosen = None
    if requested in ("u", "v"):
        chosen = next((c for c in candidates if c[1] == requested), None)
    if chosen is None:
        chosen = min(
            candidates,
            key=lambda c: (
                c[2].profile_splices,
                c[2].board_pieces,
                c[2].profile_bars,
                c[2].profile_pieces,
                round(c[2].profile_length_m, 6),
                -c[2].full_boards,
                0 if c[1] == "u" else 1,
            ),
        )
    panels, axis, selected = chosen
    options = tuple(c[2] for c in candidates)
    return panels, axis, options, selected


def _ceiling_profiles_for_panels(
    profile_axis: str,
    outline: tuple[tuple[float, float], ...],
    length: float,
    width: float,
    mod: float,
    hanger_spacing: float,
    hanger_edge: float,
    panels,
    profile_key: str,
    store: dict[str, list[CutPiece]],
    label: str,
):
    """Perfiles en la orientación adecuada, con testas apoyadas en perfiles."""

    positions, segments = _profile_lines_for_panels(
        profile_axis, outline, length, width, mod, panels
    )
    hanger_points: list[tuple[float, float]] = []
    count = 0
    for fixed, start, end in segments:
        count += 1
        seg = end - start
        _add_piece(store, profile_key, seg, label)
        for delta in geometry.hanger_positions(seg, hanger_spacing, hanger_edge):
            if profile_axis == "u":
                hanger_points.append((start + delta, fixed))
            else:
                hanger_points.append((fixed, start + delta))
    return positions, count, hanger_points


def _ceiling_union_line(
    brand: Manufacturer,
    system: str,
    splices: int,
    stock_length_m: float,
) -> MaterialLine:
    return _unit_line(
        f"empalme_{brand.value}_{system}",
        catalogs.ceiling_union_name(brand, system),
        "Accesorios",
        float(splices),
        0.0,
        Origin.DERIVED,
        (catalogs.ceiling_union_source(brand, system),),
        (
            "Una pieza de empalme por cada unión de perfiles, sin desperdicio adicional.",
            f"Empalmes derivados de barras comerciales de {stock_length_m:g} m (supuesto editable de longitud de barra).",
        ),
        f"{splices} empalme(s) en los perfiles del techo.",
        "Techo",
    )


def _compute_ceiling(
    room: RoomInput,
    brand: Manufacturer,
    shape,
) -> tuple[CeilingResult, _CeilingTotals]:
    from ..data import placo as placo_data
    from ..data import pladur as pladur_data

    config = room.ceiling
    outline = geometry.normalized_ceiling_outline(shape)
    length = max((p[0] for p in outline), default=0.0)
    width = max((p[1] for p in outline), default=0.0)
    bbox_area = max(0.0, length) * max(0.0, width)
    area = shape.area
    side_lengths = geometry.polygon_side_lengths(shape.corners)
    joint_scale = math.sqrt(area / bbox_area) if bbox_area > EPS and area > EPS else 1.0
    totals = _CeilingTotals()
    a = room.assumptions
    thickness = config.board_thickness_mm or DEFAULT_CEILING_THICKNESS_MM
    layers = config.boards_per_face or 1
    board_length = config.board_length_m or a.board_length_m

    # ------------------------------------------------------------------ Placo
    if brand is Manufacturer.PLACO and config.kind is CeilingType.CONTINUO_SIMPLE:
        mod = config.modulation_m if config.modulation_m is not None else (0.4 if config.wet_zone else 0.6)
        hanger_spacing = 1.2 if config.hanger_spacing_m is None else min(config.hanger_spacing_m, 1.2)
        f530_spec = catalogs.profile_spec(brand, "f530")
        panels, profile_axis, orientation_options, selected_orientation = _ceiling_orientation_auto(
            outline,
            length,
            width,
            layers,
            a.board_width_m,
            board_length,
            a.min_last_board_piece_m,
            mod,
            hanger_spacing,
            a.hanger_edge_distance_m,
            "f530",
            f530_spec.stock_length_m,
            config.profile_orientation,
        )
        profile_lines, profile_count, hanger_points = _ceiling_profiles_for_panels(
            profile_axis,
            outline,
            length,
            width,
            mod,
            hanger_spacing,
            a.hanger_edge_distance_m,
            panels,
            "f530",
            totals.profile_pieces,
            "perfil F-530",
        )
        hanger_count = len(hanger_points)

        angular_fixings = _angular_pieces_and_fixings(
            totals.profile_pieces, "angular_cr2", length, width, a, side_lengths
        )

        totals.board_groups[(thickness, board_length, config.board_finish)] = (
            totals.board_groups.get((thickness, board_length, config.board_finish), 0.0) + area * layers
        )
        totals.joint_length_m += sum(geometry.panel_joint_length(p, length, width) for p in panels) * joint_scale
        span_perp = width if profile_axis == "u" else length
        avg_chord = area / span_perp if span_perp > EPS else max(length, width)
        screw_layers = fasteners.ceiling_board_screws_by_layer(
            profile_count, avg_chord, layers, a, spacing_m=placo_data.F530_SCREW_SPACING_M
        )
        totals.board_screws = sum(screw_layers)
        for layer_index, count in enumerate(screw_layers, start=1):
            if count <= 0:
                continue
            screw_length = catalogs.board_screw_length_mm(brand, thickness * layer_index)
            totals.board_screws_by_length[screw_length] = (
                totals.board_screws_by_length.get(screw_length, 0) + count
            )
        totals.board_screw_sources = (placo_data.SOURCE_F530_SCREWS,)

        profile_splices = selected_orientation.profile_splices if selected_orientation else 0
        if selected_orientation is not None and selected_orientation.union_pieces > 0:
            totals.extra_lines.append(
                _ceiling_union_line(
                    brand,
                    "f530",
                    selected_orientation.union_pieces,
                    f530_spec.stock_length_m,
                )
            )

        hanger_sources = (catalogs.hanger_source(brand, "f530"),)
        totals.extra_lines.append(
            _unit_line(
                f"cuelgue_{brand.value}_f530",
                catalogs.hanger_name(brand, "f530"),
                "Cuelgues",
                hanger_count,
                a.fixing_waste,
                Origin.DERIVED,
                hanger_sources,
                (
                    f"Desperdicio de cuelgues {a.fixing_waste * 100:g} % (supuesto).",
                    "Solo la horquilla; la varilla roscada M6 y el anclaje al forjado van en partidas separadas.",
                ),
                "Cuelgues repartidos según separación máxima del manual (p. 118-120).",
            )
        )
        totals.extra_lines.append(
            _rod_line(
                brand,
                "f530",
                hanger_count,
                a,
                config,
                hanger_sources,
                notes="Una varilla por cuelgue; longitud según bajada del techo y anclaje al forjado.",
            )
        )
        totals.extra_lines.append(
            _unit_line(
                f"anclaje_techo_{brand.value}",
                catalogs.ceiling_anchor_name(brand),
                "Fijaciones",
                hanger_count,
                a.fixing_waste,
                Origin.DERIVED,
                (placo_data.SOURCE_F530_SPACING,),
                (
                    f"Desperdicio de anclajes {a.fixing_waste * 100:g} % (supuesto).",
                    "Un taco de expansión por cuelgue (manual p. 118).",
                ),
                "Cada varilla M6 necesita un anclaje al forjado (p. 118).",
            )
        )
        if angular_fixings:
            totals.extra_lines.append(
                _unit_line(
                    f"fijacion_angular_techo_{brand.value}",
                    catalogs.angular_fixing_name(),
                    "Fijaciones",
                    angular_fixings,
                    a.fixing_waste,
                    Origin.DERIVED,
                    (placo_data.SOURCE_F530_SPACING,),
                    (
                        f"Fijaciones cada {a.angular_fixing_spacing_m * 100:g} cm (según manual) + 5 % de desperdicio (supuesto).",
                    ),
                    "Angular CR2 fijado al paramento (p. 120).",
                )
            )
        if config.insulation:
            totals.insulation_area_m2 += area

        layout = CeilingLayout(
            board_columns=panels[0].columns if panels else (),
            board_rows=panels[0].rows if panels else (),
            primary_positions=tuple(profile_lines),
            hanger_points=tuple(hanger_points),
            layers=panels,
            outline=outline,
            profile_axis=profile_axis,
        )
        orientation_note = (
            f" {selected_orientation.label}; {profile_splices} empalme(s)."
            if selected_orientation is not None
            else ""
        )
        result = CeilingResult(
            kind=config.kind,
            length=length,
            width=width,
            area=area,
            modulation_m=mod,
            hanger_spacing_m=hanger_spacing,
            boards_per_face=layers,
            board_thickness_mm=thickness,
            board_length_m=board_length,
            layout=layout,
            note=f"Techo continuo con perfiles F-530 suspendidos.{orientation_note}",
            shape=shape,
            orientations=orientation_options,
            profile_splices=profile_splices,
        )
        return result, totals

    if brand is Manufacturer.PLACO and config.kind is CeilingType.REGISTRABLE_600:
        # Coeficientes directos del Manual Placo p. 111 (modulación tipo A).
        for prof_key, (coef, unit_coef, _label) in placo_data.QUICKLOCK_A_COEFFICIENTS.items():
            if prof_key == "ql_cuelgue":
                continue
            spec = catalogs.profile_spec(brand, prof_key)
            total_m = area * coef
            bars = ceil_qty(total_m / spec.stock_length_m) if total_m > EPS else 0
            waste = max(0.0, (bars * spec.stock_length_m - total_m) / total_m) if total_m > EPS else 0.0
            if bars:
                totals.extra_lines.append(
                    MaterialLine(
                        key=f"perfil_{brand.value}_{prof_key}",
                        name=spec.name,
                        category="Perfiles",
                        unit="m",
                        theoretical=total_m,
                        waste_pct=waste,
                        purchase_qty=bars,
                        purchase_unit=f"barras de {spec.stock_length_m:g} m",
                        origin=Origin.MANUAL,
                        sources=(placo_data.SOURCE_QUICKLOCK_COEFFS, spec.source),
                        assumptions=(),
                        notes=f"Coeficiente manual: {coef:g} {unit_coef} (p. 111).",
                        scope="Techo",
                    )
                )

        coef_hanger = placo_data.QUICKLOCK_A_COEFFICIENTS["ql_cuelgue"][0]
        hanger_theoretical = area * coef_hanger
        total_hangers = ceil_qty(hanger_theoretical)
        totals.extra_lines.append(
            MaterialLine(
                key=f"cuelgue_{brand.value}_ql",
                name=catalogs.hanger_name(brand, "ql"),
                category="Cuelgues",
                unit="ud",
                theoretical=hanger_theoretical,
                waste_pct=0.0,
                purchase_qty=total_hangers,
                purchase_unit="ud",
                origin=Origin.MANUAL,
                sources=(placo_data.SOURCE_QUICKLOCK_COEFFS, catalogs.hanger_source(brand, "ql")),
                assumptions=(),
                notes="Coeficiente manual: m² × 0,83 ud/m² (p. 111).",
                scope="Techo",
            )
        )
        totals.extra_lines.append(
            _rod_line(
                brand,
                "ql",
                hanger_theoretical,
                a,
                config,
                (placo_data.SOURCE_QUICKLOCK_COEFFS, catalogs.hanger_source(brand, "ql")),
                notes="Una varilla por pieza de cuelgue; longitud según bajada del techo y anclaje al forjado.",
            )
        )
        totals.extra_lines.append(
            _unit_line(
                f"anclaje_techo_{brand.value}",
                catalogs.ceiling_anchor_name(brand),
                "Fijaciones",
                total_hangers,
                a.fixing_waste,
                Origin.DERIVED,
                (placo_data.SOURCE_QUICKLOCK_COEFFS,),
                (
                    f"Desperdicio de anclajes {a.fixing_waste * 100:g} % (supuesto).",
                    "Un taco de expansión M6 por pieza de cuelgue; derivado del número de cuelgues.",
                ),
                "Derivado del número de piezas de cuelgue.",
            )
        )

        angular_fixings = _angular_pieces_and_fixings(
            totals.profile_pieces, "ql_angular", length, width, a, side_lengths
        )
        if angular_fixings:
            totals.extra_lines.append(
                _unit_line(
                    f"fijacion_angular_techo_{brand.value}",
                    catalogs.angular_fixing_name(),
                    "Fijaciones",
                    angular_fixings,
                    a.fixing_waste,
                    Origin.DERIVED,
                    (placo_data.SOURCE_QUICKLOCK_ANGLES,),
                    (
                        f"Fijaciones cada {a.angular_fixing_spacing_m * 100:g} cm (manual p. 104) + 5 % de desperdicio (supuesto).",
                    ),
                    "Angular perimetral del techo registrable.",
                )
            )

        tile_line = _tiles_line(
            brand, area, length, width, placo_data.SOURCE_QUICKLOCK_CEILING, PLACO_TILE_M, outline=outline
        )
        if tile_line:
            totals.extra_lines.append(tile_line)

        nx = max(1, math.ceil(length / PLACO_TILE_M - EPS))
        ny = max(1, math.ceil(width / PLACO_TILE_M - EPS))
        primary = geometry.line_positions(width, 1.2)
        secondary = geometry.line_positions(length, 0.6)
        hanger_points: list[tuple[float, float]] = []
        for y in primary:
            for x in geometry.hanger_positions(length, 1.2, 0.3):
                hanger_points.append((x, y))
        if config.insulation:
            totals.insulation_area_m2 += area

        layout = CeilingLayout(
            board_columns=geometry.fit_columns(length, PLACO_TILE_M),
            board_rows=geometry.fit_columns(width, PLACO_TILE_M),
            primary_positions=tuple(primary),
            secondary_positions=tuple(secondary),
            hanger_points=tuple(hanger_points),
            tile_grid=(nx, ny),
            outline=outline,
        )
        result = CeilingResult(
            kind=config.kind,
            length=length,
            width=width,
            area=area,
            modulation_m=None,
            hanger_spacing_m=None,
            boards_per_face=layers,
            board_thickness_mm=thickness,
            board_length_m=board_length,
            layout=layout,
            note="Techo registrable Quick-Lock® tipo A; cantidades por coeficientes del manual (p. 111).",
            shape=shape,
        )
        return result, totals

    # --------------------------------------------------------------- Pladur
    if brand is Manufacturer.PLADUR and config.kind is CeilingType.CONTINUO_SIMPLE:
        mod = config.modulation_m if config.modulation_m is not None else 0.4
        table_spacing, rule = pladur_data.t45_hanger_spacing(layers, thickness, mod, config.board_finish)
        if table_spacing is not None:
            hanger_spacing = table_spacing
            if config.hanger_spacing_m is not None:
                hanger_spacing = min(config.hanger_spacing_m, table_spacing)
        else:
            hanger_spacing = config.hanger_spacing_m or 1.0
        t45_spec = catalogs.profile_spec(brand, "t45")
        panels, profile_axis, orientation_options, selected_orientation = _ceiling_orientation_auto(
            outline,
            length,
            width,
            layers,
            a.board_width_m,
            board_length,
            a.min_last_board_piece_m,
            mod,
            hanger_spacing,
            a.pladur_ceiling_hanger_edge_m,
            "t45",
            t45_spec.stock_length_m,
            config.profile_orientation,
        )
        profile_lines, profile_count, hanger_points = _ceiling_profiles_for_panels(
            profile_axis,
            outline,
            length,
            width,
            mod,
            hanger_spacing,
            a.pladur_ceiling_hanger_edge_m,
            panels,
            "t45",
            totals.profile_pieces,
            "perfil T-45",
        )
        hanger_count = len(hanger_points)

        angular_fixings = _angular_pieces_and_fixings(
            totals.profile_pieces, "angular_l24", length, width, a, side_lengths
        )

        totals.board_groups[(thickness, board_length, config.board_finish)] = (
            totals.board_groups.get((thickness, board_length, config.board_finish), 0.0) + area * layers
        )
        totals.joint_length_m += sum(geometry.panel_joint_length(p, length, width) for p in panels) * joint_scale
        span_perp = width if profile_axis == "u" else length
        avg_chord = area / span_perp if span_perp > EPS else max(length, width)
        screw_layers = fasteners.ceiling_board_screws_by_layer(profile_count, avg_chord, layers, a)
        totals.board_screws = sum(screw_layers)
        for layer_index, count in enumerate(screw_layers, start=1):
            if count <= 0:
                continue
            screw_length = catalogs.board_screw_length_mm(brand, thickness * layer_index)
            totals.board_screws_by_length[screw_length] = (
                totals.board_screws_by_length.get(screw_length, 0) + count
            )
        totals.board_screw_sources = (pladur_data.SOURCE_T45,)

        profile_splices = selected_orientation.profile_splices if selected_orientation else 0
        if selected_orientation is not None and selected_orientation.union_pieces > 0:
            totals.extra_lines.append(
                _ceiling_union_line(
                    brand,
                    "t45",
                    selected_orientation.union_pieces,
                    t45_spec.stock_length_m,
                )
            )

        totals.extra_lines.append(
            _unit_line(
                f"cuelgue_{brand.value}_t45",
                catalogs.hanger_name(brand, "t45"),
                "Cuelgues",
                hanger_count,
                a.fixing_waste,
                Origin.DERIVED,
                (pladur_data.SOURCE_T45_HANGER,),
                (
                    f"Separación entre cuelgues según tabla T-45 (p. 189) y margen al muro {a.pladur_ceiling_hanger_edge_m * 100:g} cm (supuesto).",
                    "Solo la horquilla; la varilla roscada M6 y el anclaje al forjado van en partidas separadas.",
                ),
                f"Separación entre cuelgues: {hanger_spacing:g} m; modulación de perfiles: {mod * 1000:g} mm.",
            )
        )
        totals.extra_lines.append(
            _rod_line(
                brand,
                "t45",
                hanger_count,
                a,
                config,
                (pladur_data.SOURCE_T45_HANGER,),
                notes="Una varilla por cuelgue; longitud según bajada del techo y anclaje al forjado.",
            )
        )
        totals.extra_lines.append(
            _unit_line(
                f"anclaje_techo_{brand.value}",
                catalogs.ceiling_anchor_name(brand),
                "Fijaciones",
                hanger_count,
                a.fixing_waste,
                Origin.DERIVED,
                (pladur_data.SOURCE_T45_HANGER,),
                (
                    f"Desperdicio de anclajes {a.fixing_waste * 100:g} % (supuesto).",
                    "Un anclaje adecuado al soporte por cuelgue (Pladur p. 192); se propone taco de expansión M6.",
                ),
                "Derivado del número de cuelgues.",
            )
        )
        if angular_fixings:
            totals.extra_lines.append(
                _unit_line(
                    f"fijacion_angular_techo_{brand.value}",
                    catalogs.angular_fixing_name(),
                    "Fijaciones",
                    angular_fixings,
                    a.fixing_waste,
                    Origin.DERIVED,
                    (pladur_data.SOURCE_T45,),
                    (
                        f"Fijaciones cada {a.angular_fixing_spacing_m * 100:g} cm (supuesto para angular L24) + 5 % de desperdicio (supuesto).",
                    ),
                    "Angular perimetral del techo continuo.",
                )
            )
        if config.insulation:
            totals.insulation_area_m2 += area

        layout = CeilingLayout(
            board_columns=panels[0].columns if panels else (),
            board_rows=panels[0].rows if panels else (),
            primary_positions=tuple(profile_lines),
            hanger_points=tuple(hanger_points),
            layers=panels,
            outline=outline,
            profile_axis=profile_axis,
        )
        note = "Techo continuo T-45." if rule.found else f"Techo continuo T-45; combinación no admitida: {rule.note}"
        if selected_orientation is not None:
            note += f" {selected_orientation.label}; {profile_splices} empalme(s)."
        result = CeilingResult(
            kind=config.kind,
            length=length,
            width=width,
            area=area,
            modulation_m=mod,
            hanger_spacing_m=hanger_spacing,
            boards_per_face=layers,
            board_thickness_mm=thickness,
            board_length_m=board_length,
            layout=layout,
            note=note,
            shape=shape,
            orientations=orientation_options,
            profile_splices=profile_splices,
        )
        return result, totals

    # Pladur registrable (TR) o cualquier combinación no contemplada
    if brand is Manufacturer.PLADUR and config.kind is CeilingType.REGISTRABLE_600:
        primary_lines: list[float] = []
        primary_segments: list[tuple[float, float, float]] = []
        for y in geometry.line_positions(width, pladur_data.TR_PRIMARY_MODULATION_M):
            chord = geometry.polygon_chord_x(outline, y)
            if not chord:
                continue
            x0, x1 = chord
            if x1 - x0 <= EPS:
                continue
            primary_lines.append(y)
            primary_segments.append((x0, x1, y))
            _add_piece(totals.profile_pieces, "tr_primario", x1 - x0, "primario TR")

        secondary_lines: list[float] = []
        for x in geometry.line_positions(length, pladur_data.TR_SECONDARY_MODULATION_M):
            chord_y = geometry.polygon_chord_y(outline, x)
            if not chord_y:
                continue
            y0, y1 = chord_y
            seg_len = y1 - y0
            if seg_len <= EPS:
                continue
            secondary_lines.append(x)
            for seg in geometry.fit_columns(seg_len, 1.2, 0.3):
                _add_piece(totals.profile_pieces, "tr_secundario_1200", seg, "secundario TR")

        hanger_points: list[tuple[float, float]] = []
        for x0, x1, y in primary_segments:
            for x in geometry.hanger_positions(
                x1 - x0, pladur_data.TR_HANGER_SPACING_M, a.pladur_ceiling_hanger_edge_m
            ):
                hanger_points.append((x0 + x, y))
        hanger_count = len(hanger_points)

        angular_fixings = _angular_pieces_and_fixings(
            totals.profile_pieces, "tr_angular", length, width, a, side_lengths
        )

        cross_count = len(primary_lines) * len(secondary_lines)
        if cross_count:
            totals.extra_lines.append(
                _unit_line(
                    f"union_techo_{brand.value}",
                    "Pieza de unión/cruce de perfiles TR",
                    "Accesorios",
                    cross_count,
                    a.fixing_waste,
                    Origin.ASSUMPTION,
                    (pladur_data.SOURCE_TR_SPACING,),
                    (
                        "Se asume una pieza de unión por cada cruce entre perfil primario y secundario; desperdicio 5 % supuesto.",
                    ),
                    "Conteo derivado de los cruces de la rejilla TR.",
                )
            )

        totals.extra_lines.append(
            _unit_line(
                f"cuelgue_{brand.value}_tr",
                catalogs.hanger_name(brand, "tr"),
                "Cuelgues",
                hanger_count,
                a.fixing_waste,
                Origin.DERIVED,
                (pladur_data.SOURCE_TR_SPACING,),
                (
                    f"Separación entre cuelgues {pladur_data.TR_HANGER_SPACING_M:g} m (p. 245); margen al muro {a.pladur_ceiling_hanger_edge_m * 100:g} cm (supuesto).",
                    "Solo la pieza de cuelgue; la varilla roscada M6 y el anclaje al forjado van en partidas separadas.",
                ),
                "Cuelgues repartidos sobre los perfiles primarios.",
            )
        )
        totals.extra_lines.append(
            _rod_line(
                brand,
                "tr",
                hanger_count,
                a,
                config,
                (pladur_data.SOURCE_TR_SPACING,),
                notes="Una varilla por pieza de cuelgue; longitud según bajada del techo y anclaje al forjado.",
            )
        )
        totals.extra_lines.append(
            _unit_line(
                f"anclaje_techo_{brand.value}",
                catalogs.ceiling_anchor_name(brand),
                "Fijaciones",
                hanger_count,
                a.fixing_waste,
                Origin.DERIVED,
                (pladur_data.SOURCE_TR_SPACING,),
                (
                    f"Desperdicio de anclajes {a.fixing_waste * 100:g} % (supuesto).",
                    "Un anclaje adecuado al soporte por cuelgue (Pladur p. 192); se propone taco de expansión M6.",
                ),
                "Derivado del número de cuelgues.",
            )
        )
        if angular_fixings:
            totals.extra_lines.append(
                _unit_line(
                    f"fijacion_angular_techo_{brand.value}",
                    catalogs.angular_fixing_name(),
                    "Fijaciones",
                    angular_fixings,
                    a.fixing_waste,
                    Origin.DERIVED,
                    (pladur_data.SOURCE_TR,),
                    (
                        f"Fijaciones cada {a.angular_fixing_spacing_m * 100:g} cm (supuesto para angular TR 3000) + 5 % de desperdicio (supuesto).",
                    ),
                    "Angular perimetral del techo registrable.",
                )
            )

        tile_line = _tiles_line(
            brand, area, length, width, pladur_data.SOURCE_TR, PLADUR_TILE_M, outline=outline
        )
        if tile_line:
            totals.extra_lines.append(tile_line)
        if config.insulation:
            totals.insulation_area_m2 += area

        nx = max(1, math.ceil(length / PLADUR_TILE_M - EPS))
        ny = max(1, math.ceil(width / PLADUR_TILE_M - EPS))
        layout = CeilingLayout(
            board_columns=geometry.fit_columns(length, PLADUR_TILE_M),
            board_rows=geometry.fit_columns(width, PLADUR_TILE_M),
            primary_positions=tuple(primary_lines),
            secondary_positions=tuple(secondary_lines),
            hanger_points=tuple(hanger_points),
            tile_grid=(nx, ny),
            outline=outline,
        )
        result = CeilingResult(
            kind=config.kind,
            length=length,
            width=width,
            area=area,
            modulation_m=pladur_data.TR_PRIMARY_MODULATION_M,
            hanger_spacing_m=pladur_data.TR_HANGER_SPACING_M,
            boards_per_face=layers,
            board_thickness_mm=thickness,
            board_length_m=board_length,
            layout=layout,
            note="Techo registrable TR: primario 1,20 m, secundario 0,60 m (p. 245).",
            shape=shape,
        )
        return result, totals

    # Combinación no contemplada (no debería ocurrir con los datos de la UI).
    layout = CeilingLayout(
        board_columns=geometry.fit_columns(length, a.board_width_m),
        board_rows=geometry.fit_columns(width, a.board_width_m),
        primary_positions=(),
        outline=outline,
    )
    result = CeilingResult(
        kind=config.kind,
        length=length,
        width=width,
        area=area,
        modulation_m=None,
        hanger_spacing_m=None,
        boards_per_face=layers,
        board_thickness_mm=thickness,
        board_length_m=board_length,
        layout=layout,
        note="Sistema de techo no contemplado para este fabricante.",
        shape=shape,
    )
    return result, totals


# ---------------------------------------------------------------------------
# Construcción de partidas
# ---------------------------------------------------------------------------


def _profile_line(
    brand: Manufacturer,
    key: str,
    pieces: list[CutPiece],
    scope: str,
) -> MaterialLine | None:
    if not pieces:
        return None
    spec = catalogs.profile_spec(brand, key)
    plan = bin_pack_cut_plan(pieces, spec.stock_length_m)
    if plan.bars == 0:
        return None
    assumptions: list[str] = []
    if spec.stock_assumption:
        assumptions.append(f"Longitud de barra {spec.stock_length_m:g} m (supuesto editable; confirmar catálogo comercial).")
    if plan.splices:
        assumptions.append(f"Incluye {plan.splices} empalmes de pieza por longitud de barra.")
    return MaterialLine(
        key=f"perfil_{brand.value}_{key}",
        name=spec.name,
        category="Perfiles",
        unit="m",
        theoretical=plan.theoretical_length_m,
        waste_pct=plan.waste_pct,
        purchase_qty=plan.bars,
        purchase_unit=f"barras de {spec.stock_length_m:g} m",
        origin=Origin.DERIVED,
        sources=(spec.source,),
        assumptions=tuple(assumptions),
        notes=f"Despiece: {len(plan.pieces)} piezas; {plan.bars} barras.",
        scope=scope,
    )


def _board_lines(
    brand: Manufacturer,
    groups: dict[tuple[float, float, str], float],
    assumptions: Assumptions,
) -> list[MaterialLine]:
    lines: list[MaterialLine] = []
    for (thickness, length, finish), area in sorted(groups.items()):
        if area <= EPS or length <= EPS:
            continue
        board_area = assumptions.board_width_m * length
        count = boards_needed(area, board_area, assumptions.board_waste)
        name = catalogs.board_name(brand, thickness)
        if finish and finish.lower() != "estandar":
            name += f" ({finish})"
        key = f"placa_{brand.value}_{thickness:g}_{length:g}_{finish}".replace(".", "_")
        lines.append(
            MaterialLine(
                key=key,
                name=name,
                category="Placas",
                unit="m²",
                theoretical=area,
                waste_pct=assumptions.board_waste,
                purchase_qty=count,
                purchase_unit=f"placas {assumptions.board_width_m:g}×{length:g} m",
                origin=Origin.DERIVED,
                sources=(catalogs.board_source(brand),),
                assumptions=(
                    f"Desperdicio de placas {assumptions.board_waste * 100:g} % (supuesto editable).",
                    f"Formato de placa {assumptions.board_width_m:g}×{length:g} m (supuesto si el manual no fija la longitud comercial).",
                ),
                notes=f"Superficie neta revestida: {area:.2f} m²; {count} placas.",
                scope="Paredes y techo",
            )
        )
    return lines


def _build_lines(
    brand: Manufacturer,
    room: RoomInput,
    walls_totals: _WallTotals,
    ceiling_totals: _CeilingTotals,
    ceiling_result: CeilingResult,
    wall_results: list[WallResult],
) -> list[MaterialLine]:
    from ..data import placo as placo_data
    from ..data import pladur as pladur_data

    a = room.assumptions
    lines: list[MaterialLine] = []

    # Placas
    board_groups = dict(walls_totals.board_groups)
    for key, area in ceiling_totals.board_groups.items():
        board_groups[key] = board_groups.get(key, 0.0) + area
    lines.extend(_board_lines(brand, board_groups, a))

    # Perfiles de paredes y techos con despiece común
    all_profiles: dict[str, list[CutPiece]] = {}
    for store in (walls_totals.profile_pieces, ceiling_totals.profile_pieces):
        for key, pieces in store.items():
            all_profiles.setdefault(key, []).extend(pieces)
    for key, pieces in all_profiles.items():
        scope = "Paredes" if key.startswith(("canal_", "montante_")) else "Techo"
        line = _profile_line(brand, key, pieces, scope)
        if line:
            lines.append(line)

    # Pasta y cinta de juntas
    joint_total = walls_totals.joint_length_m + ceiling_totals.joint_length_m
    if joint_total > EPS:
        need = compound_need(joint_total, a)
        paste_source = placo_data.SOURCE_PASTES if brand is Manufacturer.PLACO else pladur_data.SOURCE_PASTES
        lines.append(
            MaterialLine(
                key=f"pasta_juntas_{brand.value}",
                name="Pasta para juntas",
                category="Pastas y cintas",
                unit="kg",
                theoretical=need.compound_kg,
                waste_pct=0.0,
                purchase_qty=need.compound_sacks,
                purchase_unit=f"sacos de {a.joint_compound_sack_kg:g} kg",
                origin=Origin.ASSUMPTION,
                sources=(paste_source,),
                assumptions=(
                    f"Rendimiento de pasta {a.joint_compound_kg_per_m:g} kg/m de junta (supuesto editable).",
                    f"Presentación en sacos de {a.joint_compound_sack_kg:g} kg (supuesto; Placo p. 25 indica 10/25 kg).",
                ),
                notes=f"Longitud de junta tratada: {need.joint_length_m:.1f} m.",
                scope="Paredes y techo",
            )
        )
        tape_sources = (placo_data.SOURCE_TAPES,) if brand is Manufacturer.PLACO else (pladur("30", "Cintas"),)
        lines.append(
            MaterialLine(
                key=f"cinta_juntas_{brand.value}",
                name="Cinta de juntas",
                category="Pastas y cintas",
                unit="m",
                theoretical=need.tape_length_m,
                waste_pct=0.0,
                purchase_qty=need.tape_rolls,
                purchase_unit=f"rollos de {a.tape_roll_length_m:g} m",
                origin=Origin.ASSUMPTION,
                sources=tape_sources,
                assumptions=(
                    f"Solape de cinta {a.tape_overlap_factor:g} (5 % aprox., supuesto).",
                    f"Rollo de {a.tape_roll_length_m:g} m (Placo p. 35; para Pladur se asume el mismo formato).",
                ),
                notes=f"Longitud de junta: {need.joint_length_m:.1f} m.",
                scope="Paredes y techo",
            )
        )

    # Banda estanca
    if walls_totals.seal_band_m > EPS:
        sello_source = placo_data.SOURCE_TAPES if brand is Manufacturer.PLACO else pladur("30–31", "Cintas y banda estanca")
        rolls = rolls_for_length(walls_totals.seal_band_m, a.seal_band_roll_length_m)
        lines.append(
            MaterialLine(
                key=f"banda_estanca_{brand.value}",
                name="Banda estanca",
                category="Cintas y estanqueidad",
                unit="m",
                theoretical=walls_totals.seal_band_m,
                waste_pct=0.0,
                purchase_qty=rolls,
                purchase_unit=f"rollos de {a.seal_band_roll_length_m:g} m",
                origin=Origin.DERIVED,
                sources=(sello_source,),
                assumptions=(
                    f"Rollo de {a.seal_band_roll_length_m:g} m (supuesto editable).",
                    "Longitud: canales perimetrales + montantes de extremo (derivado).",
                ),
                notes="Colocada en el alma de canales y montantes que tocan soporte.",
                scope="Paredes",
            )
        )

    # Tornillos placa-perfil (paredes + techo continuo), por longitud exacta.
    board_screws_by_length: dict[float, int] = dict(walls_totals.board_screws_by_length)
    for length_mm, count in ceiling_totals.board_screws_by_length.items():
        board_screws_by_length[length_mm] = board_screws_by_length.get(length_mm, 0) + count
    if board_screws_by_length:
        screw_sources = tuple(
            dict.fromkeys((*walls_totals.board_screw_sources, *ceiling_totals.board_screw_sources))
        )
        for length_mm in sorted(board_screws_by_length):
            count = board_screws_by_length[length_mm]
            if count <= 0:
                continue
            lines.append(
                MaterialLine(
                    key=f"tornillo_placa_{brand.value}_{length_mm:g}",
                    name=catalogs.board_screw_name(brand, length_mm),
                    category="Tornillería",
                    unit="ud",
                    theoretical=float(count),
                    waste_pct=a.fixing_waste,
                    purchase_qty=ceil_qty(count * (1 + a.fixing_waste)),
                    purchase_unit="ud",
                    origin=Origin.DERIVED,
                    sources=screw_sources
                    or (placo_data.SOURCE_BOARD_SCREWS if brand is Manufacturer.PLACO else pladur_data.SOURCE_BOARD_INSTALL,),
                    assumptions=(
                        f"Longitud de tornillo = espesor total de placa + 10 mm, eligiendo la medida comercial "
                        f"inmediatamente superior ({length_mm:g} mm); regla del manual (Placo p. 50; Pladur p. 192).",
                        f"Desperdicio de tornillería {a.fixing_waste * 100:g} % (supuesto).",
                        f"Separación de tornillos en pared: {a.wall_screw_spacing_m:g} m (Placo p. 70: 0,70 m primera placa / ~0,25 m placa vista; para Pladur, supuesto).",
                        f"Separación de tornillos en techo: {a.ceiling_screw_spacing_m:g} m (Placo p. 124; para Pladur, supuesto).",
                    ),
                    notes="Reparto por capa/cara según espesor acumulado de placa.",
                    scope="Paredes y techo",
                )
            )

    # Tornillos metal-metal
    if walls_totals.metal_screws > 0:
        metal_src = (
            placo_data.SOURCE_OPENINGS if brand is Manufacturer.PLACO else pladur_data.SOURCE_OPENINGS
        )
        lines.append(
            MaterialLine(
                key=f"tornillo_metal_{brand.value}",
                name=catalogs.metal_screw_name(brand),
                category="Tornillería",
                unit="ud",
                theoretical=walls_totals.metal_screws,
                waste_pct=a.fixing_waste,
                purchase_qty=ceil_qty(walls_totals.metal_screws * (1 + a.fixing_waste)),
                purchase_unit="ud",
                origin=Origin.DERIVED,
                sources=(metal_src,),
                assumptions=(
                    f"Desperdicio {a.fixing_waste * 100:g} % (supuesto).",
                    "Número de tornillos por unión metal-metal (supuesto de detalle).",
                ),
                notes="Uniones de arranque/encuentro y refuerzos de huecos.",
                scope="Paredes",
            )
        )

    # Fijaciones de canales al soporte
    if walls_totals.wall_anchors > 0:
        lines.append(
            MaterialLine(
                key=f"anclajes_paredes_{brand.value}",
                name=catalogs.anchor_name(brand),
                category="Fijaciones",
                unit="ud",
                theoretical=walls_totals.wall_anchors,
                waste_pct=a.fixing_waste,
                purchase_qty=ceil_qty(walls_totals.wall_anchors * (1 + a.fixing_waste)),
                purchase_unit="ud",
                origin=Origin.DERIVED,
                sources=(catalogs.anchor_source(brand),),
                assumptions=(
                    f"Desperdicio {a.fixing_waste * 100:g} % (supuesto).",
                    f"Regla de anclajes: {a.profile_anchor_spacing_m * 1000:g} mm, primero a {a.profile_anchor_first_m * 10:g} cm, mínimo {a.min_anchors_long_piece} en piezas largas / {a.min_anchors_short_piece} en cortas (manual Placo pp. 56-57; Pladur: separación 600 mm, p. 65).",
                ),
                notes="Fijaciones de canales superior e inferior.",
                scope="Paredes",
            )
        )

    # Aislamiento
    insulation_area = walls_totals.insulation_area_m2 + ceiling_totals.insulation_area_m2
    if insulation_area > EPS:
        insul_src = placo("23", "1.2 Aislamientos Isover") if brand is Manufacturer.PLACO else pladur("80–90", "Lana mineral en sistemas")
        lines.append(
            MaterialLine(
                key=f"aislamiento_{brand.value}",
                name="Lana mineral (aislamiento)",
                category="Aislamiento",
                unit="m²",
                theoretical=insulation_area,
                waste_pct=a.board_waste,
                purchase_qty=ceil_qty(insulation_area * (1 + a.board_waste)),
                purchase_unit="m²",
                origin=Origin.DERIVED,
                sources=(insul_src,),
                assumptions=(f"Desperdicio de aislamiento {a.board_waste * 100:g} % (supuesto).",),
                notes="Superficie de cámara a rellenar.",
                scope="Paredes y techo",
            )
        )

    # Partidas propias del techo
    lines.extend(ceiling_totals.extra_lines)

    return merge_material_lines(lines)


# ---------------------------------------------------------------------------
# API pública
# ---------------------------------------------------------------------------


def calculate_brand(room: RoomInput, brand: Manufacturer) -> BrandResult:
    if brand not in (Manufacturer.PLACO, Manufacturer.PLADUR):
        raise ValueError("calculate_brand requiere Placo o Pladur; usa calculate() para Indiferente")
    shape = geometry.room_shape_from_walls(
        room.wall_length(WallPosition.FRONT),
        room.wall_length(WallPosition.RIGHT),
        room.wall_length(WallPosition.BACK),
        room.wall_length(WallPosition.LEFT),
    )
    walls: list[WallResult] = []
    wall_totals = _WallTotals()
    if room.model.include_walls:
        walls, wall_totals = _compute_walls(room, brand)

    ceiling_result: CeilingResult | None = None
    ceiling_totals = _CeilingTotals()
    if room.model.include_ceiling:
        ceiling_result, ceiling_totals = _compute_ceiling(room, brand, shape)

    lines = _build_lines(brand, room, wall_totals, ceiling_totals, ceiling_result, walls)
    from .verify import run_verification

    checks = run_verification(room, brand, walls, ceiling_result, lines)
    assumptions_used = tuple(dict.fromkeys(assumption for line in lines for assumption in line.assumptions))
    walls_area = sum(w.net_area * w.faces for w in walls)
    ceiling_area = ceiling_result.area if ceiling_result is not None else 0.0
    areas = {
        "paredes_m2": walls_area,
        "techo_m2": ceiling_area,
        "total_m2": walls_area + ceiling_area,
    }
    return BrandResult(
        brand=brand,
        walls=tuple(walls),
        ceiling=ceiling_result,
        lines=tuple(lines),
        checks=tuple(checks),
        assumptions_used=assumptions_used,
        areas=areas,
        shape=shape,
    )


def calculate(room: RoomInput) -> list[BrandResult]:
    """Calcula según la marca seleccionada.

    ``Indiferente`` devuelve dos resultados independientes (Placo y Pladur),
    cada uno con su propio manual, sin mezclar productos.
    """

    if room.brand is Manufacturer.PLACO:
        return [calculate_brand(room, Manufacturer.PLACO)]
    if room.brand is Manufacturer.PLADUR:
        return [calculate_brand(room, Manufacturer.PLADUR)]
    return [calculate_brand(room, Manufacturer.PLACO), calculate_brand(room, Manufacturer.PLADUR)]
