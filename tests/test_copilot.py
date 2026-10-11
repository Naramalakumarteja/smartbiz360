import pytest
from datetime import date
from analytics.copilot import intent,period
from backend.app.db import SessionLocal
from backend.app.config import settings
from analytics.copilot_llm import enhance

@pytest.mark.parametrize('q,expected',[
 ('Why did profit decline last quarter?','finance'),('Which products are performing best?','sales'),('Which customers are most valuable?','customers'),('Which customers are at risk of churn?','churn'),('Which employees have high attrition risk?','attrition'),('Which supplier is performing poorly?','supply-chain'),('What marketing channel has the best ROI?','marketing'),('What are the biggest current business risks?','risk'),('What should management investigate this month?','risk'),('Show digital marketing CTR','digital-marketing'),('Inventory stock levels','operations'),('HR attendance','hr'),('Strategic objectives','strategy'),('Forecast revenue','forecasting'),('Tell a joke','unsupported')])
def test_intents(q,expected):assert intent(q)==expected

@pytest.mark.parametrize('q,expected',[
 ('profit last quarter',('2026-01-01','2026-03-31','2025-10-01','2025-12-31')),
 ('profit September',('2025-09-01','2025-09-30','2025-08-01','2025-08-31')),
 ('profit February 2024',('2024-02-01','2024-02-29','2024-01-01','2024-01-31'))])
def test_calendar(client,q,expected):
 with SessionLocal() as db:assert tuple(map(str,period(db,q)[:4]))==expected

@pytest.mark.parametrize('q',['Which products are performing best?','Which customers are most valuable?','What marketing channel has the best ROI?','Which supplier is performing poorly?','Show digital marketing CTR','Inventory stock levels','HR attendance','Strategic objectives','What should management investigate this month?'])
def test_grounded_topics(client,auth,q):
 r=client.post('/api/copilot',headers=auth,json={'question':q});assert r.status_code==200,r.text
 a=r.json();assert a['answer'] and a['key_metrics'] and a['evidence'] and a['supporting_data'] and a['recommended_actions'] and a['limitations'];assert not a['external_ai']


def test_profit_bridge_and_false_premise(client,auth):
 r=client.post('/api/copilot',headers=auth,json={'question':'Why did profit fall in September?'});assert r.status_code==200,r.text
 a=r.json();bridge=a['supporting_data'][0]['rows'];assert len(bridge)==3
 from analytics.modules import build_module
 with SessionLocal() as db:
  cur=build_module(db,'finance',date(2025,9,1),date(2025,9,30));old=build_module(db,'finance',date(2025,8,1),date(2025,8,31))
 get=lambda d:next(m['value'] for m in d['kpis'] if m['label']=='Net profit')
 delta=get(cur)-get(old);assert sum(x['profit_contribution'] for x in bridge)==pytest.approx(delta,abs=.02)
 assert ('declined' if delta<0 else 'increased') in a['answer']


def test_history_privacy_and_validation(client,auth):
 import os
 r=client.post('/api/copilot',headers=auth,json={'question':'Show sales'}).json();cid=r['conversation_id']
 r2=client.post('/api/copilot',headers=auth,json={'question':'What about last month?','conversation_id':cid});assert r2.status_code==200;assert r2.json()['intent']=='sales'
 history=client.get('/api/copilot/history/'+cid,headers=auth);assert len(history.json())==2
 token=client.post('/api/auth/login',json={'email':'analyst@nexora.demo','password':os.environ['SEED_PASSWORD']}).json()['access_token'];other={'Authorization':'Bearer '+token}
 assert client.get('/api/copilot/history/'+cid,headers=other).status_code==404
 assert client.post('/api/copilot',headers=other,json={'question':'Show sales','conversation_id':cid}).status_code==404
 for body in [{'question':'  '},{'question':'Show sales','start':'2026-01-01'},{'question':'profit September 2030'},{'question':'sales','fake':1}]:assert client.post('/api/copilot',headers=auth,json=body).status_code==422
 assert client.get('/api/copilot/history').status_code in [401,403]
 assert client.post('/api/copilot',headers=auth,json={'question':'What is the legal conclusion?'}).json()['intent']=='unsupported'


def test_predictive_missing_and_snapshot(client,auth,monkeypatch):
 from fastapi import HTTPException
 import backend.app.predictive as predictive
 def missing(*args):raise HTTPException(503,'missing')
 monkeypatch.setattr(predictive,'dashboard_data',missing)
 a=client.post('/api/copilot',headers=auth,json={'question':'Customer churn'}).json();assert 'unavailable' in a['answer']
 def available(*args):return {'version':'test','as_of':'2026-06-30','models':{'attrition':{'rows':[{'id':1,'name':'Example','probability':.8,'risk':'High','important_factors':['overtime associated'],'features':{}}]}},'metadata':{'attrition':{'notes':['Not for employment decisions'],'metrics':{'f1':.5}}}}
 monkeypatch.setattr(predictive,'dashboard_data',available)
 a=client.post('/api/copilot',headers=auth,json={'question':'Employee attrition'}).json();assert a['model']['as_of']=='2026-06-30';assert a['supporting_data'][0]['rows'][0]['probability']==.8


def context():return {'intent':'finance','period':{},'mode':'Deterministic Business Analytics Assistant','external_ai':False,'evidence':[{'id':'e1','text':'Revenue: INR 100','source':'sales'},{'id':'e2','text':'Leading records: Private Person','source':'customers'}],'recommended_actions':[{'id':'a1','text':'Review invoices'}],'limitations':[]}

def test_llm_missing_key(monkeypatch):
 monkeypatch.setattr(settings,'openai_api_key','');assert enhance(context())['external_ai'] is False

def test_llm_validated_selection_and_no_entity_leak(monkeypatch):
 import httpx,json
 monkeypatch.setattr(settings,'openai_api_key','test');monkeypatch.setattr(settings,'copilot_llm_model','configured-model')
 def post(*args,**kwargs):
  assert 'Private Person' not in json.dumps(kwargs['json']);assert kwargs['json']['store'] is False
  return httpx.Response(200,request=httpx.Request('POST',args[0]),json={'output':[{'content':[{'type':'output_text','text':json.dumps({'evidence_order':['e1'],'action_order':['a1']})}]}]})
 monkeypatch.setattr(httpx,'post',post);assert enhance(context())['external_ai'] is True
 def bad(*args,**kwargs):return httpx.Response(200,request=httpx.Request('POST',args[0]),json={'output':[{'content':[{'type':'output_text','text':'{"evidence_order":["invented"],"action_order":["a1"]}'}]}]})
 monkeypatch.setattr(httpx,'post',bad);a=enhance(context());assert a['external_ai'] is False;assert a['evidence'][0]['id']=='e1'
 def failed(*args,**kwargs):raise httpx.ReadTimeout('timeout')
 monkeypatch.setattr(httpx,'post',failed);assert enhance(context())['external_ai'] is False
