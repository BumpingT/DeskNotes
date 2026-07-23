import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with open('C:/project/DeskNotes/Public/main.py', 'r', encoding='utf-8') as f:
    c = f.read()

# Restore the auto-create logic with confirm
old = '''        try:
            with open(fp, "rb") as f:
                file_data = f.read()
            from backend.knowledge_export import import_file
            result = import_file(filename, file_data)
            if not result["success"]:
                return json.dumps(result, ensure_ascii=False)
            # Just return the extracted content, don't auto-save
            return json.dumps({
                "success": True,
                "title": result["title"],
                "content": result["content"],
                "tags": f"从{os.path.splitext(filename)[1]}导入",
            }, ensure_ascii=False)'''

new = '''        try:
            with open(fp, "rb") as f:
                file_data = f.read()
            from backend.knowledge_export import import_file
            result = import_file(filename, file_data)
            if not result["success"]:
                return json.dumps(result, ensure_ascii=False)
            doc_data = {
                "title": result["title"],
                "content": result["content"],
                "tags": f"从{os.path.splitext(filename)[1]}导入",
                "is_folder": False,
                "parent_id": parent_id if parent_id else None,
            }
            if self._remote_mode:
                from backend import remote
                create_result = remote.create_knowledge(doc_data)
                doc_id = create_result.get("id")
            else:
                create_result = knowledge_service.create(doc_data)
                doc_id = json.loads(create_result).get("id")
            return json.dumps({"success": True, "id": doc_id, "title": result["title"]}, ensure_ascii=False)'''

if old in c:
    c = c.replace(old, new)
    print('Python reverted with remote support')
else:
    print('Pattern NOT found')

with open('C:/project/DeskNotes/Public/main.py', 'w', encoding='utf-8') as f:
    f.write(c)
print('Done:', len(c))
