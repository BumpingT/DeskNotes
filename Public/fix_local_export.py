import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with open('C:/project/DeskNotes/Local/frontend/index.html', 'r', encoding='utf-8') as f:
    c = f.read()

old = "await window.pywebview.api.save_text_file(result.content, result.filename, '文本文件 (*.txt)', '*.txt')"
new = "await window.pywebview.api.save_text_file(result.content, result.filename, '文本文件', '.txt')"

if old in c:
    c = c.replace(old, new)
    print('Fixed Local')
else:
    print('Pattern not found')

with open('C:/project/DeskNotes/Local/frontend/index.html', 'w', encoding='utf-8') as f:
    f.write(c)
