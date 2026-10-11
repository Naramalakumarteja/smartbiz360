"""Executive read model: explicit comparisons, transparent health rules and alert evidence."""
from datetime import date,timedelta
import calendar
import pandas as pd
from sqlalchemy import select,func
from analytics.modules import Facts,rows,clean,ratio
from backend.app.db import Base
from backend.app.models import Order

KPI=[('revenue','Revenue','money','sales'),('profit','Profit','money','finance'),('margin','Margin','percent','finance'),('orders','Orders','number','sales'),('customers','Customers','number','customers'),('retention','Retention','percent','customers'),('roi','Marketing ROI','percent','marketing'),('turnover','Inventory turnover','multiple','operations'),('attrition','Employee attrition','percent','hr')]
RULES=[('financial','Financial Health','margin',15,'Net margin / 15% target × 100, clipped to 0–100'),('customer','Customer Health','retention',100,'90-day returning-customer retention percentage'),('operational','Operational Health','availability',100,'Percentage of stock positions at or above recorded reorder point'),('workforce','Workforce Health','attrition',0,'100 − 5 × period attrition percentage, clipped to 0–100'),('marketing','Marketing Health','roi',100,'50 + contribution ROI / 2, clipped to 0–100; break-even scores 50'),('supply','Supply Chain Health','supplier_score',100,'Mean supplier score: 60% delivery + 25% accepted quality + 15% lead-time score')]

def change(current,previous):return ratio(current-previous,abs(previous)) if current is not None and previous is not None and previous!=0 else None

def score(metric,key):
    if metric is None:return None
    value=metric/15*100 if key=='financial' else 100-5*metric if key=='workforce' else 50+metric/2 if key=='marketing' else metric
    return round(max(0,min(100,value)),1)

