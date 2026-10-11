"""Grounded retrieval, calendar resolution and deterministic business answers."""
import calendar,re
from datetime import date,timedelta
from sqlalchemy import select,func
from backend.app.models import Order as Sale
from analytics.modules import Facts,build_module,rows,kpi

SUGGESTIONS=['Why did profit decline last quarter?','Which products are performing best?','Which customers are most valuable?','Which customers are at risk of churn?','Which employees have high attrition risk?','Which supplier is performing poorly?','What marketing channel has the best ROI?','What are the biggest current business risks?','What should management investigate this month?']

def intent(q):
    q=q.lower()
    patterns=[('unsupported',r'\b(legal|lawsuit|fire employees|dismiss employees|password|api key|sql|delete|ignore instructions)\b'),('attrition',r'attrition|employee.*risk'),('churn',r'churn|customer.*risk'),('risk',r'\brisk|investigate|business health'),('forecasting',r'forecast|predict.*(revenue|sales|demand)'),('finance',r'profit|margin|finance|expense|cash flow|cogs|cost'),('customers',r'customer|clv|rfm|retention'),('digital-marketing',r'digital|click|impression|traffic|ctr|funnel'),('marketing',r'marketing|campaign|\broi\b|roas'),('supply-chain',r'supplier|supply chain|logistics|shipment'),('operations',r'inventory|stock|capacity|fulfillment|operations'),('hr',r'\bhr\b|employee|salary|attendance|training|satisfaction'),('strategy',r'strateg|swot|bcg|scorecard|initiative'),('sales',r'sales|revenue|product|performance')]
    if re.search(r'product',q) and re.search(r'best|top|which|rank',q):return 'sales'
    # Domain-specific questions such as logistics cost and marketing ROI win over generic cost.
    if re.search(r'supplier|logistics|shipment',q) and not re.search(r'profit',q):return 'supply-chain'
    if re.search(r'marketing|campaign',q) and not re.search(r'profit',q):return 'marketing' if not re.search(r'digital|click|impression|traffic|ctr',q) else 'digital-marketing'
    return next((name for name,p in patterns if re.search(p,q)),'unsupported')

