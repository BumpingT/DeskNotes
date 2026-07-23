import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with open('C:/project/DeskNotes/Local/frontend/index.html', 'r', encoding='utf-8') as f:
    c = f.read()

# Remove logout button
old = '<button class="drag-btn" id="logoutBtn" onclick="doLogout()" title="退出登录" style="font-size:13px;padding:0 6px">🚪</button>\n      '
if old in c:
    c = c.replace(old, '')
    print('Logout button removed')
else:
    print('Logout button NOT found')

with open('C:/project/DeskNotes/Local/frontend/index.html', 'w', encoding='utf-8') as f:
    f.write(c)
print('Done:', len(c))
