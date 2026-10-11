"""Authenticated HTTP smoke checks; creates private demo conversations, never calls LLM."""
from pathlib import Path
import sys,json,httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app.config import settings
from analytics.copilot import SUGGESTIONS

def main():
    results=[]
    with httpx.Client(base_url='http://127.0.0.1:8000/api',timeout=90) as client:
        response=client.post('/auth/login',json={'email':'admin@nexora.demo','password':settings.seed_password});response.raise_for_status()
        client.headers['Authorization']='Bearer '+response.json()['access_token']
        for question in SUGGESTIONS+['Forecast revenue','Show HR attendance','Show inventory','Show digital marketing CTR','Show strategic objectives']:
            response=client.post('/copilot',json={'question':question});response.raise_for_status();answer=response.json()
            assert answer['answer'] and answer['limitations'] and answer['recommended_actions']
            assert not answer['external_ai']
            saved=client.get('/copilot/history/'+answer['conversation_id']);saved.raise_for_status();assert saved.json()[0]['answer']==answer['answer']
            results.append(answer);print(answer['intent'],'OK',flush=True)
    target=Path('docs/copilot-http-examples.json');target.write_text(json.dumps(results,indent=2),encoding='utf-8')
    print('Verified',len(results),'live database answers and history reloads.')
if __name__=='__main__':main()