class ExecutiveFacts:
    def __init__(self,db):self.db=db;self.base=Facts(db,None,None)
    def f(self,name):return self.base.f(name)
    def window(self,a,b):
        f=Facts(self.db,a,b);f.cache=self.base.cache;return f
    def stock(self,b):
        m=self.f('inventory_movements');m=m[pd.to_datetime(m.date)<=pd.Timestamp(b)]
        stock=m.groupby(['product_id','warehouse_id']).quantity_delta.sum().reset_index().rename(columns={'quantity_delta':'stock'})
        stock=self.f('inventory')[['product_id','warehouse_id','reorder_point']].merge(stock,how='left').fillna({'stock':0})
        p=self.f('products').set_index('id');stock['product']=stock.product_id.map(p.name);stock['value']=stock.stock*stock.product_id.map(p.cost)
        return stock
    def calculate(self,a,b):
        f=self.window(a,b);s=f.sales();expenses=f.period('expenses');rev=float(s.revenue.sum());cogs=float(s.cost.sum());opex=float(expenses.amount.sum());profit=rev-cogs-opex
        allorders=self.f('orders');dates=pd.to_datetime(allorders.date);before=allorders[dates<=pd.Timestamp(b)]
        recent=set(before[pd.to_datetime(before.date)>pd.Timestamp(b-timedelta(days=90))].customer_id)
        prior=set(before[(pd.to_datetime(before.date)>pd.Timestamp(b-timedelta(days=180)))&(pd.to_datetime(before.date)<=pd.Timestamp(b-timedelta(days=90)))].customer_id)
        last=before.groupby('customer_id').date.max();inactive=last[pd.to_datetime(last)<pd.Timestamp(b-timedelta(days=90))]
        e=self.f('employee_employment');hire=pd.to_datetime(e.hire_date);left=pd.to_datetime(e.exit_date)
        opening=((hire<=pd.Timestamp(a))&(left.isna()|(left>=pd.Timestamp(a)))).sum();closing=((hire<=pd.Timestamp(b))&(left.isna()|(left>pd.Timestamp(b)))).sum();exits=((left>=pd.Timestamp(a))&(left<=pd.Timestamp(b))).sum()
        digital=f.period('digital_campaign_metrics');spend=float(digital.spend_cents.sum())/100
        sales=f.period('sales');campaign_orders=set(sales[sales.campaign_id.notna()].order_id);attributed=s[s.order_id.isin(campaign_orders)]
        roi=ratio(float(attributed.profit.sum())-spend,spend)
        stock=self.stock(b);opening_stock=self.stock(a-timedelta(days=1));avg=(float(stock.value.sum())+float(opening_stock.value.sum()))/2
        receipts=f.period('purchase_receipts','received_date').copy();receipts['lead_days']=(pd.to_datetime(receipts.received_date)-pd.to_datetime(receipts.ordered_date)).dt.days
        suppliers=receipts.groupby('supplier_id').agg(deliveries=('id','count'),on_time=('on_time','sum'),units=('quantity','sum'),defects=('defect_units','sum'),lead_days=('lead_days','mean')).reset_index()
        suppliers['supplier']=suppliers.supplier_id.map(self.f('suppliers').set_index('id').name)
        suppliers['on_time_percent']=suppliers.on_time/suppliers.deliveries*100;suppliers['quality_percent']=(suppliers.units-suppliers.defects)/suppliers.units*100
        suppliers['score']=.6*suppliers.on_time_percent+.25*suppliers.quality_percent+.15*(100-5*(suppliers.lead_days-5).clip(lower=0)).clip(lower=0)
        budgets=f.period('budgets','month');budget=float(budgets.amount_cents.sum())/100
        values=dict(revenue=rev,profit=profit,margin=ratio(profit,rev),orders=int(s.order_id.nunique()),customers=int(s.customer_id.nunique()),retention=ratio(len(prior&recent),len(prior)) if pd.Timestamp(b-timedelta(days=179))>=dates.min() else None,roi=roi,turnover=ratio(cogs,avg,1),attrition=ratio(exits,(opening+closing)/2),availability=ratio((stock.stock>=stock.reorder_point).sum(),len(stock)),supplier_score=float(suppliers.score.mean()) if len(suppliers) else None,expenses=opex,cogs=cogs,budget=budget,stockouts=int((stock.stock<=0).sum()),low_stock=int((stock.stock<stock.reorder_point).sum()),inactive=int(len(inactive)),churn_percent=ratio(len(inactive),len(last)),on_time=ratio(receipts.on_time.sum(),len(receipts)))
        return values,dict(sales=s,suppliers=suppliers,stock=stock,inactive=inactive,spend=spend,budgets=budgets,expenses=expenses)

