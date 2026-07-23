import sys
path = sys.argv[1]
with open(path, 'r', encoding='utf-8') as f:
    content = f.read()
content = content.replace("name='DeskNotes-V2'", "name='云风序笺Cloud'")
with open(path, 'w', encoding='utf-8') as f:
    f.write(content)
print('Fixed:', path)
