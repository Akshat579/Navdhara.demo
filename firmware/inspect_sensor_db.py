import sqlite3, json
p=r'C:\Users\Umar\OneDrive\Attachments\Desktop\Navdhara ai verse\backend\database\navdhara.db'
c=sqlite3.connect(p); c.row_factory=sqlite3.Row
print('TABLES', [r[0] for r in c.execute("select name from sqlite_master where type='table'")])
for t in ['sensor_events','dairy_sensor_sessions','devices']:
 try:
  print('\n',t,'COUNT',c.execute('select count(*) from '+t).fetchone()[0])
  for r in c.execute('select * from '+t+' order by rowid desc limit 3'): print(dict(r))
 except Exception as e: print(t,e)
