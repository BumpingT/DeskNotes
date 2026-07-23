import sys, sqlite3
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

db_path = str('C:/Users/Administrator/AppData/Roaming/DeskNotes/data/desknotes.db')
db = sqlite3.connect(db_path)

# Check knowledge table schema
cols = db.execute('PRAGMA table_info(knowledge)').fetchall()
col_names = [c[1] for c in cols]
print('Knowledge columns:', col_names)

if 'file_format' not in col_names:
    db.execute("ALTER TABLE knowledge ADD COLUMN file_format TEXT DEFAULT 'md'")
    db.commit()
    print('file_format column added')
else:
    print('file_format already exists')

# Check if there are any knowledge docs
cnt = db.execute('SELECT COUNT(*) FROM knowledge').fetchone()[0]
print(f'Knowledge documents: {cnt}')
db.close()
