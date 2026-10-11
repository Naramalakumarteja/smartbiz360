"""Reproducible, time-aware models over SQLAlchemy database facts.
Run with python -m ml.pipeline train|evaluate|predict|load.
Artifacts are trusted local files only; never load user-supplied pickle/joblib files.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
from datetime import datetime, timezone, timedelta
import joblib
import numpy as np
import pandas as pd
import sklearn
from sqlalchemy import select, insert, update
from sklearn.cluster import KMeans
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.metrics import (accuracy_score, precision_score, recall_score, f1_score,
    roc_auc_score, brier_score_loss, mean_absolute_error, mean_squared_error, r2_score, silhouette_score)
from backend.app.db import Base, SessionLocal
from backend.app import models as registered_models

SEED = 360
PIPELINE_VERSION = 'predictive-v1'
ARTIFACTS = Path(__file__).resolve().parents[1] / 'data' / 'models'
TABLES = ['sales','orders','order_items','customers','products','categories','inventory',
    'employees','departments','employee_employment','employee_attendance','employee_performance',
    'employee_satisfaction','employee_training','payroll','marketing_campaigns',
    'campaign_periods','digital_campaign_metrics']


def serial(value):
    if isinstance(value, dict): return {str(k): serial(v) for k,v in value.items()}
    if isinstance(value, (list,tuple,np.ndarray)): return [serial(v) for v in value]
    if isinstance(value, (pd.Timestamp,datetime)): return value.isoformat()
    if isinstance(value, np.generic): return serial(value.item())
    if isinstance(value, float): return round(value,6) if np.isfinite(value) else None
    return value


def read_facts(db):
    facts={}
    digest=hashlib.sha256(PIPELINE_VERSION.encode()+Path(__file__).read_bytes())
    for name in TABLES:
        t=Base.metadata.tables[name]
        frame=pd.DataFrame(db.execute(select(t).order_by(t.c.id)).mappings(),columns=list(t.c.keys()))
        digest.update(name.encode())
        digest.update(frame.to_json(orient='split',date_format='iso').encode())
        for column in ['date','month','joined','hire_date','exit_date','start_date','end_date']:
            if column in frame: frame[column]=pd.to_datetime(frame[column])
        facts[name]=frame
    if facts['sales'].empty: raise ValueError('No sales history available for training')
    # Exclude the latest partial calendar month from monthly targets.
    last=facts['sales'].date.max()
    facts['as_of']=last if last.is_month_end else last-pd.offsets.MonthEnd(1)
    facts['fingerprint']=digest.hexdigest()
    return facts


def regression_metrics(y,p):
    return {'MAE':mean_absolute_error(y,p),'RMSE':np.sqrt(mean_squared_error(y,p)),
            'R2':r2_score(y,p) if len(y)>1 and np.std(y)>0 else None}


def season_features(t):
    t=np.asarray(t)
    return np.column_stack([t,np.sin(t*2*np.pi/12),np.cos(t*2*np.pi/12)])


def seasonal_model():
    return Pipeline([('scale',StandardScaler()),('model',Ridge(alpha=1.0))])


def fit_series(y, months):
    y=np.asarray(y,dtype=float)
    if len(y)<18: raise ValueError('At least 18 complete months required')
    split=len(y)-6
    model=seasonal_model().fit(season_features(np.arange(split)),y[:split])
    pred=np.maximum(0,model.predict(season_features(np.arange(split,len(y)))))
    residuals=np.abs(y[split:]-pred)
    # A descriptive 90th-percentile error band; six holdout observations do not
    # support a calibrated 90% coverage claim.
    width=float(np.quantile(residuals,.9,method='higher'))
    metrics=regression_metrics(y[split:],pred)
    naive=y[np.arange(split,len(y))-12]
    metrics['seasonal_naive_MAE']=mean_absolute_error(y[split:],naive)
    model.fit(season_features(np.arange(len(y))),y)
    future=np.maximum(0,model.predict(season_features(np.arange(len(y),len(y)+12))))
    points=[{'month':(months[-1]+pd.offsets.MonthBegin(i+1)).strftime('%Y-%m'),
             'forecast':float(v),'lower':max(0,float(v)-width),'upper':float(v)+width}
            for i,v in enumerate(future)]
    holdout=[{'month':months[split+i].strftime('%Y-%m'),'actual':float(y[split+i]),
              'predicted':float(v)} for i,v in enumerate(pred)]
    return model,points,metrics,holdout


def metadata(name, algorithm, features, size, train, validation, metrics, notes, **extra):
    return dict(name=name,algorithm=algorithm,feature_names=features,dataset_size=int(size),
        training_rows=int(train),validation_rows=int(validation),metrics=serial(metrics),
        notes=notes,random_seed=SEED,**extra)


def revenue_model(f):
    sales=f['sales']; sales=sales[sales.date<=f['as_of']]
    months=pd.date_range(sales.date.min().replace(day=1),f['as_of'],freq='MS')
    y=sales.groupby(sales.date.dt.to_period('M')).total_cents.sum().reindex(months.to_period('M'),fill_value=0).astype(float).to_numpy()/100
    model,points,metrics,holdout=fit_series(y,months)
    meta=metadata('revenue','Scaled ridge trend + annual harmonics',['month_index','annual_sin','annual_cos'],len(y),len(y)-6,6,metrics,
        ['Last six complete months held out before refitting all history.',
         'Band uses the 90th percentile of six holdout absolute errors; approximate, not calibrated coverage.',
         'Compare model MAE with seasonal-naive MAE; a model can underperform its baseline.'])
    return {'model':model,'months':months,'y':y},meta,{'history':[{'month':m.strftime('%Y-%m'),'actual':v} for m,v in zip(months,y)],'forecast':points,'validation':holdout}


def customer_snapshot(f,cutoff,label=False):
    o=f['orders'].merge(f['sales'][['order_id','total_cents']],left_on='id',right_on='order_id')
    before=o[o.date<=cutoff]
    agg=before.groupby('customer_id').agg(last=('date','max'),frequency=('id','count'),monetary=('total_cents','sum'))
    c=f['customers'][f['customers'].joined<=cutoff][['id','name','joined']].set_index('id').join(agg)
    # Churn is defined for customers who have purchased at least once.
    c=c[c.frequency.notna()].copy()
    c['recency']=(cutoff-c['last']).dt.days
    c['monetary']=c.monetary.astype(float)/100
    c['average_order_value']=c.monetary/c.frequency
    recent=before[before.date>cutoff-timedelta(days=90)].groupby('customer_id').size()
    prior=before[(before.date<=cutoff-timedelta(days=90))&(before.date>cutoff-timedelta(days=180))].groupby('customer_id').size()
    c['recent_purchases']=recent.reindex(c.index,fill_value=0)
    c['purchase_trend']=c.recent_purchases-prior.reindex(c.index,fill_value=0)
    c['tenure_days']=(cutoff-c.joined).dt.days
    c['snapshot']=cutoff
    if label:
        future=set(o[(o.date>cutoff)&(o.date<=cutoff+timedelta(days=90))].customer_id)
        c['target']=[int(i not in future) for i in c.index]
    return c.reset_index().rename(columns={'index':'id'})


CHURN_FEATURES=['recency','frequency','monetary','average_order_value','recent_purchases','purchase_trend','tenure_days']
ATTRITION_FEATURES=['salary','overtime','tenure_days','satisfaction','attendance','performance','training_hours','department']


def employee_snapshot(f,cutoff,label=False):
    e=f['employee_employment'].merge(f['employees'][['id','name','department_id']],left_on='employee_id',right_on='id')
    e=e[(e.hire_date<=cutoff)&(e.exit_date.isna()|(e.exit_date>cutoff))].copy().set_index('employee_id')
    since=cutoff-timedelta(days=90)
    attendance=f['employee_attendance']; a=attendance[(attendance.date>since)&(attendance.date<=cutoff)].copy()
    a['present']=(a.status=='Present').astype(float)
    e['attendance']=a.groupby('employee_id').present.mean()
    e['overtime']=a.groupby('employee_id').overtime_hours.mean()
    # Monthly facts are only available after the month has completed.
    for source,column,target in [('employee_satisfaction','score','satisfaction'),('employee_performance','score','performance'),('payroll','gross_cents','salary')]:
        x=f[source]; available=x.month+pd.offsets.MonthEnd(0)
        x=x[(available<=cutoff)&(available>since)]
        e[target]=x.groupby('employee_id')[column].mean()
    e['salary']=e.salary/100
    t=f['employee_training']; t=t[(t.date<=cutoff)&(t.date>since)]
    e['training_hours']=t.groupby('employee_id').hours.sum().reindex(e.index,fill_value=0)
    e['tenure_days']=(cutoff-e.hire_date).dt.days
    e['department']=e.department_id.map(f['departments'].set_index('id').name)
    e['snapshot']=cutoff
    if label:e['target']=((e.exit_date>cutoff)&(e.exit_date<=cutoff+timedelta(days=90))).astype(int)
    return e.reset_index().assign(id=lambda x:x.employee_id)


def classifier(features):
    nums=[c for c in features if c!='department']
    transforms=[('numeric',Pipeline([('impute',SimpleImputer(strategy='median',keep_empty_features=True)),('scale',StandardScaler())]),nums)]
    if 'department' in features:
        transforms.append(('category',Pipeline([('impute',SimpleImputer(strategy='most_frequent')),('encode',OneHotEncoder(handle_unknown='ignore',sparse_output=False))]),['department']))
    return Pipeline([('prepare',ColumnTransformer(transforms)),('model',LogisticRegression(C=.2,max_iter=1500,random_state=SEED))])


def class_metrics(y,p):
    hat=p>=.5
    both=len(np.unique(y))==2
    return {'accuracy':accuracy_score(y,hat),'precision':precision_score(y,hat,zero_division=0) if hat.any() else None,
        'recall':recall_score(y,hat,zero_division=0) if np.sum(y)>0 else None,
        'F1':f1_score(y,hat,zero_division=0) if np.sum(y)>0 else None,
        'ROC_AUC':roc_auc_score(y,p) if both else None,'Brier':brier_score_loss(y,p),
        'majority_accuracy':max(np.mean(y),1-np.mean(y)),'positive_labels':int(np.sum(y)),
        'negative_labels':int(len(y)-np.sum(y))}


def explain(model,x):
    transformed=model['prepare'].transform(x)
    names=model['prepare'].get_feature_names_out()
    coefs=model['model'].coef_[0]
    global_factors=sorted([{'feature':str(n).replace('numeric__','').replace('category__',''),
                            'coefficient':float(c),'importance':abs(float(c))} for n,c in zip(names,coefs)],key=lambda v:-v['importance'])
    local=[]
    for row in transformed:
        contributions=row*coefs
        indices=np.argsort(contributions)[::-1]
        factors=[{'feature':str(names[i]).replace('numeric__','').replace('category__',''),
                  'log_odds_contribution':float(contributions[i]),
                  'association':'associated with higher predicted risk'} for i in indices[:3] if contributions[i]>0]
        local.append(factors)
    return global_factors,local


def classification_model(f,name,snapshot,features):
    start=f['sales'].date.min()+pd.DateOffset(months=6)
    cutoffs=[d for d in pd.date_range(start,f['as_of'],freq='3ME') if d+timedelta(days=90)<=f['as_of']]
    if len(cutoffs)<4: raise ValueError('Insufficient mature history for classification')
    data=pd.concat([snapshot(f,d,True) for d in cutoffs],ignore_index=True)
    validation_start=cutoffs[-2]
    training=data[data.snapshot+timedelta(days=90)<=validation_start]
    validation=data[data.snapshot>=validation_start]
    if training.target.nunique()<2: raise ValueError(f'{name}: training requires both outcome classes')
    model=classifier(features).fit(training[features],training.target)
    p=model.predict_proba(validation[features])[:,1]
    metrics=class_metrics(validation.target.to_numpy(),p)
    holdout=[{'id':int(r.id),'name':r['name'],'snapshot':r.snapshot.strftime('%Y-%m-%d'),
              'actual':int(r.target),'probability':float(prob)} for (_,r),prob in zip(validation.iterrows(),p)]
    model.fit(data[features],data.target)
    current=snapshot(f,f['as_of'])
    probabilities=model.predict_proba(current[features])[:,1]
    global_factors,factors=explain(model,current[features])
    output=[]
    for (_,r),prob,factor in zip(current.iterrows(),probabilities,factors):
        output.append({'id':int(r.id),'name':r['name'],'probability':float(prob),
            'risk':'High' if prob>=.7 else 'Medium' if prob>=.4 else 'Low',
            'important_factors':factor,'features':serial({c:r[c] for c in features})})
    output.sort(key=lambda r:-r['probability'])
    notes=['Target: '+('no purchase' if name=='churn' else 'recorded employment exit')+' in the next 90 days.',
        'Chronological holdout with a 90-day label-maturity gap. Repeated entities can appear at different dates; this evaluates future periods, not unseen people.',
        'Final model refits all mature snapshots; displayed metrics are from the earlier holdout model.',
        'Risk bands are management thresholds: Low <40%, Medium 40–70%, High ≥70%; not calibrated guarantees.',
        'Predictive factors describe model associations, not causes. Synthetic data limits real-world validity.']
    if name=='attrition':notes+=['Promotion history is absent and excluded. Salary uses historical paid payroll, which can vary with paid days.',
        'Few recorded exits: exploratory model only. Do not use individual scores for employment decisions.']
    meta=metadata(name,'Imputation + scaling/one-hot + regularized logistic regression',features,len(data),len(training),len(validation),metrics,notes,
        train_end=training.snapshot.max().strftime('%Y-%m-%d'),label_end=(training.snapshot.max()+timedelta(days=90)).strftime('%Y-%m-%d'),
        validation_start=validation_start.strftime('%Y-%m-%d'),unique_entities=int(data.id.nunique()),
        training_positive_labels=int(training.target.sum()),positive_labels=int(data.target.sum()),important_features=global_factors)
    return {'model':model,'current':current[features],'ids':current.id.tolist()},meta,{'rows':output,'validation':holdout}


def demand_model(f):
    items=f['order_items'].merge(f['orders'][['id','date']],left_on='order_id',right_on='id',suffixes=('','_order'))
    items=items[items.date<=f['as_of']]
    months=pd.date_range(items.date.min().replace(day=1),f['as_of'],freq='MS')
    products=f['products']; inventory=f['inventory'].groupby('product_id').stock.sum()
    categories=f['categories'].set_index('id').name
    models={};output=[];actual=[];predicted=[];naive_errors=[]
    for _,product in products.iterrows():
        x=items[items.product_id==product.id]
        y=x.groupby(x.date.dt.to_period('M')).quantity.sum().reindex(months.to_period('M'),fill_value=0).to_numpy()
        model,points,metrics,holdout=fit_series(y,months)
        models[int(product.id)]=model
        actual.extend(r['actual'] for r in holdout);predicted.extend(r['predicted'] for r in holdout)
        naive_errors.append(metrics['seasonal_naive_MAE'])
        output.append({'id':int(product.id),'name':product['name'],'category':categories[product.category_id],
                       'inventory':int(inventory.get(product.id,0)),'forecast':points,'metrics':metrics,'validation':holdout})
    metrics=regression_metrics(actual,predicted);metrics['seasonal_naive_MAE']=float(np.mean(naive_errors))
    meta=metadata('demand','Per-product scaled ridge trend + annual harmonics',['month_index','annual_sin','annual_cos'],len(months)*len(products),(len(months)-6)*len(products),6*len(products),metrics,
        ['Each product holds out its last six complete months. Category forecasts sum product predictions.',
         'Inventory is current persisted stock. Stock-out scenario assumes no replenishment or returns.',
         'High = point demand exceeds stock; Medium = upper error scenario exceeds stock. These are scenario labels, not stock-out probabilities.',
         'Summed product error bounds are conservative scenarios, not a calibrated joint interval.'])
    return models,meta,{'rows':output}


def segmentation_model(f):
    c=customer_snapshot(f,f['as_of']);features=['recency','frequency','monetary']
    x=np.log1p(c[features].astype(float))
    model=Pipeline([('scale',StandardScaler()),('model',KMeans(n_clusters=4,n_init=20,random_state=SEED))]).fit(x)
    labels=model.predict(x);c['cluster']=labels
    centroids=c.groupby('cluster')[features].mean()
    ranked=centroids.assign(score=lambda d:np.log1p(d.frequency)+np.log1p(d.monetary)-np.log1p(d.recency)).sort_values('score').index.tolist()
    mapping=dict(zip(ranked,['Occasional / dormant','Developing customers','Regular customers','High-value repeat customers']))
    output=[{'id':int(r.id),'name':r['name'],'cluster':int(r.cluster),'segment':mapping[r.cluster],
             **{v:float(r[v]) for v in features}} for _,r in c.iterrows()]
    centers=[{'cluster':int(i),'segment':mapping[i],'customers':int(sum(labels==i)),**r.to_dict()} for i,r in centroids.iterrows()]
    score=silhouette_score(model['scale'].transform(x),labels,sample_size=min(1000,len(x)),random_state=SEED)
    meta=metadata('segmentation','Log1p RFM + standardization + K-Means (k=4)',features,len(c),len(c),0,{'silhouette':score},
        ['Unsupervised fit: no accuracy, precision or R2 is claimed. Silhouette measures separation in standardized log-RFM space.',
         'Business labels rank fitted centroids by frequency/value relative to recency; they are descriptive, not a ground-truth class.',
         'Customers with no purchases are excluded because purchase RFM is undefined.'],important_features=[{'feature':v,'importance':None} for v in features])
    return {'model':model,'labels':mapping},meta,{'rows':output,'centroids':centers}


def marketing_rows(f):
    rows=[]
    for _,period in f['campaign_periods'].iterrows():
        cutoff=period.start_date+timedelta(days=6)
        if period.end_date>f['as_of'] or cutoff>=period.end_date: continue
        daily=f['digital_campaign_metrics'];daily=daily[daily.campaign_id==period.campaign_id]
        early=daily[daily.date<=cutoff];late=daily[daily.date>cutoff]
        campaign=f['marketing_campaigns'].set_index('id').loc[period.campaign_id]
        rows.append({'id':int(period.campaign_id),'name':campaign['name'],'channel':campaign.channel,
            'start':period.start_date,'end':period.end_date,'spend_7d':float(early.spend_cents.sum())/100,
            'impressions_7d':int(early.impressions.sum()),'clicks_7d':int(early.clicks.sum()),
            'conversions_7d':int(early.conversions.sum()),'remaining_days':(period.end_date-cutoff).days,
            'target':int(late.conversions.sum())})
    return pd.DataFrame(rows)


MARKETING_FEATURES=['spend_7d','impressions_7d','clicks_7d','conversions_7d','remaining_days','channel']

def marketing_model(f):
    data=marketing_rows(f).sort_values('start')
    cutoff=data.start.max()-pd.DateOffset(months=5)
    train=data[data.end<cutoff];test=data[data.start>=cutoff]
    numeric=MARKETING_FEATURES[:-1]
    prepare=ColumnTransformer([('numeric',StandardScaler(),numeric),('channel',OneHotEncoder(handle_unknown='ignore',sparse_output=False),['channel'])])
    model=Pipeline([('prepare',prepare),('model',Ridge(alpha=10))]).fit(train[MARKETING_FEATURES],train.target)
    p=np.maximum(0,model.predict(test[MARKETING_FEATURES]))
    metrics=regression_metrics(test.target,p)
    metrics['mean_baseline_MAE']=mean_absolute_error(test.target,np.repeat(train.target.mean(),len(test)))
    validation=[{'id':int(r.id),'name':r['name'],'channel':r.channel,'start':r.start.strftime('%Y-%m-%d'),
        'actual_remaining_conversions':int(r.target),'predicted_remaining_conversions':float(v),
        'observed_first_week':int(r.conversions_7d),'predicted_total_conversions':float(v+r.conversions_7d)} for (_,r),v in zip(test.iterrows(),p)]
    model.fit(data[MARKETING_FEATURES],data.target)
    names=model['prepare'].get_feature_names_out();coef=model['model'].coef_
    factors=sorted([{'feature':str(n).replace('numeric__',''),'coefficient':float(v),'importance':abs(float(v))} for n,v in zip(names,coef)],key=lambda r:-r['importance'])
    meta=metadata('marketing','Scaled/one-hot ridge regression',MARKETING_FEATURES,len(data),len(train),len(test),metrics,
        ['At day 7, predict remaining campaign conversions using only the observed first week and planned duration/channel.',
         'Table contains out-of-time holdout predictions for completed campaigns, not live future campaign claims.',
         'Last six start-months held out; training campaigns must end before the holdout begins.',
         'Coefficients show associations, not the causal effect of changing campaign spend.'],important_features=factors,
         train_end=train.end.max().strftime('%Y-%m-%d'),validation_start=cutoff.strftime('%Y-%m-%d'))
    return {'model':model,'validation':test},meta,{'rows':validation,'examples':serial(data.tail(4)[['name',*MARKETING_FEATURES]].to_dict('records'))}


def train_all(db,artifact_dir=None):
    f=read_facts(db)
    version=hashlib.sha256((f['fingerprint']+sklearn.__version__+np.__version__+pd.__version__).encode()).hexdigest()[:16]
    trained=datetime.now(timezone.utc).isoformat()
    bundle={'version':version,'fingerprint':f['fingerprint'],'pipeline_version':PIPELINE_VERSION,'models':{},'metadata':{},'predictions':{}}
    builders=[revenue_model,lambda f:classification_model(f,'churn',customer_snapshot,CHURN_FEATURES),
        lambda f:classification_model(f,'attrition',employee_snapshot,ATTRITION_FEATURES),demand_model,segmentation_model,marketing_model]
    for builder in builders:
        artifact,meta,pred=builder(f)
        name=meta['name'];meta.update(version=version,trained_at=trained,as_of=f['as_of'].strftime('%Y-%m-%d'),
            dataset_fingerprint=f['fingerprint'],pipeline_version=PIPELINE_VERSION,sklearn_version=sklearn.__version__,numpy_version=np.__version__,pandas_version=pd.__version__)
        bundle['models'][name]=artifact;bundle['metadata'][name]=serial(meta);bundle['predictions'][name]=serial(pred)
    directory=Path(artifact_dir or ARTIFACTS);directory.mkdir(parents=True,exist_ok=True)
    path=directory/f'{version}.joblib';temp=directory/f'{version}.{os.getpid()}.tmp'
    joblib.dump(bundle,temp);os.replace(temp,path)
    checksum=hashlib.sha256(path.read_bytes()).hexdigest()
    (directory/f'{version}.sha256').write_text(checksum)
    t=Base.metadata.tables['ml_models']
    for name,meta in bundle['metadata'].items():
        payload=dict(trained_at=trained,metadata_json=meta,predictions=bundle['predictions'][name])
        existing=db.scalar(select(t.c.id).where(t.c.name==name,t.c.version==version))
        if existing:db.execute(update(t).where(t.c.id==existing).values(**payload))
        else:db.execute(insert(t).values(name=name,version=version,**payload))
    db.commit()
    (directory/'latest.json').write_text(json.dumps({'version':version,'sha256':checksum},indent=2))
    return bundle


def load_bundle(directory=None):
    directory=Path(directory or ARTIFACTS)
    manifest=json.loads((directory/'latest.json').read_text())
    version=manifest['version']
    if len(version)!=16 or any(c not in '0123456789abcdef' for c in version):raise ValueError('Invalid artifact version')
    path=directory/f'{version}.joblib'
    if hashlib.sha256(path.read_bytes()).hexdigest()!=manifest['sha256']:raise ValueError('Artifact checksum mismatch')
    bundle=joblib.load(path)
    if bundle['metadata']['revenue']['sklearn_version']!=sklearn.__version__:raise ValueError('Retrain using the installed scikit-learn version')
    return bundle


def predict_loaded(bundle):
    """Execute inference again from saved models, rather than merely reading cached output."""
    output={'version':bundle['version'],'as_of':bundle['metadata']['revenue']['as_of'],
        'entity_ids':{name:bundle['models'][name]['ids'] for name in ['churn','attrition']}}
    output['entity_ids']['segmentation']=[r['id'] for r in bundle['predictions']['segmentation']['rows']]
    output['entity_ids']['marketing']=bundle['models']['marketing']['validation'].id.tolist()
    output['forecast_months']=[r['month'] for r in bundle['predictions']['revenue']['forecast']]
    revenue=bundle['models']['revenue'];n=len(revenue['y'])
    output['revenue']=np.maximum(0,revenue['model'].predict(season_features(np.arange(n,n+12)))).tolist()
    for name in ['churn','attrition']:
        a=bundle['models'][name];output[name]=a['model'].predict_proba(a['current'])[:,1].tolist()
    output['demand']={str(k):np.maximum(0,m.predict(season_features(np.arange(n,n+12)))).tolist() for k,m in bundle['models']['demand'].items()}
    a=bundle['models']['marketing'];output['marketing']=np.maximum(0,a['model'].predict(a['validation'][MARKETING_FEATURES])).tolist()
    # Segmentation inputs use saved snapshot RFM, transformed identically.
    rows=bundle['predictions']['segmentation']['rows'];x=pd.DataFrame(rows)[['recency','frequency','monetary']]
    output['segmentation']=bundle['models']['segmentation']['model'].predict(np.log1p(x)).tolist()
    return serial(output)



def evaluate_bundle(bundle):
    """Recalculate metrics from the untouched out-of-time prediction ledger."""
    result={}
    for name,meta in bundle['metadata'].items():
        prediction=bundle['predictions'][name]
        if name in ['churn','attrition']:
            records=prediction['validation']
            metrics=class_metrics(np.array([r['actual'] for r in records]),np.array([r['probability'] for r in records]))
        elif name=='revenue':
            records=prediction['validation']
            metrics=regression_metrics([r['actual'] for r in records],[r['predicted'] for r in records])
            metrics['seasonal_naive_MAE']=meta['metrics']['seasonal_naive_MAE']
        elif name=='demand':
            records=[r for product in prediction['rows'] for r in product['validation']]
            metrics=regression_metrics([r['actual'] for r in records],[r['predicted'] for r in records])
            metrics['seasonal_naive_MAE']=meta['metrics']['seasonal_naive_MAE']
        elif name=='marketing':
            records=prediction['rows']
            metrics=regression_metrics([r['actual_remaining_conversions'] for r in records],[r['predicted_remaining_conversions'] for r in records])
            metrics['mean_baseline_MAE']=meta['metrics']['mean_baseline_MAE']
        else:
            x=pd.DataFrame(prediction['rows'])[['recency','frequency','monetary']]
            model=bundle['models']['segmentation']['model']
            z=model['scale'].transform(np.log1p(x))
            metrics={'silhouette':silhouette_score(z,model['model'].predict(z),sample_size=min(1000,len(x)),random_state=SEED)}
        result[name]={'metrics':serial(metrics),'training_rows':meta['training_rows'],'validation_rows':meta['validation_rows'],'notes':meta['notes']}
    return result


def main():
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['train','evaluate','predict','load'])
    parser.add_argument('--output');args=parser.parse_args()
    if args.command=='train':
        with SessionLocal() as db:bundle=train_all(db)
        result=bundle['metadata']
    else:
        bundle=load_bundle()
        if args.command=='predict':result=predict_loaded(bundle)
        elif args.command=='evaluate':result=evaluate_bundle(bundle)
        else:result={'version':bundle['version'],'models':list(bundle['models']),'checksum_verified':True}
    text=json.dumps(serial(result),indent=2,allow_nan=False)
    if args.output:
        p=Path(args.output);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text,encoding='utf-8')
        print(f'Saved {args.command} results to {p}')
    else:print(text)

if __name__=='__main__':main()
