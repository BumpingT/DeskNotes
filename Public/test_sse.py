import urllib.request, json, urllib.parse
BASE = 'http://127.0.0.1:8765'

data = json.dumps({'password':'admin123'}).encode()
req = urllib.request.Request(BASE + '/api/admin/login', data=data, method='POST')
req.add_header('Content-Type', 'application/json')
r = urllib.request.urlopen(req, timeout=5)
tok = json.loads(r.read())['token']
print('Token:', repr(tok[:40]))

h = {'Authorization': 'Bearer '+tok}
req = urllib.request.Request(BASE + '/api/admin/stats', headers=h)
r = urllib.request.urlopen(req, timeout=5)
print('Stats via header: OK')

tok_enc = urllib.parse.quote(tok, safe='')
req = urllib.request.Request(BASE + '/api/admin/events?token=' + tok_enc)
try:
    r = urllib.request.urlopen(req, timeout=10)
    data = r.read(200)
    print('SSE via query: OK', data[:100])
except urllib.error.HTTPError as e:
    body = e.read().decode()
    print('SSE via query Error:', e.code, body[:100])
