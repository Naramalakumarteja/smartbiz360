"""Scenario preview and immutable user-owned saved comparisons."""
import csv,json
from io import StringIO
from fastapi import APIRouter,Depends,HTTPException
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from .auth import current_user,require
from .models import User,Scenario,Audit
from analytics.scenarios import ScenarioRequest,run,frame,VERSION

router=APIRouter(prefix='/api/scenario-lab',tags=['Business scenario simulator'])

def access(db,user):require(db,user,'simulations')

def calculate(db,body):
    try:return run(db,body)
    except ValueError as e:raise HTTPException(422,str(e)) from e

@router.get('/options')
def options(db:Session=Depends(get_db),user:User=Depends(current_user)):
    access(db,user)
    result={}
    for name in ['products','categories','marketing_campaigns','suppliers','departments']:
        x=frame(db,name);cols=[c for c in ['id','name','category_id','supplier_id','channel'] if c in x]
        result[name]=x[cols].to_dict('records')
    sales=frame(db,'sales')
    result['history']={'start':sales.date.min().date().isoformat(),'end':sales.date.max().date().isoformat()}
    result['channels']=sorted(set(frame(db,'marketing_campaigns').channel))
    return result

@router.post('/preview')
def preview(body:ScenarioRequest,db:Session=Depends(get_db),user:User=Depends(current_user)):
    access(db,user)
    result=calculate(db,body)
    db.commit() # Persist the execution audit event, even when the scenario is not saved.
    return result

@router.post('/saved')
def save(body:ScenarioRequest,db:Session=Depends(get_db),user:User=Depends(current_user)):
    access(db,user);result=calculate(db,body)
    row=Scenario(user_id=user.id,name=body.name,assumptions=body.model_dump(mode='json'),result=result)
    db.add(row);db.add(Audit(user_id=user.id,action='Saved business scenario: '+body.name));db.commit();db.refresh(row)
    return {'id':row.id,**result}

@router.get('/saved')
def list_saved(db:Session=Depends(get_db),user:User=Depends(current_user)):
    access(db,user)
    rows=db.scalars(select(Scenario).where(Scenario.user_id==user.id).order_by(Scenario.id.desc())).all()
    return [{'id':r.id,'name':r.name,'kind':r.assumptions.get('kind','legacy'),'created_at':r.result.get('created_at'),
        'period':r.result.get('period'),'engine_version':r.result.get('engine_version','legacy')} for r in rows]


def owned(db,user,id):
    row=db.scalar(select(Scenario).where(Scenario.id==id,Scenario.user_id==user.id))
    if not row:raise HTTPException(404,'Saved scenario not found')
    return row

@router.get('/saved/{id}')
def get_saved(id:int,db:Session=Depends(get_db),user:User=Depends(current_user)):
    access(db,user);row=owned(db,user,id)
    return {'id':row.id,'name':row.name,'inputs':row.assumptions,'result':row.result}

@router.get('/saved/{id}/export')
def export(id:int,db:Session=Depends(get_db),user:User=Depends(current_user)):
    access(db,user);row=owned(db,user,id)
    if row.result.get('engine_version')!=VERSION:raise HTTPException(422,'Export is available for current business scenario records')
    def safe(value):return "'"+value if isinstance(value,str) and value.startswith(('=','+','-','@')) else value
    buffer=StringIO();writer=csv.writer(buffer)
    writer.writerow(['Scenario',safe(row.name),'Engine',VERSION,'Saved at',row.result['created_at']])
    writer.writerow(['Reference period',json.dumps(row.result['period'])])
    writer.writerow(['Metric','Baseline','Scenario','Difference','Percentage Change','Unit'])
    for m in row.result['metrics']:writer.writerow([safe(m.get(k)) for k in ['label','baseline','scenario','difference','percentage_change','unit']])
    writer.writerow([]);writer.writerow(['Input','Value'])
    for k,v in row.assumptions.items():writer.writerow([k,safe(v)])
    writer.writerow([]);writer.writerow(['Assumption','Value','Source'])
    for a in row.result['assumptions']:writer.writerow([safe(a[k]) for k in ['assumption','value','source']])
    writer.writerow([]);writer.writerow(['Risk','Indicator','Detail'])
    for r in row.result['risks']:writer.writerow([r['level'],r['indicator'],r['detail']])
    for note in row.result['notes']:writer.writerow(['Methodology',note])
    return Response(buffer.getvalue(),media_type='text/csv',headers={'Content-Disposition':f'attachment; filename="smartbiz-scenario-{id}.csv"'})
