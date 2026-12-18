"""Visor 3D de la habitación con la forma real aproximada y capas conmutables."""

from __future__ import annotations

import math

from nicegui import ui

from ..core.models import BrandResult, WallPosition

WALL_ORDER = (WallPosition.FRONT, WallPosition.RIGHT, WallPosition.BACK, WallPosition.LEFT)


def _set_visible(objects: list, value: bool) -> None:
    for obj in objects:
        obj.visible(bool(value))


def _fallback_shape(result: BrandResult) -> tuple[tuple[float, float], ...]:
    walls = {w.position: w for w in result.walls}
    front = walls[WallPosition.FRONT].length if WallPosition.FRONT in walls else 3.0
    right = walls[WallPosition.RIGHT].length if WallPosition.RIGHT in walls else 4.0
    if result.ceiling is not None:
        w, d = result.ceiling.width, result.ceiling.length
    else:
        w, d = front, right
    return ((0.0, 0.0), (w, 0.0), (w, d), (0.0, d))


def build_scene(container, result: BrandResult) -> None:
    walls = {w.position: w for w in result.walls}
    ceiling = result.ceiling
    corners = list(result.shape.corners) if result.shape is not None and len(result.shape.corners) == 4 else list(_fallback_shape(result))

    xs = [p[0] for p in corners]
    ys = [p[1] for p in corners]
    cx = (min(xs) + max(xs)) / 2
    cy = (min(ys) + max(ys)) / 2
    span = max(max(xs) - min(xs), max(ys) - min(ys), 1.0)
    wall_heights = [w.height for w in result.walls]
    ceiling_z = sum(wall_heights) / len(wall_heights) if wall_heights else 2.6
    max_height = max(wall_heights) if wall_heights else ceiling_z

    camera = ui.scene.perspective_camera()
    camera.x = cx + span * 0.75
    camera.y = cy - span * 1.35
    camera.z = max_height * 1.85
    camera.look_at_x = cx
    camera.look_at_y = cy
    camera.look_at_z = max_height / 2

    boards_objs: list = []
    stud_objs: list = []
    ceiling_objs: list = []

    with container:
        with ui.scene(width=820, height=460, camera=camera, background_color='#f1f5f9') as scene:
            def box(width: float, height_: float, depth: float, x: float, y: float, z: float, color: str, opacity: float):
                return scene.box(width=width, height=height_, depth=depth).move(x=x, y=y, z=z).material(color, opacity)

            for idx, pos in enumerate(WALL_ORDER):
                wall = walls.get(pos)
                if wall is None:
                    continue
                p1 = corners[idx]
                p2 = corners[(idx + 1) % 4]
                dx, dy = p2[0] - p1[0], p2[1] - p1[1]
                length = math.hypot(dx, dy)
                if length <= 1e-6:
                    continue
                ux, uy = dx / length, dy / length
                # Normal interior (polígono en sentido antihorario)
                nx, ny = -uy, ux
                mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
                angle = math.atan2(dy, dx)
                h = wall.height

                # Placa de la pared (caja girada en planta)
                boards_objs.append(
                    scene.box(width=length, height=0.05, depth=h)
                    .move(x=mx, y=my, z=h / 2)
                    .rotate(0, 0, angle)
                    .material('#d6e4f0', 0.92)
                )

                # Huecos de la pared, en coordenadas locales del muro
                for opening in wall.layout.openings:
                    s = opening.x + opening.width / 2
                    ox = p1[0] + ux * s + nx * 0.03
                    oy = p1[1] + uy * s + ny * 0.03
                    boards_objs.append(
                        scene.box(width=opening.width, height=0.08, depth=opening.height)
                        .move(x=ox, y=oy, z=opening.y + opening.height / 2)
                        .rotate(0, 0, angle)
                        .material('#1f2937', 1.0)
                    )

                # Estructura: montantes verticales
                for stud in wall.layout.stud_positions:
                    sx = p1[0] + ux * stud
                    sy = p1[1] + uy * stud
                    stud_objs.append(box(0.045, 0.045, h, sx, sy, h / 2, '#f59e0b', 0.95))

            # Techo con la forma de la planta (polígono extruido)
            if ceiling is not None:
                outline = [[p[0], p[1]] for p in corners]
                ceiling_objs.append(
                    scene.extrusion(outline=outline, height=0.045)
                    .move(x=0, y=0, z=ceiling_z)
                    .material('#6fa8dc', 0.72, 'both')
                )

        with ui.row().classes('items-center gap-4 q-mt-sm'):
            if boards_objs:
                ui.checkbox('Placas', value=True, on_change=lambda e: _set_visible(boards_objs, bool(e.value))).tooltip(
                    "Muestra u oculta las placas de las paredes."
                )
            if stud_objs:
                ui.checkbox(
                    'Estructura', value=True, on_change=lambda e: _set_visible(stud_objs, bool(e.value))
                ).tooltip("Muestra u oculta los montantes verticales de las paredes.")
            if ceiling_objs:
                ui.checkbox('Techo', value=True, on_change=lambda e: _set_visible(ceiling_objs, bool(e.value))).tooltip(
                    "Muestra u oculta el techo con la forma de la planta."
                )
            ui.label('Arrastra para girar; rueda para hacer zoom.').classes('text-caption text-grey-7')
