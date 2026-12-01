import sqlite3

db_path = "backend/database/navdhara.db"

connection = sqlite3.connect(db_path)
cursor = connection.cursor()

tables = cursor.execute("""
    SELECT name, sql
    FROM sqlite_master
    WHERE type = 'table'
""").fetchall()

if not tables:
    print("NO TABLES FOUND")

for name, schema in tables:
    print("\nTABLE:", name)
    print("SCHEMA:", schema)

connection.close()