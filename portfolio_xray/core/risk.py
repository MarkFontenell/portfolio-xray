from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from portfolio_xray.models.portfolio import AssetType, Portfolio


def _max_weight_from_weights(weights: dict[str, float]) -> float:
    return max(weights.values(), default=0.0)


def _hhi_from_weights(weights: dict[str, float]) -> float:
    return sum(((i / 100) ** 2 for i in weights.values()), 0.0)


def _effective_holdings_from_hhi(hhi: float) -> float:
    if hhi == 0:
        return 0.0
    return 1 / hhi


def calculate_asset_type_weights(portfolio: Portfolio) -> dict[AssetType, float]:
    result = {asset_type: 0.0 for asset_type in AssetType}
    total = portfolio.total_value()
    if total == 0:
        return result
    for asset in portfolio.assets:
        total_v = asset.value
        result[asset.asset_type] += total_v / total * 100
    return result


def calculate_ticker_weights(portfolio: Portfolio) -> dict[str, float]:
    result = {asset.ticker: 0.0 for asset in portfolio.assets}
    total = portfolio.total_value()
    if total == 0:
        return {}
    for asset in portfolio.assets:
        result[asset.ticker] += asset.value / total * 100
    return result


def calculate_max_weight(portfolio: Portfolio) -> float:
    weights = calculate_ticker_weights(portfolio)
    return _max_weight_from_weights(weights)


def calculate_hhi(portfolio: Portfolio) -> float:  # индекс Херфиндаля — Хиршмана (HHI)
    weights = calculate_ticker_weights(portfolio)
    hhi = _hhi_from_weights(weights)
    return hhi


def calculate_effective_holdings(portfolio: Portfolio) -> float:
    hhi = calculate_hhi(portfolio)
    return _effective_holdings_from_hhi(hhi)


@dataclass(frozen=True)
class RiskReport:
    total_value: float
    asset_type_weights: Mapping[AssetType, float]
    ticker_weights: Mapping[str, float]
    max_weight: float
    hhi: float
    effective_holdings: float

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "asset_type_weights", MappingProxyType(dict(self.asset_type_weights))
        )

        object.__setattr__(
            self, "ticker_weights", MappingProxyType(dict(self.ticker_weights))
        )


def analyze_portfolio(portfolio: Portfolio) -> RiskReport:
    total_value = portfolio.total_value()
    asset_type_weights = calculate_asset_type_weights(portfolio)
    ticker_weights = calculate_ticker_weights(portfolio)
    max_weight = _max_weight_from_weights(ticker_weights)
    hhi = _hhi_from_weights(ticker_weights)
    effective_holdings = _effective_holdings_from_hhi(hhi)

    return RiskReport(
        total_value=total_value,
        asset_type_weights=asset_type_weights,
        ticker_weights=ticker_weights,
        max_weight=max_weight,
        hhi=hhi,
        effective_holdings=effective_holdings,
    )
