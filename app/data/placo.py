"""Datos de Placo® extraídos del Manual del Instalador Placo®/Isover.

Los valores numéricos están transcritos de las tablas del manual. Cada
constante o función lleva su referencia de página para que el motor pueda
mostrarla en la verificación.
"""

from __future__ import annotations

from ..core.models import WallSolution
from ..core.sources import Source, placo
from .common import HeightRule

# ---------------------------------------------------------------------------
# Placas, perfiles y productos
# ---------------------------------------------------------------------------

SOURCE_BOARDS = placo("18–22", "1.1.2 Tipos de placas")
SOURCE_PROFILES_WALL = placo("29–30", "1.5.1 Perfiles para tabiques")
SOURCE_SCREWS = placo("34", "1.5.4 Tornillos")
SOURCE_TAPES = placo("35", "1.5.5 Cintas para juntas y banda estanca")
SOURCE_PASTES = placo("25", "1.4.1 Pastas de juntas")
SOURCE_WALL_STUDS = placo("56–57", "3.1.1 Paso iniciales")
SOURCE_RAIL_ANCHORS = placo("56–57", "3.1.1 Paso iniciales")
SOURCE_STUD_SHORTENING = placo("68", "3.1.4 Huecos de paso")
SOURCE_OPENINGS = placo("64–66", "3.1.4 Huecos de paso")
SOURCE_BOARD_INSTALL = placo("69–72", "3.2 Instalación de las placas")
SOURCE_BOARD_SCREWS = placo("70", "3.2.1 Conceptos básicos")
SOURCE_RAIL_FIRST_LAYER_SCREWS = placo("70", "3.2.1 Conceptos básicos")

BOARD_WIDTH_M = 1.2
BOARD_THICKNESSES_MM = (12.5, 15.0, 18.0)
BOARD_TYPES = ("BA",)

#: Longitudes comerciales de placa mencionadas para techos continuos (p. 124).
CEILING_BOARD_LENGTHS_M = (2.0, 2.4, 2.5)

# ---------------------------------------------------------------------------
# Tabiques: alturas máximas (pp. 81–82)
# ---------------------------------------------------------------------------

_TABIQUE_COLS = ("1x12.5", "2x12.5", "1x18", "2x18")


def _expand(rows: dict[tuple[str, str], tuple[float, ...]], cols: tuple[str, ...]) -> dict[tuple[str, str, str], float]:
    out: dict[tuple[str, str, str], float] = {}
    for (profile, structure), values in rows.items():
        for col, value in zip(cols, values, strict=True):
            out[(profile, structure, col)] = value
    return out


_TABIQUE_600_ROWS: dict[tuple[str, str], tuple[float, ...]] = {
    ("48", "simple"): (2.60, 3.05, 2.85, 3.40),
    ("48", "doble"): (3.00, 3.60, 3.40, 4.05),
    ("55", "simple"): (2.75, 3.30, 3.10, 3.70),
    ("55", "doble"): (3.30, 3.95, 3.70, 4.40),
    ("70", "simple"): (3.20, 3.85, 3.60, 4.30),
    ("70", "doble"): (3.80, 4.55, 4.25, 5.10),
    ("90", "simple"): (3.70, 4.45, 4.15, 5.00),
    ("90", "doble"): (4.45, 5.30, 4.95, 5.95),
    ("100", "simple"): (3.95, 4.75, 4.45, 5.30),
    ("100", "doble"): (4.70, 5.65, 5.25, 6.30),
    ("125", "simple"): (4.50, 5.40, 5.05, 6.05),
    ("125", "doble"): (5.35, 6.45, 6.00, 7.20),
    ("150", "simple"): (5.05, 6.05, 5.65, 6.75),
    ("150", "doble"): (6.00, 7.20, 6.70, 8.00),
}

