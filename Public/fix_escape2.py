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

print('Old bytes around ===:')
idx = old_line.find(b'===')
if idx >= 0:
    for i in range(idx, min(len(old_line), idx+10)):
        b = old_line[i]
        c = chr(b) if 32 <= b < 127 else '?'
        print(f'  byte {i}: 0x{b:02x} ({c})')

# Fix: replace 'Enter' with \'Enter\' (EXACT bytes, no added spaces)
# Old: ==='Enter')  (0x3d 0x3d 0x3d 0x27 0x45 0x6e 0x74 0x65 0x72 0x27 0x29)
# New: ===\'Enter\') (0x3d 0x3d 0x3d 0x5c 0x27 0x45 0x6e 0x74 0x65 0x72 0x5c 0x27 0x29)

old_pattern = b"==='Enter')"
new_pattern = b"=== \\'Enter\\')"

print(f'Old pattern bytes: {old_pattern}')
print(f'New pattern bytes: {new_pattern}')

if old_pattern in old_line:
    new_line = old_line.replace(old_pattern, new_pattern)
    print('Enter fix applied!')
else:
    print('Old pattern NOT found in line!')
    # Check if it's there with different format
    for variant in [b'=== "Enter"', b"=== `Enter`", b"=== 'Enter'"]:
        if variant in old_line:
            print(f'Found variant: {variant}')
    new_line = old_line

# Also fix getElementById('confirmBtn')
old_btn = b"getElementById('confirmBtn')"
new_btn = b"getElementById(\\'confirmBtn\\')"
if old_btn in new_line:
    new_line = new_line.replace(old_btn, new_btn)
    print('confirmBtn fix applied!')

# Verify
if 'Enter' in str(new_line):
    idx2 = new_line.find(b"'Enter'")
    if idx2 >= 0:
        print(f'Enter at byte {idx2}')
        print(f'Byte before: 0x{new_line[idx2-1]:02x}')
        if new_line[idx2-1] == 0x5c:
            print('ESCAPED - FIXED!')
        else:
            print('NOT ESCAPED - fix failed')
    else:
        # Check if pattern was replaced completely
        idx3 = new_line.find(b"Enter")
        if idx3 >= 0:
            print(f'Enter found at {idx3}')
            for i in range(max(0,idx3-4), min(len(new_line), idx3+8)):
                b = new_line[i]
                c = chr(b) if 32 <= b < 127 else '?'
                print(f'  {i}: 0x{b:02x} ({c})')

if old_line != new_line:
    new_content = content[:start] + new_line + content[end:]
    with open('C:/project/DeskNotes/Public/frontend/admin.html', 'wb') as f:
        f.write(new_content)
    print(f'File written: {len(content)} -> {len(new_content)} bytes')
else:
    print('Line unchanged - no fix applied')
