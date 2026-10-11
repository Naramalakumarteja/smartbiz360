from sqlalchemy import select, func
from sqlalchemy.exc import OperationalError
from backend.app.db import SessionLocal, get_db
from backend.app.main import app
from backend.app.models import OrderItem, Order, Expense
import pytest


def test_database_failure_returns_safe_service_error(client):
    class Unavailable:
        def execute(self, *args):
            raise OperationalError('private SQL', {}, Exception('private credential'))
    app.dependency_overrides[get_db] = lambda: Unavailable()
    try:
        response = client.get('/api/health')
        assert response.status_code == 503
        assert 'private' not in response.text
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_financial_metrics_reconcile_with_order_lines(client, auth):
    data = client.get('/api/business/sales/dashboard', headers=auth).json()
    kpis = {item['label']: item['value'] for item in data['kpis']}
    with SessionLocal() as db:
        revenue, cost = db.execute(select(func.sum(OrderItem.quantity * OrderItem.unit_price),
                                         func.sum(OrderItem.quantity * OrderItem.unit_cost))).one()
        expenses = db.scalar(select(func.sum(Expense.amount)))
        orders = db.scalar(select(func.count(Order.id)))
    summary = client.get('/api/dashboard', headers=auth).json()
    assert summary['revenue'] == pytest.approx(revenue, abs=.01)
    assert summary['gross_profit'] == pytest.approx(revenue-cost, abs=.01)
    assert summary['net_profit'] == pytest.approx(revenue-cost-expenses, abs=.01)
    assert summary['profit_margin'] == pytest.approx((revenue-cost-expenses)/revenue*100, abs=.01)
    aov = next(item['value'] for item in data['kpis'] if 'order value' in item['label'].lower())
    assert aov == pytest.approx(revenue/orders, abs=.01)


def test_marketing_and_supplier_ratio_reconciliation(client, auth):
    response = client.get('/api/business/marketing/dashboard', headers=auth).json()
    rows = [row for table in response['tables'] for row in table['rows']
            if 'attributed_cost' in row and 'contribution_roi_percent' in row]
    assert rows
    for row in rows:
        if row['spend']:
            assert row['roas'] == pytest.approx(row['attributed_revenue']/row['spend'], abs=.02)
            assert row['contribution_roi_percent'] == pytest.approx(
                (row['attributed_revenue']-row['attributed_cost']-row['spend'])/row['spend']*100, abs=.02)
    response = client.get('/api/business/supply-chain/dashboard', headers=auth).json()
    rows = [row for table in response['tables'] for row in table['rows'] if 'supplier_score' in row]
    assert rows
    for row in rows:
        expected = .6*row['on_time_percent']+.25*row['quality_percent']+.15*max(0,100-5*max(0,row['lead_days']-5))
        assert row['supplier_score'] == pytest.approx(expected, abs=.03)


def test_customer_acquisition_clv_attrition_and_turnover(client, auth):
    import pandas as pd
    from backend.app.db import Base
    with SessionLocal() as db:
        def frame(name):
            return pd.read_sql(select(Base.metadata.tables[name]), db.connection())
        sales, orders = frame('sales'), frame('orders')
        first = orders.sort_values(['date', 'id']).drop_duplicates('customer_id')
        acquired = sales[sales.order_id.isin(first.id) & sales.campaign_id.notna()].order_id.nunique()
        spend = frame('digital_campaign_metrics').spend_cents.sum()/100
        items = frame('order_items')
        gross = (items.quantity*(items.unit_price-items.unit_cost)).sum()
        customer_count = len(frame('customers'))
        employment = frame('employee_employment')
        hire, left = pd.to_datetime(employment.hire_date), pd.to_datetime(employment.exit_date)
        start, end = pd.Timestamp('2026-04-01'), pd.Timestamp('2026-06-30')
        opening = ((hire<=start)&(left.isna()|(left>=start))).sum()
        closing = ((hire<=end)&(left.isna()|(left>end))).sum()
        exits = ((left>=start)&(left<=end)).sum()
        movements, products = frame('inventory_movements'), frame('products')
        dated = pd.to_datetime(movements.date)
        def stock_value(day):
            stock = movements[dated<=day].groupby('product_id').quantity_delta.sum()
            return (stock*products.set_index('id').cost).sum()
        avg_stock = (stock_value(start-pd.Timedelta(days=1))+stock_value(end))/2
        order_dates = pd.to_datetime(orders.date)
        ids = orders[(order_dates>=start)&(order_dates<=end)].id
        period_items = items[items.order_id.isin(ids)]
        cogs = (period_items.quantity*period_items.unit_cost).sum()
    def kpis(module):
        return {x['label']: x['value'] for x in client.get('/api/business/'+module+'/dashboard', headers=auth).json()['kpis']}
    assert kpis('marketing')['CAC'] == pytest.approx(spend/acquired, abs=.01)
    assert kpis('customers')['Observed CLV'] == pytest.approx(gross/customer_count, abs=.01)
    executive = {x['key']:x['current'] for x in client.get('/api/executive', headers=auth).json()['kpis']}
    assert executive['attrition'] == pytest.approx(exits/((opening+closing)/2)*100, abs=.01)
    assert executive['turnover'] == pytest.approx(cogs/avg_stock, abs=.01)