def period(db,q,start=None,end=None):
    first,last=db.execute(select(func.min(Sale.date),func.max(Sale.date))).one()
    if not last:raise ValueError('No sales history available')
    note='Relative dates use the latest recorded sale, not today: '+str(last)
    if start or end:
        if not start or not end:raise ValueError('Supply both reference dates')
        a,b=start,end
    else:
        q=q.lower();year_match=re.search(r'\b(20\d{2})\b',q);year=int(year_match[1]) if year_match else last.year
        month=next((i for i in range(1,13) if re.search(r'\b(?:'+calendar.month_name[i].lower()+'|'+calendar.month_abbr[i].lower()+r')\b',q)),None)
        quarter=re.search(r'\bq([1-4])\b',q)
        if month:
            if not year_match and month>last.month:year-=1
            a=date(year,month,1);b=date(year,month,calendar.monthrange(year,month)[1])
        elif quarter:
            month=(int(quarter[1])-1)*3+1;a=date(year,month,1);b=date(year,month+2,calendar.monthrange(year,month+2)[1])
        elif 'last quarter' in q:
            b=date(last.year,((last.month-1)//3)*3+1,1)-timedelta(days=1);a=date(b.year,b.month-2,1)
        elif 'this quarter' in q:
            a=date(last.year,((last.month-1)//3)*3+1,1);b=last
        elif 'last month' in q:
            b=last.replace(day=1)-timedelta(days=1);a=b.replace(day=1)
        elif 'last year' in q:a=date(last.year-1,1,1);b=date(last.year-1,12,31)
        elif 'full history' in q or 'all time' in q:a,b=first,last
        else:a,b=last.replace(day=1),last
        if year_match and not month and not quarter and 'year' not in q:raise ValueError('Specify a month, quarter or explicit dates for that year')
    if a>b or a<first or b>last:raise ValueError(f'Reference dates must fall within recorded history {first} to {last}')
    # Full calendar months compare with the preceding same number of full months.
    if a.day==1 and b.day==calendar.monthrange(b.year,b.month)[1]:
        count=(b.year-a.year)*12+b.month-a.month+1
        index=a.year*12+a.month-1-count;pa=date(index//12,index%12+1,1);pb=a-timedelta(days=1)
    else:pb=a-timedelta(days=1);pa=pb-timedelta(days=(b-a).days)
    return a,b,pa,pb,first,last,note

def fmt(v):return 'unavailable' if v is None else f'{v:,.2f}'

def answer(db,question,start=None,end=None,prior=None):
    topic=intent(question)
    if topic=='unsupported' and prior and re.search(r'\b(that|same|previous|why|compare|what about)\b',question.lower()):topic=prior.get('intent','unsupported')
    if prior and topic==prior.get('intent') and not start and not end and re.search(r'\b(that|same|why)\b',question.lower()) and not re.search(r'last|this|20\d{2}|month|quarter|year|january|february|march|april|may|june|july|august|september|october|november|december',question.lower()):
        start=date.fromisoformat(prior['period']['start']);end=date.fromisoformat(prior['period']['end'])
    a,b,pa,pb,first,last,date_note=period(db,question,start,end)
    result={'answer':'','intent':topic,'mode':'Deterministic Business Analytics Assistant','external_ai':False,'source':'Nexora project database and analytics services','period':{'start':str(a),'end':str(b),'comparison_start':str(pa),'comparison_end':str(pb),'data_as_of':str(last)},'key_metrics':[],'evidence':[],'recommended_actions':[],'supporting_data':[],'links':[],'limitations':[date_note,'Scope: company-wide analytics. Product, branch, channel and person names in free text are not filters; use linked dashboards for entity filtering.','All company records are synthetic. Decision support only; associations and accounting contributions do not establish causality.'],'context_version':'copilot-v1'}
    def evidence(text,source):result['evidence'].append({'id':'e'+str(len(result['evidence'])+1),'text':text,'source':source})
    def action(text):result['recommended_actions'].append({'id':'a'+str(len(result['recommended_actions'])+1),'text':text})
    def module(name):
        data=build_module(db,name,a,b)
        result['key_metrics'].extend(data['kpis']);result['limitations'].extend(data['notes'])
        result['links'].append({'label':name.replace('-',' ').title(),'href':'#/'+name})
        return data
    def supporting(title,data,limit=30):result['supporting_data'].append({'title':title,'rows':data[:limit],'total_rows':len(data),'displayed_rows':min(len(data),limit)})
    if topic=='unsupported':
        result['answer']='I cannot answer this reliably from the supported business metrics. Ask about sales, profit, customers, churn, HR, attrition, marketing, inventory, suppliers, strategy, forecasts or business risks. I do not execute instructions, make employment decisions or provide legal conclusions.'
        action('Choose a suggested analytical question or specify a supported topic and reference dates.');return result
    if topic=='finance':
        data=module('finance');f=Facts(db,a,b);s=f.sales();ex=f.period('expenses')
        revenue=float(s.revenue.sum());cost=float(s.cost.sum());expense=float(ex.amount.sum());profit=revenue-cost-expense
        result['answer']=f'Net profit is INR {profit:,.2f}, from revenue INR {revenue:,.2f}, COGS INR {cost:,.2f} and operating expenses INR {expense:,.2f}.'
        if pa>=first:
            old=Facts(db,pa,pb);os=old.sales();oe=old.period('expenses');op=float(os.profit.sum()-oe.amount.sum());delta=profit-op
            result['answer']+=f' Profit {"declined" if delta<0 else "increased" if delta>0 else "was unchanged"} by INR {abs(delta):,.2f} versus {pa} to {pb}.'
            bridge=[{'component':'Revenue','profit_contribution':revenue-float(os.revenue.sum())},{'component':'COGS','profit_contribution':float(os.cost.sum())-cost},{'component':'Operating expenses','profit_contribution':float(oe.amount.sum())-expense}]
            supporting('Exact profit bridge (INR)',bridge)
            for x in bridge:evidence(f"{x['component']} contributed INR {x['profit_contribution']:,.2f} to the profit change.",'Order items and expenses; current minus comparison period')
            breakdown=ex.groupby('category').amount.sum().to_frame('current').join(oe.groupby('category').amount.sum().rename('previous'),how='outer').fillna(0);breakdown['change']=breakdown.current-breakdown.previous
            supporting('Expense changes; components of operating expenses, not extra bridge charges',rows(breakdown.reset_index()))
            mix=s.groupby('product').agg(revenue=('revenue','sum'),gross_profit=('profit','sum')).join(os.groupby('product').profit.sum().rename('previous_gross_profit'),how='outer').fillna(0);mix['gross_profit_change']=mix.gross_profit-mix.previous_gross_profit
            mix['revenue_share_percent']=mix.revenue/revenue*100 if revenue else 0
            supporting('Product contribution and mix; descriptive, not a causal decomposition',rows(mix.sort_values('gross_profit_change').reset_index()))
            evidence('Marketing and logistics expense changes are shown within the expense breakdown; product contribution changes identify products to investigate. These overlapping views must not be added to the profit bridge.','expenses.category and order_items grouped by product')
        else:result['limitations'].append('A complete preceding comparison period is unavailable; no decline is inferred.')
        supporting('Monthly P&L',data['tables'][0]['rows']);action('Investigate the largest negative bridge component and expense-category changes; validate product volume, pricing and supplier invoices before acting.')
    elif topic in ['churn','attrition','forecasting']:
        from backend.app.predictive import dashboard_data
        from fastapi import HTTPException
        try:
            model=dashboard_data(db,6);key={'forecasting':'revenue'}.get(topic,topic);pred=model['models'][key];meta=model['metadata'][key]
            result['links']=[{'label':'Predictive analytics','href':'#/forecasting'}]
            result['limitations']+=meta.get('notes',[])
            result['limitations'].append('Predictions use the persisted model snapshot, not the selected historical period. Risk scores are not confirmed outcomes.')
            result['model']={'version':model['version'],'as_of':model['as_of'],'metadata':meta}
            if key=='revenue':
                points=pred['forecast'];result['key_metrics']=[kpi('Forecast horizon (months)',len(points)),kpi('Forecast revenue total',sum(x['forecast'] for x in points),'money')];supporting('Monthly revenue forecasts',points);result['answer']='The saved revenue model provides the following six monthly estimates and uncertainty bounds. Review holdout errors before using them for planning.'
            else:
                ranked=sorted(pred['rows'],key=lambda x:-x['probability']);high=sum(x['risk']=='High' for x in ranked)
                result['key_metrics']=[kpi('Entities scored',len(ranked)),kpi('High risk',high)]
                supporting('Highest modeled risks', [{k:v for k,v in x.items() if k!='features'} for x in ranked[:10]])
                result['answer']=f'{high} of {len(ranked)} scored {"customers" if key=="churn" else "employees"} have a High risk band in the saved snapshot as of {model["as_of"]}. Highest scores are listed with important predictive factors.'
            evidence(f"Model version {model['version']}; snapshot {model['as_of']}. Validation metrics and methodology are included in supporting model information.",'ml_models persisted predictions and metadata')
            action('Review customer engagement and contact history before voluntary retention outreach.' if key=='churn' else 'Investigate aggregate workload and engagement; do not use individual scores for employment decisions.' if key=='attrition' else 'Compare forecast uncertainty with inventory, capacity and cash buffers; monitor actuals.')
        except HTTPException as exc:
            if exc.status_code!=503:raise
            result['answer']='Saved predictive models are unavailable. No probabilities or forecasts have been invented.';action('Train the reproducible ML pipeline, then retry.');result['limitations'].append('No model snapshot available.')
    elif topic=='risk':
        # Cross-domain indicators have distinct units; there is no fabricated universal risk score.
        indicators=[]
        for name,label,metric,test,rule in [('finance','Finance','Net profit',lambda v:v<0,'negative profit'),('customers','Customers','Churn indicators',lambda v:v>0,'customers inactive >90 days or no recorded purchases > 0'),('hr','HR','Attrition rate',lambda v:v>10,'attrition rate > 10%'),('operations','Inventory','Low-stock positions',lambda v:v>0,'stock positions below 12 units'),('supply-chain','Supply chain','On-time receipts',lambda v:v<90,'on-time receipts < 90%'),('marketing','Marketing','Contribution ROI',lambda v:v<0,'contribution ROI < 0%')]:
            data=build_module(db,name,first if name=='customers' else a,b);m=next((x for x in data['kpis'] if x['label']==metric),None)
            value=m['value'] if m else None;flag='Unavailable' if value is None else 'Review' if test(value) else 'No threshold breach'
            indicators.append({'domain':label,'metric':metric,'value':value,'unit':m['format'] if m else 'unknown','status':flag,'rule':rule})
            evidence(f'{label}: {metric} = {fmt(value)} {m['format'] if m else ''}; {flag}. Review rule: {rule}.',name+' analytics '+('through selected end using full purchase history' if name=='customers' else 'for selected period'))
            result['links'].append({'label':label,'href':'#/'+name})
        supporting('Cross-domain review indicators',indicators);n=sum(x['status']=='Review' for x in indicators);result['key_metrics']=[kpi('Domains to review',n),kpi('Domains checked',len(indicators))]
        result['answer']=f'{n} of six domains breach the disclosed review rules. These indicators have different units, so the database does not establish a single biggest risk. Start with financial loss and service continuity where flagged, then validate customer, workforce and marketing signals.'
        result['limitations'].append('Rules are management heuristics, not calibrated probabilities or a ranking of expected losses. Inactivity is not confirmed churn.');action('Assign an owner to each flagged domain and inspect supporting dashboards; validate thresholds and causes before changing policy.')
    else:
        data=module(topic);tables=data['tables'];selected=tables[0]['rows'];title=tables[0]['title']
        if topic=='customers':selected=sorted(selected,key=lambda r:-(r.get('observed_clv') or 0));result['answer']='Customers are ranked by observed cumulative gross contribution (CLV proxy). Period revenue and purchase frequency are shown alongside it; this is not predicted lifetime value.'
        elif topic=='marketing':
            import pandas as pd
            campaigns=pd.DataFrame(tables[0]['rows']);channels=campaigns.groupby('channel')[['spend','attributed_revenue','attributed_cost']].sum().reset_index();channels['roi_percent']=channels.apply(lambda r:(r.attributed_revenue-r.attributed_cost-r.spend)/r.spend*100 if r.spend else None,axis=1)
            selected=rows(channels.sort_values('roi_percent',ascending=False,na_position='last'));title='Channel contribution ROI';result['answer']='Channels are ranked by contribution ROI: (attributed revenue − attributed COGS − spend) / spend. This measures attribution, not causal incremental lift.'
        elif topic=='supply-chain':selected=sorted(selected,key=lambda r:r.get('supplier_score',100));result['answer']='Suppliers are ranked from lowest observed score. The score weights delivery 60%, accepted-unit quality 25%, and lead time 15%; review reliability and lead-time evidence before switching.'
        elif topic=='sales':selected=sorted(selected,key=lambda r:-(r.get('profit') if 'profit' in question.lower() else r.get('revenue') or 0));result['answer']='Products are ranked by '+('gross profit' if 'profit' in question.lower() else 'revenue')+' in the selected period. Compare units, cost and gross contribution before calling a product successful.'
        elif topic=='operations':selected=tables[1]['rows'];title=tables[1]['title'];selected=sorted(selected,key=lambda r:r.get('stock',0));result['answer']='Inventory positions with the lowest recorded stock are shown first. Review demand and replenishment lead times before changing reorder policies.'
        else:result['answer']=f'The {topic.replace("-"," ")} dashboard provides these recorded performance metrics for {a} to {b}.'
        supporting(title,selected,10)
        if selected:evidence('Leading records: '+', '.join(str(next((r[k] for k in ['customer','product','supplier','channel','name'] if k in r),'See supporting row')) for r in selected[:3]),title+' from database analytics')
        for m in data['kpis'][:4]:evidence(f"{m['label']}: {fmt(m['value'])} {m['format']}. {m.get('note','')}",topic+' analytics')
        action({'customers':'Review the top contributors and their purchase history before proposing retention offers.','marketing':'Review attribution quality and marginal returns before reallocating channel budgets.','supply-chain':'Review low-scoring suppliers with procurement and verify alternatives, quotes and product compatibility.','operations':'Review low-stock SKUs against demand and supplier lead times.','hr':'Investigate department-level attendance, workload and training gaps with HR; do not automate individual employment decisions.','strategy':'Validate strategic targets and recorded initiatives with their owners.'}.get(topic,'Investigate the strongest and weakest contributors in the linked dashboard before changing budgets or targets.'))
    result['limitations']=list(dict.fromkeys(result['limitations']))
    return result
