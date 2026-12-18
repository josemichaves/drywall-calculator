"""Comprobaciones de la instalación calculada contra las reglas del manual."""

from __future__ import annotations

from . import geometry
from .models import (
    CeilingResult,
    CeilingType,
    IssueLevel,
    Manufacturer,
    MaterialLine,
    OpeningKind,
    Origin,
    RoomInput,
    VerificationIssue,
    WallPosition,
    WallResult,
    WallSolution,
    min_ceiling_drop_cm,
)
from .sources import placo, pladur

EPS = 1e-9


def _overlap_area(a: geometry.OpeningRect, b: geometry.OpeningRect) -> float:
    x1 = max(a.x, b.x)
    y1 = max(a.y, b.y)
    x2 = min(a.x + a.width, b.x + b.width)
    y2 = min(a.y + a.height, b.y + b.height)
    return max(0.0, x2 - x1) * max(0.0, y2 - y1)


def _wall_height_rule(room: RoomInput, brand: Manufacturer, wall: WallResult):
    from ..data import placo as placo_data
    from ..data import pladur as pladur_data

    config = wall.config
    if brand is Manufacturer.PLACO:
        return placo_data.wall_height_rule(
            wall.solution,
            wall.profile,
            config.structure,
            wall.modulation_m,
            wall.boards_per_face,
            wall.board_thickness_mm,
            config.braced,
        )
    return pladur_data.wall_height_rule(
        wall.solution,
        wall.profile,
        config.structure,
        wall.modulation_m,
        wall.boards_per_face,
        wall.board_thickness_mm,
        config.braced,
    )


def _check_room_geometry(room: RoomInput) -> list[VerificationIssue]:
    issues: list[VerificationIssue] = []
    for position in WallPosition:
        length, height = room.wall_dimensions(position)
        if length <= EPS:
            issues.append(
                VerificationIssue(
                    IssueLevel.ERROR,
                    "Geometría",
                    f"Largo no válido en {position.label.lower()}",
                    f"El largo debe ser mayor que cero (recibido {length}).",
                )
            )
        if room.model.include_walls and height <= EPS:
            issues.append(
                VerificationIssue(
                    IssueLevel.ERROR,
                    "Geometría",
                    f"Alto no válido en {position.label.lower()}",
                    f"El alto debe ser mayor que cero (recibido {height}).",
                )
            )
    ceiling_length, ceiling_width = room.ceiling_dimensions()
    shape = geometry.room_shape_from_walls(
        room.wall_length(WallPosition.FRONT),
        room.wall_length(WallPosition.RIGHT),
        room.wall_length(WallPosition.BACK),
        room.wall_length(WallPosition.LEFT),
    )
    if room.model.include_ceiling and (ceiling_length <= EPS or ceiling_width <= EPS):
        issues.append(
            VerificationIssue(
                IssueLevel.ERROR,
                "Geometría",
                "Medidas del techo no válidas",
                "El techo se deduce de las paredes y alguna de sus medidas no es válida.",
            )
        )
    if not issues:
        parts: list[str] = []
        if room.model.include_walls:
            dims = ", ".join(
                f"{pos.label.lower()} {length:g}×{height:g} m"
                for pos in WallPosition
                for length, height in [room.wall_dimensions(pos)]
            )
            parts.append(f"paredes: {dims}")
        if room.model.include_ceiling:
            sides = geometry.polygon_side_lengths(shape.corners)
            sides_txt = " / ".join(f"{s:.2f}" for s in sides)
            parts.append(
                f"techo con el mismo polígono que las paredes: {shape.area:.2f} m², "
                f"lados {sides_txt} m"
            )
        issues.append(
            VerificationIssue(
                IssueLevel.OK,
                "Geometría",
                f"Medidas válidas para el modelo «{room.model.label}»",
                "; ".join(parts) + ".",
            )
        )
    if not shape.valid:
        issues.append(
            VerificationIssue(
                IssueLevel.WARNING,
                "Geometría",
                "Forma de planta aproximada",
                shape.note,
            )
        )
    return issues


