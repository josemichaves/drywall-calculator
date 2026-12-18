"""Catálogo común (nombres, formatos y barras comerciales) para ambos fabricantes."""

from __future__ import annotations

from ..core.models import Manufacturer, WallSolution
from ..core.sources import Source, placo, pladur
from ..data import placo as placo_data
from ..data import pladur as pladur_data
from ..data.common import ProfileSpec

# ---------------------------------------------------------------------------
# Perfiles: nombre comercial y longitud de barra
# ---------------------------------------------------------------------------

_PLACO_PROFILES: dict[str, ProfileSpec] = {
    "canal_48": ProfileSpec("canal_48", "Raíl R-48", 3.0, placo_data.SOURCE_PROFILES_WALL),
    "canal_55": ProfileSpec("canal_55", "Raíl R-55", 3.0, placo_data.SOURCE_PROFILES_WALL),
    "canal_70": ProfileSpec("canal_70", "Raíl R-70", 3.0, placo_data.SOURCE_PROFILES_WALL),
    "canal_90": ProfileSpec("canal_90", "Raíl R-90", 3.0, placo_data.SOURCE_PROFILES_WALL),
    "canal_100": ProfileSpec("canal_100", "Raíl R-100", 3.0, placo_data.SOURCE_PROFILES_WALL),
    "canal_125": ProfileSpec("canal_125", "Raíl R-125", 3.0, placo_data.SOURCE_PROFILES_WALL),
    "canal_150": ProfileSpec("canal_150", "Raíl R-150", 3.0, placo_data.SOURCE_PROFILES_WALL),
    "montante_48": ProfileSpec(
        "montante_48", "Montante M-48", 3.0, placo_data.SOURCE_PROFILES_WALL, stock_assumption=True
    ),
    "montante_55": ProfileSpec(
        "montante_55", "Montante M-55", 3.0, placo_data.SOURCE_PROFILES_WALL, stock_assumption=True
    ),
    "montante_70": ProfileSpec(
        "montante_70", "Montante M-70", 3.0, placo_data.SOURCE_PROFILES_WALL, stock_assumption=True
    ),
    "montante_90": ProfileSpec(
        "montante_90", "Montante M-90", 3.0, placo_data.SOURCE_PROFILES_WALL, stock_assumption=True
    ),
    "montante_100": ProfileSpec(
        "montante_100", "Montante M-100", 3.0, placo_data.SOURCE_PROFILES_WALL, stock_assumption=True
    ),
    "montante_125": ProfileSpec(
        "montante_125", "Montante M-125", 3.0, placo_data.SOURCE_PROFILES_WALL, stock_assumption=True
    ),
    "montante_150": ProfileSpec(
        "montante_150", "Montante M-150", 3.0, placo_data.SOURCE_PROFILES_WALL, stock_assumption=True
    ),
    "f530": ProfileSpec("f530", "Perfil F-530", 3.0, placo_data.SOURCE_F530_SPACING, stock_assumption=True),
    "angular_cr2": ProfileSpec(
        "angular_cr2", "Angular perimetral CR2", 3.0, placo_data.SOURCE_F530_SPACING, stock_assumption=True
    ),
    "ql_primario": ProfileSpec(
        "ql_primario", "Perfil primario Quick-Lock® 3600", 3.6, placo_data.SOURCE_QUICKLOCK_COEFFS
    ),
    "ql_secundario_1200": ProfileSpec(
        "ql_secundario_1200", "Perfil secundario Quick-Lock® 1200", 1.2, placo_data.SOURCE_QUICKLOCK_COEFFS
    ),
    "ql_secundario_600": ProfileSpec(
        "ql_secundario_600", "Perfil secundario Quick-Lock® 600", 0.6, placo_data.SOURCE_QUICKLOCK_COEFFS
    ),
    "ql_angular": ProfileSpec(
        "ql_angular", "Angular perimetral TR", 3.0, placo_data.SOURCE_QUICKLOCK_ANGLES, stock_assumption=True
    ),
}

