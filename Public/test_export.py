import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# Test export from the Public folder
sys.path.insert(0, 'C:/project/DeskNotes/Public')

# Import local services
from backend import knowledge_service

# Test txt export
result_txt = knowledge_service.export_txt(1)
print('TXT export:', result_txt[:200])

# Test docx export
try:
    result_docx = knowledge_service.export_docx(1)
    print('DOCX export:', result_docx[:200])
except Exception as e:
    print('DOCX export failed:', e)
