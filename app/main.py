"""Punto de entrada de la aplicación NiceGUI (UI v2)."""

from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

# Permite ejecutar `python app/main.py` sin instalar el paquete.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nicegui import app, ui  # noqa: E402

from app.core import engine  # noqa: E402
from app.core.models import WallPosition  # noqa: E402
from app.core.projects_store import ProjectStore, create_project_store  # noqa: E402
from app.ui.inputs import (  # noqa: E402
    WALL_ICONS,
    FormState,
    RoomCalculation,
    build_inputs,
    state_from_dict,
    state_to_dict,
    to_room_input,
)
from app.ui.results import render_results  # noqa: E402
from app.ui.verification import render_verification  # noqa: E402
from app.ui.viewer2d import ceiling_notes, ceiling_svg, room_plan_svg, wall_svg  # noqa: E402
from app.ui.viewer3d import build_scene  # noqa: E402

_V2_CSS = """
<style>
:root {
  --v2-bg: #f4f7fb;
  --v2-ink: #0f172a;
  --v2-muted: #64748b;
  --v2-border: #e2e8f0;
  --v2-primary: #0f766e;
}
body { background: var(--v2-bg); color: var(--v2-ink); }
.nicegui-content { padding: 0 !important; }
.page-container { max-width: 1460px; margin: 0 auto; padding: 0 22px 36px; }
.app-header {
  background: linear-gradient(120deg, #0f766e 0%, #115e59 58%, #134e4a 100%);
  color: #fff;
  box-shadow: 0 8px 24px rgba(15, 118, 110, .20);
}
.app-header .header-subtitle { color: rgba(255,255,255,.78); font-size: 12px; letter-spacing: .02em; }
.hero-card {
  background: linear-gradient(120deg, #ffffff 0%, #effcf9 100%);
  border: 1px solid #ccfbf1;
  border-radius: 18px;
  box-shadow: 0 8px 24px rgba(15, 23, 42, .05);
}
.section-card {
  background: #fff;
  border: 1px solid var(--v2-border);
  border-radius: 16px;
  box-shadow: 0 6px 20px rgba(15, 23, 42, .05);
}
.kpi-card {
  background: #f8fafc;
  border: 1px solid var(--v2-border);
  border-radius: 14px;
  box-shadow: none;
}
.kpi-label { font-size: 12px; color: var(--v2-muted); }
.kpi-value { font-size: 22px; font-weight: 700; color: var(--v2-ink); line-height: 1.15; }
.v2-tabs {
  background: #fff;
  border: 1px solid var(--v2-border);
  border-radius: 14px;
  box-shadow: 0 4px 16px rgba(15, 23, 42, .04);
  padding: 4px;
}
.v2-tabs .q-tab {
  border-radius: 10px;
  min-height: 44px;
  color: #475569;
  font-weight: 600;
  letter-spacing: 0;
}
.v2-tabs .q-tab--active { background: var(--v2-primary); color: #fff; }
.v2-tabs .q-tab__indicator { display: none; }
.q-tab-panels { background: transparent !important; }
.q-tab-panel { padding: 14px 0 !important; }
.wall-expansion {
  border: 1px solid var(--v2-border);
  border-radius: 14px;
  background: #fff;
  margin-top: 10px;
  box-shadow: 0 2px 10px rgba(15, 23, 42, .04);
}
.wall-expansion .q-item { min-height: 52px; }
.wall-expansion .q-item__label { font-weight: 600; }
.opening-row {
  background: #f8fafc;
  border: 1px dashed #cbd5e1;
  border-radius: 12px;
  padding: 10px;
}
.segmented { background: #f1f5f9; border-radius: 12px; padding: 4px; }
.segmented .q-btn { border-radius: 9px; padding: 4px 12px; }
.panel-card {
  border: 1px solid var(--v2-border);
  border-radius: 12px;
  box-shadow: none;
}
.empty-card {
  align-items: center;
  text-align: center;
  padding: 42px 20px;
  border-radius: 16px;
  border: 1px dashed #cbd5e1;
  background: #fff;
}
.material-table { border-radius: 12px; overflow: hidden; }
.material-table thead tr { background: #f8fafc; }
.material-table th { font-weight: 600; color: #334155; }
.action-button { box-shadow: 0 8px 20px rgba(15, 118, 110, .25); }
.app-footer { display: flex; justify-content: center; padding: 22px 0 8px; }
.app-footer a { color: #64748b; font-size: 12px; text-decoration: none; letter-spacing: .01em; }
.app-footer a:hover { color: var(--v2-primary); text-decoration: underline; }
.legend-row { display: flex; flex-wrap: wrap; gap: 14px; align-items: center; }
.legend-item { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; color: #475569; }
.legend-dot { width: 10px; height: 10px; border-radius: 3px; display: inline-block; }
</style>
"""


