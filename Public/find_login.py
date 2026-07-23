import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with open('C:/project/DeskNotes/Local/frontend/index.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Find login screen HTML
idx = content.find('id="loginScreen"')
if idx >= 0:
    # Find the start of the login screen div
    start = content.rfind('<div', 0, idx)
    if start >= 0:
        # Find the matching closing div
        depth = 1
        pos = content.find('>', start) + 1
        while depth > 0 and pos < len(content):
            if content[pos:pos+4] == '<!--':
                pos2 = content.find('-->', pos)
                pos = pos2 + 3 if pos2 >= 0 else pos + 1
            elif content[pos:pos+6] == '<div c' or content[pos:pos+4] == '<div':
                depth += 1
                pos += 1
            elif content[pos:pos+6] == '</div>':
                depth -= 1
                pos += 6
            else:
                pos += 1
        end = pos
        login_html = content[start:end]
        print(f'Login screen HTML found at {start} to {end} ({end-start} bytes)')
        print(f'First 80: {login_html[:80]}')
        print(f'Last 80: {login_html[-80:]}')
    else:
        print('Could not find login screen start')
else:
    print('Login screen not found')