_TABIQUE_400_ROWS: dict[tuple[str, str], tuple[float, ...]] = {
    ("48", "simple"): (2.80, 3.35, 3.15, 3.75),
    ("48", "doble"): (3.35, 4.00, 3.75, 4.45),
    ("55", "simple"): (3.05, 3.70, 3.45, 4.10),
    ("55", "doble"): (3.65, 4.35, 4.10, 4.90),
    ("70", "simple"): (3.55, 4.25, 3.95, 4.75),
    ("70", "doble"): (4.20, 5.05, 4.75, 5.65),
    ("90", "simple"): (4.10, 4.95, 4.60, 5.50),
    ("90", "doble"): (4.90, 5.90, 5.50, 6.55),
    ("100", "simple"): (4.40, 5.25, 4.90, 5.85),
    ("100", "doble"): (5.20, 6.25, 5.85, 7.00),
    ("125", "simple"): (5.00, 6.00, 5.60, 6.70),
    ("125", "doble"): (5.95, 7.15, 6.65, 7.95),
    ("150", "simple"): (5.55, 6.70, 6.25, 7.45),
    ("150", "doble"): (6.60, 7.95, 7.40, 8.85),
}

TABIQUE_MAX_HEIGHT = {
    0.6: _expand(_TABIQUE_600_ROWS, _TABIQUE_COLS),
    0.4: _expand(_TABIQUE_400_ROWS, _TABIQUE_COLS),
}

# ---------------------------------------------------------------------------
# Trasdosados autoportantes: alturas máximas sin arriostrar (p. 100)
# ---------------------------------------------------------------------------

_TRAS_COLS = ("1x15", "1x18", "2x12.5", "2x15", "2x18")

_TRAS_600_ROWS: dict[tuple[str, str], tuple[float, ...]] = {
    ("48", "simple"): (2.15, 2.30, 2.55, 2.55, 2.85),
    ("48", "H"): (2.55, 2.70, 3.00, 3.00, 3.40),
    ("70", "simple"): (2.70, 2.90, 3.20, 3.20, 3.60),
    ("70", "H"): (3.20, 3.45, 3.80, 3.80, 4.25),
    ("90", "simple"): (3.15, 3.35, 3.70, 3.70, 4.10),
    ("90", "H"): (3.70, 4.00, 4.45, 4.45, 4.95),
}

_TRAS_400_ROWS: dict[tuple[str, str], tuple[float, ...]] = {
    ("48", "simple"): (2.35, 2.55, 2.80, 2.80, 3.15),
    ("48", "H"): (2.80, 3.00, 3.35, 3.35, 3.75),
    ("70", "simple"): (3.00, 3.20, 3.55, 3.55, 3.95),
    ("70", "H"): (3.55, 3.80, 4.20, 4.20, 4.70),
    ("90", "simple"): (3.45, 3.70, 4.10, 4.10, 4.60),
    ("90", "H"): (4.10, 4.40, 4.90, 4.90, 5.50),
}

TRASDOSADO_MAX_HEIGHT = {
    0.6: _expand(_TRAS_600_ROWS, _TRAS_COLS),
    0.4: _expand(_TRAS_400_ROWS, _TRAS_COLS),
}

PROFILE_CHOICES = ("48", "70", "90", "55", "100", "125", "150")
TRASDOSADO_PROFILE_CHOICES = ("48", "70", "90")

_TABIQUE_BOARD_KEYS = {
    (1, 12.5): "1x12.5",
    (1, 15.0): "1x12.5",
    (2, 12.5): "2x12.5",
    (2, 15.0): "2x12.5",
    (1, 18.0): "1x18",
    (2, 18.0): "2x18",
}

_TRASDOSADO_BOARD_KEYS = {
    (1, 15.0): "1x15",
    (1, 18.0): "1x18",
    (2, 12.5): "2x12.5",
    (2, 15.0): "2x15",
    (2, 18.0): "2x18",
}


def tabique_board_key(boards_per_face: int, thickness_mm: float) -> str | None:
    return _TABIQUE_BOARD_KEYS.get((boards_per_face, round(float(thickness_mm), 1)))


def trasdosado_board_key(boards_per_face: int, thickness_mm: float) -> str | None:
    return _TRASDOSADO_BOARD_KEYS.get((boards_per_face, round(float(thickness_mm), 1)))


