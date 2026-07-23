import sys, sqlite3
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

db_path = 'C:/Users/Administrator/AppData/Roaming/DeskNotes-Server/desknotes_server.db'
conn = sqlite3.connect(db_path)
tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
print('Tables:', [t[0] for t in tables])
if ('knowledge',) in tables:
    cols = conn.execute('PRAGMA table_info(knowledge)').fetchall()
    print('Knowledge cols:', [col[1] for col in cols])
else:
    print('Knowledge table does not exist')
conn.close()
