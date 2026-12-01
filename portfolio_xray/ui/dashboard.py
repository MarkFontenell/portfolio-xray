"""Local dashboard API; positions are normalized before entering the existing core."""
from pathlib import Path
from typing import Annotated, Literal
from math import isfinite
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict, field_validator
from portfolio_xray.models.portfolio import Asset, AssetType, Portfolio
from portfolio_xray.models.scenario import Scenario
from portfolio_xray.core.scenarios import simulate_asset_with_scenario, calculate_pnl
from portfolio_xray.core.risk import analyze_portfolio

# Demo inputs originally quoted in RUB; normalize once to USD per currency unit.
_RUB_RATES = {'RUB':1,'USD':92.5,'EUR':100.2,'CNY':12.8,'GBP':118.5,'CHF':105.2,'JPY':.62,'HKD':11.85,'AED':25.19}
_RUB_DAY = dict(zip(_RUB_RATES,[0,.61,-.23,.32,.24,-.11,.13,-.18,.61]))
FX = {c: v/_RUB_RATES['USD'] for c,v in _RUB_RATES.items()}
FX_DAY = {c: ((1+d/100)/(1+_RUB_DAY['USD']/100)-1)*100 for c,d in _RUB_DAY.items()}
NAMES = [('RUB','Рубли','Russian ruble'),('USD','Доллар США','US dollar'),('EUR','Евро','Euro'),('CNY','Китайский юань','Chinese yuan'),('GBP','Фунт стерлингов','Pound sterling'),('CHF','Швейцарский франк','Swiss franc'),('JPY','Японская иена','Japanese yen'),('HKD','Гонконгский доллар','Hong Kong dollar'),('AED','Дирхам ОАЭ','UAE dirham')]
SEED = [('SBER','Сбербанк','Sberbank','stock','RUB',305.42,130,1.24,0,False),('GAZP','Газпром','Gazprom','stock','RUB',128.31,150,-.82,0,False),('LKOH','Лукойл','Lukoil','stock','RUB',6342.5,3,.43,0,False),('NVDA','NVIDIA','NVIDIA','stock','USD',136.2,3,2.18,0,False),('AAPL','Apple','Apple','stock','USD',221,1,-.46,0,False),('SPACEX','SpaceX','SpaceX','stock','USD',200,2,2.72,0,True),('ANTHROPIC','Anthropic','Anthropic','stock','USD',150,2,-1.35,0,True),('OFZ','Гособлигации','Government bonds','bond','RUB',982.5,15,-.15,3.2,False)] + [(c,ru,en,'cash',c,1,10000 if c=='RUB' else round(12000/_RUB_RATES[c]),0,0,False) for c,ru,en in NAMES]
PRESETS = {'neutral':[0,0],'market_crash':[-30,2],'bull_market':[20,-1],'interest_rate_shock':[-10,3],'recession':[-20,-1.5]}
Number = Annotated[float, Field(ge=0,le=1e9,allow_inf_nan=False)]
StockShock = Annotated[float, Field(ge=-100,le=1000,allow_inf_nan=False)]
BondShock = Annotated[float, Field(ge=-100,le=100,allow_inf_nan=False)]
FXShock = Annotated[float, Field(ge=-99,le=1000,allow_inf_nan=False)]
class Position(BaseModel):
    model_config = ConfigDict(extra='forbid')
    ticker: str = Field(pattern=r'^[A-Z0-9][A-Z0-9._-]{0,19}$')
    ru: str = Field(min_length=1,max_length=80)
    en: str = Field(min_length=1,max_length=80)
    type: Literal['stock','bond','cash']
    currency: str
    price: Number
    quantity: Number
    day_change: Annotated[float, Field(gt=-100,le=1000,allow_inf_nan=False)] = 0
    duration: Annotated[float, Field(ge=0,le=100,allow_inf_nan=False)] = 0
    synthetic: bool = True
    @field_validator('currency')
    @classmethod
    def known_currency(cls,v):
        if v not in FX: raise ValueError('Unknown currency')
        return v
