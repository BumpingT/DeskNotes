import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# Check the fix
with open('C:/project/DeskNotes/Public/frontend/admin.html', 'rb') as f:
    lines = f.readlines()
line = lines[486]

print('Line 487 bytes around Enter:')
idx = line.find(b"'Enter'")
if idx >= 0:
    for i in range(max(0,idx-3), min(len(line), idx+10)):
        b = line[i]
        c = chr(b) if 32 <= b < 127 else '?'
        print(f'  {i}: 0x{b:02x} ({c})')
    print()
    # Check for backslash at idx-1 (should be before the ')
    if idx > 0 and line[idx-1] == 0x5c:
        print("BACKSLASH FOUND before 'Enter' - FIXED!")
    elif idx > 1 and line[idx-2] == 0x5c and line[idx-1] == 0x27:
        print("BACKSLASH at idx-2, quote at idx-1 - FIXED!")
    else:
        print("Still NOT ESCAPED!")
        print(f"Byte at idx-1: 0x{line[idx-1]:02x}")
        print(f"Byte at idx-2: 0x{line[idx-2]:02x}")

# Verify the server
import urllib.request
try:
    r = urllib.request.urlopen('http://127.0.0.1:8765/api/health', timeout=3)
    print('Server health:', r.read().decode()[:50])
    
    r2 = urllib.request.urlopen('http://127.0.0.1:8765/admin', timeout=5)
    html = r2.read().decode('utf-8')
    print('Admin page:', len(html), 'bytes')
    print('adminLogin:', 'adminLogin' in html)
    
    import json
    data = json.dumps({'password': 'admin123'})
    req = urllib.request.Request('http://127.0.0.1:8765/api/admin/login', data=data.encode(), headers={'Content-Type': 'application/json'})
    r3 = urllib.request.urlopen(req, timeout=5)
    login = json.loads(r3.read())
    print('Login token:', bool(login.get('token')))
except Exception as e:
    print('Error:', e)
