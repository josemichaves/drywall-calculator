"""Visores 2D en SVG: alzados de pared (por cara/capa) y planta de techo.

Incluye cotas en milímetros: separación entre montantes/perfiles, distancia de
los perfiles al muro y separación entre cuelgues.
"""

from __future__ import annotations

import math
import uuid
from html import escape

from ..core.geometry import polygon_chord_x, polygon_chord_y
from ..core.models import CeilingResult, PanelLayout, RoomShape, WallResult

SCALE = 100.0
MARGIN_L = 72.0
MARGIN_R = 28.0
MARGIN_T = 26.0
MARGIN_B = 82.0


def _fm(value_m: float) -> str:
    """Formatea una distancia en mm (redondeada al mm)."""

    return f"{round(value_m * 1000):d}"


def _board_label(out: list[str], cx: float, cy: float, w_px: float, h_px: float, text: str) -> None:
    """Etiqueta la medida de corte de una placa si cabe en su rectángulo."""

    if w_px < 24 or h_px < 12:
        return
    font_size = 8.6 if w_px >= 52 else 7.4
    angle = 0.0
    if w_px < 46 and h_px >= 44 and h_px > w_px:
        angle = -90.0
    transform = f' transform="rotate({angle:.1f} {cx:.1f} {cy:.1f})"' if angle else ""
    out.append(
        f'<text x="{cx:.1f}" y="{cy + 3:.1f}" text-anchor="middle"{transform} '
        f'font-family="sans-serif" font-size="{font_size:.1f}" font-weight="500" fill="#334155" '
        'style="paint-order:stroke;stroke:#ffffff;stroke-width:2.8;stroke-linejoin:round">'
        f"{escape(text)}</text>"
    )


def _svg_open(width: float, height: float) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.0f} {height:.0f}" '
        'preserveAspectRatio="xMidYMid meet" '
        'style="width:100%;max-width:900px;display:block;margin:0 auto;height:auto;'
        'background:#ffffff;border:1px solid #d8dee6;border-radius:8px">'
    ]


def _chain_labels(points: list[float]) -> list[tuple[float, float, str]]:
    """Devuelve (inicio, ancho, etiqueta mm) para una cadena de puntos."""

    out: list[tuple[float, float, str]] = []
    for a, b in zip(points, points[1:]):
        if b - a <= 1e-9:
            continue
        out.append((a, b - a, _fm(b - a)))
    return out


def _chain_horizontal(
    out: list[str],
    x_of,
    points: list[float],
    y_line: float,
    label_y: float,
    tick_to_y: float,
    color: str = "#37474f",
) -> None:
    if len(points) < 2:
        return
    x0, x1 = x_of(points[0]), x_of(points[-1])
    out.append(
        f'<line x1="{x0:.1f}" y1="{y_line:.1f}" x2="{x1:.1f}" y2="{y_line:.1f}" stroke="{color}" stroke-width="1"/>'
    )
    for p in points:
        xp = x_of(p)
        out.append(
            f'<line x1="{xp:.1f}" y1="{y_line - 4:.1f}" x2="{xp:.1f}" y2="{tick_to_y:.1f}" '
            f'stroke="{color}" stroke-width="1"/>'
        )
    for a, width, label in _chain_labels(points):
        cx = x_of(a + width / 2)
        out.append(
            f'<text x="{cx:.1f}" y="{label_y:.1f}" text-anchor="middle" font-family="sans-serif" '
            f'font-size="9.5" fill="{color}">{label}</text>'
        )


def _chain_vertical(
    out: list[str],
    y_of,
    points: list[float],
    x_line: float,
    label_x: float,
    tick_to_x: float,
    color: str = "#37474f",
) -> None:
    if len(points) < 2:
        return
    y0, y1 = y_of(points[0]), y_of(points[-1])
    out.append(
        f'<line x1="{x_line:.1f}" y1="{y0:.1f}" x2="{x_line:.1f}" y2="{y1:.1f}" stroke="{color}" stroke-width="1"/>'
    )
    for p in points:
        yp = y_of(p)
        out.append(
            f'<line x1="{x_line - 4:.1f}" y1="{yp:.1f}" x2="{tick_to_x:.1f}" y2="{yp:.1f}" '
            f'stroke="{color}" stroke-width="1"/>'
        )
    for a, width, label in _chain_labels(points):
        cy = y_of(a + width / 2)
        out.append(
            f'<text x="{label_x:.1f}" y="{cy + 3:.1f}" text-anchor="end" font-family="sans-serif" '
            f'font-size="9.5" fill="{color}">{label}</text>'
        )


