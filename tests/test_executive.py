def test_executive(client,auth):
    response=client.get('/api/executive',headers=auth)
    assert response.status_code==200,response.text
    d=response.json()
    assert len(d['kpis'])==10
    assert d['period']['start']=='2026-04-01'
    assert d['period']['previous_start']=='2026-01-01'
    k={x['key']:x for x in d['kpis']}
    assert k['revenue']['current']>0
    assert abs(k['margin']['current']-k['profit']['current']/k['revenue']['current']*100)<.01
    assert all(len(x['trend'])==6 for x in d['kpis'] if x['key']!='forecast')
    assert len(d['health']['domains'])==6
    assert 0<=d['health']['score']<=100
    assert len(d['rankings'])==8
    assert all(a['severity'] in ['Critical','High','Medium','Low'] for a in d['alerts'])
    assert client.get('/api/executive?start=2030-01-01&end=2030-02-01',headers=auth).status_code==422
    assert client.get('/api/executive?start=2026-01-01',headers=auth).status_code==422

def test_executive_early_period(client,auth):
    r=client.get('/api/executive?start=2024-01-01&end=2024-01-31',headers=auth)
    assert r.status_code==200,r.text
    assert not r.json()['period']['comparison_available']
    assert all(k['previous'] is None for k in r.json()['kpis'] if k['key']!='forecast')

def test_executive_reconciliation(client,auth):
    import pytest
    from sqlalchemy import text
    from backend.app.db import SessionLocal
    d=client.get('/api/executive',headers=auth).json()
    with SessionLocal() as db:
        revenue=float(db.execute(text("SELECT SUM(i.quantity*i.unit_price) FROM order_items i JOIN orders o ON o.id=i.order_id WHERE o.date BETWEEN '2026-04-01' AND '2026-06-30'")).scalar())
        expenses=float(db.execute(text("SELECT SUM(amount) FROM expenses WHERE date BETWEEN '2026-04-01' AND '2026-06-30'")).scalar())
    k={x['key']:x for x in d['kpis']}
    assert k['revenue']['current']==pytest.approx(revenue,abs=.01)
    assert sum(x['expenses'] for x in d['trend'][-3:])==pytest.approx(expenses,abs=.01)
    assert d['health']['score']==pytest.approx(sum(x['current'] for x in d['health']['domains'])/6,abs=.1)
    assert not any('bound method' in x for x in d['insights'])
    assert d['rankings'][0]['rows'][0]['product'] in d['insights'][-1]

