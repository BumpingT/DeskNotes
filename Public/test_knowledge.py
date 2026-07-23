import sys, json, urllib.request
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

data = json.dumps({'username': 'bumping', 'password': '1029384756'}).encode()
req = urllib.request.Request('http://127.0.0.1:8765/api/auth/login', data=data, headers={'Content-Type': 'application/json'})
r = urllib.request.urlopen(req, timeout=5)
login = json.loads(r.read())
token = login.get('token', '')
print('Token OK')

# 1. Create a root-level document
import random
title = 'Test Doc ' + str(random.randint(1000,9999))
create_data = json.dumps({'title': title, 'content': 'test content', 'file_format': 'txt'}).encode()
req2 = urllib.request.Request('http://127.0.0.1:8765/api/knowledge', data=create_data, headers={'Authorization': 'Bearer '+token, 'Content-Type': 'application/json'})
r2 = urllib.request.urlopen(req2, timeout=5)
create = json.loads(r2.read())
print('Create:', json.dumps(create, ensure_ascii=False))

# 2. List root-level docs
req3 = urllib.request.Request('http://127.0.0.1:8765/api/knowledge', headers={'Authorization': 'Bearer '+token})
r3 = urllib.request.urlopen(req3, timeout=5)
docs = json.loads(r3.read())
print()
print('Root-level docs:')
for d in docs:
    pid = d.get('parent_id')
    fmt = d.get('file_format', 'md')
    print(f'  [{d["id"]}] {d["title"]} (parent_id={pid}) format={fmt}')
