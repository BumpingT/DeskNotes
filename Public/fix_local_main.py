import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with open('C:/project/DeskNotes/Local/main.py', 'r', encoding='utf-8') as f:
    c = f.read()

# Find host mode section
start = c.find('Host mode: auto-start server in background')
end = c.find('sys.exit(1)', start) + 11

before = c[:start]
after = c[end:]

# Find the beginning of the host mode line
line_start = before.rfind('\n', 0, start - 2) + 1
before = c[:line_start]

new = before + '# ─── Local mode: no embedded server ───\n' + after

with open('C:/project/DeskNotes/Local/main.py', 'w', encoding='utf-8') as f:
    f.write(new)
print('Done:', len(new), 'bytes')
