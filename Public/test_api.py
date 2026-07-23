import urllib.request, json, os

BASE = 'http://127.0.0.1:8765'

# Health
r = urllib.request.urlopen(BASE + '/api/health', timeout=5)
print('Health:', json.loads(r.read()))

# Register
data = json.dumps({'username':'tester','password':'123456'}).encode()
req = urllib.request.Request(BASE + '/api/auth/register', data=data, method='POST')
req.add_header('Content-Type', 'application/json')
try:
    urllib.request.urlopen(req, timeout=5)
except:
    pass

# Login
req = urllib.request.Request(BASE + '/api/auth/login', data=data, method='POST')
req.add_header('Content-Type', 'application/json')
r = urllib.request.urlopen(req, timeout=5)
tok = json.loads(r.read())['token']
h = {'Authorization': 'Bearer ' + tok, 'Content-Type': 'application/json'}
print('Login OK')

# Create test data
req = urllib.request.Request(BASE + '/api/accounts', data=json.dumps({'platform':'GH','username':'t','password':'p'}).encode(), method='POST', headers=h)
urllib.request.urlopen(req, timeout=5)
for i in range(3):
    req = urllib.request.Request(BASE + '/api/todos', data=json.dumps({'title':'T'+str(i),'priority':1}).encode(), method='POST', headers=h)
    r = urllib.request.urlopen(req, timeout=5)
    tid = json.loads(r.read())['id']
req = urllib.request.Request(BASE + '/api/todos/'+str(tid)+'/toggle', method='DELETE', headers=h)
urllib.request.urlopen(req, timeout=5)
print('Test data created')

# Accounts
req = urllib.request.Request(BASE + '/api/accounts', headers=h)
r = urllib.request.urlopen(req, timeout=5)
accts = json.loads(r.read())
print('Accounts:', len(accts))

# Todos
req = urllib.request.Request(BASE + '/api/todos', headers=h)
r = urllib.request.urlopen(req, timeout=5)
todos = json.loads(r.read())
print('Todos:', len(todos))
for t in todos:
    print('  -', t['title'], 'completed:', t['completed'])

# REPORT
print()
print('=== REPORT ===')
req = urllib.request.Request(BASE + '/api/reports?type=weekly', headers=h)
r = urllib.request.urlopen(req, timeout=5)
rep = json.loads(r.read())
for k in ['total','completed','pending','rate','period']:
    print(' ', k + ':', rep.get(k))

# Check config files
for p in ['cloud_config.json', 'dist/cloud_config.json']:
    cfg = os.path.join(os.path.dirname(os.path.abspath(__file__)), p)
    print()
    print(p, '- exists:', os.path.exists(cfg))
    if os.path.exists(cfg):
        with open(cfg) as f:
            print(' ', json.load(f))

print()
print('ALL OK')
