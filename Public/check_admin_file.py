import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with open('C:/project/DeskNotes/Public/frontend/admin.html', 'rb') as f:
    c = f.read()

print('File size:', len(c))
print('First 4 bytes hex:', c[:4].hex())
print('Has BOM:', c[:3] == b'\xef\xbb\xbf')

# Check onclick
if b'onclick=' in c:
    idx = c.find(b'onclick=')
    ctx = c[max(0,idx-20):idx+60]
    print('onclick context:', ctx)

# Check script loads correctly
script_start = c.find(b'<script>')
script_end = c.find(b'</script>')
js = c[script_start+8:script_end]
print('JS section size:', len(js), 'bytes')

# Check adminLogin definition
if b'adminLogin' in c:
    print('adminLogin function found in file')
else:
    print('adminLogin MISSING from file!')

# Check Enter key handler
if b'adminLogin()' in c:
    print('adminLogin() call found in file')
else:
    print('adminLogin() call MISSING')
