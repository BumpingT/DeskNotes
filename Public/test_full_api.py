"""Full API test for DeskNotes Server"""
import sys, os, json, time, urllib.request, urllib.error, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import server.main as srv

PORT = 18782
BASE = f'http://localhost:{PORT}'

# Start server
t = threading.Thread(target=lambda: srv.run_server(port=PORT), daemon=True)
t.start()
time.sleep(3)

def api(method, path, data=None, token=''):
    url = BASE + path
    body = json.dumps(data).encode() if data else None
    h = {'Content-Type': 'application/json'}
    if token: h['Authorization'] = f'Bearer {token}'
    req = urllib.request.Request(url, data=body, headers=h, method=method)
    try:
        r = urllib.request.urlopen(req, timeout=10)
        return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return json.loads(e.read())
    except Exception as e:
        return {'error': str(e)}

# Test 1: Register
r = api('POST', '/api/auth/register', {'username':'report_test','password':'test1234','captcha':''})
assert r.get('success'), f'FAIL register: {r}'
token = r['token']
print(f'[OK] Register: {r["username"]}')

# Test 2: Create accounts
r = api('POST', '/api/accounts', {'platform':'GitHub','username':'dev1','password':'p1','note':'dev','tags':'code'}, token)
assert r.get('success'), f'FAIL create account: {r}'
r = api('POST', '/api/accounts', {'platform':'阿里云','username':'admin','password':'p2','note':'','tags':'cloud'}, token)
assert r.get('success'), f'FAIL create account2: {r}'
print('[OK] Accounts created')

# Test 3: Get accounts
r = api('GET', '/api/accounts', token=token)
assert isinstance(r, list) and len(r) == 2, f'FAIL get accounts: {r}'
print(f'[OK] Got {len(r)} accounts, attach_count present: {"attach_count" in r[0]}')

# Test 4: Create todos
r = api('POST', '/api/todos', {'title':'完成报告','description':'月度报告','priority':2}, token)
assert r.get('success'), f'FAIL create todo: {r}'
r = api('POST', '/api/todos', {'title':'备份数据','description':'','priority':1}, token)
assert r.get('success'), f'FAIL create todo2: {r}'
r = api('POST', '/api/todos', {'title':'清理缓存','description':'','priority':0}, token)
assert r.get('success'), f'FAIL create todo3: {r}'
print('[OK] Todos created')

# Test 5: Toggle one todo
r = api('DELETE', f'/api/todos/1/toggle', token=token)
assert r.get('success'), f'FAIL toggle: {r}'
print('[OK] Todo toggled')

# Test 6: Get todos
r = api('GET', '/api/todos', token=token)
assert isinstance(r, list) and len(r) == 3, f'FAIL get todos: {r}'
print(f'[OK] Got {len(r)} todos')

# Test 7: Daily report
r = api('GET', '/api/reports?type=daily', token=token)
assert r.get('total') == 3, f'FAIL daily report total: {r}'
assert r.get('completed') == 1, f'FAIL daily report completed: {r}'
assert r.get('account_stats', {}).get('total') == 2, f'FAIL report account_stats: {r}'
print(f'[OK] Daily report: total={r["total"]} done={r["completed"]} rate={r["rate"]}% accounts={r["account_stats"]["total"]}')

# Test 8: Weekly report
r = api('GET', '/api/reports?type=weekly', token=token)
assert r.get('total') == 3, f'FAIL weekly report: {r}'
print(f'[OK] Weekly report: total={r["total"]}')

# Test 9: Monthly report
r = api('GET', '/api/reports?type=monthly', token=token)
assert r.get('total') == 3, f'FAIL monthly report: {r}'
print(f'[OK] Monthly report: total={r["total"]}')

print()
print('=== ALL 9 TESTS PASSED ===')
