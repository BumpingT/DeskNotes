with open('C:/project/DeskNotes/Public/frontend/index.html', 'rb') as f:
    raw = f.read()
idx = raw.find(b'pid ? parseInt(pid) : null, tags:')
if idx >= 0:
    start = raw.rfind(b'\n', 0, idx) + 1
    end = raw.find(b'\n', idx)
    if end >= 0:
        line = raw[start:end]
        print('Line:', line)
    # Get more context
    ctx_start = raw.rfind(b'\n', 0, idx-50) + 1
    ctx_end = raw.find(b'\n', end + 1)
    print()
    print('Full context:')
    print(raw[ctx_start:ctx_end+1])
