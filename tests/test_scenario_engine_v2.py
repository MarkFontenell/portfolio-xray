from dataclasses import FrozenInstanceError, replace

import pytest

from portfolio_xray.core.presets import (
    BULL_MARKET,
    INTEREST_RATE_SHOCK,
    MARKET_CRASH,
    NEUTRAL,
    RECESSION,
    SCENARIO_PRESETS,
    get_preset,
    list_presets,
)
from portfolio_xray.core.risk import RiskReport, analyze_portfolio
from portfolio_xray.core.scenarios import (
    AssetScenarioResult,
    PortfolioScenarioResult,
    ScenarioRiskReport,
    analyze_scenario_risk,
    build_simulated_portfolio,
    simulate_asset_with_scenario,
    simulate_portfolio,
    simulate_portfolio_with_scenario,
)
from portfolio_xray.models.portfolio import Asset, AssetType, Portfolio
from portfolio_xray.models.scenario import Scenario


@pytest.fixture
def portfolio():
    return Portfolio(
        [
            Asset("SBER", "Sberbank", 400.0, AssetType.STOCK),
            Asset("SBER", "Sberbank", 100.0, AssetType.STOCK),
            Asset("GAZP", "Gazprom", 300.0, AssetType.STOCK),
            Asset("OFZ", "Government bond", 150.0, AssetType.BOND, 5.0),
            Asset("RUB", "Cash", 50.0, AssetType.CASH),
        ]
    )


@pytest.fixture
def scenario():
    return Scenario(
        name="Stress test",
        stock_change_percent=-20.0,
        bond_yield_change_pp=1.0,
        stock_overrides={"SBER": -40.0},
        bond_overrides={"OFZ": 2.0},
    )


# 4.9.1 — Scenario model and validation


def test_scenario_defaults():
    result = Scenario("Default")
    assert result.name == "Default"
    assert result.stock_change_percent == 0.0
    assert result.bond_yield_change_pp == 0.0
    assert result.stock_overrides == {}
    assert result.bond_overrides == {}


@pytest.mark.parametrize("name", ["", " ", "\t\n"])
def test_blank_scenario_name_is_rejected(name):
    with pytest.raises(ValueError):
        Scenario(name)


@pytest.mark.parametrize("value", [-100.01, float("nan"), float("inf"), -float("inf")])
@pytest.mark.parametrize("field", ["stock_change_percent", "stock_overrides"])
def test_invalid_stock_shocks_are_rejected(field, value):
    argument = value if field == "stock_change_percent" else {"SBER": value}
    with pytest.raises(ValueError):
        Scenario("Invalid", **{field: argument})


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -float("inf")])
@pytest.mark.parametrize("field", ["bond_yield_change_pp", "bond_overrides"])
def test_nonfinite_bond_shocks_are_rejected(field, value):
    argument = value if field == "bond_yield_change_pp" else {"OFZ": value}
    with pytest.raises(ValueError):
        Scenario("Invalid", **{field: argument})


@pytest.mark.parametrize("ticker", ["", " ", "\t"])
@pytest.mark.parametrize("field", ["stock_overrides", "bond_overrides"])
def test_blank_override_ticker_is_rejected(field, ticker):
    with pytest.raises(ValueError):
        Scenario("Invalid", **{field: {ticker: 0.0}})


@pytest.mark.parametrize("value", [-100.0, 0.0, 250.0])
def test_valid_stock_shock_boundaries(value):
    result = Scenario(
        "Valid", stock_change_percent=value, stock_overrides={"SBER": value}
    )
    assert result.get_stock_change("SBER") == value
    assert result.get_stock_change("GAZP") == value


@pytest.mark.parametrize("value", [-150.0, 0.0, 150.0])
def test_bond_shock_is_not_limited_like_stock_shock(value):
    result = Scenario(
        "Valid", bond_yield_change_pp=value, bond_overrides={"OFZ": value}
    )
    assert result.get_bond_yield_change("OFZ") == value
    assert result.get_bond_yield_change("OTHER") == value


# 4.9.2 — Scenario immutability


def test_scenario_is_frozen(scenario):
    with pytest.raises(FrozenInstanceError):
        scenario.name = "Modified"
    with pytest.raises(FrozenInstanceError):
        scenario.stock_overrides = {}


