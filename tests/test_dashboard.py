from fastapi.testclient import TestClient
from pytest import approx
from portfolio_xray.ui.dashboard import app

c=TestClient(app)

def position(ticker='AAA',typ='stock',currency='RUB',price=100,quantity=10,duration=0):
    return dict(ticker=ticker,ru=ticker,en=ticker,type=typ,currency=currency,price=price,quantity=quantity,duration=duration)

def calc(positions,**kwargs):
    r=c.post('/api/analyze',json=dict(positions=positions,**kwargs))
    assert r.status_code==200,r.text
    return r.json()

def test_demo():
    assert c.get('/').status_code==200
    d=c.get('/api/demo').json()
    r=calc(d['positions'])
    assert len(r['rows'])==17
    assert r['before']['total']==approx(321715.39)
    assert r['before']['hhi']==approx(.07501250960524203)
    assert r['pnl']==0

def test_stock_bond_cash():
    r=calc([position(),position('B','bond',duration=3.2),position('C','cash',price=1,quantity=1000)],stock=-30,bond=2)
    assert r['after']['total']==approx(2636)
    assert r['pnl']==approx(-364)

def test_fx_combines_multiplicatively():
    r=calc([position(currency='EUR')],stock=10,fx={'EUR':-10})
    assert r['pct']==approx(-1)

def test_currency_is_reporting_unit_only():
    p=[position(),position('B',currency='USD')]
    a=calc(p,stock=-25,fx={'RUB':20});b=calc(p,base='EUR',stock=-25,fx={'RUB':20})
    assert b['before']['total']==approx(a['before']['total']/100.2)
    assert b['after']['hhi']==approx(a['after']['hhi'])
    assert b['pct']==approx(a['pct'])

def test_overrides():
    r=calc([position(),position('B','bond',duration=3)],stock=-30,bond=3,stock_overrides={'AAA':0},bond_overrides={'B':-2})
    assert r['after']['total']==approx(2060)

def test_empty():
    r=calc([])
    assert r['before']['total']==r['before']['hhi']==r['pnl']==0

def test_invalid_bond_and_duplicates():
    assert c.post('/api/analyze',json={'positions':[position('B','bond',duration=100)],'bond':10}).status_code==422
    assert c.post('/api/analyze',json={'positions':[position(),position()]}).status_code==422

def test_invalid_fx_and_price():
    assert c.post('/api/analyze',json={'positions':[position()], 'fx':{'USD':1}}).status_code==422
    assert c.post('/api/analyze',json={'positions':[position('C','cash',price=2)]}).status_code==422


def test_usd_reference_quotes_and_scenario():
    d=c.get('/api/demo').json()
    assert d['rate_reference']=='USD' and d['rates']['USD']==1
    r=calc(d['positions'],stock=-30,fx={'EUR':10})
    rows={a['ticker']:a for a in r['rows']}
    assert rows['EUR']['quote']==approx(100.2/92.5)
    assert rows['EUR']['sim_change']==approx(10)
    assert rows['SBER']['sim_change']==approx(-30)
    assert rows['JPY']['sim_change']==approx(0)
    assert rows['USD']['quote_change']==approx(0)
    assert rows['RUB']['quote_change']<0