def _check_wall_openings(wall: WallResult) -> list[VerificationIssue]:
    issues: list[VerificationIssue] = []
    label = wall.position.label
    for opening in wall.config.openings:
        if not geometry.is_valid_opening(wall.length, wall.height, opening):
            issues.append(
                VerificationIssue(
                    IssueLevel.ERROR,
                    label,
                    f"Hueco fuera de la pared: {opening.name}",
                    f"Offset {opening.offset:g}, ancho {opening.width:g}, alféizar {opening.sill:g}, alto {opening.height:g}; "
                    f"pared {wall.length:g}×{wall.height:g} m.",
                )
            )
        if opening.kind is OpeningKind.DOOR and opening.sill > 1e-3:
            issues.append(
                VerificationIssue(
                    IssueLevel.WARNING,
                    label,
                    f"Puerta con alféizar: {opening.name}",
                    "Una puerta debe arrancar del suelo; revise la altura de alféizar.",
                )
            )
    rects = geometry.opening_rects(wall.length, wall.height, wall.config.openings)
    for a, b in (
        (rects[i], rects[j])
        for i in range(len(rects))
        for j in range(i + 1, len(rects))
    ):
        if _overlap_area(a, b) > EPS:
            issues.append(
                VerificationIssue(
                    IssueLevel.ERROR,
                    label,
                    f"Huecos solapados: {a.name} y {b.name}",
                    "Los huecos no pueden solaparse en la misma pared.",
                )
            )
    return issues


def _min_distance(a: tuple[float, ...], b: tuple[float, ...]) -> float | None:
    if not a or not b:
        return None
    return min(abs(x - y) for x in a for y in b)


def _stagger_min(board_width_m: float) -> float:
    """Mínimo exigible: 400 mm o media placa si la placa es más estrecha."""

    return min(0.4, max(0.1, board_width_m / 2.0))


def _interior_seams(seams: tuple[float, ...], total: float, edge: float = 0.4) -> tuple[float, ...]:
    """Descarta las juntas de remate pegadas a los extremos del paño."""

    return tuple(s for s in seams if s >= edge - 1e-6 and total - s >= edge - 1e-6)


def _row_band_violations(panel, label: str, min_required: float = 0.4) -> list[str]:
    """Comprueba el contrapeo entre filas consecutivas de un mismo panel."""

    row_seams_raw = geometry.panel_row_seams(panel)
    row_cols = panel.row_columns or (panel.columns,) * len(panel.rows)
    total = sum(row_cols[0]) if row_cols else 0.0
    row_seams = tuple(_interior_seams(s, total) for s in row_seams_raw)
    violations: list[str] = []
    for idx in range(len(row_seams) - 1):
        distance = _min_distance(row_seams[idx], row_seams[idx + 1])
        if distance is not None and distance < min_required - 1e-6:
            violations.append(
                f"{label}: filas {idx + 1}-{idx + 2} con juntas a {distance * 100:.0f} mm"
            )
    return violations


def _check_staggering(wall: WallResult, brand: Manufacturer, board_width_m: float = 1.2) -> list[VerificationIssue]:
    """Comprueba juntas contrapeadas ≥400 mm entre filas, capas y caras."""

    panels = wall.layout.panels
    if not panels:
        return []
    by_key = {(p.face, p.layer): p for p in panels}
    pairs: list[tuple[str, object, object]] = []
    for face in range(1, wall.faces + 1):
        for layer in range(1, wall.boards_per_face):
            if (face, layer) in by_key and (face, layer + 1) in by_key:
                pairs.append((f"capas {layer}-{layer + 1} de la cara {face}", by_key[(face, layer)], by_key[(face, layer + 1)]))
    if wall.faces >= 2:
        for layer in range(1, wall.boards_per_face + 1):
            if (1, layer) in by_key and (2, layer) in by_key:
                pairs.append((f"caras opuestas, capa {layer}", by_key[(1, layer)], by_key[(2, layer)]))

    min_required = _stagger_min(board_width_m)
    violations: list[str] = []
    # 1) Aparejo tipo ladrillo: filas consecutivas de cada cara/capa
    for panel in panels:
        violations.extend(_row_band_violations(panel, f"cara {panel.face}, capa {panel.layer}", min_required))

    # 2) Entre capas consecutivas y caras opuestas: juntas horizontales y
    #    patrón de la primera fila (juntas verticales).
    for label, pa, pb in pairs:
        total_a = sum(pa.columns) if pa.columns else 0.0
        total_b = sum(pb.columns) if pb.columns else 0.0
        for axis, sa, sb in (
            (
                "vertical",
                _interior_seams(geometry.internal_seams(pa.columns), total_a),
                _interior_seams(geometry.internal_seams(pb.columns), total_b),
            ),
            ("horizontal", geometry.internal_seams(pa.rows), geometry.internal_seams(pb.rows)),
        ):
            distance = _min_distance(sa, sb)
            if distance is not None and distance < min_required - 1e-6:
                violations.append(f"{label}, juntas {axis}s a {distance * 100:.0f} mm")

    if violations:
        source = (
            (placo("70–71, 82, 101", "Contrapeo de juntas entre filas, capas y caras"),)
            if brand is Manufacturer.PLACO
            else (pladur("74–76, 86–90, 316–317", "Contrapeo de juntas entre filas, capas y caras"),)
        )
        return [
            VerificationIssue(
                IssueLevel.ERROR,
                wall.position.label,
                "Juntas de placas coinciden (contrapeo <400 mm)",
                "; ".join(violations[:4]) + (" …" if len(violations) > 4 else ""),
                source,
            )
        ]

    source = (
        (placo("70–71, 82, 101", "Contrapeo de juntas entre filas, capas y caras"),)
        if brand is Manufacturer.PLACO
        else (pladur("74–76, 86–90, 316–317", "Contrapeo de juntas entre filas, capas y caras"),)
    )
    return [
        VerificationIssue(
            IssueLevel.OK,
            wall.position.label,
            "Juntas contrapeadas ≥400 mm entre filas, capas y caras",
            "Se comprobaron filas consecutivas de cada cara/capa (aparejo tipo ladrillo), "
            "capas consecutivas de la misma cara y caras opuestas.",
            source,
        )
    ]


