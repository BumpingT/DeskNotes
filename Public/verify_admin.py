import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import urllib.request, json

# Health check
r = urllib.request.urlopen('http://127.0.0.1:8765/api/health', timeout=3)
print('Server:', r.read().decode()[:50])

# Get admin page
r2 = urllib.request.urlopen('http://127.0.0.1:8765/admin', timeout=5)
html = r2.read().decode('utf-8')
print('Admin page:', len(html), 'bytes')
print('adminLogin defined:', 'function adminLogin' in html)

# Test login
data = json.dumps({'password': 'admin123'})
req = urllib.request.Request('http://127.0.0.1:8765/api/admin/login', data=data.encode(), headers={'Content-Type': 'application/json'})
r3 = urllib.request.urlopen(req, timeout=5)
login = json.loads(r3.read())
print('Login token:', 'token' in login)

# Check line 487 in the served HTML
lines = html.split('\n')
line487 = lines[486] if len(lines) > 486 else 'N/A'
print()
print('Line 487 snippet:')
# Find the onkeydown part
idx = line487.find('onkeydown')
if idx >= 0:
    print(line487[idx:idx+100])
    if "\\'Enter\\'" in line487:
        print('Enter quotes: ESCAPED correctly')
    elif "'Enter'" in line487:
        print('Enter quotes: UNESCAPED!')
    else:
        print('Enter pattern not found in expected form')
        # Show what's there
        idx2 = line487.find('key===')
        if idx2 >= 0:
            print('Around key===:', line487[idx2:idx2+30])
