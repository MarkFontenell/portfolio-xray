# Portfolio X-Ray

**Интерактивный симулятор рисков инвестиционного портфеля**  
*Investment portfolio risk analysis & stress-testing — Python prototype*

> **Статус:** реализованы модели портфеля, движок стресс-сценариев (Scenario Engine 2.0) и модуль анализа концентрации (Risk Analytics); расчёты протестированы. Веб-интерфейс, получение рыночных данных и AI-интеграции пока не реализованы.

**Portfolio X-Ray** — самостоятельный учебный FinTech-проект для анализа рисков и стресс-тестирования инвестиционных портфелей, не привязанный к конкретному брокеру. Его цель — помочь инвестору ответить на вопрос **«Что произойдёт с моим портфелем, если рынок изменится?»** с помощью прозрачных расчётов, наглядной визуализации и, в перспективе, AI-объяснений.

🔗 **Репозиторий:** https://github.com/MarkFontenell/portfolio-xray

---

## Идея продукта

В текущей Python-версии можно создать портфель вручную и смоделировать рыночные события, например:

- стоимость акций снизилась на **15%**;
- доходности облигаций выросли на **2 процентных пункта**;
- отдельные инструменты реагируют иначе, чем их класс активов.

Расчётный движок уже возвращает новую стоимость портфеля, общий P&L и вклад каждого актива. Модуль Risk Analytics рассчитывает распределение капитала и концентрацию по тикерам. **В планах:** интерактивный интерфейс, импорт портфелей, подключаемые источники рыночных данных и объяснения результатов. Ручной ввод и локальные расчёты не будут зависеть от доступа к внешним API.

**Принцип:** финансовые расчёты выполняет Python-код; языковая модель, если будет подключена, объясняет результаты, а не придумывает числа.

## Что уже реализовано

- [x] `AssetType` — типы активов: акции, облигации, деньги (`Enum`).
- [x] `Asset` — неизменяемая модель позиции (`@dataclass(frozen=True)`).
- [x] Валидация отрицательных `value` и `duration`.
- [x] `Portfolio` — коллекция активов с независимым списком у каждого экземпляра.
- [x] `add_asset()` — добавление позиции.
- [x] `total_value()` — сумма стоимостей всех позиций.
- [x] `get_asset_weight(ticker)` — доля тикера в портфеле; учитывает повторяющиеся тикеры и нулевой портфель.
- [x] `simulate_stock()` — переоценка акций при процентном изменении стоимости (без плеча).
- [x] `simulate_bond()` — приближённая переоценка облигаций через модифицированную дюрацию и изменение доходности в процентных пунктах.
- [x] `simulate_asset()` — выбор расчёта по типу актива (`STOCK`, `BOND`, `CASH`).
- [x] `calculate_pnl()` — абсолютная и процентная прибыль/убыток.
- [x] `simulate_portfolio()` — стресс-тест всего портфеля с результатами по каждой позиции.
- [x] `AssetScenarioResult` и `PortfolioScenarioResult` — неизменяемые модели результатов.
- [x] `calculate_asset_type_weights()` — процентные доли классов активов.
- [x] `calculate_ticker_weights()` — процентные доли тикеров с суммированием повторяющихся позиций.
- [x] `calculate_max_weight()` — максимальная доля тикера.
- [x] `calculate_hhi()` — индекс концентрации HHI (сумма квадратов нормированных долей).
- [x] `calculate_effective_holdings()` — эффективное число инструментов (1 / HHI).
- [x] `RiskReport` и `analyze_portfolio()` — единый отчёт с переиспользованием промежуточных расчётов.
- [x] `Scenario` — неизменяемая модель именованного сценария с общими и индивидуальными шоками.
- [x] `simulate_asset_with_scenario()` и `simulate_portfolio_with_scenario()` — применение индивидуальных шоков и подробный P&L.
- [x] `build_simulated_portfolio()` — новый портфель с переоценёнными позициями без изменения исходного.
- [x] `ScenarioRiskReport` и `analyze_scenario_risk()` — сравнение метрик концентрации до и после сценария.
- [x] Пять готовых сценариев, защищённый реестр, `get_preset()` и `list_presets()`.
- [x] Общие валидаторы рыночных шоков и защищённые словари в `Scenario` и `RiskReport`.
- [x] Автоматические тесты на `pytest` для доменных моделей, сценарного движка и Risk Analytics.