def wall_svg(
    wall: WallResult,
    panel: PanelLayout | None = None,
    scale: float = SCALE,
    margin_l: float = MARGIN_L,
    margin_r: float = MARGIN_R,
    margin_t: float = MARGIN_T,
    margin_b: float = MARGIN_B,
) -> str:
    length, height = wall.length, wall.height
    layout = wall.layout
    if panel is None:
        panel = layout.panels[-1] if layout.panels else None
    columns = panel.columns if panel else layout.columns
    rows = panel.rows if panel else layout.rows

    width_px = max(160.0, margin_l + length * scale + margin_r)
    height_px = max(160.0, margin_t + height * scale + margin_b)
    wall_bottom = margin_t + height * scale

    def X(x: float) -> float:
        return margin_l + x * scale

    def Y(y: float) -> float:
        return margin_t + (height - y) * scale

    out = _svg_open(width_px, height_px)
    out.append(
        f'<rect x="{X(0):.1f}" y="{Y(height):.1f}" width="{length * scale:.1f}" height="{height * scale:.1f}" '
        'fill="#f8fafc" stroke="#90a4ae" stroke-width="1.2"/>'
    )

    # Placas del reparto seleccionado (una distribución de columnas por fila)
    y_cum = 0.0
    for r_i, row_h in enumerate(rows):
        row_cols = panel.columns_for_row(r_i) if panel else columns
        x_cum = 0.0
        for c_i, col_w in enumerate(row_cols):
            fill = "#e8f1fa" if (r_i + c_i) % 2 == 0 else "#dde9f5"
            out.append(
                f'<rect x="{X(x_cum):.1f}" y="{Y(y_cum + row_h):.1f}" width="{col_w * scale:.1f}" '
                f'height="{row_h * scale:.1f}" fill="{fill}" stroke="#78909c" stroke-width="1"/>'
            )
            x_cum += col_w
        y_cum += row_h

    # Montantes de modulación (detrás de las juntas para que se vean ambas)
    for pos in layout.stud_positions:
        out.append(
            f'<line x1="{X(pos):.1f}" y1="{Y(0):.1f}" x2="{X(pos):.1f}" y2="{Y(height):.1f}" '
            'stroke="#fb8c00" stroke-width="3" opacity="0.85"/>'
        )
    # Montantes de jamba / refuerzo
    for pos in layout.extra_studs:
        out.append(
            f'<line x1="{X(pos):.1f}" y1="{Y(0):.1f}" x2="{X(pos):.1f}" y2="{Y(height):.1f}" '
            'stroke="#e65100" stroke-width="2" opacity="0.4" stroke-dasharray="3 3"/>'
        )

    # Canales
    for rail in layout.rails:
        out.append(
            f'<line x1="{X(rail.x1):.1f}" y1="{Y(rail.y):.1f}" x2="{X(rail.x2):.1f}" y2="{Y(rail.y):.1f}" '
            'stroke="#e65100" stroke-width="3.4" stroke-linecap="square"/>'
        )

    # Juntas internas de este reparto por encima de los montantes, con halo
    # blanco. Las verticales se dibujan por fila (aparejo tipo ladrillo).
    y_cum = 0.0
    for r_i, row_h in enumerate(rows):
        row_cols = panel.columns_for_row(r_i) if panel else columns
        x_cum = 0.0
        for col_w in row_cols[:-1]:
            x_cum += col_w
            for color, width, dash in (("#ffffff", 3.4, ""), ("#1565c0", 2.0, ' stroke-dasharray="7 4"')):
                out.append(
                    f'<line x1="{X(x_cum):.1f}" y1="{Y(y_cum):.1f}" x2="{X(x_cum):.1f}" y2="{Y(y_cum + row_h):.1f}" '
                    f'stroke="{color}" stroke-width="{width}"{dash}/>'
                )
        y_cum += row_h
    y_cum = 0.0
    for row_h in rows[:-1]:
        y_cum += row_h
        for color, width, dash in (("#ffffff", 3.4, ""), ("#1565c0", 2.0, ' stroke-dasharray="7 4"')):
            out.append(
                f'<line x1="{X(0):.1f}" y1="{Y(y_cum):.1f}" x2="{X(length):.1f}" y2="{Y(y_cum):.1f}" '
                f'stroke="{color}" stroke-width="{width}"{dash}/>'
            )

    # Medidas de corte de cada placa (ancho × alto, mm)
    y_cum = 0.0
    for r_i, row_h in enumerate(rows):
        row_cols = panel.columns_for_row(r_i) if panel else columns
        x_cum = 0.0
        for col_w in row_cols:
            _board_label(
                out,
                X(x_cum + col_w / 2),
                Y(y_cum + row_h / 2),
                col_w * scale,
                row_h * scale,
                f"{_fm(col_w)}×{_fm(row_h)}",
            )
            x_cum += col_w
        y_cum += row_h

    # Huecos
    for opening in layout.openings:
        out.append(
            f'<rect x="{X(opening.x):.1f}" y="{Y(opening.y + opening.height):.1f}" '
            f'width="{opening.width * scale:.1f}" height="{opening.height * scale:.1f}" '
            'fill="#ffffff" stroke="#c62828" stroke-width="2" stroke-dasharray="5 3"/>'
        )
        cx = X(opening.x + opening.width / 2)
        cy = Y(opening.y + opening.height / 2)
        out.append(
            f'<text x="{cx:.1f}" y="{cy:.1f}" text-anchor="middle" font-family="sans-serif" '
            f'font-size="11" fill="#b71c1c">{escape(opening.name)}</text>'
        )

    # Cota de vanos entre montantes (mm)
    studs = sorted(layout.stud_positions)
    if len(studs) >= 2:
        chain_y = wall_bottom + 18
        _chain_horizontal(
            out,
            X,
            studs,
            y_line=chain_y,
            label_y=chain_y + 14,
            tick_to_y=wall_bottom + 4,
        )
        out.append(
            f'<text x="{X(0):.1f}" y="{chain_y - 5:.1f}" font-family="sans-serif" font-size="9" '
            'fill="#546e7a">Vanos entre ejes de montantes (mm)</text>'
        )
        total_y = chain_y + 34
    else:
        total_y = wall_bottom + 24

    # Cota total de largo
    out.append(
        f'<text x="{X(length / 2):.1f}" y="{total_y + 12:.1f}" text-anchor="middle" '
        f'font-family="sans-serif" font-size="12" fill="#263238">{length:.2f} m</text>'
    )

    # Cota total de alto (izquierda)
    x_dim = margin_l - 46
    out.append(
        f'<line x1="{x_dim:.1f}" y1="{Y(0):.1f}" x2="{x_dim:.1f}" y2="{Y(height):.1f}" '
        'stroke="#37474f" stroke-width="1"/>'
    )
    for y in (0.0, height):
        out.append(
            f'<line x1="{x_dim - 4:.1f}" y1="{Y(y):.1f}" x2="{margin_l - 4:.1f}" y2="{Y(y):.1f}" '
            'stroke="#37474f" stroke-width="1"/>'
        )
    out.append(
        f'<text x="{x_dim - 8:.1f}" y="{Y(height / 2):.1f}" text-anchor="middle" '
        f'transform="rotate(-90 {x_dim - 8:.1f} {Y(height / 2):.1f})" font-family="sans-serif" '
        f'font-size="11.5" fill="#263238">{height:.2f} m</text>'
    )
    out.append("</svg>")
    return "".join(out)


