import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with open('C:/project/DeskNotes/Public/frontend/index.html', 'r', encoding='utf-8') as f:
    c = f.read()

# Update confirmCreateKnowledge to include imported content
old = '''    const pid = document.getElementById('knowledgeParent').value;
  try {
    await window.pywebview.api.create_knowledge(JSON.stringify({title: title, parent_id: pid ? parseInt(pid) : null, tags: document.getElementById('knowledgeTags').value, is_folder: false}));
    showToast('\u2705 \u6587\u6863\u521b\u5efa\u6210\u529f'); closeModal('knowledgeModal'); loadKnowledgeDocs(_knowledgeCurrentParent, document.getElementById('knowledgeSearch').value);'''

new = '''    const pid = document.getElementById('knowledgeParent').value;
    const content = window._importedContent || '';
    window._importedContent = null;
  try {
    await window.pywebview.api.create_knowledge(JSON.stringify({title: title, parent_id: pid ? parseInt(pid) : null, tags: document.getElementById('knowledgeTags').value, is_folder: false, content: content}));
    showToast('\u2705 \u6587\u6863\u521b\u5efa\u6210\u529f'); closeModal('knowledgeModal'); loadKnowledgeDocs(_knowledgeCurrentParent, document.getElementById('knowledgeSearch').value);'''

if old in c:
    c = c.replace(old, new)
    print('confirmCreateKnowledge updated')
else:
    print('Pattern NOT found')

with open('C:/project/DeskNotes/Public/frontend/index.html', 'w', encoding='utf-8') as f:
    f.write(c)
print('Done:', len(c))
