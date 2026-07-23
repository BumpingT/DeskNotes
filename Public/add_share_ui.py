import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with open('C:/project/DeskNotes/Public/frontend/index.html', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Add share modal HTML before <!-- KNOWLEDGE MODAL -->
old = '    <!-- KNOWLEDGE MODAL -->'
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

    <!-- KNOWLEDGE MODAL -->'''
if old in content:
    content = content.replace(old, new)
    print('Share modal added')
else:
    print('Knowledge modal marker NOT found')

# 2. Add share JS variables and functions
# Find the end of _refreshReportIfActive function and add before loadAccounts
old_js = '''// ==================== ACCOUNTS ====================
async function loadAccounts'''
new_js = '''// ==================== SHARE ====================
let _shareTarget = null;  // {type: 'account'|'todo'|'knowledge', id: number}
let _shareUsers = [];

async function openShareModal(type, id) {
  _shareTarget = {type, id};
  document.getElementById('shareModalTitle').textContent = '传递' + (type === 'account' ? '账号' : type === 'todo' ? '待办' : '文档');
  try {
    var result = await window.pywebview.api.get_users_for_share();
    var users = JSON.parse(result);
    var list = document.getElementById('shareUserList');
    if (!users || users.length === 0) {
      list.innerHTML = '<div style="padding:12px;text-align:center;color:rgba(255,255,255,0.3);font-size:12px">暂无其他用户</div>';
    } else {
      _shareUsers = users;
      list.innerHTML = users.map(u => '<label style="display:flex;align-items:center;gap:6px;padding:4px 0;font-size:13px;cursor:pointer">'
        + '<input type="checkbox" class="share-user-cb" value="' + u.id + '" style="accent-color:#3b82f6"> '
        + u.username + '</label>').join('');
    }
    document.getElementById('shareModal').classList.add('show');
  } catch(e) {
    showToast('\\u26a0\\ufe0f 获取用户列表失败');
  }
}

async function confirmShare() {
  if (!_shareTarget) return;
  var cbs = document.querySelectorAll('.share-user-cb:checked');
  if (cbs.length === 0) { showToast('\\u26a0\\ufe0f 请选择接收用户'); return; }
  var ids = Array.from(cbs).map(cb => parseInt(cb.value));
  try {
    var apiName = _shareTarget.type === 'account' ? 'share_account' : _shareTarget.type === 'todo' ? 'share_todo' : 'share_knowledge';
    var result = await window.pywebview.api[apiName](_shareTarget.id, JSON.stringify(ids));
    var data = JSON.parse(result);
    if (data.success) { showToast('\\u2705 已传递'); closeModal('shareModal'); }
    else { showToast('\\u26a0\\ufe0f ' + (data.error || '传递失败')); }
  } catch(e) {
    showToast('\\u26a0\\ufe0f 传递失败');
  }
}

// ==================== ACCOUNTS ====================
async function loadAccounts'''
if old_js in content:
    content = content.replace(old_js, new_js)
    print('Share JS added')
else:
    print('Accounts marker NOT found')

with open('C:/project/DeskNotes/Public/frontend/index.html', 'w', encoding='utf-8') as f:
    f.write(content)
print('Done:', len(content), 'bytes')
