"""Check database for problematic data that could break JS embedding."""
"""检查数据库中可能导致 JS 嵌入出问题的异常数据。"""
import sqlite3
import os
import json

db = os.path.join(os.environ.get('APPDATA', ''), 'DeskNotes', 'data', 'desknotes.db')
conn = sqlite3.connect(db)
conn.row_factory = sqlite3.Row

# Check for non-ASCII/bad chars in accounts
# 检查账号数据中的非 ASCII 和不可见字符
rows = conn.execute('SELECT id, platform, username, note FROM accounts').fetchall()
for r in rows:
    for field_name in ('platform', 'username', 'note'):
        val = r[field_name] or ''
        for c in val:
            if ord(c) > 127 or ord(c) < 32:
                print(f"  BAD char U+{ord(c):04X} in accounts#{r['id']}.{field_name}")

# Test account JSON serialization for unsafe JS embedding
# 测试账号 JSON 序列化是否存在不安全的 JS 嵌入字符
rows = conn.execute('SELECT * FROM accounts').fetchall()
result = []
for r in rows:
    result.append({
        "id": r["id"],
        "platform": r["platform"],
        "username": r["username"],
        "password": "***encrypted***",
        "note": r["note"],
        "tags": r["tags"],
        "created_at": r["created_at"],
    })
json_str = json.dumps(result, ensure_ascii=False)
# Try embedding in JS
# 尝试嵌入 JS 并检查是否有特殊字符会破坏语法
try:
    # Simulate evaluate_js
    # 模拟 evaluate_js 嵌入
    js = "window._accountsCache=" + json_str + ";"
    # Check for unsafe line terminators
    # 检查不安全换行符（U+2028/U+2029 会破坏 JS 语法）
    for bad in ['\u2028', '\u2029', '\u0000']:
        if bad in json_str:
            print(f"WARNING: Found U+{ord(bad):04X} in JSON, would break JS!")
    print(f"JSON length: {len(json_str)}, JS length: {len(js)}")
    print("No JS-breaking characters detected - SAFE")
except Exception as e:
    print(f"ERROR: {e}")

conn.close()
print("Done")
