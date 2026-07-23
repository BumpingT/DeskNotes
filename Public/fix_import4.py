import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with open('C:/project/DeskNotes/Public/frontend/index.html', 'r', encoding='utf-8') as f:
    c = f.read()

# Revert importKnowledgeFile to original flow but with confirm
old = '''async function importKnowledgeFile() {
  try {
    const result = JSON.parse(await window.pywebview.api.import_knowledge_file(_knowledgeCurrentParent));
    if (!result.success) {
      if (result.error !== '用户取消') showToast('⚠️ ' + (result.error || '导入失败'));
      return;
    }
    // Open create modal with imported content pre-filled
    openKnowledgeModal();
    document.getElementById('knowledgeTitle').value = result.title;
    document.getElementById('knowledgeTags').value = result.tags;
    // Store content for later use
    window._importedContent = result.content;
    showToast('✅ 已读取文件内容，点击「确定」保存');
  } catch(e) {
    showToast('⚠️ 导入失败');
  }
}'''

new = '''async function importKnowledgeFile() {
  try {
    const result = JSON.parse(await window.pywebview.api.import_knowledge_file(_knowledgeCurrentParent));
    if (!result.success) {
      if (result.error !== '用户取消') showToast('⚠️ ' + (result.error || '导入失败'));
      return;
    }
    // Confirm before saving
    if (!confirm('确认导入 "' + result.title + '"？')) return;
    showToast('✅ 已导入: ' + result.title);
    loadKnowledgeDocs(_knowledgeCurrentParent, document.getElementById('knowledgeSearch').value);
    loadKnowledgeTree();
    setTimeout(() => openKnowledgeEditor(result.id, true), 300);
  } catch(e) {
    showToast('⚠️ 导入失败');
  }
}'''

if old in c:
    c = c.replace(old, new)
    print('Reverted with confirm')
else:
    print('Pattern NOT found')

with open('C:/project/DeskNotes/Public/frontend/index.html', 'w', encoding='utf-8') as f:
    f.write(c)
print('Done:', len(c))