def _check_wall(room: RoomInput, brand: Manufacturer, wall: WallResult) -> list[VerificationIssue]:
    issues: list[VerificationIssue] = []
    label = wall.position.label
    issues.extend(_check_wall_openings(wall))

    rule = _wall_height_rule(room, brand, wall)
    scope = label
    if not rule.found:
        issues.append(
            VerificationIssue(
                IssueLevel.ERROR,
                scope,
                "Sistema no recogido en el manual",
                rule.note or "La combinación de perfil, placas y modulación no figura en la tabla.",
                (rule.source,) if rule.source else (),
            )
        )
    elif rule.max_height is None:
        issues.append(
            VerificationIssue(
                IssueLevel.OK,
                scope,
                "Altura sin límite con arriostramiento",
                rule.note or "El manual permite altura libre con arriostramiento.",
                (rule.source,) if rule.source else (),
            )
        )
    elif wall.height <= rule.max_height + EPS:
        issues.append(
            VerificationIssue(
                IssueLevel.OK,
                scope,
                "Altura dentro del máximo del manual",
                f"Alto {wall.height:.2f} m ≤ máximo {rule.max_height:.2f} m "
                f"(perfil {wall.profile}, modulación {wall.modulation_m * 1000:g} mm, "
                f"{wall.boards_per_face} placa(s) de {wall.board_thickness_mm:g} mm)."
                + (f" {rule.note}" if rule.note else ""),
                (rule.source,) if rule.source else (),
            )
        )
    else:
        issues.append(
            VerificationIssue(
                IssueLevel.ERROR,
                scope,
                "Altura supera el máximo del manual",
                f"Alto {wall.height:.2f} m > máximo {rule.max_height:.2f} m "
                f"(perfil {wall.profile}, modulación {wall.modulation_m * 1000:g} mm, "
                f"{wall.boards_per_face} placa(s) de {wall.board_thickness_mm:g} mm). "
                "Aumente perfil, reduzca modulación, añada placa o arriostre la estructura."
                + (f" {rule.note}" if rule.note else ""),
                (rule.source,) if rule.source else (),
            )
        )

    if wall.modulation_m > 0.6 + EPS:
        issues.append(
            VerificationIssue(
                IssueLevel.ERROR,
                scope,
                "Separación entre montantes superior a 600 mm",
                f"Modulación indicada: {wall.modulation_m * 1000:g} mm. "
                "El máximo general es 600 mm y submúltiplo del ancho de placa.",
                (placo("56", "3.1.1 Distancia entre ejes de montantes"),) if brand is Manufacturer.PLACO else (),
            )
        )

    if wall.net_area <= EPS:
        issues.append(
            VerificationIssue(
                IssueLevel.WARNING,
                scope,
                "Superficie neta nula",
                "Los huecos cubren toda la pared; no hay placa que instalar.",
            )
        )
    issues.extend(_check_staggering(wall, brand, room.assumptions.board_width_m))
    return issues