_EXPORT_JS = """
<script>
window.__exportSvgToPng = async function(wrapperId, filename, scale) {
  scale = scale || 2.5;
  const wrapper = document.getElementById(wrapperId);
  if (!wrapper) return false;
  const svg = wrapper.querySelector('svg');
  if (!svg) return false;
  const vb = svg.viewBox && svg.viewBox.baseVal;
  const w = (vb && vb.width) || 900;
  const h = (vb && vb.height) || 700;
  const clone = svg.cloneNode(true);
  clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
  clone.setAttribute('width', String(w));
  clone.setAttribute('height', String(h));
  clone.style.width = w + 'px';
  clone.style.height = h + 'px';
  clone.style.maxWidth = 'none';
  clone.style.margin = '0';
  clone.style.background = '#ffffff';
  const xml = new XMLSerializer().serializeToString(clone);
  const blob = new Blob([xml], {type: 'image/svg+xml;charset=utf-8'});
  const url = URL.createObjectURL(blob);
  try {
    const img = new Image();
    await new Promise((resolve, reject) => { img.onload = resolve; img.onerror = reject; img.src = url; });
    const canvas = document.createElement('canvas');
    canvas.width = Math.max(1, Math.ceil(w * scale));
    canvas.height = Math.max(1, Math.ceil(h * scale));
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
    const link = document.createElement('a');
    link.href = canvas.toDataURL('image/png');
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    return true;
  } finally {
    URL.revokeObjectURL(url);
  }
};
</script>
"""


def _safe_name(text: str) -> str:
    return "".join(ch.lower() if ch.isalnum() else "_" for ch in text).strip("_") or "plano"


def _png_button(wrapper_id: str, filename: str) -> None:
    async def handler() -> None:
        ok = await ui.run_javascript(
            f"return await window.__exportSvgToPng({wrapper_id!r}, {filename!r}, 2.5);"
        )
        if not ok:
            ui.notify("No se pudo exportar la imagen PNG", type='warning')

    ui.button(icon='image', on_click=handler).props(
        'flat round dense color=primary'
    ).tooltip("Descargar esta imagen en PNG (plano de referencia para obra).")


def _legend_item(color: str, text: str) -> None:
    ui.html(
        f'<span class="legend-item"><span class="legend-dot" style="background:{color}"></span>{text}</span>',
        sanitize=False,
    )


_PROJECT_STORE: ProjectStore | None = None


def _get_store() -> ProjectStore:
    global _PROJECT_STORE
    if _PROJECT_STORE is None:
        _PROJECT_STORE = create_project_store()
    return _PROJECT_STORE


def _browser_user_id() -> str:
    """Identificador estable del navegador (cookie firmada de sesión)."""

    try:
        session_id = app.storage.browser.get("id")
        if isinstance(session_id, str) and session_id:
            return session_id
    except Exception:
        pass
    return "local-session"


