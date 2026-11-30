from collections.abc import Mapping
from types import MappingProxyType

from portfolio_xray.models.scenario import Scenario

MARKET_CRASH = Scenario("Market crash", -30.0, 2.0)
BULL_MARKET = Scenario("Bull market", 20.0, -1.0)
INTEREST_RATE_SHOCK = Scenario("Interest rate shock", -10.0, 3.0)
RECESSION = Scenario("Recession", -20.0, -1.5)
NEUTRAL = Scenario("Neutral", 0.0, 0.0)

SCENARIO_PRESETS: Mapping[str, Scenario] = MappingProxyType(
    {
        "market_crash": MARKET_CRASH,
        "bull_market": BULL_MARKET,
        "interest_rate_shock": INTEREST_RATE_SHOCK,
        "recession": RECESSION,
        "neutral": NEUTRAL,
    }
)


def get_preset(scenario_id: str) -> Scenario:
    if scenario_id not in SCENARIO_PRESETS:
        raise ValueError(f"Unknown scenario: {scenario_id}")
    return SCENARIO_PRESETS[scenario_id]


def list_presets() -> tuple[str, ...]:
    result = tuple(SCENARIO_PRESETS.keys())
    return result