def _check_ceiling_support(ceiling: CeilingResult, brand: Manufacturer) -> list[VerificationIssue]:
    """Las testas (bordes transversales) de placa deben caer sobre un perfil."""

    if ceiling.kind is not CeilingType.CONTINUO_SIMPLE:
        return []
    layers = list(ceiling.layout.layers)
    if not layers:
        return []
    axis = getattr(ceiling.layout, "profile_axis", "u")
    profiles = tuple(ceiling.layout.primary_positions)
    if not profiles:
        return [
            VerificationIssue(
                IssueLevel.WARNING,
                "Techo",
                "Sin perfiles para comprobar el apoyo de las placas",
                "El techo continuo no tiene perfiles definidos.",
            )
        ]
    missing_cells: list[str] = []
    for panel in layers:
        if axis == "u":
            seams = geometry.internal_seams(panel.rows)
        else:
            seam_set: set[float] = set()
            row_cols = panel.row_columns or (panel.columns,) * len(panel.rows)
            for cols in row_cols:
                seam_set.update(geometry.internal_seams(cols))
            seams = tuple(sorted(seam_set))
        for seam in seams:
            if not any(abs(seam - prof) < 1e-3 for prof in profiles):
                missing_cells.append(f"capa {panel.layer}, junta a {seam * 1000:.0f} mm")
                break
    source = (
        (placo("122", "Bordes transversales de placa (testas) coinciden con perfil"),)
        if brand is Manufacturer.PLACO
        else (pladur("184", "Placas transversales a la estructura"),)
    )
    if missing_cells:
        return [
            VerificationIssue(
                IssueLevel.ERROR,
                "Techo",
                "Juntas de placa del techo sin perfil de apoyo",
                "; ".join(missing_cells[:4]) + " — se añade perfil en la junta o se ajusta la orientación.",
                source,
            )
        ]
    return [
        VerificationIssue(
            IssueLevel.OK,
            "Techo",
            "Juntas de placa del techo apoyadas sobre perfiles",
            "Todas las juntas transversales (testas) coinciden con un perfil de la estructura.",
            source,
        )
    ]


def _check_ceiling_staggering(
    ceiling: CeilingResult,
    brand: Manufacturer,
    board_width_m: float = 1.2,
) -> list[VerificationIssue]:
    """Comprueba el contrapeo mínimo entre filas y entre capas del techo."""

    if ceiling.kind is not CeilingType.CONTINUO_SIMPLE:
        return []
    layers = list(ceiling.layout.layers)
    if not layers:
        return []
    min_required = _stagger_min(board_width_m)
    violations: list[str] = []
    # 1) Aparejo tipo ladrillo entre filas de cada capa
    for panel in layers:
        violations.extend(_row_band_violations(panel, f"capa {panel.layer}", min_required))

    # 2) Entre capas consecutivas: juntas horizontales y patrón de primera fila
    for layer in range(1, len(layers)):
        pa, pb = layers[layer - 1], layers[layer]
        total_a = sum(pa.columns) if pa.columns else 0.0
        total_b = sum(pb.columns) if pb.columns else 0.0
        for axis, sa, sb in (
            (
                "vertical",
                _interior_seams(geometry.internal_seams(pa.columns), total_a),
                _interior_seams(geometry.internal_seams(pb.columns), total_b),
            ),
            ("horizontal", geometry.internal_seams(pa.rows), geometry.internal_seams(pb.rows)),
        ):
            distance = _min_distance(sa, sb)
            if distance is not None and distance < min_required - 1e-6:
                violations.append(
                    f"capas {pa.layer}-{pb.layer}, juntas {axis}s a {distance * 100:.0f} mm"
                )

    source = (
        (placo("82, 124", "Contrapeo de juntas entre filas y capas de techo"),)
        if brand is Manufacturer.PLACO
        else (pladur("74–76, 184–188, 205, 318", "Contrapeo de juntas entre filas y capas de techo"),)
    )
    if violations:
        return [
            VerificationIssue(
                IssueLevel.ERROR,
                "Techo",
                "Juntas del techo coinciden (contrapeo <400 mm)",
                "; ".join(violations[:4]),
                source,
            )
        ]

    has_rows = any(len(layer.rows) > 1 for layer in layers)
    if len(layers) == 1 and not has_rows:
        return [
            VerificationIssue(
                IssueLevel.INFO,
                "Techo",
                "Techo de una fila y una capa: no hay juntas que contrapear",
                "El techo está formado por una sola fila de placas; no hay juntas de fila ni de capa que contrapear.",
            )
        ]
    return [
        VerificationIssue(
            IssueLevel.OK,
            "Techo",
            "Juntas del techo contrapeadas ≥400 mm entre filas y capas",
            f"Se comprobaron {len(layers)} capa(s), filas consecutivas (aparejo tipo ladrillo) "
            "y capas consecutivas.",
            source,
        )
    ]


