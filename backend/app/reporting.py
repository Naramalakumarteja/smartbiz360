from datetime import date
from uuid import uuid4
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,Query,Response
from pydantic import BaseModel,ConfigDict,model_validator
from sqlalchemy import select,func
from sqlalchemy.orm import Session,defer
from .db import get_db
from .auth import current_user,require
from .models import User,GeneratedReport,Audit
from reporting.service import build,TYPES

router=APIRouter(prefix='/api/reporting',tags=['Reporting engine'])
MIMES={'pdf':'application/pdf','xlsx':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet','csv':'text/csv'}
class Request(BaseModel):
    model_config=ConfigDict(extra='forbid')
    report_type:Literal['executive','sales','finance','hr','marketing','supply-chain','customers','strategy','predictive']='executive'
    start:date|None=None
    end:date|None=None

def info(r):return {'id':r.id,'report_type':r.report_type,'title':r.title,'created':r.created.isoformat()+'Z','start':r.start,'end':r.end,'deleted':r.deleted,'formats':['pdf','xlsx','csv']}
def own(db,user,id,allow_deleted=False):
    require(db,user,'reports');r=db.get(GeneratedReport,id)
    if not r or r.user_id!=user.id or (r.deleted and not allow_deleted):raise HTTPException(404,'Report not found')
    return r

@router.get('/types')
def types(db:Session=Depends(get_db),user:User=Depends(current_user)):
    require(db,user,'reports');return [{'id':k,'title':v} for k,v in TYPES.items()]

@router.post('',status_code=201)
def generate(body:Request,db:Session=Depends(get_db),user:User=Depends(current_user)):
    require(db,user,'reports')
    try:snapshot=build(db,body.report_type,body.start,body.end)
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc
    from reporting.exporters import export_all

    files=export_all(snapshot)
    r=GeneratedReport(id=str(uuid4()),user_id=user.id,report_type=body.report_type,title=snapshot['title'],start=date.fromisoformat(snapshot['period']['start']),end=date.fromisoformat(snapshot['period']['end']),snapshot=snapshot,**files)
    db.add(r);db.add(Audit(user_id=user.id,action='Generated report '+r.id));db.commit();db.refresh(r)
    return info(r)

@router.get('')
def history(deleted:bool=False,offset:int=Query(0,ge=0),limit:int=Query(30,ge=1,le=100),db:Session=Depends(get_db),user:User=Depends(current_user)):
    require(db,user,'reports');q=select(GeneratedReport).where(GeneratedReport.user_id==user.id,GeneratedReport.deleted==deleted)
    total=db.scalar(select(func.count()).select_from(q.subquery()))
    items=db.scalars(q.options(defer(GeneratedReport.snapshot),defer(GeneratedReport.pdf),defer(GeneratedReport.xlsx),defer(GeneratedReport.csv)).order_by(GeneratedReport.created.desc(),GeneratedReport.id).offset(offset).limit(limit)).all()
    return {'total':total,'items':[info(r) for r in items]}

@router.get('/{id}')
def view(id:str,db:Session=Depends(get_db),user:User=Depends(current_user)):
    r=own(db,user,id);return {**info(r),'snapshot':r.snapshot}

@router.get('/{id}/download/{format}')
def download(id:str,format:Literal['pdf','xlsx','csv'],db:Session=Depends(get_db),user:User=Depends(current_user)):
    r=own(db,user,id)
    return Response(getattr(r,format),media_type=MIMES[format],headers={'Content-Disposition':f'attachment; filename="nexora-{r.report_type}-{r.start}-{r.id[:8]}.{format}"','Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'})

@router.delete('/{id}',status_code=204)
def delete(id:str,db:Session=Depends(get_db),user:User=Depends(current_user)):
    r=own(db,user,id);r.deleted=True;db.add(Audit(user_id=user.id,action='Trashed report '+id));db.commit();return Response(status_code=204)

@router.post('/{id}/restore')
def restore(id:str,db:Session=Depends(get_db),user:User=Depends(current_user)):
    r=own(db,user,id,True);r.deleted=False;db.add(Audit(user_id=user.id,action='Restored report '+id));db.commit();return info(r)
