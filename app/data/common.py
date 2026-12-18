"""Tipos compartidos por los módulos de datos de fabricante."""

from __future__ import annotations

from dataclasses import dataclass

from ..core.sources import Source


@dataclass(frozen=True)
class HeightRule:
    """Resultado de consultar una tabla de altura máxima."""

    found: bool
    max_height: float | None = None  # None con found=True => sin límite
    source: Source | None = None
    note: str = ""


@dataclass(frozen=True)
class ProfileSpec:
    key: str
    name: str
    stock_length_m: float
    source: Source
    stock_assumption: bool = False
    purchase_unit: str = "barra"
