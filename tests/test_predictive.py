"""Temporal leakage, artifact reproducibility, metrics and authenticated inference."""
import os
import numpy as np
import pandas as pd
import pytest
from sqlalchemy import select
from backend.app.db import SessionLocal, Base
from ml import pipeline

@pytest.fixture(scope='module')
def trained(client,tmp_path_factory):
    folder=tmp_path_factory.mktemp('ml-artifacts')
    patch=pytest.MonkeyPatch();patch.setattr(pipeline,'ARTIFACTS',folder)
    with SessionLocal() as db:bundle=pipeline.train_all(db,folder)
    yield bundle
    patch.undo()


def test_temporal_boundaries_and_metrics(trained):
    for name in ['churn','attrition']:
        meta=trained['metadata'][name]
        assert pd.Timestamp(meta['label_end'])<=pd.Timestamp(meta['validation_start'])
        assert meta['training_positive_labels']>0
        metrics=meta['metrics']
        assert 0<=metrics['ROC_AUC']<=1
        assert metrics['positive_labels']+metrics['negative_labels']==meta['validation_rows']
        assert 'left_company' not in meta['feature_names']
        assert 'promotion' not in meta['feature_names']
    m=trained['metadata']['marketing']
    assert pd.Timestamp(m['train_end'])<pd.Timestamp(m['validation_start'])
    assert trained['metadata']['revenue']['training_rows']==24
    assert trained['metadata']['revenue']['validation_rows']==6
    assert 'accuracy' not in trained['metadata']['segmentation']['metrics']
    assert trained['metadata']['attrition']['metrics']['recall']==0
    assert trained['metadata']['attrition']['metrics']['precision'] is None


def test_features_ignore_future_facts(client):
    with SessionLocal() as db:f=pipeline.read_facts(db)
    cutoff=pd.Timestamp('2025-06-30')
    customer=pipeline.customer_snapshot(f,cutoff)
    employee=pipeline.employee_snapshot(f,cutoff)
    altered={k:v.copy(deep=True) if isinstance(v,pd.DataFrame) else v for k,v in f.items()}
    future_orders=set(altered['orders'].loc[altered['orders'].date>cutoff,'id'])
    altered['sales'].loc[altered['sales'].order_id.isin(future_orders),'total_cents']=999999999
    for name,col,datecol in [('employee_satisfaction','score','month'),('employee_performance','score','month'),('payroll','gross_cents','month'),('employee_attendance','overtime_hours','date')]:
        altered[name].loc[altered[name][datecol]>cutoff,col]=999999
    pd.testing.assert_frame_equal(customer,pipeline.customer_snapshot(altered,cutoff))
    pd.testing.assert_frame_equal(employee[pipeline.ATTRITION_FEATURES],pipeline.employee_snapshot(altered,cutoff)[pipeline.ATTRITION_FEATURES])


def test_artifact_roundtrip_and_determinism(trained):
    loaded=pipeline.load_bundle()
    first=pipeline.predict_loaded(loaded)
    with SessionLocal() as db:second=pipeline.train_all(db)
    assert trained['version']==second['version']
    assert trained['predictions']==second['predictions']
    assert first==pipeline.predict_loaded(pipeline.load_bundle())
    np.testing.assert_allclose(first['revenue'],[r['forecast'] for r in trained['predictions']['revenue']['forecast']],atol=1e-5)
    assert all(0<=p<=1 for p in first['churn'])
    assert all(0<=p<=1 for p in first['attrition'])
    assert len(first['segmentation'])==1179


def test_evaluation_recomputes_holdout(trained):
    report=pipeline.evaluate_bundle(trained)
    for name,result in report.items():
        for metric,value in result['metrics'].items():
            expected=trained['metadata'][name]['metrics'][metric]
            if value is None:assert expected is None
            else:assert value==pytest.approx(expected,abs=1e-5)


def test_artifact_checksum(trained):
    path=pipeline.ARTIFACTS/f"{trained['version']}.joblib"
    original=path.read_bytes()
    try:
        path.write_bytes(original+b'corruption')
        with pytest.raises(ValueError,match='checksum'):pipeline.load_bundle()
    finally:path.write_bytes(original)


def test_predictive_api_and_horizon(client,auth,trained):
    one=client.get('/api/predictive/dashboard?horizon=1',headers=auth)
    assert one.status_code==200,one.text
    a=one.json();b=client.get('/api/predictive/dashboard?horizon=12',headers=auth).json()
    assert set(a['models'])=={'revenue','churn','attrition','demand','segmentation','marketing'}
    assert len(a['models']['revenue']['forecast'])==1
    assert len(b['models']['revenue']['forecast'])==12
    assert a['models']['revenue']['forecast'][0]==b['models']['revenue']['forecast'][0]
    for row in b['models']['demand']['rows']:
        assert row['predicted_demand']==pytest.approx(sum(p['forecast'] for p in row['forecast']),abs=.1)
        if row['stock_out_risk']=='High':assert row['predicted_demand']>row['inventory']
    assert client.get('/api/predictive/dashboard?horizon=13',headers=auth).status_code==422
    assert client.get('/api/predictive/models',headers=auth).status_code==200

@pytest.mark.parametrize('name',['revenue','churn','attrition','demand','segmentation','marketing'])
def test_prediction_exports(client,auth,trained,name):
    r=client.get('/api/predictive/export/'+name,headers=auth)
    assert r.status_code==200
    assert 'model_version' in r.text and 'as_of' in r.text
    assert len(r.text.splitlines())>1


def test_campaign_loaded_inference(client,auth,trained):
    body=trained['predictions']['marketing']['examples'][0].copy();body.pop('name')
    r=client.post('/api/predictive/marketing/estimate',headers=auth,json=body)
    assert r.status_code==200,r.text
    assert r.json()['remaining_conversions']>=0
    assert r.json()['total_conversions']>=body['conversions_7d']
    body['clicks_7d']=body['impressions_7d']+1
    assert client.post('/api/predictive/marketing/estimate',headers=auth,json=body).status_code==422


def test_prediction_permissions(client,auth,trained):
    assert client.get('/api/predictive/dashboard').status_code in [401,403]
    login=client.post('/api/auth/login',json={'email':'hr_manager@nexora.demo','password':os.environ['SEED_PASSWORD']})
    headers={'Authorization':'Bearer '+login.json()['access_token']}
    assert client.get('/api/predictive/dashboard',headers=headers).status_code==403
    assert client.get('/api/predictive/export/attrition',headers=headers).status_code==403


def test_single_class_metrics_are_honest():
    metric=pipeline.class_metrics(np.zeros(10),np.zeros(10))
    assert metric['ROC_AUC'] is None and metric['recall'] is None and metric['precision'] is None
    assert metric['accuracy']==metric['majority_accuracy']==1
