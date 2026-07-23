import http.client, json
conn = http.client.HTTPConnection('127.0.0.1', 8765, timeout=5)
data = json.dumps({'username':'bob','password':'123456'})
conn.request('POST', '/api/auth/login', data, {'Content-Type': 'application/json'})
r = conn.getresponse()
token = json.loads(r.read())['token']
print('Token OK')
headers = {'Authorization': 'Bearer '+token}
conn.request('GET', '/api/attachments?account_id=10', headers=headers)
r = conn.getresponse()
body = r.read()
print('Status:', r.status)
print('Body:', body.decode()[:500])
conn.close()
