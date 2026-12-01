
import sqlite3

DB = "backend/database/navdhara.db"

conn = sqlite3.connect(DB)
conn.row_factory = sqlite3.Row

tables = [
    "cows",
    "health_records",
    "milk_records",
    "farm_settings_by_farm",
    "notification_settings_by_farm",
    "users",
    "farms",
    "farm_members"
]

for table in tables:
    print(f"\n========== {table} ==========")

    try:
        rows = conn.execute(
            f'PRAGMA table_info("{table}")'
        ).fetchall()

        if not rows:
            print("TABLE MISSING")
            continue

        print("Columns:", [row["name"] for row in rows])

        if table in ("cows", "health_records", "milk_records"):
            count = conn.execute(
                f'SELECT COUNT(*) FROM "{table}"'
            ).fetchone()[0]

            print("Total records:", count)

            if "farm_id" in [row["name"] for row in rows]:
                distribution = conn.execute(
                    f'''
                    SELECT farm_id, COUNT(*) AS total
                    FROM "{table}"
                    GROUP BY farm_id
                    '''
                ).fetchall()

                print("Farm distribution:", [
                    dict(row) for row in distribution
                ])

    except sqlite3.Error as error:
        print("ERROR:", error)

conn.close()