@pytest.mark.parametrize("field", ["stock_overrides", "bond_overrides"])
def test_scenario_override_mapping_is_read_only(scenario, field):
    mapping = getattr(scenario, field)
    existing = next(iter(mapping))
    with pytest.raises(TypeError):
        mapping[existing] = 0.0
    with pytest.raises(TypeError):
        mapping["NEW"] = 0.0
    with pytest.raises(TypeError):
        del mapping[existing]


def test_scenario_copies_input_mappings():
    stocks = {"SBER": -10.0}
    bonds = {"OFZ": 2.0}
    result = Scenario("Copy", stock_overrides=stocks, bond_overrides=bonds)
    stocks["SBER"] = -500.0
    stocks["GAZP"] = 30.0
    bonds.clear()
    assert result.stock_overrides == {"SBER": -10.0}
    assert result.bond_overrides == {"OFZ": 2.0}


def test_default_mappings_are_independent():
    first = Scenario("First")
    second = Scenario("Second")
    assert first.stock_overrides is not second.stock_overrides
    assert first.bond_overrides is not second.bond_overrides


# 4.9.3 — Override precedence


@pytest.mark.parametrize(
    "ticker, expected", [("SBER", 0.0), ("GAZP", -30.0), ("YDEX", -20.0)]
)
def test_stock_override_replaces_general_shock(ticker, expected):
    result = Scenario("Overrides", -20.0, stock_overrides={"SBER": 0.0, "GAZP": -30.0})
    assert result.get_stock_change(ticker) == expected


@pytest.mark.parametrize(
    "ticker, expected", [("OFZ", 0.0), ("CORP", -2.0), ("OTHER", 3.0)]
)
def test_bond_override_replaces_general_shock(ticker, expected):
    result = Scenario(
        "Overrides", bond_yield_change_pp=3.0, bond_overrides={"OFZ": 0.0, "CORP": -2.0}
    )
    assert result.get_bond_yield_change(ticker) == expected


def test_override_namespaces_are_independent():
    result = Scenario("Separate", -10.0, 1.0, {"X": 25.0}, {"X": -2.0})
    assert result.get_stock_change("X") == 25.0
    assert result.get_bond_yield_change("X") == -2.0


# 4.9.4 — Asset simulation


@pytest.mark.parametrize(
    "asset_type, ticker, duration, expected",
    [
        (AssetType.STOCK, "SBER", 0.0, 60.0),
        (AssetType.STOCK, "GAZP", 0.0, 80.0),
        (AssetType.BOND, "OFZ", 5.0, 90.0),
        (AssetType.BOND, "OTHER", 5.0, 95.0),
        (AssetType.CASH, "SBER", 0.0, 100.0),
        (AssetType.BOND, "OFZ", 0.0, 100.0),
    ],
)
def test_simulate_asset_with_scenario(scenario, asset_type, ticker, duration, expected):
    asset = Asset(ticker, ticker, 100.0, asset_type, duration)
    assert simulate_asset_with_scenario(asset, scenario) == pytest.approx(expected)
    assert asset.value == 100.0


def test_stock_can_lose_all_value():
    asset = Asset("SBER", "Sberbank", 100.0, AssetType.STOCK)
    result = Scenario("Total loss", stock_change_percent=-100.0)
    assert simulate_asset_with_scenario(asset, result) == 0.0


def test_bond_cannot_have_negative_simulated_value():
    asset = Asset("OFZ", "Bond", 100.0, AssetType.BOND, 10.0)
    with pytest.raises(ValueError):
        simulate_asset_with_scenario(
            asset, Scenario("Extreme", bond_yield_change_pp=20.0)
        )


def test_stock_overflow_is_rejected():
    asset = Asset("SBER", "Sberbank", 1e308, AssetType.STOCK)
    with pytest.raises(ValueError):
        simulate_asset_with_scenario(
            asset, Scenario("Extreme", stock_change_percent=1000.0)
        )


# 4.9.5 — Building a new portfolio


