import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with open('C:/project/DeskNotes/Public/frontend/index.html', 'rb') as f:
    raw = f.read()

# Find the pattern in raw bytes
old_bytes = b"    const pid = document.getElementById('knowledgeParent').value;\n  try {\n    await window.pywebview.api.create_knowledge(JSON.stringify({title: title, parent_id: pid ? parseInt(pid) : null, tags: document.getElementById('knowledgeTags').value, is_folder: false}));\n    showToast('\\xe2\\x9c\\x85 \\xe6\\x96\\x87\\xe6\\xa1\\xa3\\xe5\\x88\\x9b\\xe5\\xbb\\xba\\xe6\\x88\\x90\\xe5\\x8a\\x9f'); closeModal('knowledgeModal'); loadKnowledgeDocs(_knowledgeCurrentParent, document.getElementById('knowledgeSearch').value);"

new_bytes = b"    const pid = document.getElementById('knowledgeParent').value;\n    const content = window._importedContent || '';\n    window._importedContent = null;\n  try {\n    await window.pywebview.api.create_knowledge(JSON.stringify({title: title, parent_id: pid ? parseInt(pid) : null, tags: document.getElementById('knowledgeTags').value, is_folder: false, content: content}));\n    showToast('\\xe2\\x9c\\x85 \\xe6\\x96\\x87\\xe6\\xa1\\xa3\\xe5\\x88\\x9b\\xbb\\xba\\xe6\\x88\\x90\\xe5\\x8a\\x9f'); closeModal('knowledgeModal'); loadKnowledgeDocs(_knowledgeCurrentParent, document.getElementById('knowledgeSearch').value);"

if old_bytes in raw:
    raw = raw.replace(old_bytes, new_bytes)
    print('Updated')
else:
    print('Pattern not found')
    idx = raw.find(b'pid ? parseInt(pid) : null, tags:')
    if idx >= 0:
        print(raw[idx-30:idx+200])

with open('C:/project/DeskNotes/Public/frontend/index.html', 'wb') as f:
    f.write(raw)
print('Done')
