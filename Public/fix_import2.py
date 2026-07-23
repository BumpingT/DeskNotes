import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with open('C:/project/DeskNotes/Public/frontend/index.html', 'rb') as f:
    raw = f.read()

old_bytes = b"    const pid = document.getElementById('knowledgeParent').value;\r\n  try {\r\n    await window.pywebview.api.create_knowledge(JSON.stringify({title: title, parent_id: pid ? parseInt(pid) : null, tags: document.getElementById('knowledgeTags').value, is_folder: false}));\r\n    showToast('\xe2\x9c\x85 \xe6\x96\x87\xe6\xa1\xa3\xe5\x88\x9b\xe5\xbb\xba\xe6\x88\x90\xe5\x8a\x9f'); closeModal('knowledgeModal'); loadKnowledgeDocs(_knowledgeCurrentParent, document.getElementById('knowledgeSearch').value);"

new_bytes = b"    const pid = document.getElementById('knowledgeParent').value;\r\n    const content = window._importedContent || '';\r\n    window._importedContent = null;\r\n  try {\r\n    await window.pywebview.api.create_knowledge(JSON.stringify({title: title, parent_id: pid ? parseInt(pid) : null, tags: document.getElementById('knowledgeTags').value, is_folder: false, content: content}));\r\n    showToast('\xe2\x9c\x85 \xe6\x96\x87\xe6\xa1\xa3\xe5\x88\x9b\xe5\xbb\xba\xe6\x88\x90\xe5\x8a\x9f'); closeModal('knowledgeModal'); loadKnowledgeDocs(_knowledgeCurrentParent, document.getElementById('knowledgeSearch').value);"

if old_bytes in raw:
    raw = raw.replace(old_bytes, new_bytes)
    print('Updated')
else:
    print('Still not found')
    # Show exact bytes around the area
    idx = raw.find(b'pid ? parseInt(pid) : null, tags:')
    if idx >= 0:
        print(repr(raw[idx-30:idx+250]))

with open('C:/project/DeskNotes/Public/frontend/index.html', 'wb') as f:
    f.write(raw)
print('Done')
