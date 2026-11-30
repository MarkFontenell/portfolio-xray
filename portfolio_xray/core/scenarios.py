import math
from dataclasses import dataclass, replace

from portfolio_xray.core.risk import RiskReport, analyze_portfolio
from portfolio_xray.models.portfolio import Asset, AssetType, Portfolio
from portfolio_xray.models.scenario import Scenario
from portfolio_xray.validation import validate_bond_change, validate_stock_change


def simulate_stock(value: float, change_percent: float) -> float:
    if value < 0:
        raise ValueError("Value cannot be negative")

    if not math.isfinite(value):
        raise ValueError("Value must be finite")

    validate_stock_change(change_percent)

    result = value * (1 + change_percent / 100)

    if not math.isfinite(result):
        raise ValueError("Simulated value must be finite")

    return result


def simulate_bond(value: float, duration: float, yield_change_pp: float) -> float:
    if value < 0:
        raise ValueError("Value cannot be negative")

    if not math.isfinite(value):
        raise ValueError("Value must be finite")

    if duration < 0:
        raise ValueError("Duration cannot be negative")

    if not math.isfinite(duration):
        raise ValueError("Duration must be finite")

    validate_bond_change(yield_change_pp)

    result = value * (1 - duration * yield_change_pp / 100)

    if result < 0:
        raise ValueError("Simulated value cannot be negative")

    if not math.isfinite(result):
        raise ValueError("Simulated value must be finite")

    return result


def simulate_asset(
    asset: Asset, stock_change_percent: float, bond_yield_change_pp: float
) -> float:
    validate_stock_change(stock_change_percent)
    validate_bond_change(bond_yield_change_pp)

    if asset.asset_type == AssetType.STOCK:
        return simulate_stock(asset.value, stock_change_percent)

    elif asset.asset_type == AssetType.BOND:
        return simulate_bond(asset.value, asset.duration, bond_yield_change_pp)

    elif asset.asset_type == AssetType.CASH:
        return asset.value

    else:
        raise ValueError("Unknown asset type")


def calculate_pnl(before: float, after: float) -> tuple[float, float]:
    if not math.isfinite(before) or not math.isfinite(after):
        raise ValueError("Values must be finite")
    elif before < 0 or after < 0:
        raise ValueError

    if before == 0:
        if after == 0:
            return 0.0, 0.0

        raise ValueError("Cannot calculate percentage from zero")

    pnl_abs = after - before
    pnl_prc = pnl_abs / before * 100

    if not math.isfinite(pnl_abs) or not math.isfinite(pnl_prc):
        raise ValueError("PnL result must be finite")

    return (pnl_abs, pnl_prc)


@dataclass(frozen=True)
class AssetScenarioResult:
    ticker: str
    asset_type: AssetType
    original_value: float
    simulated_value: float
    pnl: float


@dataclass(frozen=True)
class PortfolioScenarioResult:
    original_value: float
    simulated_value: float
    pnl: float
    pnl_percent: float
    asset_results: tuple[AssetScenarioResult, ...]


def simulate_portfolio(
    portfolio: Portfolio, stock_change_percent: float, bond_yield_change_pp: float
) -> PortfolioScenarioResult:
    scenario = Scenario(
        name="Custom scenario",
        stock_change_percent=stock_change_percent,
        bond_yield_change_pp=bond_yield_change_pp,
    )

    return simulate_portfolio_with_scenario(portfolio, scenario)


def simulate_asset_with_scenario(asset: Asset, scenario: Scenario) -> float:
    stock_change = scenario.get_stock_change(asset.ticker)
    bond_change = scenario.get_bond_yield_change(asset.ticker)

    return simulate_asset(asset, stock_change, bond_change)


def build_simulated_portfolio(portfolio: Portfolio, scenario: Scenario) -> Portfolio:
    result = Portfolio()
    for asset in portfolio.assets:
        new_value = simulate_asset_with_scenario(asset, scenario)
        new_asset = replace(asset, value=new_value)
        result.add_asset(new_asset)

    return result


@dataclass(frozen=True)
class ScenarioRiskReport:
    scenario_name: str
    before: RiskReport
    after: RiskReport


def analyze_scenario_risk(
    portfolio: Portfolio, scenario: Scenario
) -> ScenarioRiskReport:
    before = analyze_portfolio(portfolio)
    new_portfolio = build_simulated_portfolio(portfolio, scenario)
    after = analyze_portfolio(new_portfolio)
    return ScenarioRiskReport(scenario.name, before, after)


def _build_portfolio_result(
    before: Portfolio, after: Portfolio
) -> PortfolioScenarioResult:
    asset_results = []

    for old_asset, new_asset in zip(before.assets, after.assets, strict=True):
        pnl_abs, _ = calculate_pnl(old_asset.value, new_asset.value)

        asset_results.append(
            AssetScenarioResult(
                ticker=old_asset.ticker,
                asset_type=old_asset.asset_type,
                original_value=old_asset.value,
                simulated_value=new_asset.value,
                pnl=pnl_abs,
            )
        )

    total_before = before.total_value()
    total_after = after.total_value()

    pnl_abs, pnl_percent = calculate_pnl(total_before, total_after)

    return PortfolioScenarioResult(
        original_value=total_before,
        simulated_value=total_after,
        pnl=pnl_abs,
        pnl_percent=pnl_percent,
        asset_results=tuple(asset_results),
    )


def simulate_portfolio_with_scenario(
    portfolio: Portfolio, scenario: Scenario
) -> PortfolioScenarioResult:
    new_portfolio = build_simulated_portfolio(portfolio, scenario)

    return _build_portfolio_result(portfolio, new_portfolio)
