"""Datos de Pladur® extraídos de la Guía de Instalación Pladur® (oct. 2021)."""

from __future__ import annotations

from ..core.models import WallSolution
from ..core.sources import pladur
from .common import HeightRule

# ---------------------------------------------------------------------------
# Referencias generales
# ---------------------------------------------------------------------------

SOURCE_BOARDS = pladur("10–17", "1 Productos: placas y techos")
SOURCE_PROFILES = pladur("18–27", "1 Productos: perfiles y accesorios")
SOURCE_SCREWS = pladur("18–26", "1 Productos: perfiles y accesorios")
SOURCE_TAPES = pladur("30", "Cintas")
SOURCE_PASTES = pladur("28", "Pastas")
SOURCE_RAIL_ANCHORS = pladur("65", "Replanteo: distancia entre fijaciones")
SOURCE_STUD_SHORTENING = pladur("140", "No te olvides: montantes 10 mm más cortos")
SOURCE_OPENINGS = pladur("68–76", "Montaje de sistemas: huecos y reparto")
SOURCE_BOARD_INSTALL = pladur("146–156", "Tabiques de distribución: montaje de placas")
SOURCE_WALL_HEIGHT = pladur("97, 141, 157", "Alturas máximas")
SOURCE_T45 = pladur("182–189", "3.3 Techos continuos T-45")
SOURCE_T45_HANGER = pladur("189", "Distancia de cuelgues para techos Pladur®")
SOURCE_TR = pladur("232–245", "3.5 Techos registrables")
SOURCE_TR_SPACING = pladur("245", "Distancia de cuelgues y modulación")
SOURCE_T45_ACCESSORIES = pladur("24", "Accesorios para perfilería")

BOARD_WIDTH_M = 1.2
BOARD_THICKNESSES_MM = (12.5, 15.0, 18.0)
BOARD_TYPES = ("N", "H1", "F", "FON+")
PROFILE_CHOICES = ("48", "70", "90")

# ---------------------------------------------------------------------------
# Tabiques de distribución: alturas máximas (p. 157)
# ---------------------------------------------------------------------------
# Cada fila: (altura 600 sin arriostrar, 400 sin arriostrar,
#              600 con arriostramiento, 400 con arriostramiento)
# Las columnas 3.ª y 4.ª se interpretan como la disposición arriostrada de la
# propia tabla; si se usan, la app lo indica en la verificación.

_TABIQUE_ROWS: dict[tuple[str, str], tuple[float | None, float | None, float | None, float | None]] = {
    ("48", "2x13"): (None, 2.80, None, 3.35),
    ("48", "2x15"): (2.60, 2.80, 3.05, 3.35),
    ("48", "2x18"): (2.85, 3.15, 3.40, 3.75),
    ("70", "2x15"): (3.20, 3.55, 3.80, 4.20),
    ("70", "2x18"): (3.60, 3.95, 4.25, 4.70),
    ("90", "2x15"): (3.90, 4.30, 4.60, 5.10),
    ("90", "2x18"): (4.35, 4.80, 5.15, 5.70),
    ("48", "4x13"): (3.05, 3.40, 3.65, 4.00),
    ("48", "4x15"): (3.05, 3.40, 3.65, 4.00),
    ("48", "4x18"): (3.40, 3.80, 4.05, 4.50),
    ("70", "4x13"): (3.85, 4.25, 4.55, 5.05),
    ("70", "4x15"): (3.85, 4.25, 4.55, 5.05),
    ("70", "4x18"): (4.30, 4.75, 5.10, 5.65),
    ("90", "4x13"): (4.65, 5.15, 5.55, 6.15),
    ("90", "4x15"): (4.65, 5.15, 5.55, 6.15),
    ("90", "4x18"): (5.20, 5.75, 6.20, 6.85),
}

# ---------------------------------------------------------------------------
# Trasdosados autoportantes: alturas máximas (p. 141)
# ---------------------------------------------------------------------------

_TRASDOSADO_ROWS: dict[tuple[str, str], tuple[float | None, float | None, float | None, float | None]] = {
    ("48", "1x13"): (None, 2.35, None, 2.80),
    ("48", "1x15"): (2.15, 2.35, 2.55, 2.80),
    ("48", "1x18"): (2.30, 2.55, 2.75, 3.00),
    ("48", "2x13"): (2.55, 2.80, 3.05, 3.35),
    ("48", "2x15"): (2.55, 2.80, 3.05, 3.35),
    ("48", "3x15"): (2.85, 3.15, 3.40, 3.75),
    ("70", "1x15"): (2.70, 3.00, 3.20, 3.55),
    ("70", "1x18"): (2.90, 3.20, 3.45, 3.80),
    ("70", "2x13"): (3.20, 3.55, 3.80, 4.20),
    ("70", "2x15"): (3.20, 3.55, 3.80, 4.20),
    ("70", "3x13"): (3.60, 3.95, 4.25, 4.70),
    ("90", "2x13"): (3.90, 4.30, 4.60, 5.10),
    ("90", "2x15"): (3.90, 4.30, 4.60, 5.10),
    ("90", "3x15"): (4.35, 4.80, 5.15, 5.70),
}


