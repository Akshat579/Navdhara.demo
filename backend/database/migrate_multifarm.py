
from backend.database.connection import get_connection


TARGET_FARM_ID = 2


def column_exists(cursor, table_name, column_name):
    cursor.execute(f"PRAGMA table_info({table_name})")
    return column_name in [row["name"] for row in cursor.fetchall()]


def migrate():
    connection = get_connection()
    cursor = connection.cursor()

    try:
        # Start a write transaction so partial migration is rolled back.
        cursor.execute("BEGIN IMMEDIATE")

        # Verify that Farm 2 belongs to User 2 as its owner.
        cursor.execute("""
            SELECT id
            FROM farm_members
            WHERE user_id = 2
              AND farm_id = ?
              AND role = 'owner'
        """, (TARGET_FARM_ID,))

        if cursor.fetchone() is None:
            raise RuntimeError(
                "Expected owner membership for User 2 and Farm 2 was not found."
            )

        # -----------------------------------------
        # 1. Add farm_id to existing data tables
        # -----------------------------------------

        for table in ("cows", "health_records", "milk_records"):
            if not column_exists(cursor, table, "farm_id"):
                cursor.execute(
                    f"ALTER TABLE {table} ADD COLUMN farm_id INTEGER"
                )

        # Do not silently reassign records already assigned elsewhere.
        for table in ("cows", "health_records", "milk_records"):
            cursor.execute(
                f"SELECT COUNT(*) FROM {table} "
                "WHERE farm_id IS NOT NULL AND farm_id != ?",
                (TARGET_FARM_ID,)
            )

            conflicting_rows = cursor.fetchone()[0]

            if conflicting_rows:
                raise RuntimeError(
                    f"{table} contains records already assigned to another farm. "
                    "Migration stopped without changing the database."
                )

        # Assign all currently unassigned legacy records to Farm 2.
        for table in ("cows", "health_records", "milk_records"):
            cursor.execute(
                f"UPDATE {table} SET farm_id = ? WHERE farm_id IS NULL",
                (TARGET_FARM_ID,)
            )

        # -----------------------------------------
        # 2. Create farm-specific settings tables
        # -----------------------------------------

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS farm_settings_by_farm (
                farm_id INTEGER PRIMARY KEY,
                farm_name VARCHAR(150),
                farm_location VARCHAR(255),
                farm_owner VARCHAR(150),
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (farm_id) REFERENCES farms(id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS notification_settings_by_farm (
                farm_id INTEGER PRIMARY KEY,
                health_notifications INTEGER DEFAULT 1,
                milk_notifications INTEGER DEFAULT 1,
                device_notifications INTEGER DEFAULT 1,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (farm_id) REFERENCES farms(id)
            )
        """)

        # Copy the existing demo settings to Farm 2.
        cursor.execute("""
            INSERT OR IGNORE INTO farm_settings_by_farm (
                farm_id,
                farm_name,
                farm_location,
                farm_owner,
                updated_at
            )
            SELECT ?, farm_name, farm_location, farm_owner, updated_at
            FROM farm_settings
            WHERE id = 1
        """, (TARGET_FARM_ID,))

        cursor.execute("""
            INSERT OR IGNORE INTO notification_settings_by_farm (
                farm_id,
                health_notifications,
                milk_notifications,
                device_notifications,
                updated_at
            )
            SELECT ?, health_notifications, milk_notifications,
                   device_notifications, updated_at
            FROM notification_settings
            WHERE id = 1
        """, (TARGET_FARM_ID,))

        # -----------------------------------------
        # 3. Add indexes for farm-specific queries
        # -----------------------------------------

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_cows_farm_id
            ON cows(farm_id)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_health_farm_id
            ON health_records(farm_id)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_milk_farm_id
            ON milk_records(farm_id)
        """)

        # -----------------------------------------
        # 4. Verify ownership before committing
        # -----------------------------------------

        for table in ("cows", "health_records", "milk_records"):
            cursor.execute(
                f"SELECT COUNT(*) FROM {table} WHERE farm_id = ?",
                (TARGET_FARM_ID,)
            )
            print(f"{table}: {cursor.fetchone()[0]} records assigned to Farm 2")

            cursor.execute(
                f"SELECT COUNT(*) FROM {table} WHERE farm_id IS NULL"
            )
            unassigned = cursor.fetchone()[0]

            if unassigned:
                raise RuntimeError(
                    f"{unassigned} records in {table} remain unassigned."
                )

        cursor.execute("""
            SELECT COUNT(*)
            FROM farm_settings_by_farm
            WHERE farm_id = ?
        """, (TARGET_FARM_ID,))

        if cursor.fetchone()[0] != 1:
            raise RuntimeError("Farm 2 settings were not copied successfully.")

        cursor.execute("""
            SELECT COUNT(*)
            FROM notification_settings_by_farm
            WHERE farm_id = ?
        """, (TARGET_FARM_ID,))

        if cursor.fetchone()[0] != 1:
            raise RuntimeError(
                "Farm 2 notification settings were not copied successfully."
            )

        connection.commit()

        print("\nMULTI-FARM DATABASE MIGRATION SUCCESSFUL!")
        print("Legacy data assigned to Farm ID:", TARGET_FARM_ID)
        print("Original settings tables preserved.")

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


if __name__ == "__main__":
    migrate()
