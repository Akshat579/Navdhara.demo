from backend.database.connection import get_connection

def create_dairy_sensor_tables():
    con = get_connection()
    try:
        con.execute("""
            CREATE TABLE IF NOT EXISTS dairy_sensor_calibrations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                farm_id INTEGER NOT NULL,
                device_id VARCHAR(100) NOT NULL,
                sensor_type VARCHAR(20) NOT NULL CHECK(sensor_type IN ('ph','turbidity','load_cell')),
                reference_value REAL NOT NULL,
                measured_value REAL,
                unit VARCHAR(30) NOT NULL,
                method TEXT NOT NULL,
                calibration_factor REAL,
                verified INTEGER NOT NULL DEFAULT 0,
                notes TEXT,
                calibrated_by INTEGER,
                calibrated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (farm_id) REFERENCES farms(id) ON DELETE CASCADE,
                FOREIGN KEY (calibrated_by) REFERENCES users(id)
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS milking_sensor_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                farm_id INTEGER NOT NULL,
                cow_tag VARCHAR(50) NOT NULL,
                device_id VARCHAR(100) NOT NULL,
                milking_period VARCHAR(20) NOT NULL CHECK(milking_period IN ('morning','afternoon','evening')),
                sample_type VARCHAR(30) NOT NULL DEFAULT 'fresh_raw' CHECK(sample_type IN ('fresh_raw','pasteurised')),
                milk_category VARCHAR(40) NOT NULL DEFAULT 'mixed_cow_buffalo' CHECK(milk_category IN ('cow','buffalo','mixed_cow_buffalo')),
                milk_weight_kg REAL NOT NULL CHECK(milk_weight_kg > 0),
                milk_ph REAL CHECK(milk_ph IS NULL OR (milk_ph >= 0 AND milk_ph <= 14)),
                turbidity_ntu REAL CHECK(turbidity_ntu IS NULL OR turbidity_ntu >= 0),
                ph_calibration_status VARCHAR(20) NOT NULL DEFAULT 'UNCALIBRATED',
                turbidity_calibration_status VARCHAR(20) NOT NULL DEFAULT 'UNCALIBRATED',
                load_cell_calibration_status VARCHAR(20) NOT NULL DEFAULT 'UNCALIBRATED',
                ph_screening_status VARCHAR(40) NOT NULL DEFAULT 'NOT_RECORDED',
                turbidity_screening_status VARCHAR(50) NOT NULL DEFAULT 'NOT_VALIDATED',
                overall_screening_status VARCHAR(40) NOT NULL DEFAULT 'REVIEW_REQUIRED',
                notes TEXT,
                recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (farm_id, cow_tag) REFERENCES cows(farm_id, cow_tag) ON DELETE CASCADE
            )
        """)
        session_columns = {row["name"] for row in con.execute("PRAGMA table_info(milking_sensor_sessions)").fetchall()}
        if "sample_type" not in session_columns:
            con.execute("ALTER TABLE milking_sensor_sessions ADD COLUMN sample_type VARCHAR(30) NOT NULL DEFAULT 'fresh_raw'")
        if "milk_category" not in session_columns:
            con.execute("ALTER TABLE milking_sensor_sessions ADD COLUMN milk_category VARCHAR(40) NOT NULL DEFAULT 'mixed_cow_buffalo'")
        if "ph_screening_status" not in session_columns:
            con.execute("ALTER TABLE milking_sensor_sessions ADD COLUMN ph_screening_status VARCHAR(40) NOT NULL DEFAULT 'NOT_RECORDED'")
        if "turbidity_screening_status" not in session_columns:
            con.execute("ALTER TABLE milking_sensor_sessions ADD COLUMN turbidity_screening_status VARCHAR(50) NOT NULL DEFAULT 'NOT_VALIDATED'")
        if "overall_screening_status" not in session_columns:
            con.execute("ALTER TABLE milking_sensor_sessions ADD COLUMN overall_screening_status VARCHAR(40) NOT NULL DEFAULT 'REVIEW_REQUIRED'")
        columns = {row["name"] for row in con.execute("PRAGMA table_info(dairy_sensor_calibrations)").fetchall()}
        if "verified" not in columns:
            con.execute("ALTER TABLE dairy_sensor_calibrations ADD COLUMN verified INTEGER NOT NULL DEFAULT 0")
        calibration_sql = con.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='dairy_sensor_calibrations'"
        ).fetchone()["sql"] or ""
        if "sensor_type IN ('ph','turbidity','load_cell')" in calibration_sql:
            con.execute("""
                CREATE TABLE dairy_sensor_calibrations_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    farm_id INTEGER NOT NULL,
                    device_id VARCHAR(100) NOT NULL,
                    sensor_type VARCHAR(30) NOT NULL,
                    reference_value REAL NOT NULL,
                    measured_value REAL,
                    unit VARCHAR(30) NOT NULL,
                    method TEXT NOT NULL,
                    calibration_factor REAL,
                    verified INTEGER NOT NULL DEFAULT 0,
                    notes TEXT,
                    calibrated_by INTEGER,
                    calibrated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (farm_id) REFERENCES farms(id) ON DELETE CASCADE,
                    FOREIGN KEY (calibrated_by) REFERENCES users(id)
                )
            """)
            con.execute("""
                INSERT INTO dairy_sensor_calibrations_new
                (id, farm_id, device_id, sensor_type, reference_value, measured_value,
                 unit, method, calibration_factor, verified, notes, calibrated_by, calibrated_at)
                SELECT id, farm_id, device_id, sensor_type, reference_value, measured_value,
                       unit, method, calibration_factor, verified, notes, calibrated_by, calibrated_at
                FROM dairy_sensor_calibrations
            """)
            con.execute("DROP TABLE dairy_sensor_calibrations")
            con.execute("ALTER TABLE dairy_sensor_calibrations_new RENAME TO dairy_sensor_calibrations")
        con.execute("""
            CREATE TABLE IF NOT EXISTS active_milking_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                farm_id INTEGER NOT NULL,
                cow_tag VARCHAR(50) NOT NULL,
                device_id VARCHAR(100) NOT NULL,
                milking_period VARCHAR(20) NOT NULL CHECK(milking_period IN ('morning','afternoon','evening')),
                sample_type VARCHAR(30) NOT NULL DEFAULT 'fresh_raw',
                milk_category VARCHAR(40) NOT NULL DEFAULT 'mixed_cow_buffalo',
                status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE','COMPLETED','CANCELLED')),
                started_by INTEGER,
                started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                ended_at TIMESTAMP,
                final_session_id INTEGER,
                FOREIGN KEY (farm_id, cow_tag) REFERENCES cows(farm_id, cow_tag) ON DELETE CASCADE
            )
        """)
        active_columns = {row["name"] for row in con.execute("PRAGMA table_info(active_milking_sessions)").fetchall()}
        if "sample_type" not in active_columns:
            con.execute("ALTER TABLE active_milking_sessions ADD COLUMN sample_type VARCHAR(30) NOT NULL DEFAULT 'fresh_raw'")
        if "milk_category" not in active_columns:
            con.execute("ALTER TABLE active_milking_sessions ADD COLUMN milk_category VARCHAR(40) NOT NULL DEFAULT 'mixed_cow_buffalo'")
        con.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_active_milking_device
            ON active_milking_sessions(farm_id, device_id) WHERE status='ACTIVE'
        """)
        # A physical device must never feed two farms' active sessions at once.
        con.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_active_milking_device_global
            ON active_milking_sessions(device_id) WHERE status='ACTIVE'
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS milking_session_telemetry (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                active_session_id INTEGER,
                farm_id INTEGER,
                cow_tag VARCHAR(50),
                device_id VARCHAR(100) NOT NULL,
                sensor_event_id INTEGER NOT NULL,
                assignment_status VARCHAR(20) NOT NULL CHECK(assignment_status IN ('ASSIGNED','UNASSIGNED')),
                received_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (active_session_id) REFERENCES active_milking_sessions(id),
                FOREIGN KEY (sensor_event_id) REFERENCES sensor_events(id)
            )
        """)
        con.execute("CREATE INDEX IF NOT EXISTS idx_session_telemetry_active ON milking_session_telemetry(active_session_id, received_at)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_dairy_cal_farm_device ON dairy_sensor_calibrations(farm_id, device_id, sensor_type, calibrated_at)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_milking_session_farm_cow ON milking_sensor_sessions(farm_id, cow_tag, recorded_at)")
        con.commit()
    finally:
        con.close()