@app.get('/healthz')
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@ui.page('/')
def index() -> None:
    ui.page_title("Calculadora Placo / Pladur")
    ui.colors(
        primary="#0f766e",
        secondary="#334155",
        accent="#d97706",
        positive="#16a34a",
        negative="#dc2626",
        warning="#d97706",
        info="#0284c7",
    )
    ui.add_head_html(_V2_CSS)
    ui.add_head_html(_EXPORT_JS)

    store = _get_store()
    user_id = _browser_user_id()
    storage_error_shown = {"value": False}

    def _storage_error(exc: Exception, action: str) -> None:
        if not storage_error_shown["value"]:
            storage_error_shown["value"] = True
            ui.notify(f"No se pudo {action} en el almacén de proyectos: {exc}", type='warning')

    saved_data = None
    try:
        saved_data = store.get_current(user_id)
    except Exception as exc:
        _storage_error(exc, "leer el estado")
        saved_data = None
    restored_calculated = False
    if isinstance(saved_data, dict):
        state = state_from_dict(saved_data)
        restored_calculated = bool(saved_data.get("calculated"))
    else:
        state = FormState()

    viewer_index = {"value": 0}
    viewer_room_index = {"value": 0}
    last_saved = {"value": None}
    project_select = None

    results_box = None
    viewer_box = None
    verify_box = None

    def _encode(payload: dict) -> str:
        return json.dumps(payload, ensure_ascii=False, sort_keys=True)

    def _stored_projects() -> dict:
        try:
            return store.list_projects(user_id)
        except Exception as exc:
            _storage_error(exc, "listar los proyectos")
            return {}

    def save_current(force: bool = False) -> None:
        try:
            payload = state_to_dict(state)
            encoded = _encode(payload)
            if force or encoded != last_saved["value"]:
                store.set_current(user_id, payload)
                last_saved["value"] = encoded
                storage_error_shown["value"] = False
        except Exception as exc:
            _storage_error(exc, "autoguardar el estado")

    def autosave() -> None:
        save_current(force=False)

    def save_project() -> None:
        name = (state.project_name or "").strip() or f"Proyecto {len(_stored_projects()) + 1}"
        state.project_name = name
        payload = state_to_dict(state)
        try:
            store.save_project(user_id, name, payload)
            store.set_current(user_id, payload)
        except Exception as exc:
            ui.notify(f"No se pudo guardar el proyecto: {exc}", type='negative')
            return
        projects = _stored_projects()
        last_saved["value"] = _encode(payload)
        if project_select is not None:
            project_select.set_options({"": "— Elegir proyecto —", **{key: key for key in sorted(projects)}})
        ui.notify(f"Proyecto «{name}» guardado", type='positive')

    def new_project() -> None:
        fresh = FormState(project_name="Mi casa")
        payload = state_to_dict(fresh)
        try:
            store.set_current(user_id, payload)
        except Exception as exc:
            ui.notify(f"No se pudo crear el proyecto: {exc}", type='negative')
            return
        last_saved["value"] = _encode(payload)
        ui.navigate.reload()

    def load_project(event) -> None:
        name = event.value
        if not name:
            return
        try:
            data = store.get_project(user_id, name)
        except Exception as exc:
            ui.notify(f"No se pudo abrir el proyecto: {exc}", type='negative')
            return
        if not isinstance(data, dict):
            ui.notify("No se encontró el proyecto seleccionado", type='warning')
            return
        try:
            store.set_current(user_id, data)
        except Exception as exc:
            ui.notify(f"No se pudo abrir el proyecto: {exc}", type='negative')
            return
        ui.navigate.reload()

    def export_project_json() -> None:
        payload = state_to_dict(state)
        raw = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        ui.download(raw, filename=f"{_safe_name(state.project_name)}.json")

    async def import_project_json(event) -> None:
        try:
            data = await event.file.json()
            if not isinstance(data, dict):
                raise ValueError("El archivo no contiene un proyecto válido")
            imported = state_from_dict(data)
            payload = state_to_dict(imported)
            payload["calculated"] = bool(data.get("calculated", False))
            store.set_current(user_id, payload)
        except Exception as exc:
            ui.notify(f"JSON no válido: {exc}", type='negative')
            return
        ui.notify("Proyecto importado; recargando…", type='positive')
        ui.navigate.reload()

    def draw_results() -> None:
        if results_box is None:
            return
        results_box.clear()
        with results_box:
            render_results(state)

    def draw_verification() -> None:
        if verify_box is None:
            return
        verify_box.clear()
        with verify_box:
            render_verification(state)

    def draw_viewer() -> None:
        if viewer_box is None:
            return
        viewer_box.clear()
        with viewer_box:
            if not state.calculations:
                with ui.card().classes('empty-card w-full'):
                    ui.icon('visibility').classes('text-grey-5 text-6xl')
                    ui.label("Todavía no hay nada que visualizar").classes('text-h6 q-mt-sm')
                    ui.label("Pulsa «Calcular» para generar los planos y la vista 3D.").classes(
                        'text-caption text-grey-7'
                    )
                return

            room_idx = max(0, min(viewer_room_index["value"], len(state.calculations) - 1))
            with ui.row().classes('w-full items-center gap-3'):
                if len(state.calculations) > 1:
                    ui.icon('meeting_room').classes('text-primary text-2xl')
                    ui.select(
                        {str(i): c.name for i, c in enumerate(state.calculations)},
                        label="Habitación a visualizar",
                        value=str(room_idx),
                        on_change=lambda e: (
                            viewer_room_index.__setitem__("value", int(e.value)),
                            viewer_index.__setitem__("value", 0),
                            draw_viewer(),
                        ),
                    ).props('outlined dense').classes('w-60').tooltip(
                        "Elige la habitación de la casa que quieres ver en planta y 3D."
                    )
            calc = state.calculations[room_idx]
            if len(calc.results) > 1:
                with ui.row().classes('w-full items-center gap-3'):
                    ui.icon('compare_arrows').classes('text-primary text-2xl')
                    ui.select(
                        {str(i): f"{r.brand.label}" for i, r in enumerate(calc.results)},
                        label="Marca a visualizar",
                        value=str(min(viewer_index["value"], len(calc.results) - 1)),
                        on_change=lambda e: (
                            viewer_index.__setitem__("value", int(e.value)),
                            draw_viewer(),
                        ),
                    ).props('outlined dense').classes('w-60').tooltip(
                        "Con «Indiferente» se calculan dos alternativas; elige cuál quieres ver."
                    )

            idx = max(0, min(viewer_index["value"], len(calc.results) - 1))
            result = calc.results[idx]

            with ui.card().classes('section-card w-full'):
                with ui.row().classes('items-center gap-3'):
                    ui.avatar('architecture', color='primary', text_color='white', rounded=True)
                    with ui.column().classes('gap-0'):
                        ui.label(f"{calc.name} · {result.brand.label} · Visor 2D").classes('text-h5 q-ma-none')
                        ui.label(
                            "Plantas, alzados por cara/capa y detalles; todo sale del mismo despiece que la lista "
                            "de materiales."
                        ).classes('text-caption text-grey-7')
                with ui.row().classes('legend-row q-mt-sm'):
                    _legend_item('#1565c0', 'Juntas de placa')
                    _legend_item('#fb8c00', 'Montantes / perfiles')
                    _legend_item('#c62828', 'Cuelgues / huecos')
                    _legend_item('#e65100', 'Canales perimetrales')

                room_slug = _safe_name(calc.name)
                brand_slug = result.brand.value
                if result.shape is not None:
                    with ui.card().classes('panel-card w-full q-mt-md'):
                        with ui.row().classes('w-full items-center justify-between'):
                            with ui.row().classes('items-center gap-2'):
                                ui.icon('home_work').classes('text-primary text-xl')
                                ui.label("Planta de la habitación").classes('text-subtitle1 q-ma-none')
                                ui.icon('info_outline').classes('text-grey-6 cursor-help text-base').tooltip(
                                    "Forma aproximada de la habitación a partir de los cuatro largos de pared "
                                    "(cuadrilátero cíclico de máxima área). Las etiquetas indican nombre, largo y alto "
                                    "de cada pared."
                                )
                            plan_wrapper_id = f"plan_{room_idx}_{idx}"
                            _png_button(plan_wrapper_id, f"planta_{room_slug}_{brand_slug}.png")
                        ui.label(result.shape.note).classes('text-caption text-grey-7')
                        corners = list(result.shape.corners)
                        wall_by_pos = {w.position: w for w in result.walls}
                        wall_info = []
                        for i, pos in enumerate(WallPosition):
                            a = corners[i]
                            b = corners[(i + 1) % 4]
                            edge_length = math.dist(a, b)
                            wall = wall_by_pos.get(pos)
                            height = (
                                wall.height
                                if wall is not None
                                else state.rooms[room_idx].walls[pos.value].height_m
                            )
                            wall_info.append((pos.label, edge_length, height))
                        ui.html(room_plan_svg(result.shape, wall_info), sanitize=False).classes('w-full').props(
                            f'id="{plan_wrapper_id}"'
                        )

                if result.walls:
                    for wall in result.walls:
                        with ui.card().classes('section-card w-full'):
                            with ui.row().classes('items-center justify-between'):
                                with ui.row().classes('items-center gap-2'):
                                    ui.icon(WALL_ICONS.get(wall.position, 'wall')).classes(
                                        'text-primary text-2xl'
                                    )
                                    ui.label(wall.position.label).classes('text-h6 q-ma-none')
                                    ui.badge(
                                        f"{wall.length:.2f} × {wall.height:.2f} m", color='grey-7', outline=True
                                    )
                                with ui.row().classes('items-center gap-2'):
                                    ui.badge(f"{wall.faces} cara(s)", color='primary', outline=True)
                                    ui.badge(f"{wall.boards_per_face} capa(s)", color='info', outline=True)
                                    ui.badge(f"Perfil {wall.profile}", color='grey-7', outline=True)
                                    ui.badge(
                                        f"Mod. {wall.modulation_m * 1000:g} mm", color='grey-7', outline=True
                                    )
                            ui.label(
                                "Se colocan primero placas completas y solo se corta el remate. Cotas inferiores: "
                                "distancia entre ejes de montantes (arranque en el muro, 0 mm). Cada placa lleva su "
                                "medida de corte en mm (ancho × alto). Las filas alternan placas completas y "
                                "desplazadas media placa (contrapeo); compare caras/capas."
                            ).classes('text-caption text-grey-7 q-mt-xs')

                            panels = list(wall.layout.panels) if wall.layout.panels else []
                            if not panels:
                                wrapper_id = f"wall_{room_idx}_{idx}_{wall.position.value}"
                                with ui.row().classes('w-full items-center justify-between q-mt-sm'):
                                    ui.label("Alzado de pared").classes('text-caption text-weight-medium')
                                    _png_button(
                                        wrapper_id,
                                        f"pared_{wall.position.value}_{room_slug}_{brand_slug}.png",
                                    )
                                ui.html(wall_svg(wall), sanitize=False).classes('w-full').props(
                                    f'id="{wrapper_id}"'
                                )
                            elif len(panels) == 1:
                                p = panels[0]
                                wrapper_id = (
                                    f"wall_{room_idx}_{idx}_{wall.position.value}_{p.face}_{p.layer}"
                                )
                                with ui.row().classes('w-full items-center justify-between q-mt-sm'):
                                    ui.label(
                                        f"Cara {p.face} de {wall.faces} · Capa {p.layer} de {wall.boards_per_face}"
                                    ).classes('text-caption text-weight-medium')
                                    _png_button(
                                        wrapper_id,
                                        f"pared_{wall.position.value}_c{p.face}l{p.layer}_{room_slug}_{brand_slug}.png",
                                    )
                                ui.html(wall_svg(wall, p), sanitize=False).classes('w-full').props(
                                    f'id="{wrapper_id}"'
                                )
                            else:
                                with ui.grid(columns=2).classes('w-full gap-4 q-mt-sm'):
                                    for p in panels:
                                        wrapper_id = (
                                            f"wall_{room_idx}_{idx}_{wall.position.value}_{p.face}_{p.layer}"
                                        )
                                        with ui.card().classes('panel-card w-full'):
                                            with ui.row().classes('w-full items-center justify-between'):
                                                ui.label(
                                                    f"Cara {p.face} de {wall.faces} · Capa {p.layer} de {wall.boards_per_face}"
                                                ).classes('text-caption text-weight-medium')
                                                _png_button(
                                                    wrapper_id,
                                                    f"pared_{wall.position.value}_c{p.face}l{p.layer}_{room_slug}_{brand_slug}.png",
                                                )
                                            ui.html(wall_svg(wall, p), sanitize=False).classes('w-full').props(
                                                f'id="{wrapper_id}"'
                                            )
                else:
                    with ui.card().classes('panel-card w-full'):
                        ui.label("Paredes no incluidas en el modelo seleccionado.").classes(
                            'text-caption text-grey-7'
                        )

                if result.ceiling is not None:
                    with ui.card().classes('section-card w-full'):
                        with ui.row().classes('items-center justify-between'):
                            with ui.row().classes('items-center gap-2'):
                                ui.icon('roofing').classes('text-primary text-2xl')
                                ui.label("Techo").classes('text-h6 q-ma-none')
                            shape = result.ceiling.shape or result.shape
                            if shape is not None and len(shape.corners) == 4:
                                corners = shape.corners
                                sides = [math.dist(corners[i], corners[(i + 1) % 4]) for i in range(4)]
                                perimeter = sum(sides)
                                sides_txt = " / ".join(f"{s:.2f}" for s in sides)
                                caption = (
                                    f"Superficie {result.ceiling.area:.2f} m² · perímetro {perimeter:.2f} m · "
                                    f"lados (frontal/derecha/fondo/izquierda): {sides_txt} m · mismo polígono que la planta"
                                )
                            else:
                                caption = f"{result.ceiling.length:.2f} × {result.ceiling.width:.2f} m"
                            ui.label(caption).classes('text-caption text-grey-7')
                        ui.label(
                            f"{result.ceiling.note} · Se usan placas completas y solo se corta el remate; la "
                            "orientación se elige automáticamente evitando empalmes y usando menos placas. "
                            "Cada placa lleva su medida de corte en mm (ancho × largo)."
                        ).classes('text-caption text-grey-7')
                        for note in ceiling_notes(result.ceiling):
                            ui.label(note).classes('text-caption text-grey-7')
                        layers = list(result.ceiling.layout.layers)
                        if len(layers) > 1:
                            ui.label(
                                "Se muestran todas las capas del techo. Cada capa alterna filas de placas completas y "
                                "filas desplazadas media placa (p. ej. 120-120 / 60-120-60); entre capas también se "
                                "contrapean las juntas (≥400 mm; se busca media placa)."
                            ).classes('text-caption text-grey-7')
                            with ui.grid(columns=2).classes('w-full gap-4 q-mt-sm'):
                                for panel in layers:
                                    wrapper_id = f"ceil_{room_idx}_{idx}_{panel.layer}"
                                    with ui.card().classes('panel-card w-full'):
                                        with ui.row().classes('w-full items-center justify-between'):
                                            ui.label(
                                                f"Techo · Capa {panel.layer} de {len(layers)}"
                                            ).classes('text-caption text-weight-medium')
                                            _png_button(
                                                wrapper_id,
                                                f"techo_capa{panel.layer}_{room_slug}_{brand_slug}.png",
                                            )
                                        ui.html(
                                            ceiling_svg(result.ceiling, panel=panel), sanitize=False
                                        ).classes('w-full').props(f'id="{wrapper_id}"')
                        else:
                            if result.ceiling.kind.value == "continuo_simple":
                                ui.label(
                                    "Cada fila alterna placas completas y desplazadas media placa (aparejo tipo ladrillo). "
                                    "Para contrapear también entre capas, pon «Capas de placa» = 2 en Datos → Techo."
                                ).classes('text-caption text-grey-7')
                            layer_label = layers[0].layer if layers else 0
                            wrapper_id = f"ceil_{room_idx}_{idx}_{layer_label}"
                            with ui.row().classes('w-full items-center justify-between q-mt-sm'):
                                ui.label("Planta del techo").classes('text-caption text-weight-medium')
                                _png_button(
                                    wrapper_id,
                                    f"techo_{room_slug}_{brand_slug}.png",
                                )
                            ui.html(
                                ceiling_svg(result.ceiling, panel=layers[0] if layers else None),
                                sanitize=False,
                            ).classes('w-full').props(f'id="{wrapper_id}"')
                else:
                    ui.label("Techo no incluido en el modelo seleccionado.").classes(
                        'text-caption text-grey-7 q-pa-sm'
                    )

            with ui.card().classes('section-card w-full'):
                with ui.row().classes('items-center gap-3'):
                    ui.avatar('view_in_ar', color='primary', text_color='white', rounded=True)
                    with ui.column().classes('gap-0'):
                        ui.label("Vista 3D de la habitación").classes('text-h5 q-ma-none')
                        ui.label(
                            "Vista aproximada para comprobar la forma y la distribución de capas; no se usa para "
                            "medir. Oculta capas con las casillas."
                        ).classes('text-caption text-grey-7')
                scene_container = ui.column().classes('w-full q-mt-sm')
                build_scene(scene_container, result)

    def refresh_all() -> None:
        draw_results()
        draw_viewer()
        draw_verification()

    def run_calculation(notify: bool = True) -> None:
        calculations: list[RoomCalculation] = []
        try:
            for room in state.rooms:
                room_input = to_room_input(state, room)
                calculations.append(RoomCalculation(name=room.name, results=engine.calculate(room_input)))
            state.calculations = calculations
        except Exception as exc:  # pragma: no cover - protección de UI
            state.calculations = []
            if notify:
                ui.notify(f"No se pudo calcular: {exc}", type='negative')
            refresh_all()
            return
        viewer_index["value"] = 0
        viewer_room_index["value"] = 0
        save_current(force=True)
        refresh_all()
        if notify:
            ui.notify(f"Cálculo actualizado ({len(calculations)} habitación(es))", type='positive')

    with ui.header(elevated=True, fixed=False).classes('app-header items-center justify-between px-6 py-3'):
        with ui.row().classes('items-center gap-3'):
            ui.avatar('construction', color='white', text_color='primary', rounded=True)
            with ui.column().classes('gap-0'):
                ui.label("Calculadora de instalaciones Placo® / Pladur®").classes('text-h5 q-ma-none')
                ui.label(
                    "Placa de yeso laminado · cantidades, manuales, contrapeo y verificación"
                ).classes('header-subtitle')
        ui.button("Calcular", icon='calculate', on_click=lambda: run_calculation()).props(
            'unelevated color=white text-color=primary no-caps'
        ).classes('action-button').tooltip("Recalcula con los datos actuales de la pestaña Datos.")

    with ui.column().classes('page-container w-full gap-3'):
        with ui.card().classes('hero-card w-full'):
            with ui.row().classes('items-center justify-between'):
                with ui.column().classes('gap-1'):
                    ui.label("Planifica, visualiza y verifica tu instalación").classes('text-h5 q-ma-none')
                    ui.label(
                        "Cada pared con su largo y alto propios; el techo se deduce con la misma planta poligonal. "
                        "Cada partida indica si es Manual, Derivado o Supuesto."
                    ).classes('text-caption text-grey-7')
                with ui.row().classes('items-center gap-2'):
                    ui.badge("Placo® + Pladur®", color='primary', outline=True)
                    ui.badge("Sin precios", color='grey-7', outline=True)
                    ui.badge("Trazabilidad al manual", color='positive', outline=True)
            with ui.row().classes('w-full items-end gap-3 q-mt-sm'):
                ui.input(
                    "Proyecto",
                    value=state.project_name,
                    on_change=lambda e: setattr(state, "project_name", (e.value or "").strip() or "Mi casa"),
                ).props('outlined dense').classes('w-56').tooltip(
                    "Nombre del proyecto; se usa al guardar y al exportar el JSON."
                )
                ui.button("Guardar", icon='save', on_click=save_project).props(
                    'unelevated color=primary no-caps'
                ).tooltip("Guarda el proyecto con este nombre en este navegador.")
                project_select = ui.select(
                    {"": "— Abrir proyecto —", **{key: key for key in sorted(_stored_projects())}},
                    label="Proyectos guardados",
                    value="",
                    on_change=load_project,
                ).props('outlined dense').classes('w-56').tooltip(
                    "Abre un proyecto guardado en este navegador (se recarga la página)."
                )
                ui.button("Nuevo", icon='note_add', on_click=new_project).props(
                    'outline color=primary no-caps'
                ).tooltip("Crea un proyecto vacío con una habitación por defecto.")
                ui.button("Exportar JSON", icon='download', on_click=export_project_json).props(
                    'outline color=primary no-caps'
                ).tooltip("Descarga el proyecto como archivo JSON para copia de seguridad o para otro equipo.")
                ui.upload(
                    label="Importar JSON",
                    auto_upload=True,
                    on_upload=import_project_json,
                    max_file_size=2_000_000,
                ).props('flat dense color=primary').classes('w-44').tooltip(
                    "Carga un proyecto exportado previamente en JSON."
                )
                backend_label = "Supabase" if store.backend == "supabase" else "Local"
                ui.badge(f"Autoguardado · {backend_label}", color='positive', outline=True).tooltip(
                    "El estado se guarda automáticamente en este navegador; al volver a abrir la app se recupera. "
                    "Con DATABASE_URL los proyectos se guardan en Supabase."
                )

        with ui.tabs().classes('v2-tabs w-full') as tabs:
            tab_data = ui.tab("Datos", icon='edit_note')
            tab_results = ui.tab("Resultados", icon='inventory_2')
            tab_viewer = ui.tab("Visor 2D / 3D", icon='architecture')
            tab_verify = ui.tab("Verificación", icon='fact_check')

        with ui.tab_panels(tabs, value=tab_data).classes('w-full'):
            with ui.tab_panel(tab_data):
                build_inputs(state, run_calculation)
            with ui.tab_panel(tab_results):
                results_box = ui.column().classes('w-full gap-4')
            with ui.tab_panel(tab_viewer):
                viewer_box = ui.column().classes('w-full gap-4')
            with ui.tab_panel(tab_verify):
                verify_box = ui.column().classes('w-full gap-4')

        if restored_calculated:
            run_calculation(notify=False)
        else:
            refresh_all()
        last_saved["value"] = _encode(state_to_dict(state))
        ui.timer(3.0, autosave, immediate=False)
        ui.html(
            '<a href="https://github.com/josemichaves" target="_blank" rel="noopener noreferrer">'
            'Created with ❤️ by Josemi Chaves and AI'
            '</a>',
            sanitize=False,
        ).classes('app-footer w-full')


def _server_config() -> tuple[str, int, str]:
    port = int(os.environ.get("PORT", "8080"))
    cloud = bool(os.environ.get("PORT") or os.environ.get("RENDER"))
    host = os.environ.get("HOST") or ("0.0.0.0" if cloud else "127.0.0.1")
    secret = (os.environ.get("STORAGE_SECRET") or "").strip()
    if not secret:
        if cloud:
            raise RuntimeError(
                "Configura STORAGE_SECRET (cadena larga y aleatoria) para producción."
            )
        secret = "drywall-calculator-local-secret"
    return host, port, secret


if __name__ in {"__main__", "__mp_main__"}:
    host, port, storage_secret = _server_config()
    ui.run(
        title="Calculadora Placo / Pladur",
        host=host,
        port=port,
        reload=False,
        show=False,
        storage_secret=storage_secret,
    )
