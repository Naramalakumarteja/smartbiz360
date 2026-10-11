"""Historical-baseline scenario engine. Assumptions are not causal estimates."""
from datetime import date, datetime, timezone, timedelta
from math import ceil
import hashlib
import json
import numpy as np
import pandas as pd
from pydantic import BaseModel, Field, ConfigDict, model_validator
from typing import Literal
from sqlalchemy import select
from backend.app.db import Base
from backend.app import models as registered_models

VERSION='scenario-v1'
DAYS_PER_MONTH=365.25/12

class ScenarioRequest(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    name:str=Field(default='Management scenario',min_length=1,max_length=100)
    kind:Literal['price','marketing','supplier','inventory','workforce','custom']='price'
    start:date|None=None
    end:date|None=None
    months:int=Field(default=1,ge=1,le=12)
    product_id:int|None=Field(default=None,ge=1)
    category_id:int|None=Field(default=None,ge=1)
    campaign_id:int|None=Field(default=None,ge=1)
    channel:str|None=None
    supplier_id:int|None=Field(default=None,ge=1)
    department_id:int|None=Field(default=None,ge=1)
    price_change:float=Field(default=0,ge=-50,le=100)
    elasticity:float=Field(default=-1,ge=-5,le=0)
    demand_change:float=Field(default=0,ge=-90,le=200)
    budget_change:float=Field(default=0,ge=-100,le=300)
    marketing_response:float=Field(default=1,gt=0,le=2)
    purchase_cost_change:float=Field(default=0,ge=-50,le=200)
    logistics_change:float=Field(default=0,ge=-100,le=300)
    safety_stock:float|None=Field(default=None,ge=0,le=1e8)
    reorder_point:float|None=Field(default=None,ge=0,le=1e8)
    inventory_target:float|None=Field(default=None,ge=0,le=1e8)
    carrying_rate:float=Field(default=20,ge=0,le=100)
    hires:int=Field(default=0,ge=0,le=10000)
    exits:int=Field(default=0,ge=0,le=10000)
    salary_change:float=Field(default=0,ge=-50,le=200)
    productivity_change:float=Field(default=0,ge=-90,le=200)

    @model_validator(mode='after')
    def coherent(self):
        if self.start and self.end and self.start>self.end:raise ValueError('Start must not follow end')
        if self.product_id and self.category_id:raise ValueError('Choose product OR category')
        if self.campaign_id and self.channel:raise ValueError('Choose campaign OR channel')
        if self.kind=='supplier' and (not self.product_id or not self.supplier_id):raise ValueError('Supplier comparison requires a product and alternative supplier')
        if self.kind=='inventory' and not self.product_id:raise ValueError('Inventory policy requires a single product to avoid pooling non-substitutable stock')
        if any(getattr(self,k) is not None for k in ['safety_stock','reorder_point','inventory_target']) and not self.product_id:raise ValueError('Inventory policy changes require a single product')
        if self.supplier_id and not self.product_id:raise ValueError('Alternative supplier requires a single product')
        groups={'price':['price_change'],'marketing':['budget_change'],'supplier':['purchase_cost_change','logistics_change','supplier_id'],
                'inventory':['safety_stock','reorder_point','inventory_target'],'workforce':['hires','exits','salary_change','productivity_change']}
        if self.kind!='custom':
            for kind,fields in groups.items():
                if kind!=self.kind and any(getattr(self,f) not in [None,0] for f in fields):raise ValueError(f'{kind} changes require its scenario type or Custom')
            if self.demand_change:raise ValueError('Independent demand changes require Custom')
        return self


def frame(db,name):
    table=Base.metadata.tables[name]
    x=pd.DataFrame(db.execute(select(table).order_by(table.c.id)).mappings(),columns=table.c.keys())
    for c in ['date','month','ordered_date','received_date','dispatch_date','hire_date','exit_date']:
        if c in x:x[c]=pd.to_datetime(x[c])
    return x


def clean(x):
    if isinstance(x,dict):return {str(k):clean(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [clean(v) for v in x]
    if isinstance(x,(date,datetime,pd.Timestamp)):return x.isoformat()
    if isinstance(x,np.generic):return clean(x.item())
    if isinstance(x,float):return round(x,6) if np.isfinite(x) else None
    return x


def ratio(a,b,scale=100):return float(a)/float(b)*scale if b else None


def compare(key,label,baseline,scenario,unit='INR'):
    delta=None if baseline is None or scenario is None else scenario-baseline
    return dict(key=key,label=label,baseline=baseline,scenario=scenario,difference=delta,
        percentage_change=ratio(delta,abs(baseline)) if baseline and delta is not None else None,unit=unit)


def bounds(db,b):
    sales=frame(db,'sales')
    if sales.empty:raise ValueError('No historical sales available')
    end=pd.Timestamp(b.end or sales.date.max())
    start=pd.Timestamp(b.start or (end-pd.DateOffset(years=1)+timedelta(days=1)))
    if end>sales.date.max() or start<sales.date.min():raise ValueError('Choose a reference period within recorded sales history')
    days=(end-start).days+1
    if days<30:raise ValueError('Use at least 30 days of reference history')
    return start,end,days


def run(db,b:ScenarioRequest):
    start,end,days=bounds(db,b);scale=b.months*DAYS_PER_MONTH/days
    def during(x,column='date'):return x[(x[column]>=start)&(x[column]<=end)]
    def ensure(x,id,label):
        if id is not None and id not in set(x.id):raise ValueError(f'Unknown {label}')
    products=frame(db,'products');categories=frame(db,'categories');campaigns=frame(db,'marketing_campaigns');suppliers=frame(db,'suppliers');departments=frame(db,'departments')
    for data,id,label in [(products,b.product_id,'product'),(categories,b.category_id,'category'),(campaigns,b.campaign_id,'campaign'),(suppliers,b.supplier_id,'supplier'),(departments,b.department_id,'department')]:ensure(data,id,label)
    if b.channel and b.channel not in set(campaigns.channel):raise ValueError('Unknown marketing channel')
    orders=during(frame(db,'orders'));items=frame(db,'order_items').merge(orders[['id','date']],left_on='order_id',right_on='id',suffixes=('','_order'))
    items=items.merge(products[['id','category_id','supplier_id']],left_on='product_id',right_on='id',suffixes=('','_product'))
    items['revenue']=items.quantity*items.unit_price;items['cost']=items.quantity*items.unit_cost
    scope=items
    selected=products
    if b.product_id:selected=selected[selected.id==b.product_id]
    if b.category_id:selected=selected[selected.category_id==b.category_id]
    scope=scope[scope.product_id.isin(selected.id)]
    if scope.empty:raise ValueError('No sales for the selected scope and reference period')
    q=float(scope.quantity.sum())*scale;r=float(scope.revenue.sum())*scale;c=float(scope.cost.sum())*scale
    revenue=float(items.revenue.sum())*scale;cost=float(items.cost.sum())*scale
    expenses=float(during(frame(db,'expenses')).amount.sum())*scale
    unit_cost=c/q;unit_price=r/q
    assumptions=[];risks=[]
    def note(name,value,source):assumptions.append({'assumption':name,'value':value,'source':source})
    note('Projection basis',f'{b.months} months × {DAYS_PER_MONTH} days / {days} reference days','Historical daily run rate, not a forecast or seasonality model')
    note('Currency','INR, excluding tax','Project accounting policy')
    price_on=b.kind in ['price','custom'];market_on=b.kind in ['marketing','custom'];supplier_on=b.kind in ['supplier','custom'];inventory_on=b.kind in ['inventory','custom'];work_on=b.kind in ['workforce','custom']
    p=1+b.price_change/100 if price_on else 1
    d=(p**b.elasticity)*(1+b.demand_change/100) if price_on else 1
    note('Price elasticity',b.elasticity if price_on else 'Inactive','Editable assumption; historical prices do not identify causal elasticity')
    note('Independent demand change (%)',b.demand_change if b.kind=='custom' else 0,'User assumption, applied multiplicatively with price response')
    if abs(b.price_change)>20 or abs(b.demand_change)>50:risks.append({'level':'High','indicator':'Large demand extrapolation','detail':'Price/demand changes extend well beyond small local comparisons.'})
    # Campaign scope is separate from product scope. Interactions are allocated by
    # recorded campaign-attributed line items to avoid double-counting.
    ids=set(campaigns[campaigns.id==b.campaign_id].id if b.campaign_id else campaigns[campaigns.channel==b.channel].id if b.channel else campaigns.id)
    digital=during(frame(db,'digital_campaign_metrics'));digital=digital[digital.campaign_id.isin(ids)]
    leads=frame(db,'campaign_leads').merge(digital[['id']],left_on='metric_id',right_on='id')
    spend=float(digital.spend_cents.sum())/100*scale;lead_count=float(leads.leads.sum())*scale;conversions=float(digital.conversions.sum())*scale
    sales=during(frame(db,'sales'));attributed=set(sales[sales.campaign_id.isin(ids)].order_id)
    marketed=items[items.order_id.isin(attributed)];selected_marketed=scope[scope.order_id.isin(attributed)]
    mr=float(marketed.revenue.sum())*scale;mc=float(marketed.cost.sum())*scale
    sr=float(selected_marketed.revenue.sum())*scale;sc=float(selected_marketed.cost.sum())*scale;sq=float(selected_marketed.quantity.sum())*scale
    budget=1+b.budget_change/100 if market_on else 1
    response=budget**b.marketing_response if market_on else 1
    if market_on and spend<=0:raise ValueError('Selected campaign/channel has no observed spend in the reference period')
    note('Marketing response exponent',b.marketing_response if market_on else 'Inactive','Editable response assumption; 1 means proportional response, below 1 means diminishing response')
    note('Lead → conversion rate (%)',ratio(conversions,lead_count),'Observed selected campaign daily metrics; held constant')
    nq=(q+sq*(response-1))*d
    nr=(r+sr*(response-1))*p*d
    cost_multiplier=1+b.purchase_cost_change/100 if supplier_on else 1
    nc=(c+sc*(response-1))*d*cost_multiplier
    projected_revenue=revenue+(nr-r)+(mr-sr)*(response-1)
    projected_cost=cost+(nc-c)+(mc-sc)*(response-1)
    # Actual supplier observations; quoted alternative-product prices are absent.
    receipts=during(frame(db,'purchase_receipts'),'received_date')
    perf=during(frame(db,'supplier_performance'),'month')
    def supplier_stats(supplier_ids):
        rows=receipts[receipts.supplier_id.isin(supplier_ids)]
        quality=perf[perf.supplier_id.isin(supplier_ids)]
        return {'lead_days':float((rows.received_date-rows.ordered_date).dt.days.mean()) if len(rows) else None,
                'reliability':ratio(rows.on_time.sum(),len(rows)),
                'quality':ratio(quality.received_units.sum()-quality.defect_units.sum(),quality.received_units.sum()),
                'deliveries':len(rows)}
    baseline_supplier=supplier_stats(set(selected.supplier_id));alternative=supplier_stats({b.supplier_id}) if supplier_on and b.supplier_id else baseline_supplier
    if baseline_supplier['lead_days'] is None:raise ValueError('No observed supplier receipts for this scope in the reference period')
    if alternative['lead_days'] is None:raise ValueError('Alternative supplier has no observed receipts in this reference period')
    note('Alternative purchase-cost change (%)',b.purchase_cost_change if supplier_on else 0,'User quote assumption relative to observed sold-unit cost; no alternative-product quote is recorded')
    note('Supplier compatibility','Unverified' if b.supplier_id else 'Current supplier mix','Alternative qualification/capacity must be validated separately')
    # Cost is a historical fulfillment-logistics proxy, not an invented inbound quote.
    logistics=during(frame(db,'logistics'),'dispatch_date')
    freight_per_unit=float(logistics.cost_cents.sum())/100/max(float(items.quantity.sum()),1)
    base_freight=q*freight_per_unit;new_freight=nq*freight_per_unit*(1+b.logistics_change/100 if supplier_on else 1)
    freight_delta=new_freight-base_freight
    other_quantity=float(marketed.quantity.sum())*scale-sq
    freight_delta+=other_quantity*(response-1)*freight_per_unit
    note('Logistics per sold unit',freight_per_unit,'Observed company fulfillment cost / sold units; proxy held proportional to units; not an inbound supplier quote')
    # Inventory snapshot reconstructs movements at the chosen as-of date.
    movements=frame(db,'inventory_movements');movements=movements[(movements.date<=end)&movements.product_id.isin(selected.id)]
    stock=float(movements.quantity_delta.sum())
    inv=frame(db,'inventory');base_reorder=float(inv[inv.product_id.isin(selected.id)].reorder_point.sum())
    daily=scope.groupby('date').quantity.sum().reindex(pd.date_range(start,end),fill_value=0).astype(float)
    daily_mean=float(daily.mean());lead=baseline_supplier['lead_days']
    base_safety=max(0,base_reorder-daily_mean*lead);base_target=max(stock,base_reorder)
    safety=b.safety_stock if inventory_on and b.safety_stock is not None else base_safety
    reorder=b.reorder_point if inventory_on and b.reorder_point is not None else base_reorder
    target=b.inventory_target if inventory_on and b.inventory_target is not None else base_target
    if not target>=reorder>=safety:raise ValueError('Inventory target must be ≥ reorder point ≥ safety stock')
    def service(level,lead_days,factor):
        window=max(1,ceil(lead_days));observed=daily.rolling(window).sum().dropna()*factor
        if observed.empty:return None
        return float((observed<=level).mean()*100)
    base_service=service(min(base_reorder,base_target),lead,1)
    new_service=service(min(reorder,target),alternative['lead_days'],nq/q)
    base_average=(base_safety+base_target)/2;new_average=(safety+target)/2
    base_holding=base_average*unit_cost*b.carrying_rate/100*b.months/12
    new_holding=new_average*unit_cost*cost_multiplier*b.carrying_rate/100*b.months/12
    holding_delta=new_holding-base_holding
    note('Safety stock baseline',base_safety,'Inferred max(0, recorded reorder point − mean daily demand × observed lead days); not a recorded policy')
    note('Target inventory baseline',base_target,'Proxy max(current as-of stock, recorded reorder point); future receipts are not assumed')
    note('Annual carrying charge (%)',b.carrying_rate,'User economic-cost assumption; only its incremental change adjusts profit, avoiding a second baseline expense charge')
    note('Inventory policy mechanics','Average stock=(safety+target)/2; trigger=reorder point','Safety changes holding cost. Lead-time service is controlled by reorder point/target, so safety alone need not improve service.')
    note('Service / stock-out measure','Share of historical rolling lead-time demand windows covered by the policy','Empirical scenario diagnostic; not a calibrated future probability. Supplier mean lead time and proportional demand are assumed.')
    # Current active workforce at the reference end. Hiring is immediate.
    employment=frame(db,'employee_employment').merge(frame(db,'employees')[['id','department_id']],left_on='employee_id',right_on='id',suffixes=('','_employee'))
    active=employment[(employment.hire_date<=end)&(employment.exit_date.isna()|(employment.exit_date>end))]
    if b.department_id:active=active[active.department_id==b.department_id]
    head=len(active);salary=float(active.monthly_salary_cents.mean())/100 if head else 0
    if work_on and head==0:raise ValueError('No active employees in the selected department at reference end')
    hires=b.hires if work_on else 0;exits=b.exits if work_on else 0
    if exits>head:raise ValueError('Exits cannot exceed the baseline active workforce')
    new_head=head+hires-exits
    base_pay=head*salary*b.months;new_pay=new_head*salary*(1+b.salary_change/100 if work_on else 1)*b.months
    performance=during(frame(db,'employee_performance'),'month');performance=performance[performance.employee_id.isin(active.employee_id)]
    # Employee-month observations avoid inflating capacity by repeatedly counting headcount.
    goals_per_person=float(performance.goals_completed.mean()) if len(performance) else None
    goals=head*goals_per_person*b.months if goals_per_person is not None else None
    new_goals=new_head*goals_per_person*b.months*(1+b.productivity_change/100 if work_on else 1) if goals_per_person is not None else None
    note('Workforce salary baseline',salary,'Mean active contractual monthly salary from employment records; no benefits, severance, recruitment or ramp-up costs included')
    note('Capacity indicator','Completed goals per employee-month','Historical employee performance proxy, not manufacturing capacity; workforce capacity does not automatically create sales')
    op_delta=spend*(budget-1)+freight_delta+holding_delta+(new_pay-base_pay)
    projected_expenses=expenses+op_delta
    metrics=[compare('revenue','Company revenue',revenue,projected_revenue),compare('cost','Company cost of goods',cost,projected_cost),
        compare('expenses','Operating cost + incremental modeled charges',expenses,projected_expenses),
        compare('profit','Profit after modeled cost changes',revenue-cost-expenses,projected_revenue-projected_cost-projected_expenses),
        compare('selected_demand','Selected-scope demand',q,nq,'units'),compare('selected_revenue','Selected-scope revenue',r,nr),
        compare('selected_gross_profit','Selected-scope gross profit',r-c,nr-nc),compare('margin','Selected-scope gross margin',ratio(r-c,r),ratio(nr-nc,nr),'%'),
        compare('marketing_spend','Selected marketing spend',spend,spend*budget),compare('leads','Selected marketing leads',lead_count,lead_count*response,'leads'),
        compare('conversions','Selected marketing conversions',conversions,conversions*response,'conversions'),
        compare('marketing_revenue','Attributed revenue after price/demand interactions',mr,(mr-sr)*response+sr*response*p*d),
        compare('marketing_roi','Campaign contribution ROI',ratio(mr-mc-spend,spend),ratio((mr-sr)*response+sr*response*p*d-((mc-sc)*response+sc*response*d*cost_multiplier)-spend*budget,spend*budget),'%'),
        compare('purchase_unit_cost','Selected weighted unit purchase cost',unit_cost,unit_cost*cost_multiplier,'INR/unit'),
        compare('quality','Supplier accepted-unit quality',baseline_supplier['quality'],alternative['quality'],'%'),
        compare('lead_time','Supplier mean lead time',lead,alternative['lead_days'],'days'),
        compare('reliability','Supplier on-time delivery',baseline_supplier['reliability'],alternative['reliability'],'%'),
        compare('logistics','Selected-scope logistics proxy',base_freight,new_freight),
        compare('landed_margin','Selected margin after logistics proxy',ratio(r-c-base_freight,r),ratio(nr-nc-new_freight,nr),'%'),
        compare('safety','Safety stock policy',base_safety,safety,'units'),compare('reorder','Reorder point',base_reorder,reorder,'units'),
        compare('inventory','Inventory target',base_target,target,'units'),compare('inventory_value','Target inventory capital',base_target*unit_cost,target*unit_cost*cost_multiplier),
        compare('ending_stock','Ending stock without future receipts',max(0,stock-q),max(0,(target if inventory_on and b.inventory_target is not None else stock)-nq),'units'),compare('unfilled_units','Demand beyond stock without future receipts',max(0,q-stock),max(0,nq-(target if inventory_on and b.inventory_target is not None else stock)),'units'),compare('holding','Modeled carrying cost',base_holding,new_holding),compare('service','Empirical lead-time service level',base_service,new_service,'%'),
        compare('stockout','Historical lead-demand exceedance',100-base_service if base_service is not None else None,100-new_service if new_service is not None else None,'%'),
        compare('headcount','Department active headcount',head,new_head,'employees'),compare('workforce_cost','Projected workforce salary cost',base_pay,new_pay),
        compare('capacity','Department completed-goal capacity',goals,new_goals,'goals'),compare('productivity','Completed goals per employee-month',goals_per_person,goals_per_person*(1+b.productivity_change/100 if work_on else 1) if goals_per_person is not None else None,'goals')]
    if new_service is not None and new_service<95:risks.append({'level':'High' if new_service<80 else 'Medium','indicator':'Lead-time stock coverage','detail':f'{new_service:.1f}% of historical lead-demand windows covered; diagnostic thresholds 80% / 95%.'})
    if alternative['reliability'] is not None and alternative['reliability']<90:risks.append({'level':'Medium','indicator':'Supplier delivery reliability','detail':'Observed on-time rate is below the disclosed 90% management threshold.'})
    if b.supplier_id:risks.append({'level':'Review','indicator':'Supplier qualification / quote','detail':'Price adjustment is an assumption; product compatibility, inbound freight and capacity are unverified.'})
    if projected_revenue-projected_cost-projected_expenses<0:risks.append({'level':'High','indicator':'Negative modeled profit','detail':'Projected cost exceeds revenue under these assumptions.'})
    if work_on and (hires or exits):risks.append({'level':'Review','indicator':'Workforce transition','detail':'Immediate productivity is assumed. Hiring delays, ramp-up, benefits and separation costs are excluded.'})
    if market_on and abs(b.budget_change)>50:risks.append({'level':'Review','indicator':'Marketing extrapolation','detail':'Large changes rely on the chosen response exponent; observed conversion quality may not persist.'})
    if not risks:risks.append({'level':'Review','indicator':'Model uncertainty','detail':'No configured threshold breached; this does not mean the decision is risk-free.'})
    result={'engine_version':VERSION,'created_at':datetime.now(timezone.utc).isoformat(),'kind':b.kind,'name':b.name,
        'period':{'start':start.date().isoformat(),'end':end.date().isoformat(),'months':b.months,'reference_days':days},
        'scope':{'products':len(selected),'product_label':str(selected.iloc[0]['name']) if b.product_id else str(categories.set_index('id').loc[b.category_id,'name']) if b.category_id else 'All products',
                 'department':str(departments.set_index('id').loc[b.department_id,'name']) if b.department_id else 'All departments',
                 'baseline_suppliers':[str(v) for v in suppliers[suppliers.id.isin(selected.supplier_id)]['name']],
                 'alternative_supplier':str(suppliers.set_index('id').loc[b.supplier_id,'name']) if b.supplier_id else None},
        'metrics':metrics,'assumptions':assumptions,'risks':risks,'inputs':b.model_dump(mode='json'),
        'notes':['Scenario estimates based on historical relationships and explicit assumptions, not guaranteed real-world predictions.',
                 'Company totals include only incremental changes to selected scopes. Price response and selected campaign demand are multiplied before cost changes; overlapping effects are counted once.',
                 'Supplier quality and reliability are compared and flagged; they do not automatically create sales or cause defect-loss expenses.',
                 'Budget impacts use historical attributed sales, not incremental causal lift. Inventory capital is separate from profit; only incremental carrying charges enter modeled operating costs.',
                 'Unspecified product/category or campaign/channel means all. Workforce changes affect costs and capacity, not revenue without a separate custom demand assumption.',
                 'Aggregate product/category stock diagnostics pool units and may hide individual SKU shortages; policy changes require one product. Ending stock assumes no future receipts after the chosen starting target.',
                 'Percentage change is unavailable when baseline is zero. Percentage-valued metric differences are percentage points.']}
    result=clean(result)
    result['baseline_fingerprint']=hashlib.sha256(json.dumps({m['key']:m['baseline'] for m in result['metrics']},sort_keys=True).encode()).hexdigest()
    return result