**Подтверждённый локальный запуск (30 ноября 2026):** **243 passed, 3 xfailed** (0,43 с); 91 новый тестовый случай в `tests/test_scenario_engine_v2.py` прошёл успешно. Ruff: `All checks passed!` для пакета и нового тестового файла. `XFAIL` — известные ожидаемые непройденные тесты на дополнительную защиту моделей от `NaN`, `+Infinity` и переполнения суммы `float`. CI в GitHub Actions пока не настроен.

## Быстрое демо — уже работает

Для текущей версии не нужны API-ключи и доступ к брокерскому счёту.

Из корня проекта открой Python-консоль и выполни:

```python
from portfolio_xray.models.portfolio import Asset, AssetType, Portfolio
from portfolio_xray.core.scenarios import simulate_portfolio

portfolio = Portfolio()
portfolio.add_asset(Asset(
    ticker="SBER", name="Сбербанк", value=50_000.0,
    asset_type=AssetType.STOCK,
))
portfolio.add_asset(Asset(
    ticker="OFZ", name="ОФЗ", value=35_000.0,
    asset_type=AssetType.BOND, duration=3.2,
))
portfolio.add_asset(Asset(
    ticker="RUB", name="Рубли", value=15_000.0,
    asset_type=AssetType.CASH,
))

print(f"Стоимость: {portfolio.total_value():,.0f} ₽")
print(f"Доля SBER: {portfolio.get_asset_weight('SBER'):.1f}%")
print(f"Доля OFZ: {portfolio.get_asset_weight('OFZ'):.1f}%")

# Стресс-сценарий: акции -15%, доходность облигаций +2 п. п.
scenario = simulate_portfolio(
    portfolio,
    stock_change_percent=-15.0,
    bond_yield_change_pp=2.0,
)
print(f"После сценария: {scenario.simulated_value:,.0f} ₽")
print(f"PnL: {scenario.pnl:,.0f} ₽ ({scenario.pnl_percent:.2f}%)")
for item in scenario.asset_results:
    print(f"{item.ticker}: {item.original_value:,.0f} → {item.simulated_value:,.0f} ₽; PnL {item.pnl:,.0f} ₽")
```

Ожидаемый результат:

```text
Стоимость: 100,000 ₽
Доля SBER: 50.0%
Доля OFZ: 35.0%
После сценария: 90,260 ₽
PnL: -9,740 ₽ (-9.74%)
SBER: 50,000 → 42,500 ₽; PnL -7,500 ₽
OFZ: 35,000 → 32,760 ₽; PnL -2,240 ₽
RUB: 15,000 → 15,000 ₽; PnL 0 ₽
```

> `value` означает **полную стоимость позиции**, а не цену одной акции. Доходность облигаций задаётся в **процентных пунктах**, а `duration` интерпретируется как **модифицированная дюрация**. Данные вводятся вручную; рыночные котировки пока не загружаются.

### Анализ концентрации

Для портфеля из демо выше:

```python
from portfolio_xray.core.risk import analyze_portfolio

report = analyze_portfolio(portfolio)
print(report.ticker_weights)
print(f"Max weight: {report.max_weight:.1f}%")
print(f"HHI: {report.hhi:.3f}")
print(f"Effective holdings: {report.effective_holdings:.2f}")
```

Ожидаемые значения: доли SBER / OFZ / RUB — 50% / 35% / 15%; максимальная доля — 50%; HHI — 0.395; эффективное число инструментов — 2.53. При нулевой стоимости портфеля метрики концентрации возвращают 0.0, доли классов — нули, словарь долей тикеров — пустой.

### Scenario Engine 2.0 — индивидуальные шоки и сравнение рисков

Продолжим с портфелем из первого демо:

```python
from portfolio_xray.models.scenario import Scenario
from portfolio_xray.core.scenarios import (
    analyze_scenario_risk,
    build_simulated_portfolio,
    simulate_portfolio_with_scenario,
)
from portfolio_xray.core.presets import get_preset, list_presets

scenario = Scenario(
    name="Custom stress test",
    stock_change_percent=-15.0,
    bond_yield_change_pp=2.0,
    stock_overrides={"SBER": -25.0},
    bond_overrides={"OFZ": 3.0},
)

result = simulate_portfolio_with_scenario(portfolio, scenario)
simulated = build_simulated_portfolio(portfolio, scenario)
risks = analyze_scenario_risk(portfolio, scenario)

print(f"After: {result.simulated_value:,.0f} RUB")
print(f"PnL: {result.pnl:,.0f} RUB ({result.pnl_percent:.2f}%)")
print(f"Original: {portfolio.total_value():,.0f} RUB")
print(f"HHI: {risks.before.hhi:.3f} -> {risks.after.hhi:.3f}")
print(list_presets())
market_crash = get_preset("market_crash")
```