def _check_ceiling_profile_splices(
    room: RoomInput,
    brand: Manufacturer,
    ceiling: CeilingResult,
) -> list[VerificationIssue]:
    """Informa de empalmes de perfiles y compara con la orientación alternativa."""

    if ceiling.kind is not CeilingType.CONTINUO_SIMPLE or not ceiling.orientations:
        return []
    selected_axis = getattr(ceiling.layout, "profile_axis", "u")
    selected = next((o for o in ceiling.orientations if o.axis == selected_axis), None)
    if selected is None:
        return []
    source = (
        (placo("28", "Pieza de empalme F-530"),)
        if brand is Manufacturer.PLACO
        else (pladur("24", "Pieza de empalme Pladur® T-45"),)
    )
    if selected.profile_splices == 0:
        return [
            VerificationIssue(
                IssueLevel.OK,
                "Techo",
                "Perfiles sin empalmes",
                f"{selected.label}: {selected.profile_pieces} pieza(s) en {selected.profile_bars} barra(s) de "
                f"{selected.stock_length_m:g} m; ninguna supera la longitud de barra.",
                source,
            )
        ]

    alternative = min(
        (o for o in ceiling.orientations if o.axis != selected.axis),
        key=lambda o: (o.profile_splices, o.profile_bars, -o.full_boards),
        default=None,
    )
    detail = (
        f"{selected.label}: {selected.profile_splices} empalme(s); se añaden "
        f"{selected.union_pieces} pieza(s) de empalme. "
        f"{selected.profile_pieces} pieza(s) en {selected.profile_bars} barra(s) de {selected.stock_length_m:g} m."
    )
    if alternative is not None and alternative.profile_splices < selected.profile_splices:
        detail += (
            f" La orientación «{alternative.label}» tendría {alternative.profile_splices} empalme(s) "
            f"y {alternative.profile_bars} barra(s)."
        )
    elif alternative is not None:
        detail += (
            f" La alternativa «{alternative.label}» también tendría {alternative.profile_splices} empalme(s)."
        )
    return [
        VerificationIssue(
            IssueLevel.WARNING,
            "Techo",
            "Perfiles con empalmes",
            detail,
            source,
        )
    ]


def _check_ceiling_drop(room: RoomInput, brand: Manufacturer, ceiling: CeilingResult) -> list[VerificationIssue]:
    """Avisa si la bajada no deja espacio para perfil, cuelgue y nivelación.

    Los manuales no tabulan un mínimo; se usa el mínimo práctico editable de
    ``Assumptions``. Los manuales sí exigen cortar la varilla a la dimensión
    necesaria para anclar y nivelar (Placo p. 121; Pladur p. 192).
    """

    minimum = min_ceiling_drop_cm(ceiling.kind, room.assumptions)
    value = room.ceiling.drop_cm
    label = "continuo F-530/T-45" if ceiling.kind is CeilingType.CONTINUO_SIMPLE else "registrable 600×600"
    source = (
        (placo("121", "Corte de varillas a la dimensión necesaria para anclar y nivelar"),)
        if brand is Manufacturer.PLACO
        else (pladur("192", "Varillas: anclaje adecuado y 10 mm de margen de seguridad"),)
    )
    if value < minimum - EPS:
        return [
            VerificationIssue(
                IssueLevel.ERROR,
                "Techo",
                "Bajada de techo insuficiente",
                f"Bajada {value:g} cm < mínimo práctico {minimum:g} cm para techo {label}. "
                "No hay espacio para perfil, cuelgue y nivelación; el mínimo es un supuesto editable en "
                "Supuestos (el manual no lo tabula).",
                source,
            )
        ]
    return [
        VerificationIssue(
            IssueLevel.OK,
            "Techo",
            "Bajada de techo suficiente",
            f"Bajada {value:g} cm ≥ mínimo práctico {minimum:g} cm para techo {label} (supuesto editable).",
            source,
        )
    ]


