"""Pasta de juntas, cinta y banda estanca a partir de la longitud de junta."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .models import Assumptions

EPS = 1e-9


@dataclass(frozen=True)
class CompoundNeed:
    joint_length_m: float
    compound_kg: float
    compound_sacks: int
    tape_length_m: float
    tape_rolls: int


def compound_need(joint_length_m: float, assumptions: Assumptions) -> CompoundNeed:
    joint = max(0.0, joint_length_m)
    kg = joint * assumptions.joint_compound_kg_per_m
    sacks = math.ceil(kg / assumptions.joint_compound_sack_kg - EPS) if kg > EPS else 0
    tape = joint * assumptions.tape_overlap_factor
    rolls = math.ceil(tape / assumptions.tape_roll_length_m - EPS) if tape > EPS else 0
    return CompoundNeed(
        joint_length_m=joint,
        compound_kg=kg,
        compound_sacks=sacks,
        tape_length_m=tape,
        tape_rolls=rolls,
    )


def rolls_for_length(length_m: float, roll_length_m: float) -> int:
    if length_m <= EPS or roll_length_m <= EPS:
        return 0
    return math.ceil(length_m / roll_length_m - EPS)
