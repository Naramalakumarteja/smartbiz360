import os
import pytest
from backend.app.db import SessionLocal
from analytics.scenarios import ScenarioRequest,run

def metrics(result):return {m['key']:m for m in result['metrics']}

@pytest.mark.parametrize('kind',['price','marketing','supplier','inventory','workforce','custom'])
def test_neutral_scenario(client,auth,kind):
    options=client.get('/api/scenario-lab/options',headers=auth).json()
    extra={}
    if kind in ['supplier','inventory']:extra['product_id']=options['products'][0]['id']
    if kind=='supplier':extra['supplier_id']=options['products'][0]['supplier_id']
    response=client.post('/api/scenario-lab/preview',headers=auth,json={'kind':kind,**extra})
    assert response.status_code==200,response.text
    result=response.json()
    for m in result['metrics']:
        if m['baseline'] is not None:assert m['difference']==pytest.approx(0,abs=1e-5),m
    assert result['assumptions'] and result['notes'] and result['risks']


def test_price_math_and_scope(client,auth):
    r=client.post('/api/scenario-lab/preview',headers=auth,json={'kind':'price','product_id':1,'price_change':10,'elasticity':0}).json();m=metrics(r)
    assert m['selected_demand']['difference']==0
    assert m['selected_revenue']['scenario']==pytest.approx(m['selected_revenue']['baseline']*1.1,abs=.01)
    assert m['revenue']['difference']==pytest.approx(m['selected_revenue']['difference'],abs=.01)
    assert m['profit']['difference']==pytest.approx(m['selected_revenue']['difference'],abs=.01)
    inverse=metrics(client.post('/api/scenario-lab/preview',headers=auth,json={'kind':'price','price_change':10,'elasticity':-1}).json())
    assert inverse['selected_demand']['scenario']==pytest.approx(inverse['selected_demand']['baseline']/1.1,abs=.01)
    assert inverse['selected_revenue']['difference']==pytest.approx(0,abs=.01)


def test_marketing_and_custom_overlap(client,auth):
    m=metrics(client.post('/api/scenario-lab/preview',headers=auth,json={'kind':'marketing','budget_change':20}).json())
    assert m['leads']['scenario']==pytest.approx(m['leads']['baseline']*1.2,abs=.01)
    assert m['revenue']['difference']==pytest.approx(m['marketing_revenue']['baseline']*.2,abs=.01)
    response=client.post('/api/scenario-lab/preview',headers=auth,json={'kind':'custom','price_change':10,'elasticity':0,'budget_change':20,'purchase_cost_change':5})
    assert response.status_code==200,response.text
    c=metrics(response.json())
    assert c['revenue']['scenario']==pytest.approx((c['revenue']['baseline']+c['marketing_revenue']['baseline']*.2)*1.1,abs=.02)
    assert c['profit']['scenario']==pytest.approx(c['revenue']['scenario']-c['cost']['scenario']-c['expenses']['scenario'],abs=.02)
    zero=metrics(client.post('/api/scenario-lab/preview',headers=auth,json={'kind':'marketing','budget_change':-100}).json())
    assert zero['marketing_roi']['scenario'] is None
    assert zero['leads']['scenario']==0


def test_inventory_monotonic_service(client,auth):
    low=client.post('/api/scenario-lab/preview',headers=auth,json={'kind':'inventory','product_id':1,'safety_stock':0,'reorder_point':0,'inventory_target':0})
    high=client.post('/api/scenario-lab/preview',headers=auth,json={'kind':'inventory','product_id':1,'safety_stock':100,'reorder_point':500,'inventory_target':1000})
    assert low.status_code==high.status_code==200
    a,b=metrics(low.json()),metrics(high.json())
    assert a['service']['scenario']<=b['service']['scenario']
    assert a['holding']['scenario']<b['holding']['scenario']
    assert a['stockout']['scenario']+a['service']['scenario']==pytest.approx(100)


def test_workforce_cost_and_capacity(client,auth):
    response=client.post('/api/scenario-lab/preview',headers=auth,json={'kind':'workforce','department_id':1,'hires':2,'exits':1,'salary_change':10})
    assert response.status_code==200,response.text
    m=metrics(response.json());h=m['headcount']['baseline']
    assert m['headcount']['scenario']==h+1
    assert m['workforce_cost']['scenario']==pytest.approx(m['workforce_cost']['baseline']*(h+1)/h*1.1,abs=.01)
    assert m['revenue']['difference']==0
    assert m['profit']['difference']==pytest.approx(-m['workforce_cost']['difference'],abs=.01)

@pytest.mark.parametrize('body',[
 {'kind':'inventory','product_id':1,'safety_stock':50,'reorder_point':10},
 {'kind':'supplier','product_id':1,'supplier_id':999999},
 {'kind':'inventory'}, {'kind':'price','product_id':1,'category_id':1},
 {'kind':'workforce','exits':9999}, {'price_change':-100}, {'months':0},
 {'start':'2030-01-01','end':'2030-02-01'}, {'start':'2026-06-01','end':'2026-06-10'},
 {'kind':'price','budget_change':10}, {'result':{'profit':1000000}},
])
def test_rejects_invalid_scenarios(client,auth,body):
    assert client.post('/api/scenario-lab/preview',headers=auth,json=body).status_code==422


def test_saved_snapshot_privacy_and_export(client,auth):
    body={'name':'=Scenario test','kind':'custom','price_change':3,'hires':1}
    response=client.post('/api/scenario-lab/saved',headers=auth,json=body)
    assert response.status_code==200,response.text
    saved=response.json();id=saved['id']
    loaded=client.get(f'/api/scenario-lab/saved/{id}',headers=auth).json()
    assert loaded['result']['metrics']==saved['metrics']
    assert loaded['inputs']['price_change']==3
    assert any(row['id']==id for row in client.get('/api/scenario-lab/saved',headers=auth).json())
    csv=client.get(f'/api/scenario-lab/saved/{id}/export',headers=auth)
    assert csv.status_code==200 and 'Assumption,Value,Source' in csv.text
    assert "'=Scenario test" in csv.text
    login=client.post('/api/auth/login',json={'email':'analyst@nexora.demo','password':os.environ['SEED_PASSWORD']})
    other={'Authorization':'Bearer '+login.json()['access_token']}
    assert client.get(f'/api/scenario-lab/saved/{id}',headers=other).status_code==404
    assert client.get(f'/api/scenario-lab/saved/{id}/export',headers=other).status_code==404
    assert client.get('/api/scenario-lab/options').status_code in [401,403]