def _hanger_summary(ceiling: CeilingResult) -> str | None:
    """Resumen de distancias de cuelgues en la primera línea de perfiles."""

    points = list(ceiling.layout.hanger_points)
    if not points:
        return None
    axis = getattr(ceiling.layout, "profile_axis", "u")
    if axis == "u":
        # Perfiles en u (x local): cada línea tiene v constante.
        lines: dict[float, list[float]] = {}
        for u, v in points:
            lines.setdefault(round(v, 4), []).append(u)
        key = sorted(lines)[0]
        along = sorted(lines[key])
        start, end = 0.0, ceiling.length
        if ceiling.layout.outline:
            chord = polygon_chord_x(ceiling.layout.outline, key)
            if chord:
                start, end = chord
    else:
        # Perfiles en v (y local): cada línea tiene u constante.
        lines = {}
        for u, v in points:
            lines.setdefault(round(u, 4), []).append(v)
        key = sorted(lines)[0]
        along = sorted(lines[key])
        start, end = 0.0, ceiling.width
        if ceiling.layout.outline:
            chord = polygon_chord_y(ceiling.layout.outline, key)
            if chord:
                start, end = chord
    pts = [start] + [x for x in along if start - 1e-6 <= x <= end + 1e-6] + [end]
    gaps = [_fm(b - a) for a, b in zip(pts, pts[1:])]
    return "Cuelgues (1.ª línea, mm): " + " → ".join(gaps) + " (extremos del perfil → cuelgues → extremos)"


