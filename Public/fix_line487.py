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

print('Old line:', old_line[:200])

# Fix: add backslash before 'Enter' quotes and 'confirmBtn' quotes
new_line = old_line.replace(b"=== 'Enter'", b"=== \\'Enter\\'")
new_line = new_line.replace(b"getElementById('confirmBtn')", b"getElementById(\\'confirmBtn\\')")

print('New line:', new_line[:200])
print('Bytes fixed:', old_line != new_line)

# Apply the fix
new_content = content[:start] + new_line + content[end:]
with open('C:/project/DeskNotes/Public/frontend/admin.html', 'wb') as f:
    f.write(new_content)
print('File written:', len(new_content), 'bytes')
