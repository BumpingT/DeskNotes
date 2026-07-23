import sys, json, urllib.request
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# Login
data = json.dumps({'username': 'bumping', 'password': '1029384756'}).encode()
req = urllib.request.Request('http://127.0.0.1:8765/api/auth/login', data=data, headers={'Content-Type': 'application/json'})
r = urllib.request.urlopen(req, timeout=5)
login = json.loads(r.read())
token = login.get('token', '')

# First, create a test doc
create = json.dumps({'title': 'Export Test', 'content': 'Hello World', 'file_format': 'txt'}).encode()
req2 = urllib.request.Request('http://127.0.0.1:8765/api/knowledge', data=create, headers={'Authorization': 'Bearer '+token, 'Content-Type': 'application/json'})
r2 = urllib.request.urlopen(req2, timeout=5)
doc = json.loads(r2.read())
print('Created doc:', doc.get('id'))

# Now export as txt
req3 = urllib.request.Request('http://127.0.0.1:8765/api/knowledge/' + str(doc['id']) + '/export?format=txt', headers={'Authorization': 'Bearer '+token})
r3 = urllib.request.urlopen(req3, timeout=5)
export = json.loads(r3.read())
print('Export result:', json.dumps(export, ensure_ascii=False)[:100])