def test_build_simulated_portfolio_preserves_metadata_and_order(portfolio, scenario):
    original_assets = tuple(portfolio.assets)
    result = build_simulated_portfolio(portfolio, scenario)
    assert result is not portfolio
    assert result.assets is not portfolio.assets
    assert tuple(portfolio.assets) == original_assets
    assert len(result.assets) == len(original_assets)
    expected_values = [240.0, 60.0, 240.0, 135.0, 50.0]
    for old, new, expected in zip(
        original_assets, result.assets, expected_values, strict=True
    ):
        assert new is not old
        assert new.value == pytest.approx(expected)
        assert replace(new, value=old.value) == old
    assert portfolio.total_value() == pytest.approx(1000.0)
    assert result.total_value() == pytest.approx(725.0)


def test_simulated_portfolio_list_is_independent(portfolio, scenario):
    result = build_simulated_portfolio(portfolio, scenario)
    result.assets.clear()
    assert len(portfolio.assets) == 5


def test_build_empty_portfolio(scenario):
    original = Portfolio()
    result = build_simulated_portfolio(original, scenario)
    assert result is not original
    assert result.assets == []
    assert result.total_value() == 0.0


def test_failed_simulation_does_not_modify_original(portfolio):
    original = tuple(portfolio.assets)
    with pytest.raises(ValueError):
        build_simulated_portfolio(portfolio, Scenario("Extreme", -20.0, 30.0))
    assert tuple(portfolio.assets) == original


# 4.9.6 — Detailed PnL report


def test_portfolio_scenario_report_totals(portfolio, scenario):
    result = simulate_portfolio_with_scenario(portfolio, scenario)
    assert isinstance(result, PortfolioScenarioResult)
    assert result.original_value == pytest.approx(1000.0)
    assert result.simulated_value == pytest.approx(725.0)
    assert result.pnl == pytest.approx(-275.0)
    assert result.pnl_percent == pytest.approx(-27.5)
    assert sum(item.pnl for item in result.asset_results) == pytest.approx(result.pnl)
    assert portfolio.total_value() == pytest.approx(1000.0)


def test_portfolio_scenario_report_positions(portfolio, scenario):
    result = simulate_portfolio_with_scenario(portfolio, scenario)
    assert isinstance(result.asset_results, tuple)
    expected = [
        ("SBER", AssetType.STOCK, 400.0, 240.0, -160.0),
        ("SBER", AssetType.STOCK, 100.0, 60.0, -40.0),
        ("GAZP", AssetType.STOCK, 300.0, 240.0, -60.0),
        ("OFZ", AssetType.BOND, 150.0, 135.0, -15.0),
        ("RUB", AssetType.CASH, 50.0, 50.0, 0.0),
    ]
    assert len(result.asset_results) == len(expected)
    for item, (ticker, kind, before, after, pnl) in zip(
        result.asset_results, expected, strict=True
    ):
        assert isinstance(item, AssetScenarioResult)
        assert item.ticker == ticker
        assert item.asset_type == kind
        assert item.original_value == pytest.approx(before)
        assert item.simulated_value == pytest.approx(after)
        assert item.pnl == pytest.approx(pnl)


@pytest.mark.parametrize("empty", [True, False])
def test_zero_total_pnl_report(scenario, empty):
    original = (
        Portfolio()
        if empty
        else Portfolio([Asset("SBER", "Sberbank", 0.0, AssetType.STOCK)])
    )
    result = simulate_portfolio_with_scenario(original, scenario)
    assert result.original_value == 0.0
    assert result.simulated_value == 0.0
    assert result.pnl == 0.0
    assert result.pnl_percent == 0.0
    assert len(result.asset_results) == len(original.assets)
    assert all(item.pnl == 0.0 for item in result.asset_results)


def test_total_loss_pnl():
    original = Portfolio([Asset("SBER", "Sberbank", 100.0, AssetType.STOCK)])
    result = simulate_portfolio_with_scenario(original, Scenario("Loss", -100.0))
    assert result.simulated_value == 0.0
    assert result.pnl == -100.0
    assert result.pnl_percent == -100.0


def test_positive_pnl_report():
    original = Portfolio([Asset("SBER", "Sberbank", 100.0, AssetType.STOCK)])
    result = simulate_portfolio_with_scenario(original, Scenario("Growth", 25.0))
    assert result.simulated_value == pytest.approx(125.0)
    assert result.pnl == pytest.approx(25.0)
    assert result.pnl_percent == pytest.approx(25.0)