_PLADUR_PROFILES: dict[str, ProfileSpec] = {
    "canal_48": ProfileSpec(
        "canal_48", "Canal C 48/28", 3.0, pladur_data.SOURCE_PROFILES, stock_assumption=True
    ),
    "canal_70": ProfileSpec(
        "canal_70", "Canal C 70/30", 3.0, pladur_data.SOURCE_PROFILES, stock_assumption=True
    ),
    "canal_90": ProfileSpec("canal_90", "Canal C 90", 3.0, pladur_data.SOURCE_PROFILES, stock_assumption=True),
    "montante_48": ProfileSpec(
        "montante_48", "Montante M 48-35", 3.0, pladur_data.SOURCE_PROFILES, stock_assumption=True
    ),
    "montante_70": ProfileSpec(
        "montante_70", "Montante M 70-35", 3.0, pladur_data.SOURCE_PROFILES, stock_assumption=True
    ),
    "montante_90": ProfileSpec(
        "montante_90", "Montante M 90-35", 3.0, pladur_data.SOURCE_PROFILES, stock_assumption=True
    ),
    "t45": ProfileSpec("t45", "Perfil T-45", 3.6, pladur_data.SOURCE_T45, stock_assumption=True),
    "angular_l24": ProfileSpec(
        "angular_l24", "Angular perimetral L24", 3.0, pladur_data.SOURCE_T45, stock_assumption=True
    ),
    "tr_primario": ProfileSpec(
        "tr_primario", "Primario TR 24 (3600)", 3.6, pladur_data.SOURCE_PROFILES
    ),
    "tr_secundario_1200": ProfileSpec(
        "tr_secundario_1200", "Secundario TR 24 (1200)", 1.2, pladur_data.SOURCE_PROFILES
    ),
    "tr_secundario_600": ProfileSpec(
        "tr_secundario_600", "Secundario TR 24 (600)", 0.6, pladur_data.SOURCE_PROFILES
    ),
    "tr_angular": ProfileSpec("tr_angular", "Angular TR (3000)", 3.0, pladur_data.SOURCE_PROFILES),
}

PROFILE_CATALOG: dict[tuple[Manufacturer, str], ProfileSpec] = {
    **{(Manufacturer.PLACO, k): v for k, v in _PLACO_PROFILES.items()},
    **{(Manufacturer.PLADUR, k): v for k, v in _PLADUR_PROFILES.items()},
}


def profile_spec(brand: Manufacturer, key: str) -> ProfileSpec:
    if brand not in (Manufacturer.PLACO, Manufacturer.PLADUR):
        raise ValueError(f"Marca no concreta: {brand}")
    try:
        return PROFILE_CATALOG[(brand, key)]
    except KeyError as exc:  # pragma: no cover - error de programación
        raise KeyError(f"Perfil no catalogado: {brand.value}/{key}") from exc


# ---------------------------------------------------------------------------
# Placas
# ---------------------------------------------------------------------------

BOARD_SOURCES = {
    Manufacturer.PLACO: placo_data.SOURCE_BOARDS,
    Manufacturer.PLADUR: pladur_data.SOURCE_BOARDS,
}


def board_name(brand: Manufacturer, thickness_mm: float, kind: str = "estandar") -> str:
    thickness = f"{thickness_mm:g}".replace(".", ",")
    if kind == "registrable":
        base = "Placa registrable Placo®" if brand is Manufacturer.PLACO else "Placa registrable Pladur®"
        return f"{base} 600×600 (12,5 mm)"
    base = "Placa Placo® BA" if brand is Manufacturer.PLACO else "Placa Pladur® N"
    return f"{base} {thickness} mm"


def board_source(brand: Manufacturer) -> Source:
    return BOARD_SOURCES[brand]


def board_default_thickness(brand: Manufacturer, solution: WallSolution | None = None) -> float:
    # Se usa 15 mm por defecto porque es una combinación recogida en las
    # tablas de Placo y Pladur para los sistemas de este alcance.
    return 15.0


def board_choices(brand: Manufacturer) -> tuple[float, ...]:
    if brand is Manufacturer.PLACO:
        return placo_data.BOARD_THICKNESSES_MM
    if brand is Manufacturer.PLADUR:
        return pladur_data.BOARD_THICKNESSES_MM
    return (12.5, 15.0, 18.0)


# ---------------------------------------------------------------------------
# Nombres de tornillería y accesorios
# ---------------------------------------------------------------------------


# Longitudes comerciales de tornillo placa-perfil.
# Placo: manual p. 34 (TTPC: 25, 30, 35, 45, 55, 70, 80, 90, 100 mm).
# Pladur: catálogo p. 32 (PM Ø3,9×25/35/55 mm y Ø4,2×70 mm).
PLACO_TTPC_LENGTHS_MM = (25.0, 30.0, 35.0, 45.0, 55.0, 70.0, 80.0, 90.0, 100.0)
PLADUR_PM_SIZES_MM = (
    (25.0, "3,9×25"),
    (35.0, "3,9×35"),
    (55.0, "3,9×55"),
    (70.0, "4,2×70"),
)


