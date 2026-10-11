from datetime import date
from uuid import uuid4,UUID
from fastapi import APIRouter,Depends,HTTPException,Query
from pydantic import BaseModel,Field,ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from .auth import current_user,require
from .models import CopilotTurn,User
from .config import settings
from analytics.copilot import answer,SUGGESTIONS
from analytics.copilot_llm import enhance
router=APIRouter(prefix='/api/copilot',tags=['Nexora Business Copilot'])
class Ask(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    question:str=Field(min_length=3,max_length=1000)
    conversation_id:UUID|None=None
    start:date|None=None
    end:date|None=None
    use_llm:bool=False

def owned(db,user,id):
    turns=db.scalars(select(CopilotTurn).where(CopilotTurn.user_id==user.id,CopilotTurn.conversation_id==str(id)).order_by(CopilotTurn.id)).all()
    if not turns:raise HTTPException(404,'Conversation not found')
    return turns

@router.get('/capabilities')
def capabilities(db:Session=Depends(get_db),user:User=Depends(current_user)):
    require(db,user,'copilot')
    return {'name':'Nexora Business Copilot','suggestions':SUGGESTIONS,'llm_available':bool(settings.openai_api_key and settings.copilot_llm_model),'llm_disclosure':'Optional: send aggregate evidence and investigative actions to OpenAI for prioritization. Personal entity rows, questions and conversation history remain local.'}

@router.post('')
def ask(body:Ask,db:Session=Depends(get_db),user:User=Depends(current_user)):
    require(db,user,'copilot');previous=owned(db,user,body.conversation_id) if body.conversation_id else []
    if len(previous)>=50:raise HTTPException(422,'This conversation has 50 turns. Start a new conversation.')
    prior=previous[-1].response if previous else None
    try:result=answer(db,body.question,body.start,body.end,prior)
    except ValueError as e:raise HTTPException(422,str(e)) from e
    if body.use_llm:result=enhance(result)
    conversation=str(body.conversation_id or uuid4());row=CopilotTurn(user_id=user.id,conversation_id=conversation,question=body.question,response=result);db.add(row);db.commit();db.refresh(row)
    return {**result,'id':row.id,'conversation_id':conversation,'question':body.question,'created':row.created.isoformat()}

@router.get('/history')
def history(limit:int=Query(30,ge=1,le=100),db:Session=Depends(get_db),user:User=Depends(current_user)):
    require(db,user,'copilot')
    # Select first turns only; limit is applied in SQL, not after loading every response.
    from sqlalchemy import func
    first=select(func.min(CopilotTurn.id)).where(CopilotTurn.user_id==user.id).group_by(CopilotTurn.conversation_id)
    turns=db.scalars(select(CopilotTurn).where(CopilotTurn.id.in_(first)).order_by(CopilotTurn.id.desc()).limit(limit)).all()
    return [{'conversation_id':t.conversation_id,'title':t.question,'created':t.created.isoformat()} for t in turns]

@router.get('/history/{id}')
def conversation(id:UUID,db:Session=Depends(get_db),user:User=Depends(current_user)):
    require(db,user,'copilot')
    return [{**t.response,'id':t.id,'question':t.question,'conversation_id':t.conversation_id,'created':t.created.isoformat()} for t in owned(db,user,id)]