Ожидаемые результаты: стоимость после сценария — 84 140 ₽; P&L — −15 860 ₽ (−15,86%); исходный портфель — 100 000 ₽. Индивидуальный шок **заменяет**, а не дополняет общий (в том числе если индивидуальное значение равно 0). Тикеры сопоставляются точно, отдельно для акций и облигаций; неиспользованные переопределения не влияют на портфель. Денежные позиции не переоцениваются.

### Готовые сценарии

| Идентификатор | Акции, % | Изменение доходности облигаций, п. п. |
|---|---:|---:|
| `market_crash` | −30 | +2 |
| `bull_market` | +20 | −1 |
| `interest_rate_shock` | −10 | +3 |
| `recession` | −20 | −1,5 |
| `neutral` | 0 | 0 |

Пресеты — условные параметры стресс-тестирования, а не рыночные прогнозы. `get_preset()` выбрасывает `ValueError` для неизвестного идентификатора.

## Локальный запуск и тестирование

**Требования:** Python 3.11+ (проверялось в Python 3.14), Git. Для тестов — `pytest`.

```powershell
# Клонирование
git clone https://github.com/MarkFontenell/portfolio-xray.git
cd portfolio-xray

# Виртуальное окружение (Windows / PowerShell)
py -m venv .venv
.\.venv\Scripts\Activate.ps1

# Установка pytest и запуск всех тестов
python -m pip install pytest
python -m pytest tests/ -v
```

Проверка стиля и нового функционала:

```powershell
python -m pip install ruff
ruff check portfolio_xray/ tests/test_scenario_engine_v2.py
python -m pytest tests/test_scenario_engine_v2.py -q
python -m pytest tests/ -q
```

Для ручного демо запусти приведённый выше код из Python-консоли, открытой из корня проекта, или сохрани его в отдельный скрипт.

*Веб-приложения пока нет: текущий результат запускается через Python и тесты.*

## Архитектура

```text
portfolio-xray/
├── portfolio_xray/
│   ├── models/
│   │   ├── portfolio.py       # AssetType, Asset, Portfolio
│   │   └── scenario.py        # Scenario и индивидуальные шоки
│   ├── core/
│   │   ├── scenarios.py       # Scenario Engine 1.0 / 2.0
│   │   ├── risk.py            # Risk Analytics
│   │   └── presets.py         # Готовые сценарии и реестр
│   ├── validation.py          # Общая валидация шоков
│   ├── services/              # Сервисный слой — план
│   ├── ui/                    # Визуальный интерфейс — план
│   ├── integrations/
│   │   └── t_invest_mcp.py    # Неактивная заготовка; опциональная интеграция
│   └── ai/
│       ├── agent.py           # Заготовка AI-агента
│       └── explainer.py       # Заготовка объяснений
├── tests/
│   ├── test_portfolio.py     # Тесты доменных моделей
│   ├── test_scenarios.py     # Тесты Scenario Engine
│   ├── test_risk.py          # Тесты Risk Analytics
│   └── test_scenario_engine_v2.py # 91 новый тестовый случай
├── .gitignore
└── README.md
```

**Архитектурное решение:** расчётная логика отделяется от UI и внешних API. Старый интерфейс `simulate_portfolio()` делегирует расчёт новому движку; обе версии используют общий механизм переоценки и формирования P&L. Модели `Scenario` и `RiskReport` защищают словари через `MappingProxyType` с копированием входных данных. Для JSON-сериализации таких отображений потребуется явное преобразование. Это позволит подключить Streamlit, FastAPI или брокерские данные без переписывания доменных моделей.

### Планируемый слой Data Providers

Вместо обязательной интеграции с одним брокером планируется единый интерфейс поставщиков данных. Расчётное ядро будет получать нормализованные данные независимо от их происхождения.

```text
Dashboard / Application Layer
          |
   Data Provider Interface
          |
          +-- Mock Provider       # Синтетические данные для разработки и тестов
          +-- File Import          # CSV / Excel: импорт позиций
          +-- Market Data Adapters # Котировки и сведения об инструментах
          +-- Broker Adapters      # Позиции счёта при наличии разрешений
          |
   Нормализация и проверка данных
          |
   Portfolio / Scenario Engine / Risk Analytics
```

План реализации:

