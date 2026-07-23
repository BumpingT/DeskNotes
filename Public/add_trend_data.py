import sqlite3, datetime
c = sqlite3.connect('C:/project/DeskNotes/Public/server_data/desknotes_server.db')
user = c.execute("SELECT id FROM users WHERE username='tester'").fetchone()
if not user:
    user = c.execute("SELECT id FROM users LIMIT 1").fetchone()
uid = user[0]
print('Using user_id:', uid)
for i in range(5):
    day = (datetime.datetime.now() - datetime.timedelta(days=i*3)).strftime('%Y-%m-%d')
    c.execute("INSERT INTO accounts (user_id, platform, username, password, created_at, updated_at) VALUES (?,?,?,?,?,?)",
              (uid, 'Site_'+str(i), 'user'+str(i), 'pass'+str(i), day, day))
for i in range(8):
    day = (datetime.datetime.now() - datetime.timedelta(days=i*2)).strftime('%Y-%m-%d')
    c.execute("INSERT INTO todos (user_id, title, priority, completed, created_at) VALUES (?,?,?,?,?)",
              (uid, 'Task '+str(i), 1, 1 if i<3 else 0, day))
c.commit()
c.close()
print('Added 5 accounts and 8 todos with varied dates')
