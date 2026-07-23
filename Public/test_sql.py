import sqlite3
c = sqlite3.connect('C:/project/DeskNotes/Public/server_data/desknotes_server.db')
query = "SELECT a.platform, a.username, u2.username as shared_by FROM accounts a JOIN shares s ON s.item_id=a.id AND s.item_type='account' JOIN users u2 ON u2.id=s.owner_id WHERE s.shared_with_user_id=13"
rows = c.execute(query).fetchall()
print('Shared accounts for uid=13:', rows)
# Check own accounts for uid=12
own = c.execute("SELECT id, platform FROM accounts WHERE user_id=12").fetchall()
print('Own accounts of uid=12:', own)
c.close()
