import csv,io,os,hashlib
import pytest
from openpyxl import load_workbook
from reporting.service import TYPES

@pytest.mark.parametrize('kind',list(TYPES))
def test_all_reports_and_exports(client,auth,kind):
    r=client.post('/api/reporting',headers=auth,json={'report_type':kind,'start':'2026-06-01','end':'2026-06-30'})
    assert r.status_code==201,r.text
    id=r.json()['id']
    view=client.get('/api/reporting/'+id,headers=auth).json()
    assert view['snapshot']['title']==TYPES[kind]
    assert view['snapshot']['recommendations']
    assert view['snapshot']['period']['start']=='2026-06-01'
    for fmt in ['pdf','xlsx','csv']:
        r=client.get(f'/api/reporting/{id}/download/{fmt}',headers=auth)
        assert r.status_code==200,r.text
        assert len(r.content)>100
        assert r.content==client.get(f'/api/reporting/{id}/download/{fmt}',headers=auth).content
        if fmt=='pdf':assert r.content.startswith(b'%PDF-') and b'%%EOF' in r.content
        elif fmt=='xlsx':
            w=load_workbook(io.BytesIO(r.content),data_only=False)
            assert {'Summary','Sales','Customers','Finance','HR','Marketing','Inventory','Supply Chain','Forecast'}<=set(w.sheetnames)
            assert all(c.data_type!='f' for sheet in w for row in sheet for c in row)
        else:
            rows=list(csv.DictReader(io.StringIO(r.content.decode('utf-8-sig'))))
            assert {'Sales','Finance','HR','Forecast'}<={x['section'] for x in rows}
            assert any(x['field']=='revenue' for x in rows)
    if kind=='executive':
        from pathlib import Path
        Path('data/report-validation').mkdir(parents=True, exist_ok=True)
        for fmt in ['pdf','xlsx','csv']:Path(f'data/report-validation/executive.{fmt}').write_bytes(client.get(f'/api/reporting/{id}/download/{fmt}',headers=auth).content)

def test_report_history_ownership_delete_restore(client,auth):
    r=client.post('/api/reporting',headers=auth,json={'report_type':'sales'});assert r.status_code==201,r.text
    id=r.json()['id'];path='/api/reporting/'+id
    token=client.post('/api/auth/login',json={'email':'analyst@nexora.demo','password':os.environ['SEED_PASSWORD']}).json()['access_token'];other={'Authorization':'Bearer '+token}
    for suffix in ['', '/download/pdf']:assert client.get(path+suffix,headers=other).status_code==404
    assert client.delete(path,headers=other).status_code==404
    assert client.post(path+'/restore',headers=other).status_code==404
    assert all(x['id']!=id for x in client.get('/api/reporting',headers=other).json()['items'])
    assert client.delete(path,headers=auth).status_code==204
    assert client.get(path,headers=auth).status_code==404
    assert client.get(path+'/download/pdf',headers=auth).status_code==404
    assert id in [x['id'] for x in client.get('/api/reporting?deleted=true',headers=auth).json()['items']]
    assert client.post(path+'/restore',headers=auth).status_code==200
    assert client.get(path,headers=auth).status_code==200
    assert client.get('/api/reporting').status_code in [401,403]

@pytest.mark.parametrize('body',[{'report_type':'unknown'},{'report_type':'executive','start':'2026-04-01','end':'2026-06-30'},{'start':'2026-06-01'},{'start':'2030-01-01','end':'2030-01-31'},{'extra':'no'}])
def test_validation(client,auth,body):assert client.post('/api/reporting',headers=auth,json=body).status_code==422

def test_export_text_safety():
    from reporting.exporters import safe
    assert safe('=SUM(A1:A2)').startswith("'")
    assert safe('  @example').startswith("'")
    assert safe(-30)==-30