def _check_ceiling(room: RoomInput, brand: Manufacturer, ceiling: CeilingResult) -> list[VerificationIssue]:
    from ..data import placo as placo_data
    from ..data import pladur as pladur_data

    issues: list[VerificationIssue] = []
    if ceiling.area <= EPS:
        issues.append(
            VerificationIssue(IssueLevel.ERROR, "Techo", "Superficie de techo nula", "Revise largo y ancho.")
        )
        return issues

    if ceiling.kind is CeilingType.CONTINUO_SIMPLE:
        if brand is Manufacturer.PLACO:
            mod = ceiling.modulation_m if ceiling.modulation_m is not None else (0.4 if room.ceiling.wet_zone else 0.6)
            if mod > 0.6 + EPS:
                issues.append(
                    VerificationIssue(
                        IssueLevel.ERROR,
                        "Techo",
                        "Modulación de perfiles F-530 superior a 600 mm",
                        f"Modulación: {mod * 1000:g} mm; máximo 600 mm.",
                        (placo_data.SOURCE_F530_SPACING,),
                    )
                )
            elif room.ceiling.wet_zone and mod > 0.4 + EPS:
                issues.append(
                    VerificationIssue(
                        IssueLevel.ERROR,
                        "Techo",
                        "Modulación F-530 no admitida en ambiente húmedo",
                        f"Modulación: {mod * 1000:g} mm; en cocinas/baños y semi-intemperie el máximo es 400 mm "
                        "con F-530 Hydrostil.",
                        (placo_data.SOURCE_F530_SPACING,),
                    )
                )
            elif mod not in (0.4, 0.5, 0.6):
                issues.append(
                    VerificationIssue(
                        IssueLevel.WARNING,
                        "Techo",
                        "Modulación F-530 fuera de las tablas",
                        f"Modulación: {mod * 1000:g} mm; el manual tabula 500 y 600 mm (400 en húmedo).",
                        (placo_data.SOURCE_F530_SPACING,),
                    )
                )
            else:
                issues.append(
                    VerificationIssue(
                        IssueLevel.OK,
                        "Techo",
                        "Modulación F-530 válida",
                        f"Separación entre ejes de perfiles: {mod * 1000:g} mm (máx. 600 mm; 400 mm en húmedo).",
                        (placo_data.SOURCE_F530_SPACING,),
                    )
                )
            hangers = ceiling.hanger_spacing_m if ceiling.hanger_spacing_m is not None else 1.2
            if hangers > 1.2 + EPS:
                issues.append(
                    VerificationIssue(
                        IssueLevel.ERROR,
                        "Techo",
                        "Separación entre cuelgues F-530 superior a 1,20 m",
                        f"Separación indicada: {hangers:g} m; máximo 1,20 m.",
                        (placo_data.SOURCE_F530_SPACING,),
                    )
                )
            else:
                issues.append(
                    VerificationIssue(
                        IssueLevel.OK,
                        "Techo",
                        "Separación entre cuelgues F-530 válida",
                        f"Separación: {hangers:g} m ≤ 1,20 m.",
                        (placo_data.SOURCE_F530_SPACING,),
                    )
                )
        else:
            mod = ceiling.modulation_m if ceiling.modulation_m is not None else 0.4
            spacing, rule = pladur_data.t45_hanger_spacing(
                ceiling.boards_per_face, ceiling.board_thickness_mm, mod, room.ceiling.board_finish
            )
            if not rule.found:
                issues.append(
                    VerificationIssue(
                        IssueLevel.ERROR,
                        "Techo",
                        "Combinación T-45 no admitida",
                        rule.note or "La combinación no figura en la tabla de cuelgues T-45 (p. 189).",
                        (rule.source,) if rule.source else (),
                    )
                )
            else:
                issues.append(
                    VerificationIssue(
                        IssueLevel.OK,
                        "Techo",
                        "Techo T-45 dentro de tabla",
                        f"Separación entre cuelgues: {spacing:g} m para modulación {mod * 1000:g} mm, "
                        f"{ceiling.boards_per_face} placa(s) de {ceiling.board_thickness_mm:g} mm.",
                        (rule.source,) if rule.source else (),
                    )
                )
                if room.ceiling.hanger_spacing_m is not None and room.ceiling.hanger_spacing_m > spacing + EPS:
                    issues.append(
                        VerificationIssue(
                            IssueLevel.ERROR,
                            "Techo",
                            "Separación entre cuelgues T-45 superior a la tabla",
                            f"Indicada {room.ceiling.hanger_spacing_m:g} m > máximo {spacing:g} m.",
                            (rule.source,) if rule.source else (),
                        )
                    )
    else:
        if brand is Manufacturer.PLACO:
            issues.append(
                VerificationIssue(
                    IssueLevel.OK,
                    "Techo",
                    "Techo registrable Quick-Lock® tipo A",
                    "Cantidades calculadas con los coeficientes por m² del manual (p. 111).",
                    (placo_data.SOURCE_QUICKLOCK_COEFFS,),
                )
            )
        else:
            issues.append(
                VerificationIssue(
                    IssueLevel.OK,
                    "Techo",
                    "Techo registrable TR dentro de modulación",
                    "Primario 1,20 m, secundario 0,60 m y cuelgues 1,20 m (p. 245).",
                    (pladur_data.SOURCE_TR_SPACING,),
                )
            )
    issues.extend(_check_ceiling_staggering(ceiling, brand, room.assumptions.board_width_m))
    issues.extend(_check_ceiling_support(ceiling, brand))
    issues.extend(_check_ceiling_profile_splices(room, brand, ceiling))
    issues.extend(_check_ceiling_drop(room, brand, ceiling))
    return issues