def build(db,start=None,end=None,horizon=6):
    first,last=db.execute(select(func.min(Order.date),func.max(Order.date))).one()
    if not last:raise ValueError('No sales history available')
    if bool(start)!=bool(end):raise ValueError('Supply both start and end dates')
    a=start or date(last.year,((last.month-1)//3)*3+1,1);b=end or last
    if a>b or a<first or b>last:raise ValueError(f'Choose dates within recorded history {first} to {last}')
    if a.day==1 and b.day==calendar.monthrange(b.year,b.month)[1]:
        count=(b.year-a.year)*12+b.month-a.month+1;index=a.year*12+a.month-1-count;pa=date(index//12,index%12+1,1);pb=a-timedelta(days=1)
    else:pb=a-timedelta(days=1);pa=pb-timedelta(days=(b-a).days)
    f=ExecutiveFacts(db);cur,detail=f.calculate(a,b);prev,_=f.calculate(pa,pb) if pa>=first else ({},None)
    # Trailing six calendar-month observations, independent of selected-period totals.
    monthly=[]
    for stamp in pd.date_range(max(pd.Timestamp(first),pd.Timestamp(b.replace(day=1))-pd.DateOffset(months=5)),b,freq='MS'):
        ma=stamp.date();mb=min(b,date(ma.year,ma.month,calendar.monthrange(ma.year,ma.month)[1]));v,_=f.calculate(ma,mb);monthly.append({'month':str(ma)[:7],**v})
    kpis=[dict(key=k,label=l,format=fmt,module=module,current=cur[k],previous=prev.get(k),change_percent=change(cur[k],prev.get(k)),trend=[{'month':r['month'],'value':r[k]} for r in monthly],note='90-day cohort retention at period end.' if k=='retention' else 'COGS / mean opening and closing inventory value; period turns, not annualized.' if k=='turnover' else 'Departures / average opening and closing headcount; period rate, not annualized.' if k=='attrition' else '(Attributed revenue − attributed COGS − spend) / spend; attribution is not causal lift.' if k=='roi' else 'Purchasing customers in the period.' if k=='customers' else '') for k,l,fmt,module in KPI]
    health=[]
    for key,label,metric,target,method in RULES:
        current=score(cur[metric],key);previous=score(prev.get(metric),key)
        health.append(dict(key=key,label=label,current=current,previous=previous,change=None if current is None or previous is None else round(current-previous,1),rule=method,metric=metric,observed=cur[metric],trend=[{'month':r['month'],'value':score(r[metric],key)} for r in monthly]))
    def overall(values):
        valid=[v for v in values if v is not None];return round(sum(valid)/len(valid),1) if valid else None
    health_score=overall([h['current'] for h in health]);health_previous=overall([h['previous'] for h in health])
    alerts=[]
    def alert(key,severity,title,evidence,module,action):alerts.append(dict(id=key,severity=severity,title=title,evidence=evidence,module=module,action=action,as_of=str(b)))
    rg=change(cur['revenue'],prev.get('revenue'));mg=None if cur['margin'] is None or prev.get('margin') is None else cur['margin']-prev['margin']
    if rg is not None and rg<0:alert('revenue','High' if rg<=-10 else 'Medium','Revenue declining',f'Revenue changed {rg:.2f}% versus the preceding period.','sales','Review category, channel and branch contributions.')
    if cur['profit']<0:alert('loss','Critical','Negative net profit',f'Pre-tax net profit INR {cur["profit"]:,.2f}.','finance','Review the P&L and cash obligations with Finance.')
    if mg is not None and mg<0:alert('margin','High' if mg<=-3 else 'Medium','Profit margin decreasing',f'Margin declined {abs(mg):.2f} percentage points.','finance','Investigate COGS and operating-expense changes.')
    if cur['churn_percent'] is not None and cur['churn_percent']>=20:alert('churn','High' if cur['churn_percent']>=40 else 'Medium','Customer inactivity',f'{cur["inactive"]} previous purchasers ({cur["churn_percent"]:.2f}%) have no purchase for over 90 days.','customers','Validate engagement and inactivity before retention outreach.')
    if cur['attrition'] is not None and cur['attrition']>=5:alert('attrition','High' if cur['attrition']>=10 else 'Medium','Elevated workforce attrition',f'Period attrition is {cur["attrition"]:.2f}%.','hr','Investigate aggregate workload, retention and exit feedback.')
    if cur['stockouts']:alert('stockout','Critical','Stock positions depleted',f'{cur["stockouts"]} product/warehouse positions have zero stock.','operations','Confirm demand and expedite prioritized replenishment.')
    elif cur['low_stock']:alert('stockout','High','Inventory below reorder points',f'{cur["low_stock"]} product/warehouse positions are below their recorded reorder points.','operations','Review replenishment lead times and stock allocation.')
    if cur['on_time'] is not None and cur['on_time']<90:alert('supplier','High' if cur['on_time']<80 else 'Medium','Supplier delivery delays',f'{cur["on_time"]:.2f}% of receipts arrived on time.','supply-chain','Review the weakest supplier scorecards and outstanding orders.')
    if cur['roi'] is not None and prev.get('roi') is not None and cur['roi']<prev['roi']:alert('marketing','High' if cur['roi']<0 else 'Medium','Marketing ROI decline',f'Contribution ROI moved from {prev["roi"]:.2f}% to {cur["roi"]:.2f}%.','marketing','Review channel-level spend and attribution before reallocating budget.')
    budget_actual=detail['expenses'].groupby('category').amount.sum().to_frame('actual').join(detail['budgets'].groupby('category').amount_cents.sum().div(100).rename('budget'),how='outer').fillna(0)
    over=budget_actual[budget_actual.actual>budget_actual.budget]
    if len(over):alert('budget','High' if float((over.actual-over.budget).sum())>cur['expenses']*.1 else 'Medium','Budget overspend',f'{len(over)} categories exceed budget by INR {float((over.actual-over.budget).sum()):,.2f} in total. Unbudgeted spend is included.','finance','Inspect category variances with budget owners.')
    contracts=f.f('contracts');due=contracts[(pd.to_datetime(contracts.end_date)>pd.Timestamp(b))&(pd.to_datetime(contracts.end_date)<=pd.Timestamp(b+timedelta(days=90)))]
    if len(due):
        soon=int((pd.to_datetime(due.end_date)<=pd.Timestamp(b+timedelta(days=30))).sum());alert('contracts','High' if soon else 'Low','Contract expiry window',f'{len(due)} contracts expire within 90 days of {b}; {soon} within 30 days.','compliance','Confirm renewal owners and terms; this is tracking, not legal advice.')
    rank={'Critical':0,'High':1,'Medium':2,'Low':3};alerts.sort(key=lambda x:(rank[x['severity']],x['id']))
    s=detail['sales'];products=s.groupby('product').agg(revenue=('revenue','sum'),gross_profit=('profit','sum'),units=('quantity','sum')).reset_index()
    customer=s.groupby('customer_id').agg(revenue=('revenue','sum'),orders=('order_id','nunique'),gross_contribution=('profit','sum')).reset_index();customer['customer']=customer.customer_id.map(f.f('customers').set_index('id').name)
    inactive=detail['inactive'].rename('last_purchase').reset_index();inactive['customer']=inactive.customer_id.map(f.f('customers').set_index('id').name);inactive['recency_days']=(pd.Timestamp(b)-pd.to_datetime(inactive.last_purchase)).dt.days
    campaigns=f.f('marketing_campaigns').set_index('id');sales=f.window(a,b).period('sales');mapped=s.merge(sales[['order_id','campaign_id']],on='order_id');mapped['channel']=mapped.campaign_id.map(campaigns.channel)
    channels=mapped.groupby('channel').agg(revenue=('revenue','sum'),cost=('cost','sum')).join(f.window(a,b).period('digital_campaign_metrics').assign(channel=lambda x:x.campaign_id.map(campaigns.channel)).groupby('channel').spend_cents.sum().div(100).rename('spend'),how='outer').fillna(0).reset_index()
    channels['roi_percent']=channels.apply(lambda r:ratio(r.revenue-r.cost-r.spend,r.spend),axis=1)
    perf=f.window(a,b).period('employee_performance','month');emps=f.f('employees').set_index('id');perf['department']=perf.employee_id.map(emps.department_id).map(f.f('departments').set_index('id').name)
    depts=perf.groupby('department').agg(performance=('score','mean'),observations=('id','count'),goals_completed=('goals_completed','sum')).reset_index()
    rankings=[{'key':key,'label':label,'module':module,'rows':rows(frame.head(5)),'basis':basis} for key,label,module,frame,basis in [('top_products','Top products','sales',products.sort_values('revenue',ascending=False),'Revenue descending'),('bottom_products','Bottom products','sales',products.sort_values('gross_profit'),'Gross contribution ascending; includes products sold in the period'),('top_customers','Top customers','customers',customer.sort_values('gross_contribution',ascending=False),'Period gross contribution descending'),('at_risk','At-risk customers','customers',inactive.sort_values('recency_days',ascending=False),'Previous purchasers inactive >90 days; not confirmed churn'),('best_suppliers','Best suppliers','supply-chain',detail['suppliers'].sort_values('score',ascending=False),'Observed supplier score descending'),('poor_suppliers','Poor suppliers','supply-chain',detail['suppliers'].sort_values('score'),'Observed supplier score ascending'),('channels','Best marketing channels','marketing',channels.sort_values('roi_percent',ascending=False,na_position='last'),'Contribution ROI descending; not causal lift'),('departments','Departments to investigate','hr',depts.sort_values('performance'),'Mean recorded performance ascending (1–5); relative ranking, not an employment decision')]]
    forecast={'available':False,'note':'No saved revenue model available.'};forecast_previous=None
    modeltable=Base.metadata.tables['ml_models'];models=db.execute(select(modeltable).where(modeltable.c.name=='revenue').order_by(modeltable.c.trained_at.desc(),modeltable.c.id.desc())).mappings().all()
    if models:
        latest=models[0];points=latest['predictions']['forecast'][:horizon];target=points[0]['month'] if points else None
        for old in models[1:]:
            match=next((x for x in old['predictions']['forecast'] if x['month']==target),None)
            if match:forecast_previous=match['forecast'];break
        forecast=dict(available=True,version=latest['version'],as_of=latest['metadata_json'].get('as_of') or latest['predictions']['history'][-1]['month'],history=latest['predictions']['history'][-6:],points=points,metrics=latest['metadata_json']['metrics'],notes=latest['metadata_json'].get('notes',[]),note='Latest saved model snapshot; independent of historical dashboard filters. Forecast bands are approximate, not guaranteed.')
    points=forecast.get('points',[]);fv=points[0]['forecast'] if points else None
    kpis.append(dict(key='forecast',label='Forecast',format='money',module='forecasting',current=fv,previous=forecast_previous,change_percent=change(fv,forecast_previous),trend=[{'month':p['month'],'value':p['forecast']} for p in points],note='Next forecast month '+(points[0]['month'] if points else '')+'. Previous = prior saved model estimate for the same target month; unavailable if no comparable version.'))
    insights=[]
    if prev:
        insights.append(f'Revenue changed {change(cur["revenue"],prev["revenue"]):.2f}% and operating expenses changed {change(cur["expenses"],prev["expenses"]):.2f}%.' if prev['revenue'] and prev['expenses'] else 'A percentage comparison is unavailable where the previous baseline is zero.')
        insights.append(f'Profit changed by INR {cur["profit"]-prev["profit"]:,.2f}: revenue contributed INR {cur["revenue"]-prev["revenue"]:,.2f}, COGS INR {prev["cogs"]-cur["cogs"]:,.2f}, and operating expenses INR {prev["expenses"]-cur["expenses"]:,.2f}. This is an accounting bridge, not a causal explanation.')
    else:insights.append('There is no complete preceding period in recorded history; comparison values are unavailable.')
    if len(products):insights.append(f'The leading product by revenue is {products.sort_values("revenue",ascending=False).iloc[0]["product"]}; inspect its contribution and inventory before scaling demand.')
    return clean(dict(period=dict(start=a,end=b,previous_start=pa,previous_end=pb,comparison_available=bool(prev),data_start=first,data_end=last),kpis=kpis,health=dict(score=health_score,previous=health_previous,coverage=sum(h['current'] is not None for h in health),domains=health,trend=[{'month':r['month'],'value':overall([score(r[m],k) for k,_,m,_,_ in RULES])} for r in monthly],positive=[h['label']+': '+str(h['current'])+'/100' for h in health if h['current'] is not None and h['current']>=70],negative=[h['label']+': '+str(h['current'])+'/100' for h in health if h['current'] is not None and h['current']<70]),alerts=alerts,insights=insights,rankings=rankings,forecast=forecast,trend=monthly,notes=['Health scores and alert thresholds are disclosed management heuristics, not predictive probabilities. Overall score is an equal-weight mean of available domains; missing domains are excluded and coverage is shown.','Trends show the last six calendar months through the selected end; partial latest months are included. Period metrics compare preceding matching calendar months, or equal days for partial periods.','Inventory is valued using recorded product cost and reconstructed movements. Turnover uses average opening/closing inventory, not daily average.','Retention requires 180 days of recorded history. It is the previous 90-day purchasing cohort returning in the most recent 90 days. Inactivity alerts use all earlier purchases through the as-of date.','Contract reminders are relative to the data as-of date, not today. Historical comparisons do not imply seasonally adjusted growth.','Thresholds: revenue decline 10%; margin decline 3 percentage points; inactivity 20%/40%; attrition 5%/10%; supplier on-time 90%/80%; budget overspend 10% of total expenses; contract window 30/90 days.','All data is synthetic. No automatic management decisions or legal conclusions.']))
