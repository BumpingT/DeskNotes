import sys, json, time, urllib.request, urllib.error, threading
sys.path.insert(0, '.')
import server.main as srv
PORT = 18783
BASE = 'http://localhost:%d' % PORT
t = threading.Thread(target=lambda: srv.run_server(port=PORT), daemon=True)
t.start()
time.sleep(3)

def api(method, path, data=None, token=''):
    url = BASE + path
    body = json.dumps(data).encode() if data else None
    h = {'Content-Type':'application/json'}
    if token: h['Authorization'] = 'Bearer ' + token
    req = urllib.request.Request(url, data=body, headers=h, method=method)
    try:
        r = urllib.request.urlopen(req, timeout=10)
        return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return json.loads(e.read())

r = api('POST', '/api/auth/register', {'username':'u1','password':'test1234','captcha':''})
print('Register:', r.get('success'))
token = r['token']

api('POST', '/api/accounts', {'platform':'GitHub','username':'dev','password':'p1'}, token)
api('POST', '/api/accounts', {'platform':'Aliyun','username':'admin','password':'p2'}, token)
print('Accounts created')

api('POST', '/api/todos', {'title':'Task A','description':'high priority','priority':2}, token)
api('POST', '/api/todos', {'title':'Task B','description':'medium','priority':1}, token)
api('POST', '/api/todos', {'title':'Task C','description':'low','priority':0}, token)
print('Todos created')

r = api('GET', '/api/reports?type=daily', token=token)
print('Daily report: total=%d done=%d rate=%s accounts=%d' % (
    r['total'], r['completed'], r['rate'], r['account_stats']['total']))

r = api('GET', '/api/reports?type=weekly', token=token)
print('Weekly report: total=%d' % r['total'])

r = api('GET', '/api/reports?type=monthly', token=token)
print('Monthly report: total=%d' % r['total'])

print('ALL PASSED')
