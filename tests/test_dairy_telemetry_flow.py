import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.mqtt import mqtt_client
from backend.routes import dairy_sensor_routes
from backend.routes.dairy_sensor_routes import (
    _normalise_milking_readings, _build_milk_quality_comparison, MilkingSessionStart,
    start_milking_session, finish_milking_session,
)


class DairyTelemetryFlowTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "telemetry_test.db"
        con = sqlite3.connect(self.db_path)
        con.row_factory = sqlite3.Row
        con.executescript("""
            CREATE TABLE cows (
                cow_tag TEXT NOT NULL,
                farm_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                PRIMARY KEY (farm_id, cow_tag)
            );
            CREATE TABLE dairy_sensor_calibrations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                farm_id INTEGER NOT NULL,
                device_id TEXT NOT NULL,
                sensor_type TEXT NOT NULL,
                verified INTEGER NOT NULL DEFAULT 0,
                calibrated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE milking_sensor_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                farm_id INTEGER NOT NULL,
                cow_tag TEXT NOT NULL,
                device_id TEXT NOT NULL,
                milking_period TEXT NOT NULL DEFAULT 'morning',
                sample_type TEXT NOT NULL,
                milk_category TEXT NOT NULL,
                milk_weight_kg REAL NOT NULL,
                milk_ph REAL,
                turbidity_ntu REAL,
                ph_calibration_status TEXT NOT NULL,
                turbidity_calibration_status TEXT NOT NULL,
                load_cell_calibration_status TEXT NOT NULL,
                ph_screening_status TEXT NOT NULL,
                turbidity_screening_status TEXT NOT NULL,
                overall_screening_status TEXT NOT NULL,
                notes TEXT,
                recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE sensor_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT NOT NULL,
                topic TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                received_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE active_milking_sessions (
                id INTEGER PRIMARY KEY,
                farm_id INTEGER NOT NULL,
                cow_tag TEXT NOT NULL,
                device_id TEXT NOT NULL,
                milking_period TEXT NOT NULL DEFAULT 'morning',
                sample_type TEXT NOT NULL DEFAULT 'fresh_raw',
                milk_category TEXT NOT NULL DEFAULT 'mixed_cow_buffalo',
                status TEXT NOT NULL DEFAULT 'ACTIVE',
                started_by INTEGER,
                started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                ended_at TIMESTAMP,
                final_session_id INTEGER
            );
            CREATE TABLE milking_session_telemetry (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                active_session_id INTEGER,
                farm_id INTEGER,
                cow_tag TEXT,
                device_id TEXT NOT NULL,
                sensor_event_id INTEGER NOT NULL,
                assignment_status TEXT NOT NULL,
                received_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        con.commit()
        con.close()

        def test_connection():
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            return conn

        self.connection_factory = test_connection
        self.patch_connection = patch.object(mqtt_client, "get_connection", test_connection)
        self.patch_route_connection = patch.object(dairy_sensor_routes, "get_connection", test_connection)
        self.patch_connection.start()
        self.patch_route_connection.start()

    def tearDown(self):
        self.patch_connection.stop()
        self.patch_route_connection.stop()
        self.temp_dir.cleanup()

    def rows(self):
        con = self.connection_factory()
        try:
            return con.execute(
                "SELECT * FROM milking_session_telemetry ORDER BY id"
            ).fetchall()
        finally:
            con.close()

    def test_telemetry_without_session_is_unassigned(self):
        payload = {"event_id": "test-unassigned", "sensor_type": "milk_ph", "value": 6.7}
        mqtt_client._store_message(
            "navdhara/v1/devices/navdhara_esp32/telemetry",
            json.dumps(payload).encode(),
        )
        rows = self.rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["assignment_status"], "UNASSIGNED")
        self.assertIsNone(rows[0]["active_session_id"])

    def test_telemetry_with_active_session_is_assigned_to_that_cow(self):
        con = self.connection_factory()
        con.execute(
            "INSERT INTO active_milking_sessions(id,farm_id,cow_tag,device_id,status) VALUES(7,3,'COW-7','navdhara_esp32','ACTIVE')"
        )
        con.commit()
        con.close()

        payload = {"event_id": "test-assigned", "milk_weight_kg": 1.25, "milk_ph": 6.7}
        mqtt_client._store_message(
            "navdhara/v1/devices/navdhara_esp32/telemetry",
            json.dumps(payload).encode(),
        )
        rows = self.rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["assignment_status"], "ASSIGNED")
        self.assertEqual(rows[0]["active_session_id"], 7)
        self.assertEqual(rows[0]["farm_id"], 3)
        self.assertEqual(rows[0]["cow_tag"], "COW-7")

    def test_bad_topic_and_invalid_json_are_not_stored(self):
        mqtt_client._store_message("other/topic", b'{"value":1}')
        mqtt_client._store_message(
            "navdhara/v1/devices/navdhara_esp32/telemetry", b"not-json"
        )
        con = self.connection_factory()
        try:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM sensor_events").fetchone()[0], 0)
        finally:
            con.close()

    def test_reading_normalisation_handles_grams_and_sensor_fields(self):
        readings = _normalise_milking_readings([
            {"sensor_type": "weight", "value": 1250, "unit": "g"},
            {"sensor_type": "ph", "value": 6.72},
            {"sensor_type": "turbidity", "value": 14.5},
        ])
        self.assertEqual(readings["milk_weight_kg"], 1.25)
        self.assertEqual(readings["milk_ph"], 6.72)
        self.assertEqual(readings["turbidity_ntu"], 14.5)

    def test_invalid_measurements_are_ignored(self):
        readings = _normalise_milking_readings([
            {"milk_weight_kg": -2, "milk_ph": 18, "turbidity_ntu": -1}
        ])
        self.assertTrue(all(value is None for value in readings.values()))
        self.assertEqual({key: readings[key] for key in (
            "milk_weight_kg", "milk_ph", "turbidity_ntu", "tds_ppm", "milk_temperature_c"
        )}, {
            "milk_weight_kg": None, "milk_ph": None, "turbidity_ntu": None,
            "tds_ppm": None, "milk_temperature_c": None
        })

    def test_full_start_telemetry_finish_flow_saves_cow_wise_record(self):
        con = self.connection_factory()
        con.execute("INSERT INTO cows(cow_tag,farm_id,name) VALUES('COW-7',3,'Test Cow')")
        con.commit()
        con.close()

        user = {"id": 11, "farm_id": 3, "role": "owner"}
        started = start_milking_session(
            MilkingSessionStart(
                cow_tag="COW-7",
                milking_period="morning",
                device_id="navdhara_esp32",
                sample_type="fresh_raw",
                milk_category="cow",
            ),
            current_user=user,
        )
        self.assertEqual(started["status"], "ACTIVE")

        payload = {
            "event_id": "test-session-1",
            "milk_weight_kg": 1.25,
            "milk_ph": 6.72,
            "turbidity_ntu": 14.5,
            "data_source": "SIMULATED_TEST",
        }
        mqtt_client._store_message(
            "navdhara/v1/devices/navdhara_esp32/telemetry",
            json.dumps(payload).encode(),
        )
        finished = finish_milking_session(
            started["active_session_id"],
            current_user=user,
        )
        self.assertEqual(finished["status"], "COMPLETED")
        self.assertEqual(finished["cow_tag"], "COW-7")
        self.assertEqual(finished["milk_weight_kg"], 1.25)
        self.assertEqual(finished["screening"]["overall_status"], "REVIEW_REQUIRED")

        con = self.connection_factory()
        try:
            saved = con.execute("SELECT * FROM milking_sensor_sessions").fetchone()
            active = con.execute("SELECT status FROM active_milking_sessions").fetchone()
            link = con.execute("SELECT assignment_status FROM milking_session_telemetry").fetchone()
            self.assertEqual(saved["cow_tag"], "COW-7")
            self.assertEqual(saved["sample_type"], "fresh_raw")
            self.assertEqual(saved["milk_category"], "cow")
            self.assertEqual(active["status"], "COMPLETED")
            self.assertEqual(link["assignment_status"], "ASSIGNED")
        finally:
            con.close()


    def test_quality_comparison_uses_category_benchmarks_without_inventing_fat_snf(self):
        cow = _build_milk_quality_comparison("cow", 6.72, 12.5)
        buffalo = _build_milk_quality_comparison("buffalo", None, None)
        self.assertEqual(cow["fat"]["minimum_percent"], 3.2)
        self.assertEqual(cow["snf"]["minimum_percent"], 8.3)
        self.assertIsNone(cow["fat"]["measured_percent"])
        self.assertEqual(cow["fat"]["status"], "NOT_MEASURED")
        self.assertEqual(cow["ph"]["status"], "WITHIN_PROVISIONAL_REFERENCE")
        self.assertEqual(buffalo["fat"]["minimum_percent"], 5.0)
        self.assertEqual(buffalo["ph"]["status"], "NOT_MEASURED")
        self.assertEqual(buffalo["overall_status"], "INCOMPLETE_NOT_ENOUGH_PARAMETERS")


if __name__ == "__main__":
    unittest.main()

