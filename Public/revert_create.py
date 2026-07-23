with open('C:/project/DeskNotes/Public/frontend/index.html', 'rb') as f:
    raw = f.read()

# Remove the temporary code from confirmCreateKnowledge
old = b"    const content = window._importedContent || '';\r\n    window._importedContent = null;\r\n    await window.pywebview.api.create_knowledge(JSON.stringify({title: title, parent_id: pid ? parseInt(pid) : null, tags: document.getElementById('knowledgeTags').value, is_folder: false, content: content}));\r\n    showToast('\xe2\x9c\x85 \xe6\x96\x87\xe6\xa1\xa3\xe5\x88\x9b\xe5\xbb\xba\xe6\x88\x90\xe5\x8a\x9f')"

new = b"    await window.pywebview.api.create_knowledge(JSON.stringify({title: title, parent_id: pid ? parseInt(pid) : null, tags: document.getElementById('knowledgeTags').value, is_folder: false}));\r\n    showToast('\xe2\x9c\x85 \xe6\x96\x87\xe6\xa1\xa3\xe5\x88\x9b\xe5\xbb\xba\xe6\x88\x90\xe5\x8a\x9f')"

if old in raw:
    raw = raw.replace(old, new)
    print('Reverted confirmCreateKnowledge')
else:
    print('Pattern NOT found')
    idx = raw.find(b'window._importedContent')
    if idx >= 0:
        print(repr(raw[idx-10:idx+150]))

with open('C:/project/DeskNotes/Public/frontend/index.html', 'wb') as f:
    f.write(raw)
