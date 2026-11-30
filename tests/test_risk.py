from dataclasses import FrozenInstanceError
from unittest.mock import patch

import pytest

from portfolio_xray.core import risk
from portfolio_xray.models.portfolio import Asset, AssetType, Portfolio


def make_portfolio(*positions):
    return Portfolio([
        Asset(ticker=ticker, name=ticker, value=value, asset_type=asset_type)
        for ticker, value, asset_type in positions
    ])


@pytest.fixture
def mixed_portfolio():
    return make_portfolio(
        ("SBER", 30_000.0, AssetType.STOCK),
        ("SBER", 10_000.0, AssetType.STOCK),
        ("GAZP", 20_000.0, AssetType.STOCK),
        ("OFZ", 30_000.0, AssetType.BOND),
        ("RUB", 10_000.0, AssetType.CASH),
    )


def test_asset_type_weights(mixed_portfolio):
    assert risk.calculate_asset_type_weights(mixed_portfolio) == pytest.approx({
        AssetType.STOCK: 60.0,
        AssetType.BOND: 30.0,
        AssetType.CASH: 10.0,
    })


def test_missing_asset_types_are_zero():
    portfolio = make_portfolio(("SBER", 100.0, AssetType.STOCK))
    assert risk.calculate_asset_type_weights(portfolio) == pytest.approx({
        AssetType.STOCK: 100.0,
        AssetType.BOND: 0.0,
        AssetType.CASH: 0.0,
    })


def test_ticker_weights_aggregate_duplicates(mixed_portfolio):
    assert risk.calculate_ticker_weights(mixed_portfolio) == pytest.approx({
        "SBER": 40.0, "GAZP": 20.0, "OFZ": 30.0, "RUB": 10.0,
    })


def test_zero_value_ticker_in_nonzero_portfolio():
    portfolio = make_portfolio(
        ("SBER", 100.0, AssetType.STOCK),
        ("OFZ", 0.0, AssetType.BOND),
    )
    assert risk.calculate_ticker_weights(portfolio) == pytest.approx({
        "SBER": 100.0, "OFZ": 0.0,
    })


@pytest.mark.parametrize("positions", [
    (),
    (("SBER", 0.0, AssetType.STOCK), ("RUB", 0.0, AssetType.CASH)),
], ids=["empty", "all-zero"])
def test_zero_portfolio(positions):
    portfolio = make_portfolio(*positions)
    expected_types = {asset_type: 0.0 for asset_type in AssetType}
    assert risk.calculate_asset_type_weights(portfolio) == expected_types
    assert risk.calculate_ticker_weights(portfolio) == {}
    assert risk.calculate_max_weight(portfolio) == 0.0
    assert risk.calculate_hhi(portfolio) == 0.0
    assert risk.calculate_effective_holdings(portfolio) == 0.0
    report = risk.analyze_portfolio(portfolio)
    assert report == risk.RiskReport(0.0, expected_types, {}, 0.0, 0.0, 0.0)


def test_empty_metrics_return_float():
    portfolio = Portfolio()
    for calculate in (
        risk.calculate_max_weight,
        risk.calculate_hhi,
        risk.calculate_effective_holdings,
    ):
        assert isinstance(calculate(portfolio), float), calculate.__name__


@pytest.mark.parametrize("values, expected", [
    ([100.0], 100.0),
    ([50.0, 50.0], 50.0),
    ([80.0, 20.0], 80.0),
    ([25.0, 25.0, 25.0, 25.0], 25.0),
])
def test_max_weight(values, expected):
    portfolio = make_portfolio(*(
        (f"T{i}", value, AssetType.STOCK) for i, value in enumerate(values)
    ))
    assert risk.calculate_max_weight(portfolio) == pytest.approx(expected)


@pytest.mark.parametrize("values, expected", [
    ([100.0], 1.0),
    ([50.0, 50.0], 0.5),
    ([80.0, 20.0], 0.68),
    ([25.0, 25.0, 25.0, 25.0], 0.25),
])
def test_hhi(values, expected):
    portfolio = make_portfolio(*(
        (f"T{i}", value, AssetType.STOCK) for i, value in enumerate(values)
    ))
    assert risk.calculate_hhi(portfolio) == pytest.approx(expected)


@pytest.mark.parametrize("values, expected", [
    ([100.0], 1.0),
    ([50.0, 50.0], 2.0),
    ([80.0, 20.0], 25.0 / 17.0),
    ([25.0, 25.0, 25.0, 25.0], 4.0),
])
def test_effective_holdings(values, expected):
    portfolio = make_portfolio(*(
        (f"T{i}", value, AssetType.STOCK) for i, value in enumerate(values)
    ))
    assert risk.calculate_effective_holdings(portfolio) == pytest.approx(expected)


def test_report(mixed_portfolio):
    report = risk.analyze_portfolio(mixed_portfolio)
    assert isinstance(report, risk.RiskReport)
    assert report.total_value == pytest.approx(100_000.0)
    assert report.asset_type_weights == pytest.approx({
        AssetType.STOCK: 60.0, AssetType.BOND: 30.0, AssetType.CASH: 10.0,
    })
    assert report.ticker_weights == pytest.approx({
        "SBER": 40.0, "GAZP": 20.0, "OFZ": 30.0, "RUB": 10.0,
    })
    assert report.max_weight == pytest.approx(40.0)
    assert report.hhi == pytest.approx(0.30)
    assert report.effective_holdings == pytest.approx(10.0 / 3.0)


def test_weights_sum_to_100(mixed_portfolio):
    report = risk.analyze_portfolio(mixed_portfolio)
    assert sum(report.asset_type_weights.values()) == pytest.approx(100.0)
    assert sum(report.ticker_weights.values()) == pytest.approx(100.0)


def test_report_is_frozen(mixed_portfolio):
    report = risk.analyze_portfolio(mixed_portfolio)
    with pytest.raises(FrozenInstanceError):
        report.hhi = 1.0


def test_analysis_does_not_modify_portfolio(mixed_portfolio):
    before = mixed_portfolio.assets.copy()
    risk.analyze_portfolio(mixed_portfolio)
    assert mixed_portfolio.assets == before


def test_analysis_reuses_intermediate_results(mixed_portfolio):
    with (
        patch.object(risk, "calculate_ticker_weights", wraps=risk.calculate_ticker_weights) as weights,
        patch.object(risk, "_hhi_from_weights", wraps=risk._hhi_from_weights) as hhi,
    ):
        risk.analyze_portfolio(mixed_portfolio)
    weights.assert_called_once_with(mixed_portfolio)
    hhi.assert_called_once()