def ceiling_notes(ceiling: CeilingResult) -> list[str]:
    notes = [
        "Cotas en mm: en techos rectangulares se acotan perfiles primarios al muro/entre ejes y secundarios; "
        "en techos no rectangulares se etiqueta cada lado del polígono y la superficie.",
        "Las juntas transversales de placa (testas) apoyan siempre sobre un perfil; si una junta no cae en la "
        "modulación, se añade un perfil en esa junta.",
    ]
    axis = getattr(ceiling.layout, "profile_axis", "u")
    notes.append(
        "Perfiles paralelos a las paredes laterales (dirección largo)."
        if axis == "u"
        else "Perfiles paralelos a las paredes frontal/fondo (dirección ancho)."
    )
    options = getattr(ceiling, "orientations", ())
    if options:
        selected = next((o for o in options if o.axis == axis), None)
        if selected is not None:
            notes.append(
                f"Orientación elegida: {selected.label} · {selected.profile_bars} barra(s) de "
                f"{selected.stock_length_m:g} m · {selected.profile_splices} empalme(s)."
            )
        alternative = next((o for o in options if o.axis != axis), None)
        if alternative is not None:
            notes.append(
                f"Alternativa {alternative.label}: {alternative.profile_bars} barra(s) · "
                f"{alternative.profile_splices} empalme(s) · {alternative.full_boards} placa(s) entera(s)."
            )
    hanger = _hanger_summary(ceiling)
    if hanger:
        notes.append(hanger)
    if ceiling.hanger_spacing_m:
        notes.append(
            f"Separación máxima entre cuelgues: {ceiling.hanger_spacing_m * 1000:.0f} mm (según manual). "
            "Las distancias mostradas son ≤ ese máximo."
        )
    if "F-530" in ceiling.note:
        notes.append(
            "F-530: primera y última suspensión a ≤100 mm del elemento perpendicular al perfil "
            "(≤200 mm si ese elemento va trasdosado) — Manual Placo p. 121."
        )
    return notes


