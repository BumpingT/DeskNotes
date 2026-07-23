import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with open('C:/project/DeskNotes/Public/frontend/index.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Add share modal before <!-- KNOWLEDGE FOLDER MODAL -->
old = '    <!-- KNOWLEDGE FOLDER MODAL -->'
new = '''    <!-- SHARE MODAL -->
    <div class="modal-overlay" id="shareModal">
      <div class="modal-box" style="width:340px">
        <div class="modal-title" id="shareModalTitle">传递数据</div>
        <div class="modal-field"><label class="modal-label">选择接收用户</label>
          <div id="shareUserList" style="max-height:200px;overflow-y:auto;margin-bottom:8px"></div>
        </div>
        <div class="modal-actions">
          <button class="modal-btn-cancel" onclick="closeModal(\'shareModal\')">取消</button>
          <button class="btn-primary" onclick="confirmShare()">确定传递</button>
        </div>
      </div>
    </div>

    <!-- KNOWLEDGE FOLDER MODAL -->'''
if old in content:
    content = content.replace(old, new)
    print('Share modal added')
else:
    print('Marker NOT found')
    # Try to find the actual text
    idx = content.find('KNOWLEDGE FOLDER')
    print('Found at:', idx, ':', content[idx-20:idx+50] if idx >= 0 else 'NOT FOUND')

with open('C:/project/DeskNotes/Public/frontend/index.html', 'w', encoding='utf-8') as f:
    f.write(content)
print('Done:', len(content), 'bytes')
