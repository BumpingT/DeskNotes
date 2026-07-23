import sys, sqlite3
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

db = sqlite3.connect('C:/Users/Administrator/AppData/Roaming/DeskNotes/data/desknotes.db')
tables = db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
print('Tables:', [t[0] for t in tables])
for t in tables:
    cnt = db.execute('SELECT COUNT(*) as c FROM ' + t[0]).fetchone()[0]
    print(f'  {t[0]}: {cnt} rows')
db.close()
