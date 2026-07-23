with open('C:/project/DeskNotes/Public/frontend/index.html', 'rb') as f:
    raw = f.read()

# Fix knowledge table columns
old = b'<th style="width:20%;min-width:80px">\xe5\x88\x9b\xe5\xbb\xba\xe6\x97\xb6\xe9\x97\xb4</th><th style="width:20%;min-width:80px">\xe6\x9b\xb4\xe6\x96\xb0\xe6\x97\xb6\xe9\x97\xb4</th><th style="width:16%;min-width:120px">\xe6\x93\x8d\xe4\xbd\x9c / \xe5\xaf\xbc\xe5\x87\xba</th>'
new = b'<th style="width:15%;min-width:60px">\xe5\x88\x9b\xe5\xbb\xba\xe6\x97\xb6\xe9\x97\xb4</th><th style="width:15%;min-width:60px">\xe6\x9b\xb4\xe6\x96\xb0\xe6\x97\xb6\xe9\x97\xb4</th><th style="width:25%;min-width:220px">\xe6\x93\x8d\xe4\xbd\x9c / \xe5\xaf\xbc\xe5\x87\xba</th>'

if old in raw:
    raw = raw.replace(old, new)
    print('Fixed table columns')
else:
    print('Pattern NOT found')
    idx = raw.find(b'\xe6\x93\x8d\xe4\xbd\x9c / \xe5\xaf\xbc\xe5\x87\xba')
    if idx >= 0:
        print(repr(raw[idx-100:idx+20]))

with open('C:/project/DeskNotes/Public/frontend/index.html', 'wb') as f:
    f.write(raw)
print('Done')