def ceiling_svg(
    ceiling: CeilingResult,
    panel: PanelLayout | None = None,
    scale: float = 96.0,
    margin_l: float = 82.0,
    margin_r: float = 30.0,
    margin_t: float = 28.0,
    margin_b: float = 88.0,
) -> str:
    length, width = ceiling.length, ceiling.width  # local u (vertical) / v (horizontal)
    layout = ceiling.layout
    layers = list(layout.layers)
    if panel is None and layers:
        panel = layers[-1]
    columns = panel.columns if panel else layout.board_columns
    rows = panel.rows if panel else layout.board_rows

    # Misma orientación que la planta de la habitación:
    #   horizontal = v (dirección de la pared frontal)
    #   vertical   = u invertida (0 abajo = frente; max arriba = fondo)
    width_px = max(180.0, margin_l + width * scale + margin_r)
    height_px = max(180.0, margin_t + length * scale + margin_b)
    plan_bottom = margin_t + length * scale

    def SX(v: float) -> float:
        return margin_l + v * scale

    def SY(u: float) -> float:
        return margin_t + (length - u) * scale

    out = _svg_open(width_px, height_px)
    outline = layout.outline or ((0.0, 0.0), (length, 0.0), (length, width), (0.0, width))
    svg_outline = " ".join(f"{SX(v):.1f},{SY(u):.1f}" for u, v in outline)
    clip_id = f"ceilclip_{uuid.uuid4().hex}"
    out.append(f'<defs><clipPath id="{clip_id}"><polygon points="{svg_outline}"/></clipPath></defs>')
    out.append(f'<polygon points="{svg_outline}" fill="#f8fafc" stroke="none"/>')
    out.append(f'<g clip-path="url(#{clip_id})">')

    # Placas / losetas de la capa seleccionada: filas en v (horizontal),
    # columnas en u (vertical) dentro de cada fila.
    v_cum = 0.0
    for r_i, row_h in enumerate(rows):
        row_cols = panel.columns_for_row(r_i) if panel else columns
        u_cum = 0.0
        for c_i, col_w in enumerate(row_cols):
            fill = "#e8f1fa" if (r_i + c_i) % 2 == 0 else "#dde9f5"
            x0 = SX(v_cum)
            x1 = SX(v_cum + row_h)
            ytop = SY(u_cum + col_w)
            ybottom = SY(u_cum)
            out.append(
                f'<rect x="{x0:.1f}" y="{ytop:.1f}" width="{max(0.0, x1 - x0):.1f}" '
                f'height="{max(0.0, ybottom - ytop):.1f}" fill="{fill}" stroke="#78909c" stroke-width="1"/>'
            )
            u_cum += col_w
        v_cum += row_h

    # Perfiles primarios y secundarios según la orientación elegida
    profile_axis = getattr(layout, "profile_axis", "u")
    if profile_axis == "u":
        # Perfiles en u (verticales en pantalla) a posición v
        for v in layout.primary_positions:
            out.append(
                f'<line x1="{SX(v):.1f}" y1="{SY(0):.1f}" x2="{SX(v):.1f}" y2="{SY(length):.1f}" '
                'stroke="#fb8c00" stroke-width="2.6" opacity="0.95"/>'
            )
        for u in layout.secondary_positions:
            out.append(
                f'<line x1="{SX(0):.1f}" y1="{SY(u):.1f}" x2="{SX(width):.1f}" y2="{SY(u):.1f}" '
                'stroke="#f9a825" stroke-width="2" opacity="0.8" stroke-dasharray="5 3"/>'
            )
    else:
        # Perfiles en v (horizontales en pantalla) a posición u
        for u in layout.primary_positions:
            out.append(
                f'<line x1="{SX(0):.1f}" y1="{SY(u):.1f}" x2="{SX(width):.1f}" y2="{SY(u):.1f}" '
                'stroke="#fb8c00" stroke-width="2.6" opacity="0.95"/>'
            )
        for v in layout.secondary_positions:
            out.append(
                f'<line x1="{SX(v):.1f}" y1="{SY(0):.1f}" x2="{SX(v):.1f}" y2="{SY(length):.1f}" '
                'stroke="#f9a825" stroke-width="2" opacity="0.8" stroke-dasharray="5 3"/>'
            )

    # Juntas de la capa seleccionada por encima de los perfiles
    v_cum = 0.0
    for r_i, row_h in enumerate(rows):
        row_cols = panel.columns_for_row(r_i) if panel else columns
        u_cum = 0.0
        for col_w in row_cols[:-1]:
            u_cum += col_w
            for color, width_line, dash in (("#ffffff", 3.4, ""), ("#1565c0", 2.0, ' stroke-dasharray="7 4"')):
                out.append(
                    f'<line x1="{SX(v_cum):.1f}" y1="{SY(u_cum):.1f}" x2="{SX(v_cum + row_h):.1f}" '
                    f'y2="{SY(u_cum):.1f}" stroke="{color}" stroke-width="{width_line}"{dash}/>'
                )
        v_cum += row_h
    v_cum = 0.0
    for row_h in rows[:-1]:
        v_cum += row_h
        for color, width_line, dash in (("#ffffff", 3.4, ""), ("#1565c0", 2.0, ' stroke-dasharray="7 4"')):
            out.append(
                f'<line x1="{SX(v_cum):.1f}" y1="{SY(0):.1f}" x2="{SX(v_cum):.1f}" y2="{SY(length):.1f}" '
                f'stroke="{color}" stroke-width="{width_line}"{dash}/>'
            )

    # Medidas de corte de cada placa / loseta (ancho × largo, mm)
    v_cum = 0.0
    for r_i, row_h in enumerate(rows):
        row_cols = panel.columns_for_row(r_i) if panel else columns
        u_cum = 0.0
        for col_w in row_cols:
            x0, x1 = SX(v_cum), SX(v_cum + row_h)
            ytop, ybottom = SY(u_cum + col_w), SY(u_cum)
            _board_label(
                out,
                (x0 + x1) / 2,
                (ytop + ybottom) / 2,
                abs(x1 - x0),
                abs(ybottom - ytop),
                f"{_fm(col_w)}×{_fm(row_h)}",
            )
            u_cum += col_w
        v_cum += row_h

    # Cuelgues
    for hu, hv in layout.hanger_points:
        out.append(
            f'<circle cx="{SX(hv):.1f}" cy="{SY(hu):.1f}" r="3.5" fill="#c62828" opacity="0.9"/>'
        )
    out.append("</g>")
    out.append(
        f'<polygon points="{svg_outline}" fill="none" stroke="#1565c0" stroke-width="2.6"/>'
    )

    poly_area = abs(
        sum(
            outline[i][0] * outline[(i + 1) % len(outline)][1]
            - outline[(i + 1) % len(outline)][0] * outline[i][1]
            for i in range(len(outline))
        )
    ) / 2.0
    is_rect = len(outline) == 4 and abs(poly_area - length * width) <= max(1e-6, 0.002 * length * width)

    if not is_rect:
        # Techo no rectangular: etiquetar cada lado del polígono y la superficie.
        pts_svg = [(SX(v), SY(u)) for u, v in outline]
        cx = sum(p[0] for p in pts_svg) / len(pts_svg)
        cy = sum(p[1] for p in pts_svg) / len(pts_svg)
        for i in range(len(outline)):
            u1, v1 = outline[i]
            u2, v2 = outline[(i + 1) % len(outline)]
            side = math.hypot(u2 - u1, v2 - v1)
            p1, p2 = pts_svg[i], pts_svg[(i + 1) % len(outline)]
            mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
            vx, vy = cx - mx, cy - my
            norm = math.hypot(vx, vy) or 1.0
            lx, ly = mx + vx / norm * 20, my + vy / norm * 20
            angle = math.degrees(math.atan2(p2[1] - p1[1], p2[0] - p1[0]))
            if angle > 90:
                angle -= 180
            elif angle < -90:
                angle += 180
            out.append(
                f'<text x="{lx:.1f}" y="{ly + 4:.1f}" text-anchor="middle" '
                f'transform="rotate({angle:.1f} {lx:.1f} {ly:.1f})" font-family="sans-serif" '
                f'font-size="10" font-weight="600" fill="#1f2937" '
                'style="paint-order:stroke;stroke:#ffffff;stroke-width:3.5;stroke-linejoin:round">'
                f"{side:.2f} m</text>"
            )
        total_y = plan_bottom + 26
        note = f"Superficie {ceiling.area:.2f} m²"
        if ceiling.modulation_m:
            note += f" · separación entre perfiles {ceiling.modulation_m * 1000:g} mm"
        out.append(
            f'<text x="{SX(width / 2):.1f}" y="{total_y:.1f}" text-anchor="middle" '
            f'font-family="sans-serif" font-size="12" fill="#263238">{note}</text>'
        )
    else:
        # Techo rectangular: cadenas de distancias al muro y entre perfiles.
        left_positions = None
        left_label = ""
        bottom_positions = None
        bottom_label = ""
        if profile_axis == "u":
            if layout.primary_positions:
                bottom_positions = layout.primary_positions
                bottom_label = "Primarios al muro y entre ejes (mm)"
            if layout.secondary_positions:
                left_positions = layout.secondary_positions
                left_label = "Secundarios al muro y entre ejes (mm)"
        else:
            if layout.primary_positions:
                left_positions = layout.primary_positions
                left_label = "Primarios al muro y entre ejes (mm)"
            if layout.secondary_positions:
                bottom_positions = layout.secondary_positions
                bottom_label = "Secundarios al muro y entre ejes (mm)"

        if left_positions is not None:
            left_pts = [0.0, *sorted(left_positions), length]
            chain_x = margin_l - 20
            _chain_vertical(
                out,
                SY,
                left_pts,
                x_line=chain_x,
                label_x=chain_x - 4,
                tick_to_x=margin_l - 4,
            )
            out.append(
                f'<text x="{14:.1f}" y="{SY(length / 2):.1f}" text-anchor="middle" '
                f'transform="rotate(-90 14 {SY(length / 2):.1f})" font-family="sans-serif" '
                f'font-size="10.5" fill="#546e7a">{left_label} · largo {length:.2f} m</text>'
            )
        else:
            out.append(
                f'<text x="{14:.1f}" y="{SY(length / 2):.1f}" text-anchor="middle" '
                f'transform="rotate(-90 14 {SY(length / 2):.1f})" font-family="sans-serif" '
                f'font-size="10.5" fill="#263238">Largo {length:.2f} m</text>'
            )

        if bottom_positions is not None:
            bottom_pts = [0.0, *sorted(bottom_positions), width]
            chain_y = plan_bottom + 18
            _chain_horizontal(
                out,
                SX,
                bottom_pts,
                y_line=chain_y,
                label_y=chain_y + 14,
                tick_to_y=plan_bottom + 4,
            )
            out.append(
                f'<text x="{SX(0):.1f}" y="{chain_y - 5:.1f}" font-family="sans-serif" font-size="9" '
                f'fill="#546e7a">{bottom_label}</text>'
            )
            total_y = chain_y + 34
        else:
            total_y = plan_bottom + 22

        out.append(
            f'<text x="{SX(width / 2):.1f}" y="{total_y + 10:.1f}" text-anchor="middle" '
            f'font-family="sans-serif" font-size="12" fill="#263238">Ancho {width:.2f} m</text>'
        )
    out.append("</svg>")
    return "".join(out)


