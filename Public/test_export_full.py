import sys, json, urllib.request
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# Login
data = json.dumps({'username': 'bumping', 'password': '1029384756'}).encode()
req = urllib.request.Request('http://192.168.0.215:8765/api/auth/login', data=data, headers={'Content-Type': 'application/json'})
r = urllib.request.urlopen(req, timeout=5)
login = json.loads(r.read())
token = login.get('token', '')
print('1. Login OK, token:', token[:20])

# List knowledge docs
req2 = urllib.request.Request('http://192.168.0.215:8765/api/knowledge', headers={'Authorization': 'Bearer '+token})
r2 = urllib.request.urlopen(req2, timeout=5)
docs = json.loads(r2.read())
print(f'2. Found {len(docs)} docs')
if not docs:
    # Create a test doc
    create = json.dumps({'title': 'Test Export', 'content': 'Hello World', 'file_format': 'txt'}).encode()
    req_c = urllib.request.Request('http://192.168.0.215:8765/api/knowledge', data=create, headers={'Authorization': 'Bearer '+token, 'Content-Type': 'application/json'})
    rc = urllib.request.urlopen(req_c, timeout=5)
    doc = json.loads(rc.read())
    doc_id = doc.get('id')
    print(f'3. Created test doc: {doc_id}')
else:
    doc_id = docs[0]['id']
    print(f'3. Using doc: {doc_id}')

# Export as txt
req3 = urllib.request.Request(f'http://192.168.0.215:8765/api/knowledge/{doc_id}/export?format=txt', headers={'Authorization': 'Bearer '+token})
try:
    r3 = urllib.request.urlopen(req3, timeout=5)
    export = json.loads(r3.read())
    print(f'4. Export result: success={export.get("success")}')
    print(f'   filename={export.get("filename")}')
    print(f'   content length={len(export.get("content",""))}')
except urllib.error.HTTPError as e:
    print(f'4. Export FAILED: HTTP {e.code} {e.read().decode()[:200]}')
except Exception as e:
    print(f'4. Export FAILED: {e}')
