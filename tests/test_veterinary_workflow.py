import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.database import init_db, dairy_sensor_schema
from backend.routes import veterinary_routes as vet


class VeterinaryWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "vet_test.db"

        def connect():
            con = sqlite3.connect(self.db_path)
            con.row_factory = sqlite3.Row
            return con

        self.connect = connect
        self.init_patch = patch.object(init_db, "get_connection", connect)
        self.vet_patch = patch.object(vet, "get_connection", connect)
        self.dairy_patch = patch.object(dairy_sensor_schema, "get_connection", connect)
        self.init_patch.start()
        self.vet_patch.start()
        self.dairy_patch.start()
        init_db.create_tables()
        dairy_sensor_schema.create_dairy_sensor_tables()

        con = connect()
        con.execute(
            "INSERT INTO users (full_name,email,phone,password_hash) VALUES (?,?,?,?)",
            ("Farm Owner", "owner@example.test", "9999999999", "hash"),
        )
        self.owner_id = con.execute("SELECT last_insert_rowid()").fetchone()[0]
        con.execute(
            "INSERT INTO farms (farm_name,farm_location,cow_count) VALUES (?,?,?)",
            ("Test Farm", "Test District", "1"),
        )
        self.farm_id = con.execute("SELECT last_insert_rowid()").fetchone()[0]
        con.execute(
            "INSERT INTO farm_members (user_id,farm_id,role) VALUES (?,?,?)",
            (self.owner_id, self.farm_id, "owner"),
        )
        con.execute(
            "INSERT INTO cows (cow_tag,name,breed,farm_id) VALUES (?,?,?,?)",
            ("COW-T1", "Moti", "Gir", self.farm_id),
        )
        con.commit()
        con.close()
        self.owner = {"id": self.owner_id, "full_name": "Farm Owner",
                      "farm_id": self.farm_id, "role": "owner"}

    def tearDown(self):
        self.dairy_patch.stop()
        self.vet_patch.stop()
        self.init_patch.stop()
        self.temp.cleanup()

    def test_invite_accept_case_consultation_and_farm_scoping(self):
        invite = vet.create_invitation(vet.InvitationCreate(email="doctor@example.test"), self.owner)
        self.assertEqual(invite["status"], "INVITED")
        accepted = vet.accept_invitation(vet.InvitationAccept(
            invitation_code=invite["invitation_code"],
            full_name="Dr Vet", phone="8888888888", password="secure-pass-123",
            registration_number="REG-12345", qualification="BVSc & AH",
        ))
        self.assertEqual(accepted["status"], "SUCCESS")

        con = self.connect()
        row = con.execute(
            "SELECT u.id, fm.role FROM users u JOIN farm_members fm ON fm.user_id=u.id WHERE u.email=?",
            ("doctor@example.test",),
        ).fetchone()
        vet_id = row["id"]
        self.assertEqual(row["role"], "veterinarian")
        con.close()

        doctor = {"id": vet_id, "full_name": "Dr Vet", "farm_id": self.farm_id, "role": "veterinarian"}
        dashboard = vet.veterinarian_dashboard(doctor)
        self.assertEqual(dashboard["cow_count"], 1)
        self.assertEqual(dashboard["farm"]["farm_name"], "Test Farm")

        case = vet.create_case(vet.CaseCreate(
            cow_tag="COW-T1", symptoms="Not eating and appears lethargic",
            severity="high", observed_since="Since morning",
        ), self.owner)
        self.assertEqual(case["status"], "SUBMITTED")

        saved = vet.add_consultation(case["case_id"], vet.ConsultationCreate(
            clinical_observations="Examination performed by attending veterinarian",
            assessment="Requires in-person follow-up",
            advice="Monitor closely and arrange a physical examination",
            prescription="Example medicine", dosage="As directed after examination",
            issue_prescription=True,
        ), doctor)
        self.assertEqual(saved["prescription_status"], "ISSUED")

        history = vet.list_consultations(case["case_id"], self.owner)
        self.assertEqual(len(history["items"]), 1)
        self.assertEqual(history["items"][0]["veterinarian_name"], "Dr Vet")

        overview = vet.cow_health_overview("COW-T1", doctor)
        self.assertEqual(len(overview["health_records"]), 1)
        self.assertEqual(overview["health_records"][0]["veterinarian"], "Dr Vet")

        with self.assertRaises(Exception):
            vet.cow_health_overview("COW-T1", {**doctor, "farm_id": self.farm_id + 999})

    def test_owner_can_revoke_veterinarian_access(self):
        invite = vet.create_invitation(vet.InvitationCreate(email="doctor2@example.test"), self.owner)
        vet.accept_invitation(vet.InvitationAccept(
            invitation_code=invite["invitation_code"], full_name="Dr Two",
            phone="7777777777", password="secure-pass-456",
            registration_number="REG-67890", qualification="BVSc",
        ))
        con = self.connect()
        vet_id = con.execute("SELECT id FROM users WHERE email='doctor2@example.test'").fetchone()["id"]
        con.close()
        result = vet.remove_veterinarian(vet_id, self.owner)
        self.assertEqual(result["status"], "REMOVED")

    def test_invitation_is_single_use(self):
        invite = vet.create_invitation(vet.InvitationCreate(email="doctor3@example.test"), self.owner)
        data = vet.InvitationAccept(
            invitation_code=invite["invitation_code"], full_name="Dr Three",
            phone="6666666666", password="secure-pass-789",
            registration_number="REG-333", qualification="BVSc",
        )
        vet.accept_invitation(data)
        with self.assertRaises(Exception):
            vet.accept_invitation(data)


if __name__ == "__main__":
    unittest.main()