def _check_lines(lines: list[MaterialLine]) -> list[VerificationIssue]:
    issues: list[VerificationIssue] = []
    pending = [line for line in lines if line.origin is Origin.PENDING]
    if pending:
        issues.append(
            VerificationIssue(
                IssueLevel.WARNING,
                "Partidas",
                "Hay partidas pendientes de datos",
                ", ".join(line.name for line in pending),
            )
        )
    without_source = [line for line in lines if not line.sources]
    if without_source:
        issues.append(
            VerificationIssue(
                IssueLevel.ERROR,
                "Trazabilidad",
                "Partidas sin referencia al manual",
                ", ".join(line.name for line in without_source),
            )
        )
    else:
        issues.append(
            VerificationIssue(
                IssueLevel.OK,
                "Trazabilidad",
                "Todas las partidas tienen referencia o etiqueta de origen",
                "Cada línea indica si es Manual, Derivado, Supuesto o Pendiente.",
            )
        )

    high_waste = [
        line for line in lines if line.category == "Perfiles" and line.waste_pct > 0.30 + EPS and line.theoretical > EPS
    ]
    for line in high_waste:
        issues.append(
            VerificationIssue(
                IssueLevel.WARNING,
                "Perfiles",
                f"Desperdicio de corte alto en {line.name}",
                f"{line.waste_pct * 100:.1f} % de la longitud teórica; revise longitudes de barra o agrupación de piezas.",
            )
        )

    assumptions = {a for line in lines for a in line.assumptions}
    if assumptions:
        issues.append(
            VerificationIssue(
                IssueLevel.INFO,
                "Supuestos",
                f"{len(assumptions)} supuestos activos",
                "Los valores no tomados directamente del manual están marcados como «Supuesto» en los resultados.",
            )
        )

    if not any(line.category == "Placas" and line.purchase_qty > 0 for line in lines):
        issues.append(
            VerificationIssue(
                IssueLevel.ERROR,
                "Partidas",
                "No se han calculado placas",
                "Revise la geometría y el sistema seleccionado.",
            )
        )
    return issues


def run_verification(
    room: RoomInput,
    brand: Manufacturer,
    walls: list[WallResult],
    ceiling: CeilingResult | None,
    lines: list[MaterialLine],
) -> list[VerificationIssue]:
    issues: list[VerificationIssue] = []
    issues.extend(_check_room_geometry(room))
    for wall in walls:
        issues.extend(_check_wall(room, brand, wall))
    if ceiling is not None:
        issues.extend(_check_ceiling(room, brand, ceiling))
    issues.extend(_check_lines(lines))
    return issues
