from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from portfolio_xray.validation import validate_bond_change, validate_stock_change


def _validate_ticker(ticker: str) -> None:
    if not ticker.strip():
        raise ValueError("Ticker cannot be empty")


@dataclass(frozen=True)
class Scenario:
    name: str
    stock_change_percent: float = 0.0
    bond_yield_change_pp: float = 0.0
    stock_overrides: Mapping[str, float] = field(default_factory=dict)
    bond_overrides: Mapping[str, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Scenario name cannot be empty")

        validate_stock_change(self.stock_change_percent)
        validate_bond_change(self.bond_yield_change_pp)

        for ticker, value in self.stock_overrides.items():
            _validate_ticker(ticker)
            validate_stock_change(value)

        for ticker, value in self.bond_overrides.items():
            _validate_ticker(ticker)
            validate_bond_change(value)

        object.__setattr__(
            self, "stock_overrides", MappingProxyType(dict(self.stock_overrides))
        )

        object.__setattr__(
            self, "bond_overrides", MappingProxyType(dict(self.bond_overrides))
        )

    def get_stock_change(self, ticker: str) -> float:
        return self.stock_overrides.get(ticker, self.stock_change_percent)

    def get_bond_yield_change(self, ticker: str) -> float:
        return self.bond_overrides.get(ticker, self.bond_yield_change_pp)