def wall_height_rule(
    solution: WallSolution,
    profile: str,
    structure: str,
    modulation_m: float,
    boards_per_face: int,
    thickness_mm: float,
    braced: bool,
) -> HeightRule:
    mod = round(float(modulation_m), 1)
    if mod not in (0.4, 0.6):
        return HeightRule(False, note="Modulación de montantes no admitida (solo 400 o 600 mm).")

    profile = str(profile)
    structure_key = structure.lower()

    if solution is WallSolution.TABIQUE_AUTOPORTANTE:
        board_key = tabique_board_key(boards_per_face, thickness_mm)
        if board_key is None:
            return HeightRule(False, note="Combinación de placas no recogida en la tabla de tabiques (pp. 81–82).")
        if structure_key not in ("simple", "doble"):
            return HeightRule(False, note="Estructura no admitida: use simple o doble.")
        key = (profile, structure_key, board_key)
        table = TABIQUE_MAX_HEIGHT[mod]
        if key not in table:
            return HeightRule(False, note="Combinación de perfil, estructura y placas no recogida en la tabla (pp. 81–82).")
        page = "81" if mod == 0.6 else "82"
        return HeightRule(
            True,
            table[key],
            placo(page, f"3.2.7 Tabla de alturas máximas, modulación {int(mod * 1000)} mm"),
        )

    # Trasdosado autoportante
    if structure_key == "doble":
        structure_key = "H"
    if structure_key not in ("simple", "H"):
        return HeightRule(False, note="Estructura no admitida: use simple o doble (H).")
    if profile not in TRASDOSADO_PROFILE_CHOICES:
        return HeightRule(False, note="Perfil no recogido en la tabla de trasdosados (p. 100): 48, 70 u 90.")
    board_key = trasdosado_board_key(boards_per_face, thickness_mm)
    if board_key is None:
        return HeightRule(False, note="Combinación de placas no recogida en la tabla de trasdosados (p. 100).")
    key = (profile, structure_key, board_key)
    table = TRASDOSADO_MAX_HEIGHT[mod]
    if key not in table:
        return HeightRule(False, note="Combinación no recogida en la tabla de trasdosados (p. 100).")
    if braced:
        return HeightRule(
            True,
            None,
            placo("100", "4.3.5 Altura máxima sin arriostrado"),
            "Con estructura arriostrada no hay limitación de altura (p. 100).",
        )
    page = "100"
    return HeightRule(
        True,
        table[key],
        placo(page, f"4.3.5 Trasdosados autoportantes sin arriostrar, modulación {int(mod * 1000)} mm"),
    )


# ---------------------------------------------------------------------------
# Techos
# ---------------------------------------------------------------------------

SOURCE_F530_SPACING = placo("118–120", "5.2 Techos continuos: F-530")
SOURCE_F530_BOARDS = placo("124", "5.2 Techos continuos: atornillado de placas")
SOURCE_F530_SCREWS = placo("124", "5.2 Techos continuos: tornillos cada ±200 mm")
SOURCE_F530_ACCESSORIES = placo("28", "1.5.1 Perfiles y accesorios de techos")
SOURCE_QUICKLOCK = placo("104–115", "5.1 Techos desmontables: Quick-Lock")
SOURCE_QUICKLOCK_COEFFS = placo("111", "5.1.3 Modulación y cálculo de la periflería")
SOURCE_QUICKLOCK_ANGLES = placo("104", "5.1.2 Instalación de la periflería")
SOURCE_QUICKLOCK_CEILING = placo("102–115", "5.1 Techos desmontables")

F530_ALLOWED_MODULATIONS_NORMAL = (0.5, 0.6)
F530_ALLOWED_MODULATIONS_WET = (0.4,)
F530_MAX_HANGER_SPACING_M = 1.2
F530_HANGER_EDGE_M = 0.1
F530_SCREW_SPACING_M = 0.2

# Coeficientes por m² del techo registrable tipo A (600×600, p. 111).
QUICKLOCK_A_COEFFICIENTS = {
    "ql_primario": (0.83, "m/m²", "Perfil primario Quick-Lock® 3600"),
    "ql_secundario_1200": (1.66, "m/m²", "Perfil secundario Quick-Lock® 1200"),
    "ql_secundario_600": (0.83, "m/m²", "Perfil secundario Quick-Lock® 600"),
    "ql_cuelgue": (0.83, "ud/m²", "Pieza de cuelgue"),
}

# Fijaciones del angular perimetral del techo desmontable: cada 60 cm (p. 104).
QUICKLOCK_ANGULAR_FIXING_SPACING_M = 0.6
