import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# Read the file as bytes to handle CRLF
with open('C:/project/DeskNotes/Local/frontend/index.html', 'rb') as f:
    raw = f.read()

old = b"await window.pywebview.api.save_text_file(result.content, result.filename, '\xe6\x96\x87\xe6\x9c\xac\xe6\x96\x87\xe4\xbb\xb6 (*.txt)', '*.txt')"
new = b"await window.pywebview.api.save_text_file(result.content, result.filename, '\xe6\x96\x87\xe6\x9c\xac\xe6\x96\x87\xe4\xbb\xb6', '.txt')"

if old in raw:
    raw = raw.replace(old, new)
    print('Fixed Local')
else:
    print('Pattern not found')
    # Debug
    idx = raw.find(b'save_text_file')
    if idx >= 0:
        print(repr(raw[idx:idx+120]))

with open('C:/project/DeskNotes/Local/frontend/index.html', 'wb') as f:
    f.write(raw)
print('Done')
