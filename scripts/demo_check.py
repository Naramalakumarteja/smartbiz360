"""Live, non-destructive demo readiness check. Never prints passwords or tokens."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
import httpx
from dotenv import dotenv_values

MODULES = ['sales', 'customers', 'finance', 'hr', 'marketing', 'digital-marketing',
           'operations', 'supply-chain', 'strategy', 'leadership', 'knowledge', 'compliance']
ACCOUNTS = ['admin', 'executive', 'finance_manager', 'hr_manager', 'marketing_manager',
            'operations_manager', 'supply_chain_manager', 'analyst']


def check(base_url):
    root = Path(__file__).resolve().parents[1]
    password = dotenv_values(root / '.env').get('SEED_PASSWORD')
    if not password:
        raise RuntimeError('Configure SEED_PASSWORD in the private .env file')
    results = []
    with httpx.Client(base_url=base_url, timeout=180) as client:
        for account in ACCOUNTS:
            response = client.post('/api/auth/login', json={'email': account + '@nexora.demo', 'password': password})
            response.raise_for_status()
            session = response.json()
            results.append({'check': 'login:' + account, 'status': 'passed', 'role': session['role']})
            headers = {'Authorization': 'Bearer ' + session['access_token']}
            if account == 'admin':
                admin_headers = headers
            else:
                assert client.get('/api/admin/users', headers=headers).status_code == 403
        endpoints = ['/api/health', '/api/executive', '/api/predictive/dashboard',
                     '/api/scenario-lab/options', '/api/copilot/capabilities',
                     '/api/reporting/types', '/api/reporting', '/api/admin/overview',
                     '/api/admin/users', '/api/admin/roles', '/api/admin/audit?limit=5',
                     '/api/data/quality']
        endpoints += ['/api/business/' + module + '/dashboard' for module in MODULES]
        for endpoint in endpoints:
            response = client.get(endpoint, headers=admin_headers)
            response.raise_for_status()
            value = response.json()
            if endpoint == '/api/data/quality':
                assert value['passed'], value.get('failures')
            results.append({'check': endpoint, 'status': 'passed'})
        for endpoint, expected in [('/api/admin/users', 401), ('/api/executive', 401)]:
            assert client.get(endpoint).status_code == expected
        response = client.get('/api/business/sales/dashboard?start=2030-01-01&end=2030-01-31', headers=admin_headers)
        response.raise_for_status()
        assert client.post('/api/scenario-lab/preview', headers=admin_headers, json={'kind': 'invalid'}).status_code == 422
        summary = client.get('/api/dashboard', headers=admin_headers).json()
        results.append({'check': 'authentication, invalid inputs and empty period', 'status': 'passed'})
    return {'checked_at': datetime.now(timezone.utc).isoformat(), 'base_url': base_url,
            'checks': results, 'summary': {key: summary[key] for key in
            ['revenue', 'gross_profit', 'expenses', 'net_profit', 'profit_margin', 'orders', 'customers']},
            'limitations': ['HTTP/API checks do not verify browser rendering.',
                            'Login and denied-access audit records are created; no business records are changed.']}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--base-url', default='http://127.0.0.1:8000')
    parser.add_argument('--output', default='data/demo-readiness.json')
    args = parser.parse_args()
    report = check(args.base_url)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(f"Passed {len(report['checks'])} live checks. Report: {output}")


if __name__ == '__main__':
    main()
