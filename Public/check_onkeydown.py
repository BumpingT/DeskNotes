import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with open('C:/project/DeskNotes/Public/frontend/admin.html', 'rb') as f:
    content = f.read()

# Find onkeydown
idx = content.find(b'onkeydown')
# Find the > that closes this input tag
end = content.find(b'>', idx)
# Include the >
if end >= 0:
    end += 1
    line = content[idx:end]
    print('onkeydown line:', line)
    print()
    print('Bytes:')
    for i, b in enumerate(line):
        c = chr(b) if 32 <= b < 127 else f'[{b}]'
        print(f'  {i}: 0x{b:02x} = {c}')

print()
# Also check the <script> tag content has no weird characters
script_start = content.find(b'<script>')
script_end = content.find(b'</script>')
js = content[script_start+8:script_end]

# Count occurrences
print(f'Script section: {len(js)} bytes')
print(f'?? count: {js.count(b"??")}')
print(f'=== count: {js.count(b"===")}')
