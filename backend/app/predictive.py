"""Authenticated inference and persisted model metadata; GET never trains models."""
import csv
from io import StringIO
import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import Base, get_db
from .auth import current_user, require
from .models import User
from ml.pipeline import load_bundle, MARKETING_FEATURES, serial

router=APIRouter(prefix='/api/predictive',tags=['Predictive analytics'])


def authorize(db,user):require(db,user,'forecasting')


def saved_models(db):
    t=Base.metadata.tables['ml_models']
    records=db.execute(select(t).order_by(t.c.trained_at.desc(),t.c.id.desc())).mappings().all()
    if not records:raise HTTPException(503,'Models have not been trained. Run python -m ml.pipeline train.')
    # Every run publishes all six models in one database transaction.
    version=records[0]['version']
    return {r['name']:r for r in records if r['version']==version}


def dashboard_data(db,horizon):
    stored=saved_models(db)
    result={'version':stored['revenue']['version'],'as_of':stored['revenue']['metadata_json']['as_of'],
        'horizon':horizon,'metadata':{k:v['metadata_json'] for k,v in stored.items()},
        'models':{k:v['predictions'] for k,v in stored.items()}}
    # Deep-copy JSON before shortening cached/persisted lists.
    import copy
    result=copy.deepcopy(result)
    result['models']['revenue']['forecast']=result['models']['revenue']['forecast'][:horizon]
    demand=[]
    for row in result['models']['demand']['rows']:
        points=row['forecast'][:horizon]
        predicted=sum(p['forecast'] for p in points);upper=sum(p['upper'] for p in points)
        demand.append({**row,'forecast':points,'predicted_demand':round(predicted,1),
            'upper_demand':round(upper,1),'shortfall':round(max(0,predicted-row['inventory']),1),
            'stock_out_risk':'High' if predicted>row['inventory'] else 'Medium' if upper>row['inventory'] else 'Low'})
    demand.sort(key=lambda r:-r['shortfall'])
    result['models']['demand']['rows']=demand
    categories={}
    for row in demand:
        c=categories.setdefault(row['category'],dict(category=row['category'],predicted_demand=0,inventory=0))
        c['predicted_demand']+=row['predicted_demand'];c['inventory']+=row['inventory']
    result['models']['demand']['categories']=list(categories.values())
    return serial(result)


@router.get('/dashboard')
def dashboard(horizon:int=Query(6,ge=1,le=12),db:Session=Depends(get_db),user:User=Depends(current_user)):
    authorize(db,user)
    return dashboard_data(db,horizon)


@router.get('/models')
def models(db:Session=Depends(get_db),user:User=Depends(current_user)):
    authorize(db,user)
    t=Base.metadata.tables['ml_models']
    return [r.metadata_json for r in db.execute(select(t.c.metadata_json).order_by(t.c.trained_at.desc(),t.c.name))]


class CampaignEstimate(BaseModel):
    spend_7d:float=Field(ge=0,le=1e9,allow_inf_nan=False)
    impressions_7d:int=Field(ge=0,le=1000000000)
    clicks_7d:int=Field(ge=0,le=1000000000)
    conversions_7d:int=Field(ge=0,le=1000000000)
    remaining_days:int=Field(ge=1,le=90)
    channel:str=Field(min_length=1,max_length=60)

    @model_validator(mode='after')
    def funnel(self):
        if not self.conversions_7d<=self.clicks_7d<=self.impressions_7d:
            raise ValueError('Conversions must not exceed clicks, and clicks must not exceed impressions')
        return self


@router.post('/marketing/estimate')
def campaign_estimate(body:CampaignEstimate,db:Session=Depends(get_db),user:User=Depends(current_user)):
    authorize(db,user)
    saved=saved_models(db)
    try:bundle=load_bundle()
    except (FileNotFoundError,ValueError) as exc:raise HTTPException(503,'Saved model artifact unavailable; retrain models.') from exc
    if bundle['version']!=saved['marketing']['version']:raise HTTPException(503,'Model registry/artifact version mismatch; retrain models.')
    model=bundle['models']['marketing']['model']
    channels=model['prepare'].named_transformers_['channel'].categories_[0]
    if body.channel not in channels:raise HTTPException(422,'Channel was not observed in training data')
    x=pd.DataFrame([body.model_dump()])[MARKETING_FEATURES]
    prediction=float(max(0,model.predict(x)[0]))
    train=bundle['models']['marketing']['validation']
    return {'remaining_conversions':round(prediction,1),'total_conversions':round(prediction+body.conversions_7d,1),
        'version':bundle['version'],'note':'Conditional estimate from first-week activity; associated factors are not causal effects. Extrapolation beyond historical activity can be unreliable.'}


@router.get('/export/{name}')
def export(name:str,horizon:int=Query(6,ge=1,le=12),db:Session=Depends(get_db),user:User=Depends(current_user)):
    authorize(db,user)
    data=dashboard_data(db,horizon)
    if name not in data['models']:raise HTTPException(404,'Unknown prediction model')
    prediction=data['models'][name]
    rows=prediction.get('rows',prediction.get('forecast',[]))
    import json
    cleaned=[]
    for row in rows:
        clean={}
        for key,value in row.items():
            if isinstance(value,(list,dict)):value=json.dumps(value)
            if isinstance(value,str) and value.startswith(('=','+','-','@')):value="'"+value
            clean[key]=value
        clean.update(model_version=data['version'],as_of=data['as_of'])
        cleaned.append(clean)
    output=StringIO();writer=csv.DictWriter(output,fieldnames=list(cleaned[0]) if cleaned else ['model_version','as_of'])
    writer.writeheader();writer.writerows(cleaned)
    return Response(output.getvalue(),media_type='text/csv',headers={'Content-Disposition':f'attachment; filename="smartbiz-{name}-predictions.csv"'})
