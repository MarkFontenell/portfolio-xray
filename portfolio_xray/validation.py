import math


def validate_stock_change(value: float) -> None:
    if not math.isfinite(value):
        raise ValueError("Stock change must be finite")

    if value < -100:
        raise ValueError("Stock change cannot be less than -100%")


def validate_bond_change(value: float) -> None:
    if not math.isfinite(value):
        raise ValueError("Bond yield change must be finite")
