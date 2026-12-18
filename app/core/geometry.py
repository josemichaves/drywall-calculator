"""Geometría auxiliar: reparto de placas, juntas, huecos y rejillas."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .models import (
    CeilingConfig,
    Opening,
    OpeningKind,
    OpeningRect,
    PanelLayout,
    RailSegment,
    RoomShape,
    WallConfig,
    WallLayout,
)

EPS = 1e-9


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def fit_columns(total: float, max_piece: float, min_piece: float | None = None) -> tuple[float, ...]:
    """Divide ``total`` en piezas iguales de como máximo ``max_piece``.

    Se usa un reparto homogéneo: si la última pieza quedaría por debajo de
    ``min_piece`` se intenta reducir el número de piezas (siempre que no se
    supere ``max_piece``).
    """

    if total <= EPS or max_piece <= EPS:
        return ()
    n = max(1, math.ceil(total / max_piece - 1e-9))
    if min_piece and n > 1 and total / n < min_piece - EPS:
        if total / (n - 1) <= max_piece + EPS:
            n -= 1
    return tuple(total / n for _ in range(n))


def stud_positions(total: float, max_spacing: float, min_gap: float = 0.35) -> tuple[float, ...]:
    """Líneas de montante incluyendo arranque y encuentro (extremos).

    Se mantienen vanos de la modulación elegida (400/600 mm) y se ajustan los
    vanos extremos para no dejar una pieza menor que ``min_gap`` cuando cabe.
    """

    if total <= EPS or max_spacing <= EPS:
        return ()
    n = max(1, math.ceil(total / max_spacing - 1e-9))
    if n == 1:
        return (0.0, total)
    gaps = [max_spacing] * n
    extra = n * max_spacing - total
    # Ajustar preferentemente los vanos extremos, manteniendo el resto en módulo.
    for idx in (n - 1, 0):
        if extra <= EPS:
            break
        red = min(extra, max(0.0, gaps[idx] - min_gap))
        gaps[idx] -= red
        extra -= red
    if extra > EPS:
        cap = sum(max(0.0, g - min_gap) for g in gaps)
        if cap > EPS:
            share = min(extra, cap) / len(gaps)
            for i in range(n):
                red = min(extra, max(0.0, gaps[i] - min_gap), share)
                gaps[i] -= red
                extra -= red
        for i in range(n):
            if extra <= EPS:
                break
            red = min(extra, max(0.0, gaps[i]))
            gaps[i] -= red
            extra -= red
    total_gaps = sum(gaps)
    if total_gaps > EPS:
        factor = total / total_gaps
        gaps = [g * factor for g in gaps]
    positions = [0.0]
    acc = 0.0
    for g in gaps[:-1]:
        acc += g
        positions.append(acc)
    positions.append(total)
    return tuple(positions)


def aligned_columns(
    length: float,
    studs: tuple[float, ...],
    board_width: float,
    min_last: float,
) -> tuple[float, ...]:
    """Anchos de franja de placa con las juntas verticales sobre montantes.

    Se busca el menor número de piezas posible entre las líneas de montante
    disponibles, sin superar el ancho de placa y procurando que la última
    pieza no baje de ``min_last``.
    """

    if length <= EPS or board_width <= EPS:
        return ()
    positions = sorted({0.0, length, *(round(x, 9) for x in studs if 0 <= x <= length)})
    if len(positions) <= 2:
        return fit_columns(length, board_width, min_last)
    n = len(positions)
    end = n - 1
    inf = 10**9
    dp = [inf] * n
    prev = [-1] * n
    dp[0] = 0
    for j in range(1, n):
        for i in range(j):
            if positions[j] - positions[i] <= board_width + EPS and dp[i] + 1 < dp[j]:
                dp[j] = dp[i] + 1
                prev[j] = i
    if dp[end] == inf:
        return fit_columns(length, board_width, min_last)

    # Elegir el predecesor final priorizando que la última pieza cumpla el mínimo.
    best_i = prev[end]
    best_key: tuple[int, int, float] | None = None
    for i in range(end):
        if positions[end] - positions[i] <= board_width + EPS and dp[i] < inf:
            last = positions[end] - positions[i]
            key = (0 if last >= min_last - EPS else 1, dp[i] + 1, -last)
            if best_key is None or key < best_key:
                best_key = key
                best_i = i
    if best_i < 0:
        return fit_columns(length, board_width, min_last)

    path = [end, best_i]
    cur = best_i
    while cur != 0:
        cur = prev[cur]
        if cur < 0:
            return fit_columns(length, board_width, min_last)
        path.append(cur)
    path.reverse()
    widths = [positions[path[k + 1]] - positions[path[k]] for k in range(len(path) - 1)]
    return tuple(w for w in widths if w > EPS)


def layout_from_parts(
    total_x: float,
    total_y: float,
    columns: tuple[float, ...],
    rows: tuple[float, ...],
    include_perimeter: bool = True,
) -> "SurfaceLayout":
    vertical = max(0, len(columns) - 1) * total_y
    horizontal = max(0, len(rows) - 1) * total_x
    internal = vertical + horizontal
    perimeter = 2 * (total_x + total_y) if include_perimeter else 0.0
    return SurfaceLayout(
        total_x=total_x,
        total_y=total_y,
        columns=columns,
        rows=rows,
        seam_length=internal,
        internal_joint_length=internal,
        perimeter_length=perimeter,
    )


def profile_positions(total: float, spacing: float) -> tuple[float, ...]:
    """Líneas de perfil a separación exacta, centradas en el ancho total."""

    if total <= EPS or spacing <= EPS:
        return ()
    n = max(1, int(math.floor(total / spacing + 1e-9)))
    if n == 1:
        return (total / 2.0,)
    span = (n - 1) * spacing
    offset = (total - span) / 2.0
    return tuple(offset + i * spacing for i in range(n))


def profile_positions_with_breaks(
    total: float,
    max_spacing: float,
    breaks: tuple[float, ...] | list[float],
) -> tuple[float, ...]:
    """Perfiles con separación ≤ máximo que incluyen las juntas de placa.

    Las juntas transversales (testas) deben apoyar sobre un perfil; si no caen
    en una modulación regular se añade un perfil en la junta.
    """

    if total <= EPS or max_spacing <= EPS:
        return ()
    required = sorted(
        {round(b, 9) for b in breaks if EPS < b < total - EPS}
    )
    anchors = [0.0, *required, round(total, 9)]
    positions: set[float] = set(required)
    for a, b in zip(anchors, anchors[1:]):
        segment = b - a
        if segment <= EPS:
            continue
        n = max(1, math.ceil(segment / max_spacing - 1e-9))
        for k in range(1, n):
            positions.add(round(a + k * segment / n, 9))
    return tuple(sorted(positions))


def line_positions(total: float, max_spacing: float) -> tuple[float, ...]:
    """Líneas interiores repartidas con separación ≤ ``max_spacing``.

    Se centra la rejilla para que la separación a los muros no supere la
    modulación. Se usa para perfiles de techo.
    """

    if total <= EPS or max_spacing <= EPS:
        return ()
    n = max(1, math.ceil(total / max_spacing - 1e-9))
    return tuple((i + 0.5) * total / n for i in range(n))


def hanger_positions(length: float, max_spacing: float, edge_max: float) -> tuple[float, ...]:
    """Puntos de cuelgue a lo largo de un perfil.

    El primer y último cuelgue quedan a ≤ ``edge_max`` del extremo y la
    separación entre cuelgues no supera ``max_spacing``.
    """

    if length <= EPS:
        return ()
    if length <= 2 * edge_max:
        return (length / 2,)
    start = min(edge_max, length / 2)
    end = length - start
    n = max(1, math.ceil((end - start) / max_spacing - 1e-9))
    return tuple(start + i * (end - start) / n for i in range(n + 1))


def opening_rects(length: float, height: float, openings: tuple[Opening, ...]) -> tuple[OpeningRect, ...]:
    rects: list[OpeningRect] = []
    for opening in openings:
        x1 = clamp(opening.offset, 0.0, length)
        x2 = clamp(opening.offset + max(0.0, opening.width), 0.0, length)
        y1 = clamp(opening.sill, 0.0, height)
        y2 = clamp(opening.top, 0.0, height)
        if x2 - x1 <= EPS or y2 - y1 <= EPS:
            continue
        rects.append(
            OpeningRect(
                x=x1,
                y=y1,
                width=x2 - x1,
                height=y2 - y1,
                kind=opening.kind,
                name=opening.name,
            )
        )
    return tuple(rects)


@dataclass(frozen=True)
class OpeningTotals:
    gross_area: float
    opening_area: float
    net_area: float
    rects: tuple[OpeningRect, ...]


def wall_areas(length: float, height: float, openings: tuple[Opening, ...]) -> OpeningTotals:
    gross = max(0.0, length) * max(0.0, height)
    rects = opening_rects(length, height, openings)
    opening_area = sum(r.area for r in rects)
    # Evita que huecos solapados dejen superficie negativa; el solape se avisa
    # en la capa de verificación.
    opening_area = min(opening_area, gross)
    return OpeningTotals(gross, opening_area, max(0.0, gross - opening_area), rects)


@dataclass(frozen=True)
class SurfaceLayout:
    total_x: float
    total_y: float
    columns: tuple[float, ...]
    rows: tuple[float, ...]
    seam_length: float
    internal_joint_length: float
    perimeter_length: float

    @property
    def joint_length(self) -> float:
        return self.internal_joint_length + self.perimeter_length


def surface_layout(
    total_x: float,
    total_y: float,
    piece_x: float,
    piece_y: float,
    min_last_x: float | None = None,
    include_perimeter: bool = True,
) -> SurfaceLayout:
    columns = fit_columns(total_x, piece_x, min_last_x)
    rows = fit_columns(total_y, piece_y)
    # Juntas paralelas al eje Y (entre columnas) y juntas paralelas al eje X
    # (entre filas). El perímetro se suma como junta de encuentro perimetral.
    vertical = max(0, len(columns) - 1) * total_y
    horizontal = max(0, len(rows) - 1) * total_x
    internal = vertical + horizontal
    perimeter = 2 * (total_x + total_y) if include_perimeter else 0.0
    return SurfaceLayout(
        total_x=total_x,
        total_y=total_y,
        columns=columns,
        rows=rows,
        seam_length=internal,
        internal_joint_length=internal,
        perimeter_length=perimeter,
    )


def wall_surface_layout(
    length: float,
    height: float,
    config: WallConfig,
    board_width: float,
    board_length: float,
    min_last: float,
) -> SurfaceLayout:
    return surface_layout(length, height, board_width, board_length, min_last_x=min_last)


def ceiling_surface_layout(
    length: float,
    width: float,
    config: CeilingConfig,
    board_width: float,
    board_length: float,
    min_last: float,
) -> SurfaceLayout:
    # Perfiles a lo largo de la dimensión ``length``; placas transversales.
    return surface_layout(length, width, board_width, board_length, min_last_x=min_last)


def build_rails(length: float, height: float, openings: tuple[OpeningRect, ...]) -> tuple[RailSegment, ...]:
    """Canales horizontales de la estructura de pared.

    - Canal superior continuo en toda la longitud.
    - Canal inferior interrumpido por las puertas que llegan al suelo.
    - En cada hueco, canal de dintel y (si hay antepecho) canal de antepecho.
    """

    rails: list[RailSegment] = []

    # Canal inferior: se recorta por los huecos que nacen en el suelo.
    floor_openings = sorted(
        (o for o in openings if o.y <= EPS),
        key=lambda o: o.x,
    )
    cursor = 0.0
    for opening in floor_openings:
        if opening.x > cursor + EPS:
            rails.append(RailSegment(cursor, opening.x, 0.0, "canal inferior"))
        cursor = max(cursor, opening.x + opening.width)
    if cursor < length - EPS or not floor_openings:
        rails.append(RailSegment(cursor, length, 0.0, "canal inferior"))

    # Canal superior continuo.
    rails.append(RailSegment(0.0, length, height, "canal superior"))

    for opening in openings:
        # Canal de dintel a la altura superior del hueco.
        rails.append(RailSegment(opening.x, opening.x + opening.width, opening.y + opening.height, "canal dintel"))
        if opening.y > EPS:
            rails.append(RailSegment(opening.x, opening.x + opening.width, opening.y, "canal antepecho"))
    return tuple(rails)


def internal_seams(parts: tuple[float, ...]) -> tuple[float, ...]:
    """Posiciones acumuladas de las juntas internas de un reparto."""

    acc = 0.0
    seams: list[float] = []
    for part in parts[:-1]:
        acc += part
        seams.append(round(acc, 9))
    return tuple(seams)


def _is_staggered(a: tuple[float, ...], b: tuple[float, ...], min_stagger: float) -> bool:
    """True si las juntas internas de dos repartos no coinciden (< mínimo)."""

    sa = internal_seams(a)
    sb = internal_seams(b)
    if not sa or not sb:
        return True
    return min(abs(x - y) for x in sa for y in sb) >= min_stagger - 1e-6


def _grid_candidates(total: float, min_piece: float, step: float = 0.05) -> tuple[float, ...]:
    if total <= 2 * min_piece:
        return ()
    n = int(math.floor(total / step))
    values = []
    for i in range(1, n):
        value = round(i * step, 9)
        if min_piece - EPS <= value <= total - min_piece + EPS:
            values.append(value)
    return tuple(values)


def _staggered_breaks(
    total: float,
    max_piece: float,
    min_piece: float,
    candidates: tuple[float, ...],
    forbidden: tuple[float, ...],
    min_stagger: float,
) -> tuple[float, ...] | None:
    """Busca un reparto válido cuyas juntas internas eviten ``forbidden``.

    Se minimiza primero el número de piezas y, a igualdad, el tamaño máximo de
    pieza (reparto más equilibrado). Devuelve ``None`` si no hay solución.
    """

    if total <= EPS or max_piece <= EPS:
        return ()
    if total <= max_piece + EPS:
        return (total,)
    if total < min_piece - EPS:
        return (total,)
    positions = sorted({0.0, round(total, 9), *(round(c, 9) for c in candidates if 0 < c < total)})
    n = len(positions)
    end = n - 1

    def is_forbidden(value: float) -> bool:
        return any(abs(value - f) < min_stagger - EPS for f in forbidden)

    allowed = [True] * n
    for j in range(1, end):
        allowed[j] = not is_forbidden(positions[j])

    dp: list[tuple[int, float] | None] = [None] * n
    prev = [-1] * n
    dp[0] = (0, 0.0)
    for j in range(1, n):
        if not allowed[j]:
            continue
        best: tuple[int, float] | None = None
        best_i = -1
        for i in range(j):
            if dp[i] is None:
                continue
            seg = positions[j] - positions[i]
            if seg < min_piece - EPS or seg > max_piece + EPS:
                continue
            candidate = (dp[i][0] + 1, max(dp[i][1], seg))
            if best is None or candidate < best:
                best = candidate
                best_i = i
        if best is not None:
            dp[j] = best
            prev[j] = best_i
    if dp[end] is None:
        return None
    path = [end]
    cur = end
    while cur != 0:
        cur = prev[cur]
        if cur < 0:
            return None
        path.append(cur)
    path.reverse()
    segs = [positions[path[k + 1]] - positions[path[k]] for k in range(len(path) - 1)]
    segs[-1] = total - sum(segs[:-1])
    return tuple(s for s in segs if s > EPS)


def staggered_columns(
    length: float,
    studs: tuple[float, ...],
    board_width: float,
    min_piece: float,
    forbidden: tuple[float, ...],
    min_stagger: float,
) -> tuple[float, ...] | None:
    """Columnas con juntas sobre montantes y separadas de las juntas prohibidas."""

    if not studs:
        return None
    candidates = tuple(s for s in studs if EPS < s < length - EPS)
    return _staggered_breaks(length, board_width, min_piece, candidates, forbidden, min_stagger)


def staggered_rows(
    height: float,
    board_length: float,
    min_piece: float,
    forbidden: tuple[float, ...],
    min_stagger: float,
) -> tuple[float, ...] | None:
    """Filas con juntas horizontales separadas de las juntas prohibidas."""

    candidates = _grid_candidates(height, min_piece)
    return _staggered_breaks(height, board_length, min_piece, candidates, forbidden, min_stagger)


def _panel_with_row_pattern(
    face: int,
    layer: int,
    rows: tuple[float, ...],
    cols_a: tuple[float, ...],
    cols_b: tuple[float, ...],
    flip: bool,
) -> PanelLayout:
    """Construye un panel con aparejo tipo ladrillo: filas alternas A/B."""

    row_cols = tuple(cols_b if ((i % 2 == 0) == flip) else cols_a for i in range(len(rows)))
    return PanelLayout(
        face=face,
        layer=layer,
        columns=row_cols[0] if row_cols else cols_a,
        rows=rows,
        row_columns=row_cols,
    )


def build_panel_layouts(
    length: float,
    height: float,
    base_columns: tuple[float, ...],
    base_rows: tuple[float, ...],
    studs: tuple[float, ...],
    faces: int,
    layers: int,
    board_width: float,
    board_length: float,
    min_piece: float,
    min_stagger: float = 0.4,
    ideal_stagger: float = 0.6,
) -> tuple[PanelLayout, ...]:
    """Genera el reparto de todas las caras y capas, contrapeando juntas.

    - Dentro de cada capa, las filas alternan los patrones A/B (aparejo tipo
      ladrillo: juntas desplazadas media placa o ≥400 mm).
    - Entre capas consecutivas de una cara y entre caras opuestas también se
      alternan los patrones y se contrapean las juntas horizontales.
    """

    if faces <= 0 or layers <= 0:
        return ()
    rows_a = base_rows or full_board_columns(height, board_length, min_piece, 0.0)

    if board_width < 1.2 - EPS:
        # Placas estrechas: se usa aparejo de placas completas / media placa.
        cols_a = full_board_columns(length, board_width, min_piece, 0.0)
        cols_b = full_board_columns(length, board_width, min_piece, board_width / 2.0)
        forbidden_cols = internal_seams(cols_a)
        forbidden_rows = internal_seams(rows_a)

        def find_cols() -> tuple[float, ...] | None:
            return None

    else:
        cols_a = base_columns or fit_columns(length, board_width, min_piece)
        forbidden_cols = internal_seams(cols_a)
        forbidden_rows = internal_seams(rows_a)

        def find_cols() -> tuple[float, ...] | None:
            for target in (max(ideal_stagger, min_stagger), min_stagger):
                result = staggered_columns(length, studs, board_width, min_piece, forbidden_cols, target)
                if result:
                    return result
            return None

    def find_rows() -> tuple[float, ...] | None:
        for target in (max(ideal_stagger, min_stagger), min_stagger):
            result = staggered_rows(height, board_length, min_piece, forbidden_rows, target)
            if result:
                return result
        return None

    cols_b = find_cols()
    if cols_b is None or cols_b == cols_a:
        # Placas estrechas (60/80/90 cm): no siempre hay montantes alternativos
        # a la modulación; se usa el aparejo de media placa para poder contrapear.
        cols_b = full_board_columns(length, board_width, min_piece, board_width / 2.0)
        if not _is_staggered(cols_a, cols_b, min_stagger):
            for target in (max(ideal_stagger, min_stagger), min_stagger):
                alt = staggered_grid(length, board_width, min_piece, forbidden_cols, target)
                if alt and _is_staggered(cols_a, alt, min_stagger):
                    cols_b = alt
                    break
    rows_b = full_board_columns(height, board_length, min_piece, board_length / 2.0)
    if not _is_staggered(rows_a, rows_b, min_stagger):
        rows_b = find_rows() or rows_a

    panels: list[PanelLayout] = []
    for face in range(1, faces + 1):
        for layer in range(1, layers + 1):
            flip = ((face - 1 + layer - 1) % 2) == 1
            rows = rows_b if flip else rows_a
            panels.append(_panel_with_row_pattern(face, layer, rows, cols_a, cols_b, flip))
    return tuple(panels)


def full_board_columns(
    total: float,
    board_width: float,
    min_piece: float,
    offset: float = 0.0,
) -> tuple[float, ...]:
    """Reparto empezando por piezas completas (o media placa si ``offset``)."""

    if total <= EPS or board_width <= EPS:
        return ()
    if offset > EPS:
        if total <= board_width + EPS and total <= 2 * min_piece:
            return (total,)
        if total <= offset + min_piece + EPS:
            return full_board_columns(total, board_width, min_piece, 0.0)
        pieces: list[float] = [offset]
        remaining = total - offset
        while remaining > board_width + EPS:
            pieces.append(board_width)
            remaining -= board_width
        if remaining > EPS:
            if remaining < min_piece - EPS and len(pieces) >= 2:
                deficit = min_piece - remaining
                red = min(deficit, max(0.0, pieces[-1] - min_piece))
                pieces[-1] -= red
                remaining += red
            if remaining > EPS:
                pieces.append(remaining)
        if all(p <= board_width + EPS for p in pieces) and sum(pieces) > 0:
            return tuple(pieces)
        n = max(1, math.ceil(total / board_width - 1e-9))
        return tuple(total / n for _ in range(n))

    if total <= board_width + EPS:
        return (total,)
    n_full = int(math.floor((total + 1e-9) / board_width))
    remaining = total - n_full * board_width
    pieces = [board_width] * n_full
    if remaining <= EPS:
        return tuple(pieces)
    if remaining >= min_piece - EPS:
        pieces.append(remaining)
    else:
        deficit = min_piece - remaining
        red = min(deficit, max(0.0, pieces[-1] - min_piece))
        pieces[-1] -= red
        remaining += red
        if remaining >= min_piece - EPS and pieces[-1] <= board_width + EPS:
            pieces.append(remaining)
        else:
            n = max(1, math.ceil(total / board_width - 1e-9))
            return tuple(total / n for _ in range(n))
    return tuple(p for p in pieces if p > EPS)


def build_ceiling_panels(
    length: float,
    width: float,
    layers: int,
    piece_u: float,
    piece_v: float,
    min_piece: float,
    base_rows: tuple[float, ...] | None = None,
    min_stagger: float = 0.4,
    ideal_stagger: float = 0.6,
) -> tuple[PanelLayout, ...]:
    """Genera el reparto de capas de un techo continuo con piezas ``piece_u`` × ``piece_v``.

    Primero se colocan placas completas y solo se corta el remate. Las filas
    alternan patrones A/B (aparejo tipo ladrillo) y las capas se contrapean.
    """

    if layers <= 0:
        return ()
    rows_a = base_rows or full_board_columns(width, piece_v, min_piece, 0.0)
    cols_a = full_board_columns(length, piece_u, min_piece, 0.0)
    cols_b = full_board_columns(length, piece_u, min_piece, piece_u / 2.0)
    if length <= piece_u + 1e-9:
        cols_b = cols_a
    if not _is_staggered(cols_a, cols_b, min_stagger):
        forb = internal_seams(cols_a)
        for target in (max(ideal_stagger, min_stagger), min_stagger):
            alt = staggered_grid(length, piece_u, min_piece, forb, target)
            if alt and _is_staggered(cols_a, alt, min_stagger):
                cols_b = alt
                break

    rows_b = full_board_columns(width, piece_v, min_piece, piece_v / 2.0)
    if not _is_staggered(rows_a, rows_b, min_stagger):
        forbidden_rows = internal_seams(rows_a)
        rows_b = rows_a
        for target in (max(ideal_stagger, min_stagger), min_stagger):
            alt = staggered_rows(width, piece_v, min_piece, forbidden_rows, target)
            if alt and _is_staggered(rows_a, alt, min_stagger):
                rows_b = alt
                break

    panels: list[PanelLayout] = []
    for layer in range(1, layers + 1):
        flip = (layer - 1) % 2 == 1
        rows = rows_b if flip else rows_a
        panels.append(_panel_with_row_pattern(1, layer, rows, cols_a, cols_b, flip))
    return tuple(panels)


def build_ceiling_panel_layouts(
    length: float,
    width: float,
    base_columns: tuple[float, ...],
    base_rows: tuple[float, ...],
    layers: int,
    board_width: float,
    board_length: float,
    min_piece: float,
    min_stagger: float = 0.4,
    ideal_stagger: float = 0.6,
) -> tuple[PanelLayout, ...]:
    """Compatibilidad: ancho de placa en u, largo en v."""

    return build_ceiling_panels(
        length,
        width,
        layers,
        board_width,
        board_length,
        min_piece,
        base_rows=base_rows or None,
        min_stagger=min_stagger,
        ideal_stagger=ideal_stagger,
    )


def panel_joint_length(panel: PanelLayout, length: float, height: float) -> float:
    vertical = 0.0
    for row_h, cols in zip(panel.rows, panel.row_columns or (panel.columns,) * len(panel.rows)):
        vertical += max(0, len(cols) - 1) * row_h
    horizontal = max(0, len(panel.rows) - 1) * length
    return vertical + horizontal + 2 * (length + height)


def panel_row_seams(panel: PanelLayout) -> tuple[tuple[float, ...], ...]:
    """Juntas verticales (posiciones x) de cada fila del panel."""

    if panel.row_columns:
        return tuple(internal_seams(cols) for cols in panel.row_columns)
    return (internal_seams(panel.columns),) * len(panel.rows)


def panel_row_y_ranges(panel: PanelLayout) -> tuple[tuple[float, float], ...]:
    """Intervalos (y0, y1) de cada fila, desde el borde inferior."""

    out: list[tuple[float, float]] = []
    acc = 0.0
    for row_h in panel.rows:
        out.append((acc, acc + row_h))
        acc += row_h
    return tuple(out)


def staggered_grid(
    total: float,
    max_piece: float,
    min_piece: float,
    forbidden: tuple[float, ...],
    min_stagger: float,
) -> tuple[float, ...] | None:
    """Reparto libre (sin montantes) que evita las juntas prohibidas."""

    candidates = _grid_candidates(total, min_piece)
    return _staggered_breaks(total, max_piece, min_piece, candidates, forbidden, min_stagger)


def build_wall_layout(
    length: float,
    height: float,
    layout: SurfaceLayout,
    config: WallConfig,
    stud_positions: tuple[float, ...],
    openings: tuple[OpeningRect, ...],
    panels: tuple[PanelLayout, ...] = (),
) -> WallLayout:
    rails = build_rails(length, height, openings)
    extra: list[float] = []
    for opening in openings:
        extra.extend([opening.x, opening.x + opening.width])
    return WallLayout(
        columns=layout.columns,
        rows=layout.rows,
        stud_positions=stud_positions,
        rails=rails,
        openings=openings,
        extra_studs=tuple(extra),
        panels=panels,
    )


def is_valid_opening(length: float, height: float, opening: Opening) -> bool:
    return (
        opening.width > EPS
        and opening.height > EPS
        and opening.offset >= -EPS
        and opening.sill >= -EPS
        and opening.offset + opening.width <= length + EPS
        and opening.sill + opening.height <= height + EPS
    )


def _circle_intersections(
    c0: tuple[float, float],
    r0: float,
    c1: tuple[float, float],
    r1: float,
) -> list[tuple[float, float]]:
    x0, y0 = c0
    x1, y1 = c1
    dx, dy = x1 - x0, y1 - y0
    d = math.hypot(dx, dy)
    if d <= EPS or d > r0 + r1 + EPS or d < abs(r0 - r1) - EPS:
        return []
    a = (r0 * r0 - r1 * r1 + d * d) / (2 * d)
    h = math.sqrt(max(0.0, r0 * r0 - a * a))
    bx = x0 + a * dx / d
    by = y0 + a * dy / d
    ox = -dy / d * h
    oy = dx / d * h
    return [(bx + ox, by + oy), (bx - ox, by - oy)]


def _side_of_line(pa: tuple[float, float], pb: tuple[float, float], p: tuple[float, float]) -> float:
    return (pb[0] - pa[0]) * (p[1] - pa[1]) - (pb[1] - pa[1]) * (p[0] - pa[0])


def polygon_side_lengths(corners: tuple[tuple[float, float], ...]) -> tuple[float, ...]:
    return tuple(
        math.hypot(corners[(i + 1) % len(corners)][0] - corners[i][0], corners[(i + 1) % len(corners)][1] - corners[i][1])
        for i in range(len(corners))
    )


def point_in_polygon(x: float, y: float, corners: tuple[tuple[float, float], ...]) -> bool:
    inside = False
    n = len(corners)
    for i in range(n):
        x1, y1 = corners[i]
        x2, y2 = corners[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            xat = (x2 - x1) * (y - y1) / (y2 - y1) + x1
            if x < xat:
                inside = not inside
    return inside


def polygon_chord_x(outline: tuple[tuple[float, float], ...], y: float) -> tuple[float, float] | None:
    """Intersección horizontal de un polígono convexo con la recta ``y``."""

    if len(outline) < 3:
        return None
    xs: list[float] = []
    n = len(outline)
    for i in range(n):
        x1, y1 = outline[i]
        x2, y2 = outline[(i + 1) % n]
        if abs(y1 - y2) <= EPS:
            if abs(y - y1) <= 1e-9:
                xs.extend([x1, x2])
            continue
        if min(y1, y2) - 1e-9 <= y <= max(y1, y2) + 1e-9:
            t = (y - y1) / (y2 - y1)
            if -1e-9 <= t <= 1 + 1e-9:
                xs.append(x1 + t * (x2 - x1))
    if len(xs) < 2:
        return None
    return min(xs), max(xs)


def polygon_chord_y(outline: tuple[tuple[float, float], ...], x: float) -> tuple[float, float] | None:
    """Intersección vertical de un polígono convexo con la recta ``x``."""

    if len(outline) < 3:
        return None
    ys: list[float] = []
    n = len(outline)
    for i in range(n):
        x1, y1 = outline[i]
        x2, y2 = outline[(i + 1) % n]
        if abs(x1 - x2) <= EPS:
            if abs(x - x1) <= 1e-9:
                ys.extend([y1, y2])
            continue
        if min(x1, x2) - 1e-9 <= x <= max(x1, x2) + 1e-9:
            t = (x - x1) / (x2 - x1)
            if -1e-9 <= t <= 1 + 1e-9:
                ys.append(y1 + t * (y2 - y1))
    if len(ys) < 2:
        return None
    return min(ys), max(ys)


def normalized_ceiling_outline(shape: RoomShape) -> tuple[tuple[float, float], ...]:
    """Pasa la planta a coordenadas locales del techo (u=largo, v=ancho).

    Se intercambian los ejes respecto a la planta de la habitación para mantener
    la orientación de siempre: perfiles a lo largo del lado largo.
    """

    pts = [(p[1], p[0]) for p in shape.corners]
    min_u = min(p[0] for p in pts)
    min_v = min(p[1] for p in pts)
    return tuple((round(u - min_u, 9), round(v - min_v, 9)) for u, v in pts)


def room_shape_from_walls(front: float, right: float, back: float, left: float) -> RoomShape:
    """Construye una planta aproximada cerrada con los 4 largos de pared.

    Con cuatro lados la forma no es única. Se elige el cuadrilátero cíclico
    (el de mayor área posible para esos lados), que en una habitación
    rectangular coincide exactamente con el rectángulo. Si los lados no pueden
    cerrar un cuadrilátero, se devuelve un rectángulo equivalente con
    ``valid=False``.
    """

    sides = (front, right, back, left)
    if any(s <= EPS for s in sides):
        w = max(0.2, (front + back) / 2 if front > 0 and back > 0 else max(front, back, 0.2))
        d = max(0.2, (left + right) / 2 if left > 0 and right > 0 else max(left, right, 0.2))
        return RoomShape(((0.0, 0.0), (w, 0.0), (w, d), (0.0, d)), False, "Algún largo de pared no es válido; se usa un rectángulo equivalente.")
    s = sum(sides) / 2.0
    if max(sides) >= s - EPS:
        w = (front + back) / 2.0
        d = (left + right) / 2.0
        return RoomShape(((0.0, 0.0), (w, 0.0), (w, d), (0.0, d)), False, "Los largos no permiten cerrar un cuadrilátero; se usa un rectángulo equivalente.")

    a, b, c, d = sides
    denom = a * b + c * d
    numer = (a * c + b * d) * (a * d + b * c)
    diag = math.sqrt(max(EPS, numer / denom)) if denom > EPS else math.hypot(a, b)
    p0 = (0.0, 0.0)
    p1 = (a, 0.0)
    pts2 = _circle_intersections(p0, diag, p1, b)
    if not pts2:
        w = (front + back) / 2.0
        dd = (left + right) / 2.0
        return RoomShape(((0.0, 0.0), (w, 0.0), (w, dd), (0.0, dd)), False, "No se pudo construir el cuadrilátero; se usa un rectángulo equivalente.")
    p2 = max(pts2, key=lambda q: q[1])
    pts3 = _circle_intersections(p0, d, p2, c)
    if not pts3:
        w = (front + back) / 2.0
        dd = (left + right) / 2.0
        return RoomShape(((0.0, 0.0), (w, 0.0), (w, dd), (0.0, dd)), False, "No se pudo construir el cuadrilátero; se usa un rectángulo equivalente.")
    sign_p1 = _side_of_line(p0, p2, p1)
    p3 = min(pts3, key=lambda q: _side_of_line(p0, p2, q) * sign_p1)
    corners = (p0, p1, p2, p3)
    # Comprobación de cierre: cada arista debe medir el largo de su pared.
    expected = (front, right, back, left)
    for i in range(4):
        x1, y1 = corners[i]
        x2, y2 = corners[(i + 1) % 4]
        if abs(math.hypot(x2 - x1, y2 - y1) - expected[i]) > 0.01:
            w = (front + back) / 2.0
            dd = (left + right) / 2.0
            return RoomShape(((0.0, 0.0), (w, 0.0), (w, dd), (0.0, dd)), False, "El cuadrilátero no cierra con los largos indicados; se usa un rectángulo equivalente.")
    return RoomShape(
        corners,
        True,
        "Planta aproximada como cuadrilátero cíclico (máxima área posible con los 4 largos).",
    )
