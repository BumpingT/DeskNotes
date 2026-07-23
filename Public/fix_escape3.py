import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with open('C:/project/DeskNotes/Public/frontend/admin.html', 'rb') as f:
    content = f.read()

# Find line 487
start = 0
for i in range(486):
    start = content.find(b'\n', start) + 1
end = content.find(b'\n', start)
old_line = content[start:end]

# OLD bytes: === 'Enter'  (0x3d 0x3d 0x3d 0x27 ...)
# OLD bytes: Actually NO space: ==='Enter'  (0x3d 0x3d 0x3d 0x27 ...)
# NEW bytes: ===\'Enter\' (0x3d 0x3d 0x3d 0x5c 0x27 ...)

# In Python b"..." literal:
# \\ = one backslash (0x5c)
# '  = literal quote (0x27) - fine inside double quotes

old_enter = b"==='Enter')"
new_enter = b"===\\'Enter\\')"

print('Old pattern:', old_enter)
print('New pattern:', new_enter)
print('New pattern hex:', [hex(b) for b in new_enter])

if old_enter in old_line:
    new_line = old_line.replace(old_enter, new_enter)
    print('Enter fix applied')
else:
    print('Enter pattern not found - trying with space')
    old_enter2 = b"=== 'Enter')"
    if old_enter2 in old_line:
        new_line = old_line.replace(old_enter2, b"=== \\'Enter\\')")
        print('Enter fix (with space) applied')
    else:
        new_line = old_line
        print('Cannot find Enter pattern!')

# Also fix confirmBtn
old_btn = b"getElementById('confirmBtn')"
new_btn = b"getElementById(\\'confirmBtn\\')"
if old_btn in new_line:
    new_line = new_line.replace(old_btn, new_btn)
    print('confirmBtn fix applied')

# Verify
print()
idx = new_line.find(b'key==')
if idx >= 0:
    print('Verification bytes around key==:')
    for i in range(idx, min(len(new_line), idx+20)):
        b = new_line[i]
        c = chr(b) if 32 <= b < 127 else '?'
        print(f'  {i}: 0x{b:02x} ({c})')

if old_line != new_line:
    new_content = content[:start] + new_line + content[end:]
    with open('C:/project/DeskNotes/Public/frontend/admin.html', 'wb') as f:
        f.write(new_content)
    print(f'Written: {len(content)} -> {len(new_content)} bytes')
else:
    print('No changes made')