def test_portfolio_report_is_frozen(portfolio, scenario):
    result = simulate_portfolio_with_scenario(portfolio, scenario)
    with pytest.raises(FrozenInstanceError):
        result.pnl = 0.0
    with pytest.raises(FrozenInstanceError):
        result.asset_results[0].pnl = 0.0


def test_portfolio_total_overflow_is_rejected():
    original = Portfolio(
        [
            Asset("A", "A", 1e308, AssetType.STOCK),
            Asset("B", "B", 1e308, AssetType.STOCK),
        ]
    )
    with pytest.raises(ValueError):
        simulate_portfolio_with_scenario(original, NEUTRAL)


# 4.9.7 — Risk comparison


def test_scenario_risk_report(portfolio, scenario):
    result = analyze_scenario_risk(portfolio, scenario)
    assert isinstance(result, ScenarioRiskReport)
    assert result.scenario_name == scenario.name
    assert result.before.total_value == pytest.approx(1000.0)
    assert result.after.total_value == pytest.approx(725.0)
    assert result.before.ticker_weights == pytest.approx(
        {"SBER": 50, "GAZP": 30, "OFZ": 15, "RUB": 5}
    )
    assert result.after.ticker_weights == pytest.approx(
        {
            "SBER": 300 / 725 * 100,
            "GAZP": 240 / 725 * 100,
            "OFZ": 135 / 725 * 100,
            "RUB": 50 / 725 * 100,
        }
    )
    assert result.before.asset_type_weights == pytest.approx(
        {
            AssetType.STOCK: 80.0,
            AssetType.BOND: 15.0,
            AssetType.CASH: 5.0,
        }
    )
    assert result.after.asset_type_weights == pytest.approx(
        {
            AssetType.STOCK: 540 / 725 * 100,
            AssetType.BOND: 135 / 725 * 100,
            AssetType.CASH: 50 / 725 * 100,
        }
    )
    expected_hhi = 168325 / 725**2
    assert result.before.hhi == pytest.approx(0.365)
    assert result.after.hhi == pytest.approx(expected_hhi)
    assert result.before.effective_holdings == pytest.approx(1 / 0.365)
    assert result.after.effective_holdings == pytest.approx(1 / expected_hhi)
    assert result.before.max_weight == pytest.approx(50.0)
    assert result.after.max_weight == pytest.approx(300 / 725 * 100)
    assert portfolio.total_value() == pytest.approx(1000.0)


def test_empty_portfolio_risk_report(scenario):
    result = analyze_scenario_risk(Portfolio(), scenario)
    for report in (result.before, result.after):
        assert report.total_value == 0.0
        assert report.ticker_weights == {}
        assert report.hhi == 0.0
        assert report.max_weight == 0.0
        assert report.effective_holdings == 0.0
        assert all(value == 0.0 for value in report.asset_type_weights.values())


def test_total_loss_risk_report():
    original = Portfolio([Asset("SBER", "Sberbank", 100.0, AssetType.STOCK)])
    result = analyze_scenario_risk(original, Scenario("Loss", -100.0))
    assert result.before.hhi == pytest.approx(1.0)
    assert result.after.total_value == 0.0
    assert result.after.hhi == 0.0
    assert result.after.effective_holdings == 0.0
    assert result.after.ticker_weights == {}


def test_scenario_risk_report_is_frozen(portfolio, scenario):
    result = analyze_scenario_risk(portfolio, scenario)
    with pytest.raises(FrozenInstanceError):
        result.scenario_name = "Changed"


# 4.9.8 — Presets and registry


@pytest.mark.parametrize(
    "key, expected, stock, bond",
    [
        ("market_crash", MARKET_CRASH, -30.0, 2.0),
        ("bull_market", BULL_MARKET, 20.0, -1.0),
        ("interest_rate_shock", INTEREST_RATE_SHOCK, -10.0, 3.0),
        ("recession", RECESSION, -20.0, -1.5),
        ("neutral", NEUTRAL, 0.0, 0.0),
    ],
)
def test_preset_values(key, expected, stock, bond):
    result = get_preset(key)
    assert result is expected
    assert isinstance(result, Scenario)
    assert result.stock_change_percent == stock
    assert result.bond_yield_change_pp == bond
    assert result.stock_overrides == {}
    assert result.bond_overrides == {}


