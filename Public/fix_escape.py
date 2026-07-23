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

# Show exact bytes around Enter
idx = old_line.find(b"'Enter'")
print('Bytes before fix:')
for i in range(max(0,idx-3), min(len(old_line), idx+10)):
    b = old_line[i]
    c = chr(b) if 32 <= b < 127 else '?'
    print(f'  {i}: 0x{b:02x} ({c})')

# Fix: replace 'Enter' with \'Enter\' (no space between === and ')
# Bytes: ==='Enter' → ===\'Enter\'
# In Python bytes literal with double quotes, \\ = one backslash
new_line = old_line.replace(
    b"=== 'Enter'",
    b"=== \\'Enter\\'"
)
new_line = new_line.replace(
    b"getElementById('confirmBtn')",
    b"getElementById(\\'confirmBtn\\')"
)

# Verify the fix
idx2 = new_line.find(b"'Enter'")
if idx2 >= 0:
    # Check if there's a backslash before
    bs_before = new_line[idx2-1] == 0x5c
    print(f'Backslash before Enter quote: {bs_before}')
    print('Bytes after fix:')
    for i in range(max(0,idx2-3), min(len(new_line), idx2+10)):
        b = new_line[i]
        c = chr(b) if 32 <= b < 127 else '?'
        print(f'  {i}: 0x{b:02x} ({c})')

if old_line == new_line:
    print('ERROR: Line unchanged - replace failed!')
else:
    # Apply the fix
    new_content = content[:start] + new_line + content[end:]
    with open('C:/project/DeskNotes/Public/frontend/admin.html', 'wb') as f:
        f.write(new_content)
    print(f'FIXED! File size: {len(content)} -> {len(new_content)} bytes')
