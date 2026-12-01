import sqlite3
import shutil
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "navdhara.db"


def table_columns(cursor, table):
    return {row[1] for row in cursor.execute(f'PRAGMA table_info("{table}")')}


def migrate():
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database not found: {DB_PATH}")

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = DB_PATH.with_name(f"{DB_PATH.stem}_backup_{stamp}{DB_PATH.suffix}")
    shutil.copy2(DB_PATH, backup_path)
    print(f"Backup created: {backup_path}")

    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    cursor = connection.cursor()

    try:
        # Prevent SQLite from enforcing old single-column foreign keys while
        # the related tables are rebuilt. This must be set before BEGIN.
        cursor.execute("PRAGMA foreign_keys = OFF")
        cursor.execute("BEGIN IMMEDIATE")

        required = {"cows", "health_records", "milk_records", "cow_muzzle_embeddings"}
        existing = {r[0] for r in cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        missing = required - existing
        if missing:
            raise RuntimeError(f"Required tables missing: {', '.join(sorted(missing))}")

        cow_cols = table_columns(cursor, "cows")
        required_cow_cols = {"id", "cow_tag", "name", "breed", "age", "gender", "registration_date", "photo_filename", "farm_id"}
        if not required_cow_cols.issubset(cow_cols):
            raise RuntimeError(f"Unexpected cows schema; missing columns: {sorted(required_cow_cols - cow_cols)}")

        # Refuse to migrate ambiguous or invalid existing relationships.
        bad_cows = cursor.execute("SELECT id, cow_tag FROM cows WHERE farm_id IS NULL").fetchall()
        if bad_cows:
            raise RuntimeError(f"{len(bad_cows)} cow(s) have no farm_id. Resolve these before migration.")

        duplicate_tags = cursor.execute("""
            SELECT farm_id, cow_tag, COUNT(*) AS n
            FROM cows GROUP BY farm_id, cow_tag HAVING COUNT(*) > 1
        """).fetchall()
        if duplicate_tags:
            raise RuntimeError("Duplicate Cow Tags already exist within a farm; migration stopped.")

        for table in ("health_records", "milk_records", "cow_muzzle_embeddings"):
            orphan_rows = cursor.execute(f"""
                SELECT child.id
                FROM {table} child
                LEFT JOIN cows parent
                  ON parent.farm_id = child.farm_id
                 AND parent.cow_tag = child.cow_tag
                WHERE parent.id IS NULL
                LIMIT 10
            """).fetchall()
            if orphan_rows:
                raise RuntimeError(f"{table} contains rows not matching a cow in the same farm; migration stopped.")

        # Build replacement parent table with farm-scoped identity.
        cursor.execute("""
            CREATE TABLE cows_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cow_tag VARCHAR(50) NOT NULL,
                name VARCHAR(100) NOT NULL,
                breed VARCHAR(100),
                age INTEGER,
                gender VARCHAR(20),
                registration_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                photo_filename VARCHAR(255),
                farm_id INTEGER NOT NULL,
                UNIQUE (farm_id, cow_tag),
                FOREIGN KEY (farm_id) REFERENCES farms(id) ON DELETE CASCADE
            )
        """)
        cursor.execute("""
            INSERT INTO cows_new
                (id, cow_tag, name, breed, age, gender, registration_date, photo_filename, farm_id)
            SELECT id, cow_tag, name, breed, age, gender, registration_date, photo_filename, farm_id
            FROM cows
        """)

        # Rebuild all tables whose old foreign keys assumed globally unique cow_tag.
        cursor.execute("""
            CREATE TABLE health_records_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cow_tag VARCHAR(50) NOT NULL,
                record_type VARCHAR(50) NOT NULL,
                title VARCHAR(150) NOT NULL,
                description TEXT,
                record_date DATE NOT NULL,
                veterinarian VARCHAR(100),
                medication TEXT,
                next_due_date DATE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                farm_id INTEGER NOT NULL,
                FOREIGN KEY (farm_id, cow_tag)
                    REFERENCES cows_new(farm_id, cow_tag) ON DELETE CASCADE
            )
        """)
        cursor.execute("""
            INSERT INTO health_records_new
                (id, cow_tag, record_type, title, description, record_date, veterinarian,
                 medication, next_due_date, created_at, farm_id)
            SELECT id, cow_tag, record_type, title, description, record_date, veterinarian,
                   medication, next_due_date, created_at, farm_id
            FROM health_records
        """)

        cursor.execute("""
            CREATE TABLE milk_records_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cow_tag VARCHAR(50) NOT NULL,
                production_date DATE NOT NULL,
                morning_litres REAL DEFAULT 0,
                afternoon_litres REAL DEFAULT 0,
                evening_litres REAL DEFAULT 0,
                total_litres REAL DEFAULT 0,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                farm_id INTEGER NOT NULL,
                FOREIGN KEY (farm_id, cow_tag)
                    REFERENCES cows_new(farm_id, cow_tag) ON DELETE CASCADE,
                UNIQUE (farm_id, cow_tag, production_date)
            )
        """)
        cursor.execute("""
            INSERT INTO milk_records_new
                (id, cow_tag, production_date, morning_litres, afternoon_litres,
                 evening_litres, total_litres, notes, created_at, farm_id)
            SELECT id, cow_tag, production_date, morning_litres, afternoon_litres,
                   evening_litres, total_litres, notes, created_at, farm_id
            FROM milk_records
        """)

        cursor.execute("""
            CREATE TABLE cow_muzzle_embeddings_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cow_tag VARCHAR(50) NOT NULL,
                farm_id INTEGER NOT NULL,
                embedding BLOB NOT NULL,
                embedding_dimensions INTEGER NOT NULL DEFAULT 2048,
                model_version VARCHAR(100) NOT NULL,
                photo_filename VARCHAR(255),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (farm_id, cow_tag)
                    REFERENCES cows_new(farm_id, cow_tag) ON DELETE CASCADE,
                FOREIGN KEY (farm_id) REFERENCES farms(id) ON DELETE CASCADE,
                UNIQUE (farm_id, cow_tag)
            )
        """)
        cursor.execute("""
            INSERT INTO cow_muzzle_embeddings_new
                (id, cow_tag, farm_id, embedding, embedding_dimensions,
                 model_version, photo_filename, created_at)
            SELECT id, cow_tag, farm_id, embedding, embedding_dimensions,
                   model_version, photo_filename, created_at
            FROM cow_muzzle_embeddings
        """)

        # Drop children before parent, then rename replacements.
        cursor.execute("DROP TABLE health_records")
        cursor.execute("DROP TABLE milk_records")
        cursor.execute("DROP TABLE cow_muzzle_embeddings")
        cursor.execute("DROP TABLE cows")
        cursor.execute("ALTER TABLE cows_new RENAME TO cows")
        cursor.execute("ALTER TABLE health_records_new RENAME TO health_records")
        cursor.execute("ALTER TABLE milk_records_new RENAME TO milk_records")
        cursor.execute("ALTER TABLE cow_muzzle_embeddings_new RENAME TO cow_muzzle_embeddings")

        # Restore useful indexes (two old indexes were duplicates; keep one per table).
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_cows_farm ON cows(farm_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_health_farm ON health_records(farm_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_milk_farm ON milk_records(farm_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_muzzle_embeddings_farm ON cow_muzzle_embeddings(farm_id)")

        # Validate data and FK structure before commit.
        fk_errors = cursor.execute("PRAGMA foreign_key_check").fetchall()
        if fk_errors:
            raise RuntimeError(f"Foreign-key validation failed: {len(fk_errors)} issue(s)")

        counts = {}
        for table in ("cows", "health_records", "milk_records", "cow_muzzle_embeddings"):
            counts[table] = cursor.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

        connection.commit()
        cursor.execute("PRAGMA foreign_keys = ON")
        print("Migration completed successfully.")
        print("Preserved row counts:", counts)
        print("Backup:", backup_path)

    except Exception:
        connection.rollback()
        cursor.execute("PRAGMA foreign_keys = ON")
        print("Migration failed. Transaction rolled back; original database remains unchanged.")
        raise
    finally:
        connection.close()


if __name__ == "__main__":
    migrate()