def test_list_presets():
    result = list_presets()
    assert isinstance(result, tuple)
    assert result == (
        "market_crash",
        "bull_market",
        "interest_rate_shock",
        "recession",
        "neutral",
    )


@pytest.mark.parametrize("key", ["unknown", "", "MARKET_CRASH", "interest rate shock"])
def test_unknown_preset_raises_value_error(key):
    with pytest.raises(ValueError, match="Unknown scenario"):
        get_preset(key)


def test_registry_is_read_only():
    with pytest.raises(TypeError):
        SCENARIO_PRESETS["market_crash"] = NEUTRAL
    with pytest.raises(TypeError):
        SCENARIO_PRESETS["new"] = NEUTRAL
    with pytest.raises(TypeError):
        del SCENARIO_PRESETS["neutral"]


# 4.9.9 — RiskReport immutability


@pytest.mark.parametrize("field", ["ticker_weights", "asset_type_weights"])
def test_risk_report_mappings_are_read_only(portfolio, field):
    result = analyze_portfolio(portfolio)
    mapping = getattr(result, field)
    key = next(iter(mapping))
    with pytest.raises(TypeError):
        mapping[key] = 999.0
    with pytest.raises(TypeError):
        del mapping[key]


def test_risk_report_copies_input_mappings():
    types = {AssetType.STOCK: 100.0}
    tickers = {"SBER": 100.0}
    result = RiskReport(100.0, types, tickers, 100.0, 1.0, 1.0)
    types.clear()
    tickers["SBER"] = 0.0
    assert result.asset_type_weights == {AssetType.STOCK: 100.0}
    assert result.ticker_weights == {"SBER": 100.0}
    assert result.hhi == 1.0


def test_nested_risk_report_mappings_are_read_only(portfolio, scenario):
    result = analyze_scenario_risk(portfolio, scenario)
    for report in (result.before, result.after):
        with pytest.raises(TypeError):
            report.ticker_weights["SBER"] = 999.0


# 4.9.10 — Integration and backward compatibility


@pytest.mark.parametrize(
    "stock, bond", [(0.0, 0.0), (-20.0, 2.0), (20.0, -1.0), (-100.0, 0.0)]
)
def test_legacy_and_new_engine_agree(portfolio, stock, bond):
    old = simulate_portfolio(portfolio, stock, bond)
    new = simulate_portfolio_with_scenario(portfolio, Scenario("General", stock, bond))
    assert old == new


@pytest.mark.parametrize(
    "stock, bond", [(-101.0, 0.0), (float("nan"), 0.0), (0.0, float("inf"))]
)
def test_legacy_rejects_invalid_shocks_even_for_empty_portfolio(stock, bond):
    with pytest.raises(ValueError):
        simulate_portfolio(Portfolio(), stock, bond)


def test_neutral_preset_changes_nothing(portfolio):
    preset = get_preset("neutral")
    simulated = build_simulated_portfolio(portfolio, preset)
    pnl = simulate_portfolio_with_scenario(portfolio, preset)
    risk = analyze_scenario_risk(portfolio, preset)
    assert simulated.assets == portfolio.assets
    assert pnl.pnl == 0.0
    assert pnl.pnl_percent == 0.0
    assert risk.before == risk.after


def test_market_crash_end_to_end(portfolio):
    preset = get_preset("market_crash")
    simulated = build_simulated_portfolio(portfolio, preset)
    pnl = simulate_portfolio_with_scenario(portfolio, preset)
    risk = analyze_scenario_risk(portfolio, preset)
    # Stocks: 800 -> 560; bonds: 150 -> 135; cash: 50 -> 50.
    assert simulated.total_value() == pytest.approx(745.0)
    assert pnl.simulated_value == pytest.approx(745.0)
    assert pnl.pnl == pytest.approx(-255.0)
    assert pnl.pnl_percent == pytest.approx(-25.5)
    assert risk.after.total_value == pytest.approx(pnl.simulated_value)
    assert risk.after == analyze_portfolio(simulated)
    assert portfolio.total_value() == pytest.approx(1000.0)
