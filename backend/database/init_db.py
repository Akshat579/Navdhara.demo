from backend.database.connection import get_connection


def create_tables():
    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute("PRAGMA foreign_keys = ON")

        # Users
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name VARCHAR(150) NOT NULL,
                email VARCHAR(255) NOT NULL UNIQUE COLLATE NOCASE,
                phone VARCHAR(20) NOT NULL,
                password_hash TEXT NOT NULL,
                is_active INTEGER DEFAULT 1,
                email_verified INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Farms
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS farms (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                farm_name VARCHAR(150) NOT NULL,
                farm_location VARCHAR(255) NOT NULL,
                cow_count VARCHAR(30),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Farm members
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS farm_members (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                farm_id INTEGER NOT NULL,
                role VARCHAR(30) NOT NULL
                    CHECK (role IN ('owner', 'manager', 'staff')),
                joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (farm_id) REFERENCES farms(id) ON DELETE CASCADE,
                UNIQUE (user_id, farm_id)
            )
        """)

        # Extend farm membership to support assigned veterinarians.
        membership_sql = cursor.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='farm_members'"
        ).fetchone()[0]
        if "'veterinarian'" not in membership_sql:
            cursor.execute("""
                CREATE TABLE farm_members_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    farm_id INTEGER NOT NULL,
                    role VARCHAR(30) NOT NULL
                        CHECK (role IN ('owner', 'manager', 'staff', 'veterinarian')),
                    joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                    FOREIGN KEY (farm_id) REFERENCES farms(id) ON DELETE CASCADE,
                    UNIQUE (user_id, farm_id)
                )
            """)
            cursor.execute("""
                INSERT INTO farm_members_new (id, user_id, farm_id, role, joined_at)
                SELECT id, user_id, farm_id, role, joined_at FROM farm_members
            """)
            cursor.execute("DROP TABLE farm_members")
            cursor.execute("ALTER TABLE farm_members_new RENAME TO farm_members")

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS veterinary_invitations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                farm_id INTEGER NOT NULL,
                email VARCHAR(255) NOT NULL COLLATE NOCASE,
                token_hash VARCHAR(64) NOT NULL UNIQUE,
                invited_by INTEGER NOT NULL,
                expires_at TEXT NOT NULL,
                accepted_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (farm_id) REFERENCES farms(id) ON DELETE CASCADE,
                FOREIGN KEY (invited_by) REFERENCES users(id)
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS veterinarian_profiles (
                user_id INTEGER PRIMARY KEY,
                registration_number VARCHAR(100) NOT NULL,
                qualification VARCHAR(150) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS veterinary_cases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                farm_id INTEGER NOT NULL,
                cow_tag VARCHAR(50) NOT NULL,
                reported_by INTEGER NOT NULL,
                symptoms TEXT NOT NULL,
                observed_since VARCHAR(100),
                severity VARCHAR(20) NOT NULL DEFAULT 'moderate'
                    CHECK (severity IN ('low', 'moderate', 'high', 'emergency')),
                appetite_change TEXT,
                milk_production_change TEXT,
                measured_temperature_c REAL,
                additional_notes TEXT,
                status VARCHAR(20) NOT NULL DEFAULT 'OPEN'
                    CHECK (status IN ('OPEN', 'REVIEWED', 'CLOSED')),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (farm_id, cow_tag)
                    REFERENCES cows(farm_id, cow_tag) ON DELETE CASCADE,
                FOREIGN KEY (reported_by) REFERENCES users(id)
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS veterinary_consultations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                farm_id INTEGER NOT NULL,
                case_id INTEGER NOT NULL,
                cow_tag VARCHAR(50) NOT NULL,
                veterinarian_id INTEGER NOT NULL,
                clinical_observations TEXT NOT NULL,
                assessment TEXT NOT NULL,
                advice TEXT NOT NULL,
                prescription TEXT,
                dosage TEXT,
                route TEXT,
                duration TEXT,
                withdrawal_period_milk TEXT,
                withdrawal_period_meat TEXT,
                follow_up_date DATE,
                prescription_status VARCHAR(20) NOT NULL DEFAULT 'NOT_ISSUED'
                    CHECK (prescription_status IN ('NOT_ISSUED', 'ISSUED')),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (farm_id, cow_tag)
                    REFERENCES cows(farm_id, cow_tag) ON DELETE CASCADE,
                FOREIGN KEY (case_id) REFERENCES veterinary_cases(id) ON DELETE CASCADE,
                FOREIGN KEY (veterinarian_id) REFERENCES users(id)
            )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_vet_cases_farm_status ON veterinary_cases(farm_id, status, severity)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_vet_consultations_case ON veterinary_consultations(farm_id, case_id)")

        # Cows: Cow Tag is unique only within a farm.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS cows (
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

        # Health records reference the cow by its farm-scoped identity.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS health_records (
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
                    REFERENCES cows(farm_id, cow_tag) ON DELETE CASCADE
            )
        """)

        # One milk record per cow per date, scoped to the farm.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS milk_records (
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
                    REFERENCES cows(farm_id, cow_tag) ON DELETE CASCADE,
                UNIQUE (farm_id, cow_tag, production_date)
            )
        """)

        # Farm-specific AI muzzle reference embeddings.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS cow_muzzle_embeddings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cow_tag VARCHAR(50) NOT NULL,
                farm_id INTEGER NOT NULL,
                embedding BLOB NOT NULL,
                embedding_dimensions INTEGER NOT NULL DEFAULT 2048,
                model_version VARCHAR(100) NOT NULL,
                photo_filename VARCHAR(255),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (farm_id, cow_tag)
                    REFERENCES cows(farm_id, cow_tag) ON DELETE CASCADE,
                FOREIGN KEY (farm_id) REFERENCES farms(id) ON DELETE CASCADE,
                UNIQUE (farm_id, cow_tag)
            )
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_cows_farm ON cows(farm_id)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_health_farm ON health_records(farm_id)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_milk_farm ON milk_records(farm_id)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_muzzle_embeddings_farm
            ON cow_muzzle_embeddings(farm_id)
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS cow_muzzle_photo_embeddings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cow_tag VARCHAR(50) NOT NULL,
                farm_id INTEGER NOT NULL,
                embedding BLOB NOT NULL,
                embedding_dimensions INTEGER NOT NULL DEFAULT 2048,
                model_version VARCHAR(100) NOT NULL,
                photo_filename VARCHAR(255) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (farm_id, cow_tag) REFERENCES cows(farm_id, cow_tag) ON DELETE CASCADE,
                FOREIGN KEY (farm_id) REFERENCES farms(id) ON DELETE CASCADE
            )
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_cow_muzzle_photo_embeddings
            ON cow_muzzle_photo_embeddings(farm_id, cow_tag)
        """)

        # Raw MQTT sensor telemetry. Kept separate from manual milk-production records.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sensor_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id VARCHAR(100) NOT NULL,
                topic VARCHAR(255) NOT NULL,
                payload_json TEXT NOT NULL,
                received_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_sensor_events_device_received
            ON sensor_events(device_id, received_at)
        """)

        # Farm-specific settings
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

        # Legacy settings tables retained for compatibility.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS farm_settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                farm_name VARCHAR(150),
                farm_location VARCHAR(255),
                farm_owner VARCHAR(150),
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS notification_settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                health_notifications INTEGER DEFAULT 1,
                milk_notifications INTEGER DEFAULT 1,
                device_notifications INTEGER DEFAULT 1,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.commit()
        print("Database tables verified successfully.")

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()
