"""Cálculo de fijaciones y tornillos a partir de las separaciones del manual."""

from __future__ import annotations

import math

from .models import Assumptions, OpeningRect, WallPosition

EPS = 1e-9


def anchors_for_piece(length: float, assumptions: Assumptions) -> int:
    """Fijaciones de un canal/raíl al soporte.

    Manual Placo pp. 56–57: separación máxima 600 mm, primera fijación a
    ≤50 mm del extremo, mínimo 3 remaches para piezas >500 mm y 2 para las
    menores.
    """

    if length <= EPS:
        return 0
    if length <= assumptions.short_piece_threshold_m:
        return assumptions.min_anchors_short_piece
    inner = max(0.0, length - 2 * assumptions.profile_anchor_first_m)
    gaps = math.ceil(inner / assumptions.profile_anchor_spacing_m - EPS)
    return max(assumptions.min_anchors_long_piece, gaps + 1)


def angular_fixings_for_side(length: float, spacing_m: float) -> int:
    if length <= EPS:
        return 0
    return max(2, math.ceil(length / spacing_m - EPS) + 1)


def wall_metal_screws(openings: tuple[OpeningRect, ...]) -> int:
    """Tornillos metal-metal en arranques, encuentros y refuerzos de huecos.

    Se parte de las uniones exigidas por el manual en los extremos y en los
    huecos (jambas, dintel y antepecho). El número exacto por unión es un
    supuesto de detalle; la necesidad de atornillar esas uniones es del manual.
    """

    total = 4  # dos montantes de extremo, unión superior e inferior
    for opening in openings:
        total += 12  # 4 montantes de hueco x 2 extremos + dintel
        if opening.y > EPS:
            total += 4  # canal de antepecho
    return total


def wall_board_screws_by_layer(
    stud_lines: int,
    height: float,
    horizontal_seams: int,
    layers: int,
    faces: int,
    assumptions: Assumptions,
    first_layer_spacing_m: float | None = None,
) -> list[int]:
    """Tornillos placa-perfil por capa (de la 1.ª a la última) en una pared.

    Se reparten tornillos a lo largo de cada línea de montante con la
    separación máxima indicada (Placo p. 70: 700 mm en la primera placa y
    ~250 mm en la placa vista) y se añade una fijación por línea en cada junta
    horizontal de placa. El orden de la lista permite asignar a cada capa la
    longitud de tornillo necesaria según el espesor acumulado.
    """

    if height <= EPS or stud_lines <= 0 or layers <= 0 or faces <= 0:
        return []
    counts: list[int] = []
    for layer in range(layers):
        if layers > 1 and layer == 0 and first_layer_spacing_m is not None:
            spacing = first_layer_spacing_m
        else:
            spacing = assumptions.wall_screw_spacing_m
        per_line = math.floor(height / spacing + EPS) + 1 + max(0, horizontal_seams)
        counts.append(per_line * stud_lines * faces)
    return counts


def wall_board_screws(
    stud_lines: int,
    height: float,
    horizontal_seams: int,
    layers: int,
    faces: int,
    assumptions: Assumptions,
    first_layer_spacing_m: float | None = None,
) -> int:
    """Tornillos placa-perfil en una pared (total de todas las capas)."""

    return sum(
        wall_board_screws_by_layer(
            stud_lines, height, horizontal_seams, layers, faces, assumptions, first_layer_spacing_m
        )
    )


def ceiling_board_screws_by_layer(
    profile_lines: int,
    profile_length: float,
    layers: int,
    assumptions: Assumptions,
    spacing_m: float | None = None,
) -> list[int]:
    """Tornillos placa-perfil por capa en techos continuos."""

    if profile_lines <= 0 or profile_length <= EPS or layers <= 0:
        return []
    spacing = spacing_m or assumptions.ceiling_screw_spacing_m
    per_line = math.floor(profile_length / spacing + EPS) + 1
    per_layer = per_line * profile_lines
    return [per_layer for _ in range(layers)]


def ceiling_board_screws(
    profile_lines: int,
    profile_length: float,
    layers: int,
    assumptions: Assumptions,
    spacing_m: float | None = None,
) -> int:
    """Tornillos placa-perfil en techos continuos.

    Placo p. 124: separación entre tornillos ≤200 mm. Para Pladur se usa la
    misma separación como supuesto hasta disponer de tabla propia.
    """

    return sum(ceiling_board_screws_by_layer(profile_lines, profile_length, layers, assumptions, spacing_m))


def hanger_anchors(hanger_count: int) -> int:
    return max(0, int(hanger_count))
