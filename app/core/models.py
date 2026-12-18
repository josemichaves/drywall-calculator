"""Modelos de dominio de la calculadora."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Iterable

from .sources import Source


class Manufacturer(str, Enum):
    PLACO = "placo"
    PLADUR = "pladur"
    INDIFERENTE = "indiferente"

    @property
    def label(self) -> str:
        return {
            Manufacturer.PLACO: "Placo®",
            Manufacturer.PLADUR: "Pladur®",
            Manufacturer.INDIFERENTE: "Indiferente",
        }[self]


class WallSolution(str, Enum):
    TRASDOSADO_AUTOPORTANTE = "trasdosado_autoportante"
    TABIQUE_AUTOPORTANTE = "tabique_autoportante"

    @property
    def label(self) -> str:
        return {
            WallSolution.TRASDOSADO_AUTOPORTANTE: "Trasdosado autoportante",
            WallSolution.TABIQUE_AUTOPORTANTE: "Tabique autoportante",
        }[self]

    @property
    def faces(self) -> int:
        # Un trasdosado se ve por una sola cara; un tabique tiene dos caras.
        return 1 if self is WallSolution.TRASDOSADO_AUTOPORTANTE else 2


class WallPosition(str, Enum):
    FRONT = "frente"
    RIGHT = "derecha"
    BACK = "fondo"
    LEFT = "izquierda"

    @property
    def label(self) -> str:
        return {
            WallPosition.FRONT: "Pared frontal",
            WallPosition.RIGHT: "Pared derecha",
            WallPosition.BACK: "Pared del fondo",
            WallPosition.LEFT: "Pared izquierda",
        }[self]


class CeilingType(str, Enum):
    CONTINUO_SIMPLE = "continuo_simple"
    REGISTRABLE_600 = "registrable_600"

    @property
    def label(self) -> str:
        return {
            CeilingType.CONTINUO_SIMPLE: "Techo continuo simple",
            CeilingType.REGISTRABLE_600: "Techo registrable 600×600",
        }[self]


class WorkModel(str, Enum):
    """Qué elementos se calculan en el proyecto."""

    TECHO = "techo"
    PAREDES = "paredes"
    PARED_TECHO = "pared_techo"

    @property
    def label(self) -> str:
        return {
            WorkModel.TECHO: "Techo",
            WorkModel.PAREDES: "Pared",
            WorkModel.PARED_TECHO: "Pared + techo",
        }[self]

    @property
    def include_walls(self) -> bool:
        return self in (WorkModel.PAREDES, WorkModel.PARED_TECHO)

    @property
    def include_ceiling(self) -> bool:
        return self in (WorkModel.TECHO, WorkModel.PARED_TECHO)


class OpeningKind(str, Enum):
    DOOR = "door"
    WINDOW = "window"

    @property
    def label(self) -> str:
        return "Puerta" if self is OpeningKind.DOOR else "Ventana"


class Origin(str, Enum):
    MANUAL = "Manual"
    DERIVED = "Derivado"
    ASSUMPTION = "Supuesto"
    PENDING = "Pendiente"


class IssueLevel(str, Enum):
    OK = "ok"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


@dataclass(frozen=True)
class Opening:
    """Hueco rectangular medido desde el suelo y desde el extremo izquierdo."""

    name: str = "Hueco"
    kind: OpeningKind = OpeningKind.DOOR
    offset: float = 0.0
    width: float = 0.0
    height: float = 0.0
    sill: float = 0.0

    @property
    def area(self) -> float:
        return max(0.0, self.width) * max(0.0, self.height)

    @property
    def top(self) -> float:
        return self.sill + self.height

    @property
    def rect(self) -> tuple[float, float, float, float]:
        return (self.offset, self.sill, self.width, self.height)


@dataclass(frozen=True)
class WallConfig:
    """Configuración de una pared. Los ``None`` se resuelven por marca."""

    solution: WallSolution = WallSolution.TRASDOSADO_AUTOPORTANTE
    profile: str | None = None  # "48", "70", "90"; None = automático
    modulation_m: float | None = None  # 0.4 o 0.6; None = 0.6
    boards_per_face: int | None = None  # None = 1
    board_thickness_mm: float | None = None  # None = 15 por defecto
    board_length_m: float | None = None  # None = supuesto de catálogo
    board_finish: str = "estandar"  # "estandar" o "F"
    structure: str = "simple"  # "simple" o "doble" (H en Placo)
    braced: bool = False
    insulation: bool = False
    openings: tuple[Opening, ...] = ()
    length_m: float | None = None  # medida propia de esta pared; None = la de la habitación
    height_m: float | None = None  # altura propia de esta pared; None = la de la habitación

    def with_opening(self, opening: Opening) -> "WallConfig":
        return replace(self, openings=(*self.openings, opening))

    def without_opening(self, index: int) -> "WallConfig":
        return replace(self, openings=tuple(o for i, o in enumerate(self.openings) if i != index))


@dataclass(frozen=True)
class CeilingConfig:
    kind: CeilingType = CeilingType.CONTINUO_SIMPLE
    modulation_m: float | None = None  # 0.4/0.5/0.6 según sistema
    boards_per_face: int | None = 1
    board_thickness_mm: float | None = None
    board_length_m: float | None = None
    board_finish: str = "estandar"
    hanger_spacing_m: float | None = None  # None = tabla del manual
    wet_zone: bool = False
    insulation: bool = False
    width_m: float | None = None  # ancho propio del techo; None = el de la habitación
    length_m: float | None = None  # largo propio del techo; None = el de la habitación
    drop_cm: float = 10.0  # bajada del techo respecto al forjado (cm)
    profile_orientation: str = "auto"  # auto, u (a lo largo), v (a lo ancho)


@dataclass(frozen=True)
class Assumptions:
    """Parámetros editables que no aparecen en los manuales.

    Cualquiera de estos valores queda marcado como «Supuesto» en las partidas.
    """

    board_width_m: float = 1.2
    board_length_m: float = 2.5
    min_last_board_piece_m: float = 0.35
    board_waste: float = 0.10
    joint_compound_kg_per_m: float = 0.15
    joint_compound_sack_kg: float = 25.0
    tape_overlap_factor: float = 1.05
    tape_roll_length_m: float = 150.0
    seal_band_roll_length_m: float = 50.0
    fixing_waste: float = 0.05
    anchor_embedment_mm: float = 50.0  # tramo de varilla dentro del anclaje al forjado (supuesto)
    min_ceiling_drop_continuous_cm: float = 5.0  # mínimo práctico techo continuo (supuesto)
    min_ceiling_drop_registrable_cm: float = 8.0  # mínimo práctico techo registrable (supuesto)
    wall_screw_spacing_m: float = 0.25
    ceiling_screw_spacing_m: float = 0.20
    open_return_m: float = 0.15
    hanger_edge_distance_m: float = 0.10
    pladur_ceiling_hanger_edge_m: float = 0.30
    angular_fixing_spacing_m: float = 0.60
    profile_anchor_spacing_m: float = 0.60
    profile_anchor_first_m: float = 0.05
    min_anchors_short_piece: int = 2
    min_anchors_long_piece: int = 3
    short_piece_threshold_m: float = 0.5
    varillas_por_cuelgue: float = 1.0
    default_wall_thickness_mm: float = 15.0
    default_tabique_thickness_mm: float = 15.0
    default_trasdosado_thickness_pladur_mm: float = 15.0


def min_ceiling_drop_cm(kind: CeilingType, assumptions: Assumptions) -> float:
    """Bajada mínima práctica del techo (supuesto editable, no tabulado)."""

    if kind is CeilingType.REGISTRABLE_600:
        return assumptions.min_ceiling_drop_registrable_cm
    return assumptions.min_ceiling_drop_continuous_cm


@dataclass(frozen=True)
class RoomInput:
    width: float = 3.0  # longitud de las paredes frontal y del fondo
    length: float = 4.0  # longitud de las paredes derecha e izquierda
    height: float = 2.6
    brand: Manufacturer = Manufacturer.PLACO
    model: WorkModel = WorkModel.PARED_TECHO
    walls: dict[str, WallConfig] = field(
        default_factory=lambda: {p.value: WallConfig() for p in WallPosition}
    )
    ceiling: CeilingConfig = field(default_factory=CeilingConfig)
    assumptions: Assumptions = field(default_factory=Assumptions)

    def wall_length(self, position: WallPosition | str) -> float:
        pos = WallPosition(position)
        cfg = self.wall_config(pos)
        if cfg.length_m is not None:
            return cfg.length_m
        return self.width if pos in (WallPosition.FRONT, WallPosition.BACK) else self.length

    def wall_height(self, position: WallPosition | str) -> float:
        cfg = self.wall_config(position)
        return cfg.height_m if cfg.height_m is not None else self.height

    def wall_config(self, position: WallPosition | str) -> WallConfig:
        pos = WallPosition(position)
        return self.walls.get(pos.value, WallConfig())

    def wall_dimensions(self, position: WallPosition | str) -> tuple[float, float]:
        pos = WallPosition(position)
        return self.wall_length(pos), self.wall_height(pos)

    def ceiling_dimensions(self) -> tuple[float, float]:
        """Devuelve (largo, ancho) del techo.

        Si no hay una medida propia en ``CeilingConfig``, se deduce de las
        paredes: largo = media de las paredes izquierda/derecha; ancho = media
        de las paredes frontal/fondo. En una habitación rectangular coincide
        exactamente con las medidas de las paredes.
        """

        if self.ceiling.length_m is not None and self.ceiling.width_m is not None:
            return self.ceiling.length_m, self.ceiling.width_m
        side_left = self.wall_length(WallPosition.LEFT)
        side_right = self.wall_length(WallPosition.RIGHT)
        front = self.wall_length(WallPosition.FRONT)
        back = self.wall_length(WallPosition.BACK)
        derived_length = (side_left + side_right) / 2.0 if self.ceiling.length_m is None else self.ceiling.length_m
        derived_width = (front + back) / 2.0 if self.ceiling.width_m is None else self.ceiling.width_m
        return derived_length, derived_width

    def iter_walls(self) -> Iterable[tuple[WallPosition, float, WallConfig]]:
        for pos in WallPosition:
            yield pos, self.wall_length(pos), self.wall_config(pos)


@dataclass(frozen=True)
class CutPiece:
    profile_key: str
    length: float
    label: str = ""


@dataclass(frozen=True)
class OpeningRect:
    x: float
    y: float
    width: float
    height: float
    kind: OpeningKind
    name: str

    @property
    def area(self) -> float:
        return self.width * self.height


@dataclass(frozen=True)
class RailSegment:
    x1: float
    x2: float
    y: float
    label: str = ""


@dataclass(frozen=True)
class PanelLayout:
    """Reparto de placas de una cara y una capa concreta.

    ``row_columns`` guarda el ancho de las placas de cada fila (aparejo tipo
    ladrillo: filas alternas desplazadas media placa). ``columns`` es la
    primera fila, por compatibilidad y para el cálculo de juntas de capa.
    """

    face: int  # 1..n
    layer: int  # 1..n
    columns: tuple[float, ...]
    rows: tuple[float, ...]
    row_columns: tuple[tuple[float, ...], ...] = ()

    def columns_for_row(self, row_index: int) -> tuple[float, ...]:
        if self.row_columns and 0 <= row_index < len(self.row_columns):
            return self.row_columns[row_index]
        return self.columns


@dataclass(frozen=True)
class WallLayout:
    """Geometría de una cara de pared para el visor 2D."""

    columns: tuple[float, ...]  # anchos de cada franja de placa (capa base)
    rows: tuple[float, ...]  # alturas de cada fila de placa (capa base)
    stud_positions: tuple[float, ...]  # líneas de montante (m)
    rails: tuple[RailSegment, ...]
    openings: tuple[OpeningRect, ...]
    extra_studs: tuple[float, ...] = ()
    panels: tuple[PanelLayout, ...] = ()  # repartos de todas las caras/capas, contrapeados


@dataclass(frozen=True)
class CeilingLayout:
    board_columns: tuple[float, ...]
    board_rows: tuple[float, ...]
    primary_positions: tuple[float, ...]  # líneas de perfiles paralelas al largo
    secondary_positions: tuple[float, ...] = ()
    hanger_points: tuple[tuple[float, float], ...] = ()
    tile_grid: tuple[int, int] | None = None  # (columnas, filas) si registrable
    layers: tuple[PanelLayout, ...] = ()  # repartos por capa (techo continuo)
    outline: tuple[tuple[float, float], ...] = ()  # polígono del techo en coordenadas locales
    profile_axis: str = "u"  # "u": perfiles corren en u; "v": perfiles corren en v


@dataclass(frozen=True)
class MaterialLine:
    key: str
    name: str
    category: str
    unit: str
    theoretical: float
    waste_pct: float
    purchase_qty: float
    purchase_unit: str
    origin: Origin
    sources: tuple[Source, ...] = ()
    assumptions: tuple[str, ...] = ()
    notes: str = ""
    scope: str = ""

    @property
    def source_refs(self) -> str:
        return " · ".join(dict.fromkeys(s.ref() for s in self.sources if s))

    def with_quantity(self, theoretical: float | None = None, purchase_qty: float | None = None) -> "MaterialLine":
        return replace(
            self,
            theoretical=self.theoretical if theoretical is None else theoretical,
            purchase_qty=self.purchase_qty if purchase_qty is None else purchase_qty,
        )


@dataclass(frozen=True)
class VerificationIssue:
    level: IssueLevel
    scope: str
    title: str
    detail: str = ""
    sources: tuple[Source, ...] = ()

    @property
    def source_refs(self) -> str:
        return " · ".join(dict.fromkeys(s.ref() for s in self.sources if s))


@dataclass(frozen=True)
class WallResult:
    position: WallPosition
    length: float
    height: float
    config: WallConfig
    solution: WallSolution
    profile: str
    modulation_m: float
    boards_per_face: int
    board_thickness_mm: float
    board_length_m: float
    faces: int
    net_area: float  # por cara, descontando huecos
    gross_area: float  # por cara
    max_height: float | None
    height_ok: bool
    layout: WallLayout
    profile_stud_key: str
    profile_rail_key: str
    stud_shortening_m: float


@dataclass(frozen=True)
class CeilingOrientationOption:
    """Comparativa de una orientación de perfiles del techo continuo."""

    axis: str  # u (a lo largo) o v (a lo ancho)
    label: str
    stock_length_m: float
    profile_pieces: int
    profile_bars: int
    profile_splices: int
    union_pieces: int
    profile_length_m: float
    full_boards: int
    board_pieces: int
    hanger_count: int


@dataclass(frozen=True)
class CeilingResult:
    kind: CeilingType
    length: float
    width: float
    area: float
    modulation_m: float | None
    hanger_spacing_m: float | None
    boards_per_face: int
    board_thickness_mm: float
    board_length_m: float
    layout: CeilingLayout
    note: str = ""
    shape: RoomShape | None = None
    orientations: tuple[CeilingOrientationOption, ...] = ()
    profile_splices: int = 0


@dataclass(frozen=True)
class RoomShape:
    """Planta aproximada de la habitación (cuadrilátero a partir de los 4 largos)."""

    corners: tuple[tuple[float, float], ...]  # P0 frente-izq, P1 frente-der, P2 fondo-der, P3 fondo-izq
    valid: bool = True
    note: str = ""

    @property
    def area(self) -> float:
        if len(self.corners) < 3:
            return 0.0
        acc = 0.0
        for i, (x1, y1) in enumerate(self.corners):
            x2, y2 = self.corners[(i + 1) % len(self.corners)]
            acc += x1 * y2 - x2 * y1
        return abs(acc) / 2.0


@dataclass(frozen=True)
class BrandResult:
    brand: Manufacturer
    walls: tuple[WallResult, ...]
    ceiling: CeilingResult | None
    lines: tuple[MaterialLine, ...]
    checks: tuple[VerificationIssue, ...]
    assumptions_used: tuple[str, ...] = ()
    areas: dict[str, float] = field(default_factory=dict)
    shape: RoomShape | None = None


ORIGIN_PRIORITY = {
    Origin.MANUAL: 0,
    Origin.DERIVED: 1,
    Origin.ASSUMPTION: 2,
    Origin.PENDING: 3,
}


def cautious_origin(origins: Iterable[Origin]) -> Origin:
    return max(origins, key=lambda o: ORIGIN_PRIORITY[o], default=Origin.DERIVED)


def merge_material_lines(lines: Iterable[MaterialLine]) -> list[MaterialLine]:
    """Agrupa líneas de la misma partida, unidad y formato de compra."""

    grouped: dict[tuple[str, str, str, str], MaterialLine] = {}
    for line in lines:
        gkey = (line.key, line.unit, line.purchase_unit, line.scope)
        if gkey not in grouped:
            grouped[gkey] = line
            continue
        prev = grouped[gkey]
        waste_q = prev.theoretical * prev.waste_pct + line.theoretical * line.waste_pct
        theoretical = prev.theoretical + line.theoretical
        grouped[gkey] = replace(
            prev,
            theoretical=theoretical,
            waste_pct=(waste_q / theoretical) if theoretical else 0.0,
            purchase_qty=prev.purchase_qty + line.purchase_qty,
            origin=cautious_origin([prev.origin, line.origin]),
            sources=tuple(dict.fromkeys((*prev.sources, *line.sources))),
            assumptions=tuple(dict.fromkeys((*prev.assumptions, *line.assumptions))),
            notes="; ".join(n for n in (prev.notes, line.notes) if n),
        )
    return list(grouped.values())