class Request(BaseModel):
    model_config = ConfigDict(extra='forbid')
    positions: list[Position] = Field(max_length=200)
    base: str = 'RUB'
    stock: StockShock = 0
    bond: BondShock = 0
    stock_overrides: dict[str,StockShock] = Field(default_factory=dict,max_length=200)
    bond_overrides: dict[str,BondShock] = Field(default_factory=dict,max_length=200)
    fx: dict[str,FXShock] = Field(default_factory=dict,max_length=9)
    @field_validator('base')
    @classmethod
    def known_base(cls,v):
        if v not in FX: raise ValueError('Unknown currency')
        return v

def calculate(req: Request):
    if len({p.ticker for p in req.positions}) != len(req.positions): raise ValueError('Duplicate tickers')
    if any(c not in FX or c=='USD' for c in req.fx): raise ValueError('Unknown FX shock currency')
    for p in req.positions:
        if p.type=='cash' and p.price!=1: raise ValueError('Currency unit price must be 1')
    scenario=Scenario('Dashboard', req.stock, req.bond, req.stock_overrides, req.bond_overrides)
    before,after=Portfolio(),Portfolio()
    rows=[]
    for p in req.positions:
        local=p.price*p.quantity
        asset=Asset(p.ticker,p.en,local,AssetType(p.type),p.duration)
        # Use unit price too, so zero-quantity positions still have a scenario quote.
        unit=Asset(p.ticker,p.en,p.price,AssetType(p.type),p.duration)
        try:
            simulated_price=simulate_asset_with_scenario(unit,scenario)
        except ValueError as e:
            raise ValueError(f'{p.ticker}: {e}') from e
        current_fx=FX[p.currency]; future_fx=current_fx*(1+req.fx.get(p.currency,0)/100)
        orig=local*current_fx/FX[req.base]
        # fixed baseline reporting rate, so currency selection changes units only (USD numeraire)
        new=simulated_price*p.quantity*future_fx/FX[req.base]
        prior=orig/((1+p.day_change/100)*(1+FX_DAY[p.currency]/100))
        before.add_asset(Asset(p.ticker,p.en,orig,asset.asset_type,p.duration))
        after.add_asset(Asset(p.ticker,p.en,new,asset.asset_type,p.duration))
        quote=p.price*current_fx if p.type=='cash' else p.price
        sim_quote=simulated_price*future_fx if p.type=='cash' else simulated_price
        rows.append(dict(**p.model_dump(),value=orig,after=new,pnl=new-orig,day=orig-prior,sort_price=p.price*current_fx/FX[req.base],quote=quote,sim_quote=sim_quote,quote_change=FX_DAY[p.currency] if p.type=='cash' else p.day_change,sim_change=(sim_quote/quote-1)*100 if quote else 0))
    def report(port):
        r=analyze_portfolio(port)
        return dict(total=r.total_value,types={k.value:v for k,v in r.asset_type_weights.items()},weights=dict(r.ticker_weights),hhi=r.hhi,effective=r.effective_holdings,max=r.max_weight)
    b,a=report(before),report(after)
    for r in rows: r.update(weight=b['weights'].get(r['ticker'],0),after_weight=a['weights'].get(r['ticker'],0))
    pnl,pct=calculate_pnl(b['total'],a['total'])
    day=sum(r['day'] for r in rows); prior=b['total']-day
    exposure={c:sum(r['after'] for r in rows if r['currency']==c)/a['total']*100 if a['total'] else 0 for c in FX}
    return dict(rows=rows,before=b,after=a,pnl=pnl,pct=pct,day=day,day_pct=day/prior*100 if prior else 0,exposure=exposure)
app=FastAPI(title='Portfolio X-Ray Dashboard',version='0.2.0')
@app.get('/api/demo')
def demo():
    keys=['ticker','ru','en','type','currency','price','quantity','day_change','duration','synthetic']
    return {'positions':[dict(zip(keys,a)) for a in SEED],'rates':FX,'rate_reference':'USD','currencies':NAMES,'presets':PRESETS}
@app.post('/api/analyze')
def analyze(req:Request):
    try: return calculate(req)
    except ValueError as e: raise HTTPException(422,str(e)) from e
app.mount('/',StaticFiles(directory=Path(__file__).parent/'static',html=True),name='dashboard')