def board_screw_length_mm(brand: Manufacturer, total_board_thickness_mm: float) -> float:
    """Longitud comercial de tornillo placa-perfil.

    Regla de los manuales: longitud ≥ espesor total de placa + 10 mm
    (Placo p. 50; Pladur p. 32 y 192). Se elige la longitud comercial
    inmediatamente superior.
    """

    required = max(0.0, float(total_board_thickness_mm)) + 10.0
    if brand is Manufacturer.PLACO:
        options = PLACO_TTPC_LENGTHS_MM
    else:
        options = tuple(length for length, _ in PLADUR_PM_SIZES_MM)
    for length in options:
        if length >= required - 1e-9:
            return length
    return options[-1]


def board_screw_name(brand: Manufacturer, length_mm: float | None = None) -> str:
    if length_mm is None:
        return "Tornillo TTPC (placa-perfil)" if brand is Manufacturer.PLACO else "Tornillo PM (placa-perfil)"
    if brand is Manufacturer.PLACO:
        return f"Tornillo TTPC {length_mm:g} mm (placa-perfil)"
    size = next((label for length, label in PLADUR_PM_SIZES_MM if abs(length - length_mm) < 1e-9), f"{length_mm:g}")
    return f"Tornillo PM Ø {size} mm (placa-perfil)"


def board_screw_source(brand: Manufacturer) -> Source:
    return placo_data.SOURCE_SCREWS if brand is Manufacturer.PLACO else pladur_data.SOURCE_SCREWS


def metal_screw_name(brand: Manufacturer) -> str:
    if brand is Manufacturer.PLACO:
        return "Tornillo TRPF 13 mm (metal-metal)"
    return "Tornillo MM Ø 3,5×25 mm (metal-metal)"


def metal_screw_source(brand: Manufacturer) -> Source:
    return placo_data.SOURCE_SCREWS if brand is Manufacturer.PLACO else pladur_data.SOURCE_BOARD_INSTALL


def anchor_name(brand: Manufacturer) -> str:
    return "Taco de expansión o remache para canal (según soporte)"


def anchor_source(brand: Manufacturer) -> Source:
    return placo_data.SOURCE_RAIL_ANCHORS if brand is Manufacturer.PLACO else pladur_data.SOURCE_RAIL_ANCHORS


def ceiling_anchor_name(brand: Manufacturer) -> str:
    return "Taco de expansión para varilla M6 (anclaje a forjado)"


def ceiling_anchor_source(brand: Manufacturer, system: str) -> Source:
    if brand is Manufacturer.PLACO:
        if system == "ql":
            return placo_data.SOURCE_QUICKLOCK_COEFFS
        return placo_data.SOURCE_F530_SPACING
    if system == "tr":
        return pladur_data.SOURCE_TR_SPACING
    return pladur_data.SOURCE_T45_HANGER


def rod_name(length_mm: float) -> str:
    return f"Varilla roscada M6 · L = {length_mm:g} mm"


def angular_fixing_name() -> str:
    return "Fijación para angular perimetral (según soporte)"


def ceiling_union_name(brand: Manufacturer, system: str) -> str:
    if brand is Manufacturer.PLACO and system == "f530":
        return "Pieza de empalme F-530"
    if brand is Manufacturer.PLADUR and system == "t45":
        return "Pieza de empalme Pladur® T-45"
    return "Pieza de empalme de perfiles"


def ceiling_union_source(brand: Manufacturer, system: str) -> Source:
    if brand is Manufacturer.PLACO and system == "f530":
        return placo_data.SOURCE_F530_ACCESSORIES
    if brand is Manufacturer.PLADUR and system == "t45":
        return pladur_data.SOURCE_T45_ACCESSORIES
    return placo_data.SOURCE_F530_ACCESSORIES if brand is Manufacturer.PLACO else pladur_data.SOURCE_T45_ACCESSORIES


def hanger_name(brand: Manufacturer, system: str) -> str:
    names = {
        (Manufacturer.PLACO, "f530"): "Horquilla de cuelgue F-530",
        (Manufacturer.PLADUR, "t45"): "Horquilla de cuelgue T-45",
        (Manufacturer.PLACO, "ql"): "Pieza de cuelgue Quick-Lock®",
        (Manufacturer.PLADUR, "tr"): "Pieza de cuelgue TR",
    }
    return names[(brand, system)]


def hanger_source(brand: Manufacturer, system: str) -> Source:
    mapping = {
        (Manufacturer.PLACO, "f530"): placo_data.SOURCE_F530_SPACING,
        (Manufacturer.PLADUR, "t45"): pladur_data.SOURCE_T45_HANGER,
        (Manufacturer.PLACO, "ql"): placo_data.SOURCE_QUICKLOCK,
        (Manufacturer.PLADUR, "tr"): pladur_data.SOURCE_TR,
    }
    return mapping[(brand, system)]
