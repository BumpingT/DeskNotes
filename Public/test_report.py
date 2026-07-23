import sys, json, urllib.request
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# Login
data = json.dumps({'username': 'bumping', 'password': '1029384756'}).encode()
req = urllib.request.Request('http://127.0.0.1:8765/api/auth/login', data=data, headers={'Content-Type': 'application/json'})
r = urllib.request.urlopen(req, timeout=5)
login = json.loads(r.read())
token = login.get('token', '')
print('Token:', token[:20]+'...')

# Daily report
req2 = urllib.request.Request('http://127.0.0.1:8765/api/reports?type=daily', headers={'Authorization': 'Bearer '+token})
r2 = urllib.request.urlopen(req2, timeout=5)
report = json.loads(r2.read())
print('=== 日报 ===')
print('时段:', report.get('period'))
print('总数:', report.get('total'))
print('已完成:', report.get('completed'))
print('待办列表条数:', len(report.get('todos', [])))

# Weekly report
req3 = urllib.request.Request('http://127.0.0.1:8765/api/reports?type=weekly', headers={'Authorization': 'Bearer '+token})
r3 = urllib.request.urlopen(req3, timeout=5)
report_w = json.loads(r3.read())
print()
print('=== 周报 ===')
print('时段:', report_w.get('period'))
print('总数:', report_w.get('total'))
print('已完成:', report_w.get('completed'))
print('待办列表条数:', len(report_w.get('todos', [])))

# List all todos for this user
req4 = urllib.request.Request('http://127.0.0.1:8765/api/todos', headers={'Authorization': 'Bearer '+token})
r4 = urllib.request.urlopen(req4, timeout=5)
todos = json.loads(r4.read())
print()
print('=== 用户所有待办 ===')
print('总待办数:', len(todos))
for t in todos[:5]:
    print(f'  [{t["id"]}] {t["title"]} completed={t["completed"]} created_at={t["created_at"]}')
