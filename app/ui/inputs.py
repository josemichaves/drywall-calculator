"""Formulario de entrada v2: modelo, paredes, techo, formato y supuestos."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field, replace
from typing import Callable

from nicegui import ui

from ..core.models import (
    Assumptions,
    BrandResult,
    CeilingConfig,
    CeilingType,
    Manufacturer,
    Opening,
    OpeningKind,
    RoomInput,
    WallConfig,
    WallPosition,
    WallSolution,
    WorkModel,
    min_ceiling_drop_cm,
)

WALL_ICONS = {
    WallPosition.FRONT: 'south',
    WallPosition.RIGHT: 'east',
    WallPosition.BACK: 'north',
    WallPosition.LEFT: 'west',
}

BOARD_WIDTH_OPTIONS = {
    "0.6": "60 cm",
    "0.8": "80 cm",
    "0.9": "90 cm",
    "1.2": "120 cm",
}
BOARD_LENGTH_OPTIONS = {
    "2.0": "2,00 m",
    "2.4": "2,40 m",
    "2.5": "2,50 m",
    "2.6": "2,60 m",
    "2.7": "2,70 m",
    "2.8": "2,80 m",
    "3.0": "3,00 m",
    "3.6": "3,60 m",
}


@dataclass
class OpeningState:
    kind: OpeningKind = OpeningKind.DOOR
    offset: float = 0.5
    width: float = 0.8
    height: float = 2.0
    sill: float = 0.0
    name: str = ""


@dataclass
class WallState:
    solution: WallSolution = WallSolution.TRASDOSADO_AUTOPORTANTE
    profile: str = "auto"  # auto, 48, 70, 90
    modulation_m: float | None = None  # None = automático
    boards_per_face: int = 1
    board_thickness_mm: float = 15.0
    structure: str = "simple"
    braced: bool = False
    insulation: bool = False
    openings: list[OpeningState] = field(default_factory=list)
    length_m: float = 3.0
    height_m: float = 2.6


@dataclass
class CeilingState:
    kind: CeilingType = CeilingType.CONTINUO_SIMPLE
    modulation_m: float | None = None
    boards_per_face: int = 1
    board_thickness_mm: float = 12.5
    finish: str = "estandar"
    wet_zone: bool = False
    insulation: bool = False
    drop_cm: float = 10.0
    profile_orientation: str = "auto"


def _default_walls() -> dict[str, WallState]:
    return {
        WallPosition.FRONT.value: WallState(length_m=3.0, height_m=2.6),
        WallPosition.RIGHT.value: WallState(length_m=4.0, height_m=2.6),
        WallPosition.BACK.value: WallState(length_m=3.0, height_m=2.6),
        WallPosition.LEFT.value: WallState(length_m=4.0, height_m=2.6),
    }


@dataclass
class RoomState:
    name: str = "Habitación 1"
    width: float = 3.0
    length: float = 4.0
    height: float = 2.6
    walls: dict[str, WallState] = field(default_factory=_default_walls)
    ceiling: CeilingState = field(default_factory=CeilingState)


@dataclass
class RoomCalculation:
    name: str
    results: list[BrandResult] = field(default_factory=list)


@dataclass
class FormState:
    project_name: str = "Mi casa"
    brand: Manufacturer = Manufacturer.PLACO
    model: WorkModel = WorkModel.PARED_TECHO
    assumptions: Assumptions = field(default_factory=Assumptions)
    rooms: list[RoomState] = field(default_factory=lambda: [RoomState(name="Habitación 1")])
    active_room: int = 0
    calculations: list[RoomCalculation] = field(default_factory=list)

    def active_room_state(self) -> RoomState:
        if not self.rooms:
            self.rooms.append(RoomState(name="Habitación 1"))
        self.active_room = max(0, min(self.active_room, len(self.rooms) - 1))
        return self.rooms[self.active_room]


def _as_float(value: object, default: float) -> float:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _as_int(value: object, default: int) -> int:
    try:
        return int(round(float(value)))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _as_bool(value: object, default: bool) -> bool:
    return bool(value) if isinstance(value, bool) else (bool(int(value)) if isinstance(value, (int, float)) else default)


def _opening_to_dict(opening: OpeningState) -> dict:
    return {
        "kind": opening.kind.value,
        "offset": opening.offset,
        "width": opening.width,
        "height": opening.height,
        "sill": opening.sill,
        "name": opening.name,
    }


def _opening_from_dict(data: dict) -> OpeningState:
    default = OpeningState()
    kind_value = data.get("kind", default.kind.value)
    try:
        kind = OpeningKind(kind_value)
    except ValueError:
        kind = default.kind
    return OpeningState(
        kind=kind,
        offset=_as_float(data.get("offset"), default.offset),
        width=_as_float(data.get("width"), default.width),
        height=_as_float(data.get("height"), default.height),
        sill=_as_float(data.get("sill"), default.sill),
        name=str(data.get("name", "")),
    )


def _wall_to_dict(wall: WallState) -> dict:
    return {
        "solution": wall.solution.value,
        "profile": wall.profile,
        "modulation_m": wall.modulation_m,
        "boards_per_face": wall.boards_per_face,
        "board_thickness_mm": wall.board_thickness_mm,
        "structure": wall.structure,
        "braced": wall.braced,
        "insulation": wall.insulation,
        "openings": [_opening_to_dict(op) for op in wall.openings],
        "length_m": wall.length_m,
        "height_m": wall.height_m,
    }


def _wall_from_dict(data: dict) -> WallState:
    default = WallState()
    try:
        solution = WallSolution(data.get("solution", default.solution.value))
    except ValueError:
        solution = default.solution
    mod_raw = data.get("modulation_m", default.modulation_m)
    modulation = None if mod_raw in (None, "", "auto") else _as_float(mod_raw, 0.6)
    return WallState(
        solution=solution,
        profile=str(data.get("profile", default.profile)),
        modulation_m=modulation,
        boards_per_face=max(1, _as_int(data.get("boards_per_face"), default.boards_per_face)),
        board_thickness_mm=_as_float(data.get("board_thickness_mm"), default.board_thickness_mm),
        structure=str(data.get("structure", default.structure)),
        braced=_as_bool(data.get("braced"), default.braced),
        insulation=_as_bool(data.get("insulation"), default.insulation),
        openings=[_opening_from_dict(op) for op in data.get("openings", []) if isinstance(op, dict)],
        length_m=_as_float(data.get("length_m"), default.length_m),
        height_m=_as_float(data.get("height_m"), default.height_m),
    )


def _ceiling_to_dict(ceiling: CeilingState) -> dict:
    return {
        "kind": ceiling.kind.value,
        "modulation_m": ceiling.modulation_m,
        "boards_per_face": ceiling.boards_per_face,
        "board_thickness_mm": ceiling.board_thickness_mm,
        "finish": ceiling.finish,
        "wet_zone": ceiling.wet_zone,
        "insulation": ceiling.insulation,
        "drop_cm": ceiling.drop_cm,
        "profile_orientation": ceiling.profile_orientation,
    }


def _ceiling_from_dict(data: dict) -> CeilingState:
    default = CeilingState()
    try:
        kind = CeilingType(data.get("kind", default.kind.value))
    except ValueError:
        kind = default.kind
    mod_raw = data.get("modulation_m", default.modulation_m)
    modulation = None if mod_raw in (None, "", "auto") else _as_float(mod_raw, 0.6)
    return CeilingState(
        kind=kind,
        modulation_m=modulation,
        boards_per_face=max(1, _as_int(data.get("boards_per_face"), default.boards_per_face)),
        board_thickness_mm=_as_float(data.get("board_thickness_mm"), default.board_thickness_mm),
        finish=str(data.get("finish", default.finish)),
        wet_zone=_as_bool(data.get("wet_zone"), default.wet_zone),
        insulation=_as_bool(data.get("insulation"), default.insulation),
        drop_cm=max(0.0, _as_float(data.get("drop_cm"), default.drop_cm)),
        profile_orientation=(
            str(data.get("profile_orientation"))
            if str(data.get("profile_orientation")) in ("auto", "u", "v")
            else default.profile_orientation
        ),
    )


def _room_to_dict(room: RoomState) -> dict:
    return {
        "name": room.name,
        "width": room.width,
        "length": room.length,
        "height": room.height,
        "walls": {pos.value: _wall_to_dict(room.walls[pos.value]) for pos in WallPosition if pos.value in room.walls},
        "ceiling": _ceiling_to_dict(room.ceiling),
    }


def _room_from_dict(data: dict, index: int = 0) -> RoomState:
    raw_walls = data.get("walls", {}) if isinstance(data.get("walls", {}), dict) else {}
    walls = _default_walls()
    for pos in WallPosition:
        if pos.value in raw_walls and isinstance(raw_walls[pos.value], dict):
            walls[pos.value] = _wall_from_dict(raw_walls[pos.value])
    ceiling_data = data.get("ceiling", {})
    ceiling = _ceiling_from_dict(ceiling_data) if isinstance(ceiling_data, dict) else CeilingState()
    return RoomState(
        name=str(data.get("name") or f"Habitación {index + 1}"),
        width=_as_float(data.get("width"), 3.0),
        length=_as_float(data.get("length"), 4.0),
        height=_as_float(data.get("height"), 2.6),
        walls=walls,
        ceiling=ceiling,
    )


def state_to_dict(state: FormState) -> dict:
    """Convierte el estado editable a un diccionario JSON serializable."""

    return {
        "version": 1,
        "project_name": state.project_name,
        "brand": state.brand.value,
        "model": state.model.value,
        "assumptions": {name: getattr(state.assumptions, name) for name in Assumptions.__dataclass_fields__},
        "rooms": [_room_to_dict(room) for room in state.rooms],
        "active_room": state.active_room,
        "calculated": bool(state.calculations),
    }


def state_from_dict(data: dict) -> FormState:
    """Reconstruye un estado desde un diccionario guardado; tolera campos ausentes."""

    fallback = FormState()
    if not isinstance(data, dict):
        return fallback
    try:
        brand = Manufacturer(data.get("brand", fallback.brand.value))
    except ValueError:
        brand = fallback.brand
    try:
        model = WorkModel(data.get("model", fallback.model.value))
    except ValueError:
        model = fallback.model
    default_assumptions = Assumptions()
    raw_assumptions = data.get("assumptions", {}) if isinstance(data.get("assumptions", {}), dict) else {}
    assumption_kwargs = {}
    for name, field_info in Assumptions.__dataclass_fields__.items():
        default_value = getattr(default_assumptions, name)
        raw = raw_assumptions.get(name, default_value)
        assumption_kwargs[name] = _as_float(raw, default_value) if isinstance(default_value, float) else raw
    assumptions = Assumptions(**assumption_kwargs)
    raw_rooms = data.get("rooms", [])
    rooms = [
        _room_from_dict(item, idx)
        for idx, item in enumerate(raw_rooms)
        if isinstance(item, dict)
    ] or fallback.rooms
    active_room = max(0, min(_as_int(data.get("active_room"), 0), len(rooms) - 1))
    return FormState(
        project_name=str(data.get("project_name") or "Mi casa"),
        brand=brand,
        model=model,
        assumptions=assumptions,
        rooms=rooms,
        active_room=active_room,
        calculations=[],
    )


def _mod_value(modulation_m: float | None) -> str:
    if modulation_m is None:
        return "auto"
    return str(int(round(modulation_m * 1000)))


def _parse_mod(value: object) -> float | None:
    if value in (None, "auto", ""):
        return None
    return float(value) / 1000.0


def _num(value: object, fallback: float) -> float:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return fallback


def _int_num(value: object, fallback: int) -> int:
    try:
        return max(1, int(round(float(value))))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return fallback


def to_room_input(state: FormState, room: RoomState | None = None) -> RoomInput:
    room = room or state.active_room_state()
    walls: dict[str, WallConfig] = {}
    for pos in WallPosition:
        ws = room.walls.get(pos.value, WallState())
        openings = tuple(
            Opening(
                name=op.name or f"{op.kind.label} {idx + 1}",
                kind=op.kind,
                offset=op.offset,
                width=op.width,
                height=op.height,
                sill=op.sill,
            )
            for idx, op in enumerate(ws.openings)
        )
        walls[pos.value] = WallConfig(
            solution=ws.solution,
            profile=None if ws.profile == "auto" else ws.profile,
            modulation_m=ws.modulation_m,
            boards_per_face=ws.boards_per_face,
            board_thickness_mm=ws.board_thickness_mm,
            board_length_m=None,
            board_finish="estandar",
            structure=ws.structure,
            braced=ws.braced,
            insulation=ws.insulation,
            openings=openings,
            length_m=ws.length_m,
            height_m=ws.height_m,
        )
    ceiling_state = room.ceiling
    ceiling = CeilingConfig(
        kind=ceiling_state.kind,
        modulation_m=ceiling_state.modulation_m,
        boards_per_face=ceiling_state.boards_per_face,
        board_thickness_mm=ceiling_state.board_thickness_mm,
        board_finish=ceiling_state.finish,
        wet_zone=ceiling_state.wet_zone,
        insulation=ceiling_state.insulation,
        drop_cm=ceiling_state.drop_cm,
        profile_orientation=ceiling_state.profile_orientation,
    )
    return RoomInput(
        width=room.width,
        length=room.length,
        height=room.height,
        brand=state.brand,
        model=state.model,
        walls=walls,
        ceiling=ceiling,
        assumptions=state.assumptions,
    )


def _option_key(value: float, options: dict[str, str]) -> str:
    """Devuelve la clave de un select que coincide numéricamente con ``value``."""

    for key in options:
        try:
            if abs(float(key) - float(value)) < 1e-9:
                return key
        except ValueError:
            continue
    return next(iter(options))


def _tip_icon(text: str):
    return ui.icon('info_outline').classes('text-grey-6 cursor-help text-base').tooltip(text)


def _section_title(title: str, subtitle: str = "", icon: str = "") -> None:
    with ui.row().classes('items-center gap-2 q-mb-none'):
        if icon:
            ui.icon(icon).classes('text-primary text-2xl')
        ui.label(title).classes('text-h6 q-ma-none')
    if subtitle:
        ui.label(subtitle).classes('text-caption text-grey-7')


def _build_opening_row(ws: WallState, idx: int, opening: OpeningState, rerender: Callable[[], None]) -> None:
    with ui.row().classes('opening-row w-full items-end gap-2'):
        ui.select(
            {"door": "Puerta", "window": "Ventana"},
            label="Tipo",
            value=opening.kind.value,
            on_change=lambda e, op=opening: setattr(op, "kind", OpeningKind(e.value)),
        ).props('outlined dense').classes('w-28').tooltip(
            "Puerta: arranca del suelo e interrumpe el canal inferior. Ventana: lleva alféizar y canal de antepecho."
        )
        for label, field_name, min_value, tip in (
            ("Desde izq. (m)", "offset", 0.0, "Distancia desde el extremo izquierdo de la pared hasta el borde izquierdo del hueco."),
            ("Ancho (m)", "width", 0.05, "Ancho horizontal del hueco."),
            ("Alto (m)", "height", 0.05, "Altura vertical del hueco."),
            ("Alféizar (m)", "sill", 0.0, "Altura desde el suelo hasta la base del hueco (0 en puertas)."),
        ):
            ui.number(
                label,
                value=getattr(opening, field_name),
                min=min_value,
                step=0.05,
                precision=2,
                on_change=lambda e, op=opening, f=field_name, fb=getattr(opening, field_name): setattr(
                    op, f, _num(e.value, fb)
                ),
            ).props('outlined dense').classes('w-32').tooltip(tip)

        def remove() -> None:
            if 0 <= idx < len(ws.openings):
                ws.openings.pop(idx)
            rerender()

        ui.button(icon='delete_outline', on_click=remove).props('flat round dense color=negative').tooltip(
            'Eliminar hueco'
        )


def _build_wall_controls(pos: WallPosition, ws: WallState) -> None:
    with ui.expansion(
        pos.label, icon=WALL_ICONS[pos], value=(pos is WallPosition.FRONT)
    ).classes('wall-expansion w-full'):
        with ui.column().classes('w-full gap-4 q-pa-md'):
            with ui.row().classes('w-full items-end gap-3'):
                ui.number(
                    "Largo pared (m)",
                    value=ws.length_m,
                    min=0.2,
                    max=30.0,
                    step=0.1,
                    precision=2,
                    on_change=lambda e: setattr(ws, "length_m", _num(e.value, ws.length_m)),
                ).props('outlined dense').classes('w-36').tooltip(
                    "Largo medido por el interior de esta pared. Las paredes frontal/fondo van de izquierda a derecha; "
                    "las laterales de frente a fondo."
                )
                ui.number(
                    "Alto pared (m)",
                    value=ws.height_m,
                    min=0.5,
                    max=12.0,
                    step=0.1,
                    precision=2,
                    on_change=lambda e: setattr(ws, "height_m", _num(e.value, ws.height_m)),
                ).props('outlined dense').classes('w-36').tooltip(
                    "Alto libre de esta pared (suelo a techo). El manual limita la altura según perfil, placas y modulación."
                )
                ui.select(
                    {
                        WallSolution.TRASDOSADO_AUTOPORTANTE.value: WallSolution.TRASDOSADO_AUTOPORTANTE.label,
                        WallSolution.TABIQUE_AUTOPORTANTE.value: WallSolution.TABIQUE_AUTOPORTANTE.label,
                    },
                    label="Solución",
                    value=ws.solution.value,
                    on_change=lambda e: setattr(ws, "solution", WallSolution(e.value)),
                ).props('outlined dense').classes('w-56').tooltip(
                    "Trasdosado: reviste un muro existente por una cara. Tabique autoportante: pared nueva con placas "
                    "por las dos caras y cámara interior."
                )
                ui.select(
                    {"auto": "Automático", "48": "48 mm", "70": "70 mm", "90": "90 mm"},
                    label="Perfil (ancho)",
                    value=ws.profile,
                    on_change=lambda e: setattr(ws, "profile", e.value),
                ).props('outlined dense').classes('w-40').tooltip(
                    "Ancho del perfil de montante. En Automático se elige el menor (48/70/90) que cumpla la altura "
                    "máxima de la tabla del manual para la modulación y placas indicadas."
                )
            with ui.row().classes('w-full items-end gap-3'):
                ui.select(
                    {"auto": "Automático", "400": "400 mm", "600": "600 mm"},
                    label="Modulación",
                    value=_mod_value(ws.modulation_m),
                    on_change=lambda e: setattr(ws, "modulation_m", _parse_mod(e.value)),
                ).props('outlined dense').classes('w-40').tooltip(
                    "Separación entre ejes de montantes (400 o 600 mm). Debe ser submúltiplo del ancho de placa y "
                    "cumplir la altura máxima del manual."
                )
                ui.number(
                    "Capas/cara",
                    value=ws.boards_per_face,
                    min=1,
                    max=3,
                    step=1,
                    precision=0,
                    on_change=lambda e: setattr(ws, "boards_per_face", _int_num(e.value, ws.boards_per_face)),
                ).props('outlined dense').classes('w-28').tooltip(
                    "Número de capas de placa por cara. Las capas se contrapean entre sí; en tabiques también se "
                    "contrapean las dos caras."
                )
                ui.select(
                    {"12.5": "12,5 mm", "15": "15 mm", "18": "18 mm"},
                    label="Espesor",
                    value=f"{ws.board_thickness_mm:g}",
                    on_change=lambda e: setattr(ws, "board_thickness_mm", float(e.value)),
                ).props('outlined dense').classes('w-32').tooltip(
                    "Espesor de cada placa. La combinación de espesor y número de capas debe estar recogida en la "
                    "tabla de alturas del manual."
                )
                ui.select(
                    {"simple": "Simple", "doble": "Doble / H"},
                    label="Estructura",
                    value=ws.structure,
                    on_change=lambda e: setattr(ws, "structure", e.value),
                ).props('outlined dense').classes('w-36').tooltip(
                    "Simple: una línea de montantes. Doble/H: dos montantes o montantes en H (Placo); "
                    "consulta la tabla de alturas del manual."
                )
            with ui.row().classes('items-center gap-6'):
                ui.switch(
                    "Arriostrado",
                    value=ws.braced,
                    on_change=lambda e: setattr(ws, "braced", bool(e.value)),
                ).tooltip(
                    "Indica que la estructura lleva arriostramientos. En Placo permite altura libre en trasdosados; "
                    "en Pladur usa las columnas de arriostramiento de la tabla."
                )
                ui.switch(
                    "Aislamiento",
                    value=ws.insulation,
                    on_change=lambda e: setattr(ws, "insulation", bool(e.value)),
                ).tooltip("Añade lana mineral a la cámara del trasdosado o tabique.")

            with ui.row().classes('w-full items-center gap-2'):
                ui.icon('door_sliding').classes('text-primary')
                ui.label("Huecos").classes('text-subtitle2 q-ma-none')
                _tip_icon(
                    "Cada hueco descuenta su superficie de la placa y añade montantes de jamba/refuerzo, canal de "
                    "dintel y, si tiene alféizar, canal de antepecho."
                )
            openings_box = ui.column().classes('w-full gap-2')

            def render_openings() -> None:
                openings_box.clear()
                with openings_box:
                    if not ws.openings:
                        ui.label("Sin huecos en esta pared.").classes('text-caption text-grey-7')
                    for idx, opening in enumerate(list(ws.openings)):
                        _build_opening_row(ws, idx, opening, render_openings)

            def add_opening() -> None:
                ws.openings.append(OpeningState())
                render_openings()

            ui.button("Añadir hueco", icon='add', on_click=add_opening).props(
                'flat dense color=primary'
            ).tooltip('Añade una puerta o ventana a esta pared.')
            render_openings()


def _build_room_content(room: RoomState, assumptions: Assumptions) -> None:
    # ------------------------------------------------------------ paredes
    with ui.card().classes('section-card w-full'):
        _section_title(
            "Paredes",
            "Cada pared tiene su largo y alto propios; pueden no formar un rectángulo. El techo se deduce de ellas.",
            icon='grid_view',
        )
        with ui.row().classes('items-center gap-2 q-mt-xs'):
            ui.icon('info').classes('text-info text-base')
            ui.label(
                "Cotas de replanteo: cada pared se identifica por su posición (frontal, derecha, fondo, izquierda). "
                "Puedes añadir huecos por pared."
            ).classes('text-caption text-grey-7')
        for pos in WallPosition:
            _build_wall_controls(pos, room.walls[pos.value])

    # ------------------------------------------------------------ techo
    with ui.card().classes('section-card w-full'):
        _section_title(
            "Techo",
            "El techo usa la misma planta poligonal que las paredes; no hay que introducir medidas de techo.",
            icon='roofing',
        )
        ce = room.ceiling
        drop_input = None

        def _change_kind(e) -> None:
            ce.kind = CeilingType(e.value)
            floor = min_ceiling_drop_cm(ce.kind, assumptions)
            if ce.drop_cm < floor:
                ce.drop_cm = floor
            if drop_input is not None:
                drop_input.props(f'min={floor}')
                drop_input.value = ce.drop_cm

        def _set_drop(e) -> None:
            floor = min_ceiling_drop_cm(ce.kind, assumptions)
            ce.drop_cm = max(floor, _num(e.value, ce.drop_cm))

        with ui.row().classes('w-full items-end gap-3 q-mt-sm'):
            ui.select(
                {
                    CeilingType.CONTINUO_SIMPLE.value: CeilingType.CONTINUO_SIMPLE.label,
                    CeilingType.REGISTRABLE_600.value: CeilingType.REGISTRABLE_600.label,
                },
                label="Tipo de techo",
                value=ce.kind.value,
                on_change=_change_kind,
            ).props('outlined dense').classes('w-60').tooltip(
                "Continuo simple: Placo F-530 o Pladur T-45. Registrable 600×600: Placo Quick-Lock® tipo A o Pladur TR."
            )
            ui.select(
                {
                    "auto": "Automático",
                    "u": "Perfiles a lo largo · placas a lo ancho",
                    "v": "Perfiles a lo ancho · placas a lo largo",
                },
                label="Orientación placas/perfiles",
                value=ce.profile_orientation,
                on_change=lambda e: setattr(ce, "profile_orientation", e.value),
            ).props('outlined dense').classes('w-64').tooltip(
                "Orientación de placas y perfiles para esta habitación. En Automático se elige la que evita "
                "empalmes y usa menos piezas de placa. Puedes forzar perfiles a lo largo o a lo ancho; "
                "las placas se colocan perpendiculares a los perfiles."
            )
            ui.select(
                {"auto": "Automático", "400": "400 mm", "500": "500 mm", "600": "600 mm"},
                label="Modulación",
                value=_mod_value(ce.modulation_m),
                on_change=lambda e: setattr(ce, "modulation_m", _parse_mod(e.value)),
            ).props('outlined dense').classes('w-40').tooltip(
                "Separación entre perfiles del techo continuo. En F-530: máx. 600 mm (400 mm en zona húmeda); "
                "en T-45 depende de la placa y se consulta en la tabla (p. 189)."
            )
            ui.number(
                "Capas de placa",
                value=ce.boards_per_face,
                min=1,
                max=3,
                step=1,
                precision=0,
                on_change=lambda e: setattr(ce, "boards_per_face", _int_num(e.value, ce.boards_per_face)),
            ).props('outlined dense').classes('w-32').tooltip(
                "Número de capas de placa del techo. Con 2 o más capas se contrapean las juntas entre capas."
            )
            ui.select(
                {"12.5": "12,5 mm", "15": "15 mm", "18": "18 mm"},
                label="Espesor",
                value=f"{ce.board_thickness_mm:g}",
                on_change=lambda e: setattr(ce, "board_thickness_mm", float(e.value)),
            ).props('outlined dense').classes('w-32').tooltip(
                "Espesor de placa del techo. La combinación debe estar admitida por el manual."
            )
            ui.select(
                {"estandar": "Estándar", "F": "F (fuego)"},
                label="Acabado placa",
                value=ce.finish,
                on_change=lambda e: setattr(ce, "finish", e.value),
            ).props('outlined dense').classes('w-36').tooltip(
                "Acabado de la placa. En techos T-45, la placa F tiene una tabla de cuelgues distinta."
            )
            drop_input = ui.number(
                "Bajada techo (cm)",
                value=ce.drop_cm,
                min=min_ceiling_drop_cm(ce.kind, assumptions),
                max=300,
                step=1,
                precision=1,
                on_change=_set_drop,
            ).props('outlined dense').classes('w-40').tooltip(
                "Altura a la que se baja el techo respecto al forjado. Cada varilla roscada M6 se calcula como "
                "bajada + anclaje al forjado. Mínimo práctico (editable en Supuestos): 5 cm en continuo y 8 cm "
                "en registrable."
            )
        with ui.row().classes('items-center gap-6'):
            ui.switch(
                "Zona húmeda",
                value=ce.wet_zone,
                on_change=lambda e: setattr(ce, "wet_zone", bool(e.value)),
            ).tooltip("En Placo F-530 la modulación máxima baja a 400 mm en cocinas/baños y semi-intemperie.")
            ui.switch(
                "Aislamiento",
                value=ce.insulation,
                on_change=lambda e: setattr(ce, "insulation", bool(e.value)),
            ).tooltip("Añade lana mineral en el plénum del techo.")


def build_inputs(state: FormState, on_calculate: Callable[[], None]) -> None:
    # ------------------------------------------------------------ modelo
    with ui.card().classes('section-card w-full'):
        _section_title(
            "Modelo y fabricante",
            "Elige qué elementos se calculan y con qué manual se contrastan.",
            icon='tune',
        )
        with ui.row().classes('w-full items-end gap-6 q-mt-sm'):
            with ui.column().classes('gap-1'):
                with ui.row().classes('items-center gap-1'):
                    ui.label("Modelo a calcular").classes('text-caption text-grey-7')
                    _tip_icon(
                        "Techo: solo cielos rasos (planta deducida de las paredes). Pared: solo paredes. "
                        "Pared + techo: ambas cosas."
                    )
                ui.toggle(
                    {
                        WorkModel.TECHO.value: "Techo",
                        WorkModel.PAREDES.value: "Pared",
                        WorkModel.PARED_TECHO.value: "Pared + techo",
                    },
                    value=state.model.value,
                    on_change=lambda e: setattr(state, "model", WorkModel(e.value)),
                ).props('no-caps unelevated').classes('segmented')
            with ui.column().classes('gap-1'):
                with ui.row().classes('items-center gap-1'):
                    ui.label("Fabricante").classes('text-caption text-grey-7')
                    _tip_icon(
                        "Placo® o Pladur® aplican las tablas y reglas de su manual. Indiferente calcula las dos "
                        "alternativas por separado, sin mezclar productos."
                    )
                ui.toggle(
                    {
                        Manufacturer.PLACO.value: "Placo®",
                        Manufacturer.PLADUR.value: "Pladur®",
                        Manufacturer.INDIFERENTE.value: "Indiferente",
                    },
                    value=state.brand.value,
                    on_change=lambda e: setattr(state, "brand", Manufacturer(e.value)),
                ).props('no-caps unelevated').classes('segmented')

    # ------------------------------------------------------------ formato
    with ui.card().classes('section-card w-full'):
        _section_title(
            "Formato de placa",
            "Ancho y largo comercial de la placa. El despiece, placas y juntas se recalculan con este formato.",
            icon='aspect_ratio',
        )
        with ui.row().classes('w-full items-end gap-4 q-mt-sm'):
            with ui.column().classes('gap-1'):
                with ui.row().classes('items-center gap-1'):
                    ui.label("Ancho de placa").classes('text-caption text-grey-7')
                    _tip_icon(
                        "Pladur N 12,5: 60/80/120 cm (p. 14). Placo: 60/90/120 cm (pp. 18–22). "
                        "Los anchos disponibles son los de estos manuales."
                    )
                ui.select(
                    BOARD_WIDTH_OPTIONS,
                    value=_option_key(state.assumptions.board_width_m, BOARD_WIDTH_OPTIONS),
                    on_change=lambda e: setattr(
                        state,
                        "assumptions",
                        replace(state.assumptions, board_width_m=float(e.value)),
                    ),
                ).props('outlined dense').classes('w-40')
            with ui.column().classes('gap-1'):
                with ui.row().classes('items-center gap-1'):
                    ui.label("Largo de placa").classes('text-caption text-grey-7')
                    _tip_icon(
                        "2,00/2,40/2,50 m constan en Placo para techos (p. 124); el manual admite hasta 3,60 m (p. 18). "
                        "El resto de largos son comerciales habituales a confirmar con catálogo."
                    )
                ui.select(
                    BOARD_LENGTH_OPTIONS,
                    value=_option_key(state.assumptions.board_length_m, BOARD_LENGTH_OPTIONS),
                    on_change=lambda e: setattr(
                        state,
                        "assumptions",
                        replace(state.assumptions, board_length_m=float(e.value)),
                    ),
                ).props('outlined dense').classes('w-40')

    # ------------------------------------------------------------ habitaciones
    with ui.card().classes('section-card w-full'):
        _section_title(
            "Habitaciones",
            "Añade tantas habitaciones como necesites. Las medidas, paredes, huecos y techo son propios de cada habitación; "
            "modelo, fabricante, formato de placa y supuestos son globales para toda la casa.",
            icon='meeting_room',
        )
        ui.label(
            "Al calcular se obtiene el resultado de cada habitación y un total de la casa por fabricante."
        ).classes('text-caption text-grey-7')
        manager_box = ui.column().classes('w-full gap-3 q-mt-sm')

    room_box = ui.column().classes('w-full gap-4')
    chip_refs: dict[int, object] = {}

    def select_room(index: int) -> None:
        state.active_room = index
        rebuild_rooms()

    def add_room() -> None:
        existing = {r.name for r in state.rooms}
        n = len(state.rooms) + 1
        name = f"Habitación {n}"
        while name in existing:
            n += 1
            name = f"Habitación {n}"
        state.rooms.append(RoomState(name=name))
        state.active_room = len(state.rooms) - 1
        rebuild_rooms()

    def duplicate_room() -> None:
        source = state.active_room_state()
        clone = copy.deepcopy(source)
        existing = {r.name for r in state.rooms}
        base = f"Copia de {source.name}"
        name = base
        k = 2
        while name in existing:
            name = f"{base} {k}"
            k += 1
        clone.name = name
        state.rooms.append(clone)
        state.active_room = len(state.rooms) - 1
        rebuild_rooms()

    def delete_room() -> None:
        if len(state.rooms) <= 1:
            return
        state.rooms.pop(state.active_room)
        state.active_room = min(state.active_room, len(state.rooms) - 1)
        rebuild_rooms()

    def rename_room(event) -> None:
        idx = state.active_room
        value = (event.value or "").strip() or f"Habitación {idx + 1}"
        state.rooms[idx].name = value
        button = chip_refs.get(idx)
        if button is not None:
            button.set_text(value)

    def rebuild_rooms() -> None:
        manager_box.clear()
        chip_refs.clear()
        active = state.active_room_state()
        with manager_box:
            with ui.row().classes('w-full items-center justify-between'):
                ui.label(f"{len(state.rooms)} habitación(es) en la casa").classes('text-caption text-grey-7')
                with ui.row().classes('items-center gap-2'):
                    ui.button("Añadir", icon='add', on_click=add_room).props(
                        'outline dense color=primary no-caps'
                    ).tooltip("Añade una habitación nueva con medidas por defecto (3 × 4 × 2,6 m).")
                    ui.button("Duplicar", icon='content_copy', on_click=duplicate_room).props(
                        'outline dense color=primary no-caps'
                    ).tooltip("Crea una copia de la habitación activa con todas sus paredes y techo.")
                    delete_btn = ui.button("Eliminar", icon='delete_outline', on_click=delete_room).props(
                        'outline dense color=negative no-caps'
                    ).tooltip("Elimina la habitación activa.")
                    if len(state.rooms) <= 1:
                        delete_btn.set_enabled(False)
            with ui.row().classes('w-full items-center gap-2 q-mt-xs'):
                for i, room_item in enumerate(state.rooms):
                    btn = ui.button(
                        room_item.name,
                        icon='meeting_room',
                        on_click=lambda idx=i: select_room(idx),
                    ).props('no-caps dense')
                    if i == state.active_room:
                        btn.props('unelevated color=primary')
                    else:
                        btn.props('outline color=grey-7')
                    btn.tooltip("Cambiar a esta habitación para editar sus medidas, paredes, huecos y techo.")
                    chip_refs[i] = btn
            with ui.row().classes('w-full items-end gap-3 q-mt-xs'):
                ui.input(
                    "Nombre de la habitación",
                    value=active.name,
                    on_change=rename_room,
                ).props('outlined dense').classes('w-72').tooltip(
                    "Nombre que aparecerá en Resultados, Verificación y exportaciones (p. ej. Hab 1, Salón, Dormitorio)."
                )
                ui.badge(
                    f"Editando: {active.name}",
                    color='primary',
                    outline=True,
                )
        room_box.clear()
        with room_box:
            _build_room_content(active, state.assumptions)

    rebuild_rooms()

    # ------------------------------------------------------------ supuestos
    with ui.card().classes('section-card w-full'):
        with ui.expansion(
            "Supuestos editables (no proceden del manual)",
            icon='tune',
            caption="Rendimientos, desperdicios y embalajes que los manuales no tabulan",
        ).classes('w-full'):
            ui.label(
                "Estos valores se usan para rendimientos, desperdicios y embalajes que los manuales adjuntos no "
                "tabulan. Quedan marcados como «Supuesto» en los resultados."
            ).classes('text-caption text-grey-7 q-mb-sm')
            with ui.row().classes('items-end gap-3'):
                ui.number(
                    "Desperdicio placas (%)",
                    value=state.assumptions.board_waste * 100,
                    min=0,
                    max=50,
                    step=1,
                    precision=1,
                    on_change=lambda e: setattr(
                        state,
                        "assumptions",
                        replace(
                            state.assumptions,
                            board_waste=max(0.0, _num(e.value, state.assumptions.board_waste * 100) / 100.0),
                        ),
                    ),
                ).props('outlined dense').classes('w-44').tooltip("Porcentaje de placa que se pierde por cortes y remates.")
                ui.number(
                    "Pasta (kg/m junta)",
                    value=state.assumptions.joint_compound_kg_per_m,
                    min=0,
                    max=5,
                    step=0.05,
                    precision=2,
                    on_change=lambda e: setattr(
                        state,
                        "assumptions",
                        replace(
                            state.assumptions,
                            joint_compound_kg_per_m=_num(e.value, state.assumptions.joint_compound_kg_per_m),
                        ),
                    ),
                ).props('outlined dense').classes('w-44').tooltip("Rendimiento supuesto de pasta por metro lineal de junta tratada.")
                ui.number(
                    "Saco pasta (kg)",
                    value=state.assumptions.joint_compound_sack_kg,
                    min=1,
                    max=50,
                    step=1,
                    precision=1,
                    on_change=lambda e: setattr(
                        state,
                        "assumptions",
                        replace(
                            state.assumptions,
                            joint_compound_sack_kg=max(
                                1.0, _num(e.value, state.assumptions.joint_compound_sack_kg)
                            ),
                        ),
                    ),
                ).props('outlined dense').classes('w-40').tooltip("Peso del saco de pasta para redondear la compra (Placo p. 25: 10/25 kg).")
                ui.number(
                    "Rollo cinta (m)",
                    value=state.assumptions.tape_roll_length_m,
                    min=1,
                    max=500,
                    step=10,
                    precision=0,
                    on_change=lambda e: setattr(
                        state,
                        "assumptions",
                        replace(
                            state.assumptions,
                            tape_roll_length_m=max(1.0, _num(e.value, state.assumptions.tape_roll_length_m)),
                        ),
                    ),
                ).props('outlined dense').classes('w-40').tooltip("Longitud del rollo de cinta de juntas para redondear la compra.")
                ui.number(
                    "Desperdicio fijaciones (%)",
                    value=state.assumptions.fixing_waste * 100,
                    min=0,
                    max=50,
                    step=1,
                    precision=1,
                    on_change=lambda e: setattr(
                        state,
                        "assumptions",
                        replace(
                            state.assumptions,
                            fixing_waste=max(0.0, _num(e.value, state.assumptions.fixing_waste * 100) / 100.0),
                        ),
                    ),
                ).props('outlined dense').classes('w-44').tooltip("Margen de tornillos y fijaciones sobre el cálculo teórico.")
                ui.number(
                    "Anclaje al forjado (mm)",
                    value=state.assumptions.anchor_embedment_mm,
                    min=0,
                    max=300,
                    step=5,
                    precision=1,
                    on_change=lambda e: setattr(
                        state,
                        "assumptions",
                        replace(
                            state.assumptions,
                            anchor_embedment_mm=max(0.0, _num(e.value, state.assumptions.anchor_embedment_mm)),
                        ),
                    ),
                ).props('outlined dense').classes('w-48').tooltip(
                    "Tramo de varilla previsto dentro del anclaje al forjado. Se suma a la bajada del techo para dar "
                    "la longitud de cada varilla. Supuesto editable: el manual indica cortar las varillas a la dimensión necesaria."
                )
                ui.number(
                    "Varillas por cuelgue",
                    value=state.assumptions.varillas_por_cuelgue,
                    min=0,
                    max=4,
                    step=0.5,
                    precision=1,
                    on_change=lambda e: setattr(
                        state,
                        "assumptions",
                        replace(
                            state.assumptions,
                            varillas_por_cuelgue=max(0.0, _num(e.value, state.assumptions.varillas_por_cuelgue)),
                        ),
                    ),
                ).props('outlined dense').classes('w-44').tooltip(
                    "Número de varillas roscadas M6 por punto de cuelgue (normalmente 1)."
                )
                ui.number(
                    "Bajada mín. continuo (cm)",
                    value=state.assumptions.min_ceiling_drop_continuous_cm,
                    min=0,
                    max=100,
                    step=1,
                    precision=1,
                    on_change=lambda e: setattr(
                        state,
                        "assumptions",
                        replace(
                            state.assumptions,
                            min_ceiling_drop_continuous_cm=max(
                                0.0, _num(e.value, state.assumptions.min_ceiling_drop_continuous_cm)
                            ),
                        ),
                    ),
                ).props('outlined dense').classes('w-52').tooltip(
                    "Mínimo práctico de bajada en techo continuo F-530/T-45 (perfil + cuelgue + nivelación). "
                    "El manual no tabula un mínimo; es un supuesto editable."
                )
                ui.number(
                    "Bajada mín. registrable (cm)",
                    value=state.assumptions.min_ceiling_drop_registrable_cm,
                    min=0,
                    max=150,
                    step=1,
                    precision=1,
                    on_change=lambda e: setattr(
                        state,
                        "assumptions",
                        replace(
                            state.assumptions,
                            min_ceiling_drop_registrable_cm=max(
                                0.0, _num(e.value, state.assumptions.min_ceiling_drop_registrable_cm)
                            ),
                        ),
                    ),
                ).props('outlined dense').classes('w-56').tooltip(
                    "Mínimo práctico de bajada en techo registrable 600×600 (perfil primario + pieza de cuelgue). "
                    "Para poder retirar placas de 600×600 hace falta más plénum; el manual no tabula un mínimo."
                )

    with ui.row().classes('w-full items-center justify-between q-mt-md q-mb-lg'):
        ui.label(
            "Los cálculos se contrastan con las tablas del manual; los datos no disponibles se marcan como Supuesto."
        ).classes('text-caption text-grey-7')
        ui.button("Calcular", icon='calculate', on_click=lambda: on_calculate()).props(
            'unelevated size=lg color=primary no-caps'
        ).classes('action-button')