def room_plan_svg(
    shape: RoomShape,
    wall_info: list[tuple[str, float, float]],
    margin: float = 46.0,
    max_side_px: float = 560.0,
) -> str:
    """Planta 2D de la habitación con el nombre y medidas de cada pared.

    ``wall_info`` va en orden: frontal, derecha, fondo, izquierda; cada tupla es
    (nombre, largo, alto).
    """

    corners = list(shape.corners)
    if len(corners) != 4:
        return ""
    xs = [p[0] for p in corners]
    ys = [p[1] for p in corners]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    span_x = max(max_x - min_x, 0.5)
    span_y = max(max_y - min_y, 0.5)
    scale = max(35.0, min(115.0, max_side_px / max(span_x, span_y)))
    width_px = margin * 2 + span_x * scale
    height_px = margin * 2 + span_y * scale

    def X(x: float) -> float:
        return margin + (x - min_x) * scale

    def Y(y: float) -> float:
        return margin + (max_y - y) * scale

    pts = [(X(x), Y(y)) for x, y in corners]
    cx = sum(p[0] for p in pts) / 4
    cy = sum(p[1] for p in pts) / 4

    out: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width_px:.0f} {height_px:.0f}" '
        'preserveAspectRatio="xMidYMid meet" '
        'style="width:100%;max-width:620px;display:block;margin:0 auto;height:auto;background:#ffffff;'
        'border:1px solid #d8dee6;border-radius:8px">'
    ]
    points = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    out.append(f'<polygon points="{points}" fill="#eef5fb" stroke="#1565c0" stroke-width="3"/>')

    edge_colors = ("#1565c0", "#fb8c00", "#2e7d32", "#6a1b9a")
    for i in range(4):
        p1, p2 = pts[i], pts[(i + 1) % 4]
        x1, y1 = p1
        x2, y2 = p2
        out.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{edge_colors[i]}" stroke-width="5" stroke-linecap="round"/>'
        )
        out.append(f'<circle cx="{x1:.1f}" cy="{y1:.1f}" r="4" fill="#263238"/>')

        if i < len(wall_info):
            name, length, height = wall_info[i]
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            # Desplazar la etiqueta hacia el interior del polígono
            vx, vy = cx - mx, cy - my
            norm = math.hypot(vx, vy) or 1.0
            lx, ly = mx + vx / norm * 22, my + vy / norm * 22
            angle = math.degrees(math.atan2(y2 - y1, x2 - x1))
            if angle > 90:
                angle -= 180
            elif angle < -90:
                angle += 180
            label = f"{name}: {length:.2f} m · alto {height:.2f} m"
            out.append(
                f'<text x="{lx:.1f}" y="{ly + 4:.1f}" text-anchor="middle" '
                f'transform="rotate({angle:.1f} {lx:.1f} {ly:.1f})" font-family="sans-serif" '
                f'font-size="11" font-weight="600" fill="#1f2937" '
                'style="paint-order:stroke;stroke:#ffffff;stroke-width:4;stroke-linejoin:round">'
                f"{escape(label)}</text>"
            )
    out.append("</svg>")
    return "".join(out)
