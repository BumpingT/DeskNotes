import urllib.request, json
BASE = 'http://127.0.0.1:8765'
data = json.dumps({'password':'admin123'}).encode()
req = urllib.request.Request(BASE + '/api/admin/login', data=data, method='POST')
req.add_header('Content-Type', 'application/json')
r = urllib.request.urlopen(req, timeout=5)
tok = json.loads(r.read())['token']
h = {'Authorization': 'Bearer '+tok}

# Get stats
req = urllib.request.Request(BASE + '/api/admin/stats', headers=h)
r = urllib.request.urlopen(req, timeout=5)
data = json.loads(r.read())
for u in data['users']:
    sac = u.get('shared_accounts', [])
    sto = u.get('shared_todos', [])
    if sac or sto:
        print(u['username'], 'shared_accounts:', len(sac), 'shared_todos:', len(sto))
        for s in sac: print('  acct:', s['platform'], 'from:', s.get('shared_by'))
        for s in sto: print('  todo:', s['title'], 'from:', s.get('shared_by'))

# Check user 13 detail
req = urllib.request.Request(BASE + '/api/admin/user/13/detail', headers=h)
r = urllib.request.urlopen(req, timeout=5)
d = json.loads(r.read())
sac = d.get('shared_accounts', [])
print('\nmulti_b shared:', len(sac))
for s in sac: print(' ', s['platform'], 'from:', s.get('shared_by'))
print('DONE')
