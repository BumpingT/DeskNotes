import sys, json, socket, urllib.request, urllib.parse
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

print("=== 1. 浏览器直接访问admin页面 ===")
r = urllib.request.urlopen('http://192.168.0.215:8765/admin', timeout=5)
html = r.read().decode('utf-8')
print(f"状态: {r.status}, 大小: {len(html)} 字节")

# 检查关键函数是否存在
for fn in ['adminLogin', 'loadData', 'api', 'startAdminEvents', 'renderAll']:
    found = fn in html
    print(f"  {'OK' if found else 'MISSING!'}: 函数 {fn}")

print()
print("=== 2. 模拟点击登录按钮 ===")
# 像浏览器一样POST登录
data = json.dumps({"password": "admin123"}).encode()
req = urllib.request.Request(
    'http://192.168.0.215:8765/api/admin/login',
    data=data,
    headers={'Content-Type': 'application/json'},
    method='POST'
)
try:
    resp = urllib.request.urlopen(req, timeout=5)
    resp_data = json.loads(resp.read())
    print(f"状态码: {resp.status}")
    print(f"响应: success={resp_data.get('success')}, 有token={bool(resp_data.get('token'))}")
    
    token = resp_data.get('token', '')
    print(f"Token前10位: {token[:10] if token else '无'}")
    
    print()
    print("=== 3. 登录后用token加载数据 ===")
    req2 = urllib.request.Request(
        'http://192.168.0.215:8765/api/admin/stats',
        headers={'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'}
    )
    resp2 = urllib.request.urlopen(req2, timeout=5)
    stats = json.loads(resp2.read())
    print(f"状态码: {resp2.status}")
    print(f"数据: {stats['stats']['total_users']}用户, {stats['stats']['total_accounts']}密码, {stats['stats']['total_todos']}待办")
    
except urllib.error.HTTPError as e:
    print(f"错误: HTTP {e.code} {e.read().decode()[:200]}")
except Exception as e:
    print(f"异常: {e}")
