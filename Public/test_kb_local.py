import sys, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# Test the knowledge_service directly
sys.path.insert(0, 'C:/project/DeskNotes/Local')
from backend import knowledge_service

# Test get_docs
result = knowledge_service.get_docs(0, '')
data = json.loads(result)
print(f'get_docs(0): {len(data)} docs')
for d in data[:3]:
    print(f'  id={d["id"]} title={d["title"]} format={d.get("file_format","?")}')

# Test get_tree
tree = json.loads(knowledge_service.get_tree())
print(f'Tree: {len(tree)} folders')
