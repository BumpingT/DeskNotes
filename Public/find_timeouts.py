import sys, re
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with open('C:/project/DeskNotes/Public/frontend/index.html', 'rb') as f:
    c = f.read()

matches = list(re.finditer(b'setTimeout', c))
print(f'Found {len(matches)} setTimeout calls:')
for m in matches:
    start = max(0, m.start()-30)
    end = min(len(c), m.end()+80)
    ctx = c[start:end]
    text = ctx.decode('utf-8', errors='replace')
    # Only show relevant ones (not calendar/render helpers)
    if b'load' in ctx or b'login' in ctx or b'auto' in ctx or b'init' in ctx or b'splash' in ctx:
        print(f'  pos {m.start()}: ...{text}...')
        print()

print()
print('--- All setTimeout locations ---')
for m in matches:
    start = max(0, m.start()-20)
    end = min(len(c), m.end()+80)
    ctx = c[start:end]
    print(f'  {m.start()}: {ctx.decode("utf-8", errors="replace")[:100]}')
