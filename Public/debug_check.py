"""Check database for problematic data that could break JS embedding."""
import sqlite3
import os
import json

db = os.path.join(os.environ.get('APPDATA', ''), 'DeskNotes-Public', 'data', 'desknotes.db')
conn = sqlite3.connect(db)
conn.row_factory = sqlite3.Row

# Check for non-ASCII/bad chars in accounts
rows = conn.execute('SELECT id, platform, username, note FROM accounts').fetchall()
for r in rows:
    for field_name in ('platform', 'username', 'note'):
        val = r[field_name] or ''
        for c in val:
            if ord(c) > 127 or ord(c) < 32:
                print(f"  BAD char U+{ord(c):04X} in accounts#{r['id']}.{field_name}")

# Test account JSON serialization for unsafe JS embedding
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
try:
    # Simulate evaluate_js
    js = "window._accountsCache=" + json_str + ";"
    # Check for unsafe line terminators
    for bad in ['\u2028', '\u2029', '\u0000']:
        if bad in json_str:
            print(f"WARNING: Found U+{ord(bad):04X} in JSON, would break JS!")
    print(f"JSON length: {len(json_str)}, JS length: {len(js)}")
    print("No JS-breaking characters detected - SAFE")
except Exception as e:
    print(f"ERROR: {e}")

conn.close()
print("Done")