- Определить контракты для получения котировок и импорта позиций; использовать `Protocol` или абстрактные классы.
- Реализовать локальный Mock Provider и импорт CSV; Excel — дополнительный формат.
- Подключить один доступный внешний источник через адаптер. Кандидаты: MOEX ISS, Alor API, Finam Trade API, T-Invest API/MCP, Twelve Data. Выбор зависит от покрытия инструментов, авторизации, лимитов и условий использования.
- Добавить тайм-ауты, обработку ошибок, кеширование, проверку актуальности данных и указание источника/времени котировки.
- Сохранить работоспособность ручного режима без ключей, сети и брокерского счёта.

Котировки и сведения о финансовых инструментах не равнозначны данным личного брокерского портфеля. Для последних потребуется отдельная авторизация и разрешения пользователя. Интеграции будут предназначены для чтения данных; размещение торговых заявок не входит в текущий план. Публичное использование рыночных данных возможно только при соблюдении условий соответствующего поставщика.

### Планируемый AI-слой

AI Explainability будет опираться на результаты расчётного ядра и явно обозначать допущения. В качестве отдельного расширения рассматривается собственный MCP-сервер Portfolio X-Ray, предоставляющий инструменты анализа портфеля, стресс-тестирования и получения доступных данных. Для этой архитектуры MCP-сервер конкретного брокера не обязателен.

Все перечисленные интеграции и AI-возможности пока находятся на стадии планирования.

## Технологии

| Используются сейчас | Планируются |
|---|---|
| Python 3, `dataclasses`, `Enum`, `math`, Git/GitHub, Pytest, Ruff | Pandas, Streamlit, Plotly, HTTP API, подключаемые адаптеры данных, LLM API, MCP (опционально), FastAPI (при необходимости), GitHub Actions |

## Roadmap

- [x] **Этап 1. Domain Models:** активы, портфель, валидация, тесты.
- [x] **Этап 2. Scenario Engine:** переоценка акций и облигаций, учёт денежных средств, P&L и результаты по позициям; 69 сценарных тестов пройдены.
- [x] **Этап 3. Risk Analytics:** доли классов и тикеров, максимальная концентрация, HHI, Effective Holdings и единый отчёт; 24 теста модуля пройдены.
- [x] **Этап 4. Scenario Engine 2.0:** индивидуальные шоки, пресеты, сравнение рисков, общий P&L-движок и 91 новый тестовый случай.
- [ ] **Этап 5. Dashboard и UX/UI:** продуктовые требования, проектирование интерфейса, ручной ввод портфеля, визуализация рисков и интерактивное стресс-тестирование.
- [ ] **Этап 6. Data Providers:** единый интерфейс, Mock Provider, импорт CSV/Excel и адаптеры доступных источников рыночных и брокерских данных.
- [ ] **Этап 7. AI Explainability:** объяснения рисков на основе проверенных расчётов; собственный MCP-сервер как возможное расширение.
- [ ] **Этап 8. MVP, CI/CD и Deployment:** автоматический запуск тестов в GitHub Actions, подготовка демонстрационного сценария и развёртывание приложения.

## Ограничения

Это **учебный прототип**, а не сервис инвестиционных рекомендаций. Сценарии «что, если» не являются прогнозом доходности. Общие шоки можно переопределять для отдельных тикеров; облигации пересчитываются по **линейному приближению модифицированной дюрации** (без учёта купонов, выпуклости и кредитных спредов), а денежные средства не переоцениваются. Не учитываются торговые издержки, налоги, валютные курсы, плечо и короткие позиции. HHI и Effective Holdings учитывают концентрацию по тикерам, включая денежные позиции, но не учитывают корреляции, волатильность и общих эмитентов. Для денежных расчётов в реальной системе потребуется более строгая обработка точности чисел, например `Decimal`. Три известных `xfail` отражают ещё не устранённые ограничения валидации доменных моделей и суммирования.

---

### English summary

**Portfolio X-Ray** is a Python-based educational investment portfolio risk and stress-testing prototype. The implemented domain models support asset types, position values and portfolio weights. The Scenario Engine models stock percentage shocks, approximate bond repricing via modified duration, cash positions, and portfolio-level/asset-level P&L. Risk Analytics provides asset-class and ticker allocations, maximum ticker weight, HHI, effective holdings and a unified report. Scenario Engine 2.0 adds immutable scenario definitions, ticker-specific overrides, five presets, non-mutating portfolio repricing, and before/after concentration analysis. The legacy simulation API remains available. The full local suite reported **243 passed, 3 xfailed**, with 91 new test cases; Ruff checks passed for the package and new test file. Planned features include an interactive dashboard, a broker-independent data provider layer (mock data, file imports and optional market/broker API adapters), explainable AI summaries, an optional Portfolio X-Ray MCP server, and CI/CD and deployment. **Live market data, trading, the dashboard and AI features are not implemented.**
