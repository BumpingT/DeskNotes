import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with open('C:/project/DeskNotes/Public/server/main.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Add knowledge share route
old = 'self._share_todo(uid, int(parts[3]), d)'
new = 'self._share_todo(uid, int(parts[3]), d)\n            elif path.startswith("/api/knowledge/") and path.endswith("/share"):\n                parts = path.split("/")\n                self._share_knowledge(uid, int(parts[3]), d)'
if old in content:
    content = content.replace(old, new)
    print('Knowledge share route added')
else:
    print('Route NOT found')

# 2. Add _share_knowledge method after _share_todo
old = "        self._share_todo(uid, tid, d)"
new = "        self._share_todo(uid, tid, d)\n\n    def _share_knowledge(self, uid, kid, d):\n        c = get_conn()\n        user_ids = d.get(\"user_ids\", [])\n        for suid in user_ids:\n            c.execute(\"INSERT INTO shares (item_type, item_id, owner_id, shared_with_user_id) VALUES (?,?,?,?)\",\n                      (\"knowledge\", kid, uid, suid))\n        c.commit()\n        c.close()\n        self._send(200, {\"success\": True})"
# Find the method to insert after
idx = content.find('def _share_todo')
if idx >= 0:
    end = content.find('\n    def ', idx + 1)
    if end < 0:
        end = content.find('\n\n', idx)
    before = content[:end]
    after = content[end:]
    # Rebuild with the new method after _share_todo
    # Actually, let's just find _share_todo's end and insert after it
    method_end = content.find("\n        self._send(200, {\"success\": True})", idx)
    if method_end >= 0:
        method_end = content.find('\n', method_end) + 1
        next_method = content.find('\n    def ', method_end)
        insert = content[method_end:next_method] if next_method >= 0 else content[method_end:]
        new_method = '\n    def _share_knowledge(self, uid, kid, d):\n        c = get_conn()\n        user_ids = d.get("user_ids", [])\n        for suid in user_ids:\n            c.execute("INSERT INTO shares (item_type, item_id, owner_id, shared_with_user_id) VALUES (?,?,?,?)",\n                      ("knowledge", kid, uid, suid))\n        c.commit()\n        c.close()\n        self._send(200, {"success": True})\n'
        content = content[:method_end] + new_method + content[method_end:]
        print('_share_knowledge method added')
    else:
        print('Method end NOT found')
else:
    print('_share_todo NOT found')

with open('C:/project/DeskNotes/Public/server/main.py', 'w', encoding='utf-8') as f:
    f.write(content)
print('Done:', len(content), 'bytes')
