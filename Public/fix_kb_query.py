import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with open('C:/project/DeskNotes/Local/backend/knowledge_service.py', 'r', encoding='utf-8') as f:
    c = f.read()

# Fix SELECT to include file_format
c = c.replace(
    'SELECT id, parent_id, title, content, is_folder, sort_order, tags, created_at, updated_at\n              FROM knowledge',
    'SELECT id, parent_id, title, content, is_folder, sort_order, tags, file_format, created_at, updated_at\n              FROM knowledge'
)

# Fix r.get for file_format
c = c.replace(
    'r.get("file_format", "md")',
    'r["file_format"] if "file_format" in r.keys() else "md"'
)

with open('C:/project/DeskNotes/Local/backend/knowledge_service.py', 'w', encoding='utf-8') as f:
    f.write(c)
print('Fixed')
