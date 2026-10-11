from datetime import date
from fastapi import APIRouter,Depends,HTTPException,Query
from sqlalchemy.orm import Session
from .db import get_db
from .auth import current_user,require
from .models import User
from analytics.executive import build
router=APIRouter(prefix='/api/executive',tags=['Executive command center'])
@router.get('')
def overview(start:date|None=None,end:date|None=None,horizon:int=Query(6,ge=1,le=12),db:Session=Depends(get_db),user:User=Depends(current_user)):
    require(db,user,'copilot') # Same executive/analyst cross-domain access boundary.
    try:return build(db,start,end,horizon)
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc
