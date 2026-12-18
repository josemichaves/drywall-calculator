"""Corte de perfiles, desperdicio y redondeo a unidades de compra."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .models import CutPiece

EPS = 1e-9


@dataclass(frozen=True)
class CutPlan:
    stock_length_m: float
    bars: int
    theoretical_length_m: float
    waste_length_m: float
    waste_pct: float
    splices: int
    pieces: tuple[CutPiece, ...]


def ceil_qty(value: float) -> int:
    return max(0, math.ceil(value - EPS))


def boards_needed(net_area: float, board_area: float, waste_pct: float) -> int:
    if net_area <= EPS or board_area <= EPS:
        return 0
    return ceil_qty(net_area * (1.0 + waste_pct) / board_area)


def split_long_piece(piece: CutPiece, stock_length_m: float) -> tuple[list[CutPiece], int]:
    """Divide una pieza que no cabe en una barra comercial."""

    if piece.length <= stock_length_m + EPS:
        return [piece], 0
    n = max(2, math.ceil(piece.length / stock_length_m - EPS))
    remainder = piece.length - stock_length_m * (n - 1)
    pieces = [CutPiece(piece.profile_key, stock_length_m, f"{piece.label} (tramo)") for _ in range(n - 1)]
    label = f"{piece.label} (empalme)" if piece.label else "empalme"
    pieces.append(CutPiece(piece.profile_key, remainder, label))
    return pieces, n - 1


def bin_pack_cut_plan(pieces: list[CutPiece] | tuple[CutPiece, ...], stock_length_m: float) -> CutPlan:
    """Reparte piezas en barras comerciales mediante first-fit decreasing."""

    if stock_length_m <= EPS:
        raise ValueError("Longitud de barra no válida")
    split: list[CutPiece] = []
    splices = 0
    for piece in pieces:
        if piece.length <= EPS:
            continue
        parts, extra_splices = split_long_piece(piece, stock_length_m)
        split.extend(parts)
        splices += extra_splices

    theoretical = sum(p.length for p in split)
    if not split:
        return CutPlan(stock_length_m, 0, 0.0, 0.0, 0.0, splices, ())

    ordered = sorted(split, key=lambda p: p.length, reverse=True)
    bars: list[float] = []  # longitud ya usada en cada barra
    for piece in ordered:
        placed = False
        for i, used in enumerate(bars):
            if used + piece.length <= stock_length_m + EPS:
                bars[i] = used + piece.length
                placed = True
                break
        if not placed:
            bars.append(piece.length)
    used_total = sum(bars)
    waste = max(0.0, len(bars) * stock_length_m - theoretical)
    pct = (waste / theoretical) if theoretical > EPS else 0.0
    return CutPlan(
        stock_length_m=stock_length_m,
        bars=len(bars),
        theoretical_length_m=theoretical,
        waste_length_m=waste,
        waste_pct=pct,
        splices=splices,
        pieces=tuple(ordered),
    )
