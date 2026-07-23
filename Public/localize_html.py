import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with open('C:/project/DeskNotes/Local/frontend/index.html', 'r', encoding='utf-8') as f:
    c = f.read()

# 1. Remove login screen HTML
s = c.find('id="loginScreen"')
if s > 0:
    start = c.rfind('<div', 0, s)
    main_start = c.find('<div class="main-window"', start)
    if main_start > start:
        c = c[:start] + c[main_start:]
        print('1. Login screen HTML removed')
    else:
        print('1. main-window not found')
else:
    print('1. loginScreen not found')

# 2. Remove logout button from drag bar
c = c.replace(
    '<button class="drag-btn" id="logoutBtn" onclick="doLogout()" title="退出登录" style="font-size:13px;padding:0 6px">🚪</button>\n      ',
    ''
)
print('2. Logout button removed')

# 3. Replace initApp to skip remote mode check
old_init = '''  // Check remote mode FIRST — if remote, show login and skip loading data
  if (ss) ss.textContent = '\u68c0\u67e5\u6a21\u5f0f...';
  let isRemote = false;
  try {
    isRemote = await isRemoteMode();
  } catch (e) {
    console.error('Remote mode check error:', e);
  }
  if (isRemote) {
    hideSplash();
    return;  // Login screen handles data loading after auth
  }
  try {
    if (ss) ss.textContent = '\u52a0\u8f7d\u6570\u636e...';
    await loadAllData();
  } catch (e) {
    if (ss) ss.textContent = '\u6570\u636e\u52a0\u8f7d\u9519\u8bef: ' + e.message;
    console.error('Data load error:', e);
  }'''

new_init = '''  // Local mode: load data directly
  try {
    if (ss) ss.textContent = '\u52a0\u8f7d\u6570\u636e...';
    await loadAllData();
  } catch (e) {
    if (ss) ss.textContent = '\u6570\u636e\u52a0\u8f7d\u9519\u8bef: ' + e.message;
    console.error('Data load error:', e);
  }'''

if old_init in c:
    c = c.replace(old_init, new_init)
    print('3. initApp remote check removed')
else:
    print('3. initApp pattern NOT found')
    # Show what's around the area
    idx = c.find('检查模式')
    if idx >= 0:
        print(f'   Found near: {c[idx-50:idx+50]}')

# 4. Remove the shared modal since share is server-only
share_start = c.find('id="shareModal"')
if share_start > 0:
    start = c.rfind('<div', 0, share_start)
    # Find the closing div of the share modal (next KNOWLEDGE FOLDER MODAL or similar)
    next_marker = c.find('KNOWLEDGE FOLDER MODAL', start)
    if next_marker > start:
        share_html = c[start:next_marker]
        opens = share_html.count('<div')
        closes = share_html.count('</div>')
        # Remove the share modal block
        # Find the right end
        pos = start
        depth = 0
        in_tag = False
        while pos < len(c):
            if c[pos:pos+4] == '<!--':
                pos2 = c.find('-->', pos)
                pos = pos2 + 3 if pos2 >= 0 else pos + 1
            elif c[pos:pos+6] == '<' + 'div':
                depth += 1
                pos += 5
            elif c[pos:pos+6] == '<' + '/' + 'div>':
                depth -= 1
                if depth == 0:
                    pos += 6
                    break
                pos += 6
            else:
                pos += 1
        c = c[:start] + c[pos:]
        print(f'4. Share modal removed')

with open('C:/project/DeskNotes/Local/frontend/index.html', 'w', encoding='utf-8') as f:
    f.write(c)
print(f'Done: {len(c)} bytes')