def _nominal_thickness(thickness_mm: float) -> str:
    return {12.5: "13", 15.0: "15", 18.0: "18"}.get(round(float(thickness_mm), 1), "")


def tabique_board_key(boards_per_face: int, thickness_mm: float) -> str:
    nom = _nominal_thickness(thickness_mm)
    return f"{boards_per_face * 2}x{nom}" if nom else ""


def trasdosado_board_key(boards_per_face: int, thickness_mm: float) -> str:
    nom = _nominal_thickness(thickness_mm)
    return f"{boards_per_face}x{nom}" if nom else ""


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
        return HeightRule(False, note="Modulación no admitida (solo 400 o 600 mm).")
    if structure.lower() != "simple":
        return HeightRule(False, note="La guía no recoge tablas para estructura doble en este alcance.")
    profile = str(profile)
    if profile not in PROFILE_CHOICES:
        return HeightRule(False, note="Perfil no recogido en las tablas (solo M 48-35, M 70-35, M 90-35).")

    if solution is WallSolution.TABIQUE_AUTOPORTANTE:
        board_key = tabique_board_key(boards_per_face, thickness_mm)
        rows = _TABIQUE_ROWS
        page = "157"
        section = "Tabiques de distribución: alturas máximas"
    else:
        board_key = trasdosado_board_key(boards_per_face, thickness_mm)
        rows = _TRASDOSADO_ROWS
        page = "141"
        section = "Trasdosados autoportantes: alturas máximas"

    if not board_key or (profile, board_key) not in rows:
        return HeightRule(
            False,
            note="Combinación de perfil y placas no recogida en la tabla del manual.",
            source=pladur(page, section),
        )
    row = rows[(profile, board_key)]
    if braced:
        idx = 2 if mod == 0.6 else 3
    else:
        idx = 0 if mod == 0.6 else 1
    value = row[idx]
    if value is None:
        return HeightRule(
            False,
            note="La tabla no admite esta combinación a esa modulación (celda «-»).",
            source=pladur(page, section),
        )
    note = ""
    if braced:
        note = "Altura tomada de la columna de arriostramiento de la tabla."
    return HeightRule(True, value, pladur(page, section), note)


# ---------------------------------------------------------------------------
# Techos continuos T-45 (p. 189)
# ---------------------------------------------------------------------------

T45_ALLOWED_MODULATIONS = (0.4, 0.5, 0.6)
T45_HANGER_TABLE: dict[tuple[str, float], float | None] = {
    ("1x13", 0.4): 1.10,
    ("1x13", 0.5): 1.10,
    ("1x13", 0.6): None,
    ("1x15", 0.4): 1.10,
    ("1x15", 0.5): 1.10,
    ("1x15", 0.6): 1.00,
    ("1x15F", 0.4): 0.60,
    ("1x15F", 0.5): None,
    ("1x15F", 0.6): None,
    ("2x13", 0.4): 0.90,
    ("2x13", 0.5): 0.90,
    ("2x13", 0.6): 0.90,
    ("2x15F", 0.4): 0.60,
    ("2x15F", 0.5): None,
    ("2x15F", 0.6): None,
}


def t45_board_key(boards_per_face: int, thickness_mm: float, finish: str = "estandar") -> str | None:
    nom = _nominal_thickness(thickness_mm)
    fire = finish.lower() in ("f", "fuego", "fire")
    if boards_per_face == 1 and nom == "13" and not fire:
        return "1x13"
    if boards_per_face == 1 and nom == "15":
        return "1x15F" if fire else "1x15"
    if boards_per_face == 2 and nom == "13" and not fire:
        return "2x13"
    if boards_per_face == 2 and nom == "15" and fire:
        return "2x15F"
    return None


def t45_hanger_spacing(boards_per_face: int, thickness_mm: float, modulation_m: float, finish: str) -> tuple[float | None, HeightRule]:
    mod = round(float(modulation_m), 1)
    if mod not in T45_ALLOWED_MODULATIONS:
        return None, HeightRule(False, note="Modulación de techo T-45 no admitida (400, 500 o 600 mm).")
    key = t45_board_key(boards_per_face, thickness_mm, finish)
    if key is None:
        return None, HeightRule(
            False,
            note="Combinación de placas no recogida en la tabla T-45 (p. 189).",
            source=pladur("189", "Distancia de cuelgues T-45"),
        )
    value = T45_HANGER_TABLE.get((key, mod))
    if value is None:
        return None, HeightRule(
            False,
            note="La tabla T-45 no admite esta combinación a esa modulación (celda «-»).",
            source=pladur("189", "Distancia de cuelgues T-45"),
        )
    return value, HeightRule(True, value, pladur("189", "Distancia de cuelgues T-45"))


# ---------------------------------------------------------------------------
# Techos registrables TR (p. 245)
# ---------------------------------------------------------------------------

TR_PRIMARY_MODULATION_M = 1.2
TR_SECONDARY_MODULATION_M = 0.6
TR_HANGER_SPACING_M = 1.2
TR_TILE_MODULATION_M = 0.6
