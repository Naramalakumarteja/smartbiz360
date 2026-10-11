"""Immutable reporting snapshots composed from the same services as the dashboards."""
from datetime import date, datetime, timezone
from sqlalchemy import select,func
from fastapi import HTTPException
from backend.app.models import Order
from analytics.modules import build_module,clean
from analytics.executive import build as executive
from backend.app.predictive import dashboard_data

TYPES={'executive':'Executive Monthly Report','sales':'Sales Report','finance':'Financial Report','hr':'HR Analytics Report','marketing':'Marketing Report','supply-chain':'Supply Chain Report','customers':'Customer Analytics Report','strategy':'Strategic Performance Report','predictive':'Predictive Analytics Report'}
SHEETS={'sales':'Sales','customers':'Customers','finance':'Finance','hr':'HR','marketing':'Marketing','operations':'Inventory','supply-chain':'Supply Chain'}

def build(db,kind,start=None,end=None):
    first,last=db.execute(select(func.min(Order.date),func.max(Order.date))).one()
    if not last:raise ValueError('No recorded sales history available')
    if (start is None)!=(end is None):raise ValueError('Supply both dates or neither')
    start=start or last.replace(day=1);end=end or last
    if start>end or start<first or end>last:raise ValueError(f'Report period must fall within {first} to {last}')
    if kind=='executive' and (start.day!=1 or start.year!=end.year or start.month!=end.month):raise ValueError('Executive Monthly Report requires one calendar month starting on day 1')
    overview=executive(db,start,end)
    sections={name:build_module(db,module,start,end) for module,name in SHEETS.items()}
    if kind=='strategy':sections['Strategy']=build_module(db,'strategy',start,end)
    forecast={'module':'forecasting','kpis':[],'charts':[],'tables':[],'notes':['Latest saved model snapshot; independent of selected historical period. Estimates are not guarantees.']}
    try:
        prediction=dashboard_data(db,6)
        forecast['notes'].append(f"Model version {prediction['version']}; training data through {prediction['as_of']}.")
        revenue=prediction['models']['revenue']
        forecast['kpis']=[{'label':'Next month revenue estimate','value':revenue['forecast'][0]['forecast'],'format':'money','note':'Latest saved model; not guaranteed.'}] if revenue['forecast'] else []
        forecast['charts']=[{'title':'Monthly revenue forecast (INR)','x':'month','series':['forecast','lower','upper'],'data':revenue['forecast']}]
        forecast['tables']=[{'title':'Revenue forecast','rows':revenue['forecast']}]
        for name in ['revenue','churn','attrition','demand','segmentation','marketing']:
            model=prediction['models'][name]
            meta=prediction['metadata'][name]
            forecast['tables'].append({'title':name+' model information','rows':[{'field':k,'value':v} for k,v in meta.items()]})
            if name!='revenue' and model.get('rows'):forecast['tables'].append({'title':name+' predictions','rows':model['rows']})
    except HTTPException as exc:
        if exc.status_code!=503:raise
        forecast['notes'].append('Models unavailable. Train the reproducible ML pipeline before requesting forecasts. No substitute predictions were generated.')
    sections['Forecast']=forecast
    # Lead digests with business identifiers and decision metrics, not internal keys.
    priority=['month','date','label','field','supplier','product','customer','name','department','campaign','channel','supplier_score','probability','risk','on_time_percent','quality_percent','lead_days','revenue','profit','forecast','lower','upper']
    for section in sections.values():
        for table in section['tables']:
            for i,row in enumerate(table['rows']):
                keys=[k for k in priority if k in row]+[k for k in row if k not in priority and k!='id' and not k.endswith('_id')]+[k for k in row if k=='id' or k.endswith('_id')]
                table['rows'][i]={k:row[k] for k in keys}
    chosen=list(SHEETS.values())+['Forecast'] if kind=='executive' else ['Forecast'] if kind=='predictive' else ['Strategy'] if kind=='strategy' else [SHEETS[kind]]
    relevant=overview['alerts'] if kind=='executive' else [a for a in overview['alerts'] if a['module']==kind]
    if kind=='executive':summary=overview['insights']
    else:
        metrics=sections[chosen[0]]['kpis']
        summary=[f"{m['label']}: {m['value'] if m['value'] is not None else 'unavailable'} ({m.get('format','number')})." for m in metrics[:6]] or forecast['notes']
    recommendations=[a['action']+' Evidence: '+a['evidence'] for a in relevant]
    if not recommendations:recommendations=['Review the reported KPIs, trends and exceptions with the responsible department; the monitored rules did not produce a specific alert for this report.']
    return clean({'schema_version':1,'type':kind,'title':TYPES[kind],'created':datetime.now(timezone.utc).isoformat(),'period':{'start':start,'end':end},'executive_summary':summary,'overview':overview,'sections':sections,'selected_sections':chosen,'recommendations':recommendations,'limitations':['All company records are synthetic. Values use INR unless otherwise labelled. Profit excludes tax.','Reports freeze the database analytics and saved-model outputs at generation time. Historical relationships are not causal explanations.','PDF is a management digest: tables show up to 10 rows and 6 columns. Excel and CSV retain all returned analytics rows and fields. These are analytical tables, not raw transaction dumps.','Workbook tabs include supporting cross-business context; the PDF focuses on the selected report type.']})
