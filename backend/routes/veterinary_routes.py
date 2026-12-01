from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import re
import secrets

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from pwdlib import PasswordHash

from backend.database.connection import get_connection
from backend.routes.auth_routes import get_current_user

router = APIRouter(prefix="/veterinary", tags=["Veterinary Care"])
password_hash = PasswordHash.recommended()


def _farm_id(user):
    if user.get("farm_id") is None:
        raise HTTPException(status_code=403, detail="No farm selected.")
    return int(user["farm_id"])


def _require_owner(user):
    if str(user.get("role", "")).lower() != "owner":
        raise HTTPException(status_code=403, detail="Only the farm owner can invite or remove veterinarians.")


def _require_vet(user):
    if str(user.get("role", "")).lower() != "veterinarian":
        raise HTTPException(status_code=403, detail="Veterinarian access required.")


class InvitationCreate(BaseModel):
    email: str = Field(min_length=5, max_length=255)


class InvitationAccept(BaseModel):
    invitation_code: str = Field(min_length=20, max_length=200)
    full_name: str = Field(min_length=2, max_length=150)
    phone: str = Field(min_length=10, max_length=15)
    password: str = Field(min_length=8, max_length=128)
    registration_number: str = Field(min_length=2, max_length=100)
    qualification: str = Field(min_length=2, max_length=150)


class CaseCreate(BaseModel):
    cow_tag: str = Field(min_length=1, max_length=50)
    symptoms: str = Field(min_length=3, max_length=4000)
    observed_since: str | None = Field(default=None, max_length=100)
    severity: str = Field(default="moderate", pattern="^(low|moderate|high|emergency)$")
    appetite_change: str | None = Field(default=None, max_length=500)
    milk_production_change: str | None = Field(default=None, max_length=500)
    measured_temperature_c: float | None = Field(default=None, ge=20, le=50)
    additional_notes: str | None = Field(default=None, max_length=3000)


class ConsultationCreate(BaseModel):
    clinical_observations: str = Field(min_length=3, max_length=5000)
    assessment: str = Field(min_length=3, max_length=3000)
    advice: str = Field(min_length=3, max_length=5000)
    prescription: str | None = Field(default=None, max_length=4000)
    dosage: str | None = Field(default=None, max_length=1000)
    route: str | None = Field(default=None, max_length=100)
    duration: str | None = Field(default=None, max_length=200)
    withdrawal_period_milk: str | None = Field(default=None, max_length=200)
    withdrawal_period_meat: str | None = Field(default=None, max_length=200)
    follow_up_date: date | None = None
    issue_prescription: bool = False


@router.get("/team")
def veterinary_team(current_user: dict = Depends(get_current_user)):
    _require_owner(current_user)
    farm_id = _farm_id(current_user)
    con = get_connection()
    try:
        rows = con.execute(
            """SELECT u.id, u.full_name, u.email, vp.registration_number,
                      vp.qualification, fm.joined_at
               FROM farm_members fm
               JOIN users u ON u.id=fm.user_id
               LEFT JOIN veterinarian_profiles vp ON vp.user_id=u.id
               WHERE fm.farm_id=? AND fm.role='veterinarian'
               ORDER BY fm.joined_at DESC""",
            (farm_id,),
        ).fetchall()
        return {"items": [dict(r) for r in rows]}
    finally:
        con.close()


@router.delete("/team/{veterinarian_id}")
def remove_veterinarian(veterinarian_id: int, current_user: dict = Depends(get_current_user)):
    _require_owner(current_user)
    farm_id = _farm_id(current_user)
    con = get_connection()
    try:
        cur = con.execute(
            "DELETE FROM farm_members WHERE farm_id=? AND user_id=? AND role='veterinarian'",
            (farm_id, veterinarian_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Veterinarian assignment not found.")
        con.commit()
        return {"status": "REMOVED", "message": "Veterinarian access to this farm has been revoked. Existing clinical records are retained."}
    finally:
        con.close()


@router.post("/invitations")
def create_invitation(data: InvitationCreate, current_user: dict = Depends(get_current_user)):
    _require_owner(current_user)
    email = data.email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(status_code=400, detail="Enter a valid email address.")
    farm_id = _farm_id(current_user)
    code = secrets.token_urlsafe(32)
    code_hash = sha256(code.encode()).hexdigest()
    expires = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
    con = get_connection()
    try:
        existing = con.execute(
            "SELECT id FROM users WHERE email=? COLLATE NOCASE", (email,)
        ).fetchone()
        if existing:
            raise HTTPException(status_code=409, detail="This email already has a Navdhara account. Ask the user to contact support before assigning a veterinary role.")
        con.execute(
            """INSERT INTO veterinary_invitations
               (farm_id, email, token_hash, invited_by, expires_at)
               VALUES (?, ?, ?, ?, ?)""",
            (farm_id, email, code_hash, current_user["id"], expires),
        )
        con.commit()
        farm = con.execute("SELECT farm_name FROM farms WHERE id=?", (farm_id,)).fetchone()
        return {
            "status": "INVITED",
            "email": email,
            "farm_name": farm["farm_name"] if farm else "Farm",
            "invitation_code": code,
            "expires_at": expires,
            "message": "Share this one-time code privately with the veterinarian. It expires in 7 days."
        }
    finally:
        con.close()


@router.post("/invitations/accept")
def accept_invitation(data: InvitationAccept):
    if not data.phone.isdigit():
        raise HTTPException(status_code=400, detail="Phone number must contain digits only.")
    code_hash = sha256(data.invitation_code.strip().encode()).hexdigest()
    con = get_connection()
    try:
        invite = con.execute(
            """SELECT * FROM veterinary_invitations
               WHERE token_hash=? AND accepted_at IS NULL""", (code_hash,)
        ).fetchone()
        if not invite:
            raise HTTPException(status_code=400, detail="Invitation is invalid or already used.")
        expiry = datetime.fromisoformat(invite["expires_at"])
        if expiry < datetime.now(timezone.utc):
            raise HTTPException(status_code=410, detail="Invitation has expired. Ask the farm owner for a new one.")
        email = invite["email"].strip().lower()
        if con.execute("SELECT 1 FROM users WHERE email=? COLLATE NOCASE", (email,)).fetchone():
            raise HTTPException(status_code=409, detail="An account with this email already exists.")
        cur = con.execute(
            """INSERT INTO users (full_name, email, phone, password_hash)
               VALUES (?, ?, ?, ?)""",
            (data.full_name.strip(), email, data.phone.strip(), password_hash.hash(data.password)),
        )
        user_id = cur.lastrowid
        con.execute(
            "INSERT INTO farm_members (user_id, farm_id, role) VALUES (?, ?, 'veterinarian')",
            (user_id, invite["farm_id"]),
        )
        con.execute(
            """INSERT INTO veterinarian_profiles
               (user_id, registration_number, qualification)
               VALUES (?, ?, ?)""",
            (user_id, data.registration_number.strip(), data.qualification.strip()),
        )
        con.execute(
            "UPDATE veterinary_invitations SET accepted_at=CURRENT_TIMESTAMP WHERE id=?",
            (invite["id"],),
        )
        con.commit()
        return {"status": "SUCCESS", "message": "Veterinarian account created. Sign in through the Navdhara login page.", "email": email}
    except HTTPException:
        con.rollback()
        raise
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


@router.get("/dashboard")
def veterinarian_dashboard(current_user: dict = Depends(get_current_user)):
    _require_vet(current_user)
    farm_id = _farm_id(current_user)
    con = get_connection()
    try:
        farm = con.execute("SELECT farm_name, farm_location FROM farms WHERE id=?", (farm_id,)).fetchone()
        cows = con.execute(
            "SELECT cow_tag, name, breed, age, gender FROM cows WHERE farm_id=? ORDER BY name",
            (farm_id,),
        ).fetchall()
        cases = con.execute(
            """SELECT vc.*, c.name AS cow_name, u.full_name AS reported_by_name
               FROM veterinary_cases vc
               JOIN cows c ON c.farm_id=vc.farm_id AND c.cow_tag=vc.cow_tag
               JOIN users u ON u.id=vc.reported_by
               WHERE vc.farm_id=? ORDER BY
                 CASE vc.severity WHEN 'emergency' THEN 0 WHEN 'high' THEN 1 WHEN 'moderate' THEN 2 ELSE 3 END,
                 vc.created_at DESC""",
            (farm_id,),
        ).fetchall()
        profile = con.execute(
            "SELECT registration_number, qualification FROM veterinarian_profiles WHERE user_id=?",
            (current_user["id"],),
        ).fetchone()
        return {
            "farm": dict(farm) if farm else {},
            "veterinarian": {"name": current_user["full_name"], **(dict(profile) if profile else {})},
            "cow_count": len(cows),
            "open_case_count": sum(1 for c in cases if c["status"] == "OPEN"),
            "cows": [dict(c) for c in cows],
            "cases": [dict(c) for c in cases],
        }
    finally:
        con.close()


@router.get("/cows/{cow_tag}/health-overview")
def cow_health_overview(cow_tag: str, current_user: dict = Depends(get_current_user)):
    _require_vet(current_user)
    farm_id = _farm_id(current_user)
    con = get_connection()
    try:
        cow = con.execute(
            "SELECT cow_tag, name, breed, age, gender FROM cows WHERE farm_id=? AND cow_tag=?",
            (farm_id, cow_tag),
        ).fetchone()
        if not cow:
            raise HTTPException(status_code=404, detail="Cow not found in your assigned farm.")
        health = con.execute(
            "SELECT * FROM health_records WHERE farm_id=? AND cow_tag=? ORDER BY record_date DESC LIMIT 100",
            (farm_id, cow_tag),
        ).fetchall()
        milk = con.execute(
            "SELECT production_date, morning_litres, afternoon_litres, evening_litres, total_litres, notes FROM milk_records WHERE farm_id=? AND cow_tag=? ORDER BY production_date DESC LIMIT 60",
            (farm_id, cow_tag),
        ).fetchall()
        cases = con.execute(
            "SELECT id, symptoms, severity, status, created_at FROM veterinary_cases WHERE farm_id=? AND cow_tag=? ORDER BY created_at DESC LIMIT 50",
            (farm_id, cow_tag),
        ).fetchall()
        milking = con.execute(
            """SELECT recorded_at, milking_period, milk_weight_kg, milk_ph,
                      turbidity_ntu, overall_screening_status
               FROM milking_sensor_sessions WHERE farm_id=? AND cow_tag=?
               ORDER BY recorded_at DESC LIMIT 60""",
            (farm_id, cow_tag),
        ).fetchall()
        return {"cow": dict(cow), "health_records": [dict(r) for r in health],
                "milk_records": [dict(r) for r in milk], "milking_sensor_sessions": [dict(r) for r in milking],
                "health_cases": [dict(r) for r in cases]}
    finally:
        con.close()


@router.get("/cases")
def list_cases(current_user: dict = Depends(get_current_user)):
    farm_id = _farm_id(current_user)
    con = get_connection()
    try:
        rows = con.execute(
            """SELECT vc.*, c.name AS cow_name, u.full_name AS reported_by_name
               FROM veterinary_cases vc
               JOIN cows c ON c.farm_id=vc.farm_id AND c.cow_tag=vc.cow_tag
               JOIN users u ON u.id=vc.reported_by
               WHERE vc.farm_id=? ORDER BY vc.created_at DESC""",
            (farm_id,),
        ).fetchall()
        return {"items": [dict(r) for r in rows]}
    finally:
        con.close()


@router.post("/cases")
def create_case(data: CaseCreate, current_user: dict = Depends(get_current_user)):
    if str(current_user.get("role", "")).lower() == "veterinarian":
        raise HTTPException(status_code=403, detail="Veterinarians add clinical notes through consultations.")
    farm_id = _farm_id(current_user)
    con = get_connection()
    try:
        cow = con.execute(
            "SELECT 1 FROM cows WHERE farm_id=? AND cow_tag=?", (farm_id, data.cow_tag)
        ).fetchone()
        if not cow:
            raise HTTPException(status_code=404, detail="Cow not found in this farm.")
        cur = con.execute(
            """INSERT INTO veterinary_cases
               (farm_id, cow_tag, reported_by, symptoms, observed_since, severity,
                appetite_change, milk_production_change, measured_temperature_c, additional_notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (farm_id, data.cow_tag, current_user["id"], data.symptoms.strip(),
             data.observed_since, data.severity, data.appetite_change,
             data.milk_production_change, data.measured_temperature_c, data.additional_notes),
        )
        con.commit()
        return {"status": "SUBMITTED", "case_id": cur.lastrowid, "message": "Health concern shared with the farm's assigned veterinarians."}
    finally:
        con.close()


@router.get("/cases/{case_id}/consultations")
def list_consultations(case_id: int, current_user: dict = Depends(get_current_user)):
    farm_id = _farm_id(current_user)
    con = get_connection()
    try:
        case = con.execute(
            "SELECT id FROM veterinary_cases WHERE id=? AND farm_id=?", (case_id, farm_id)
        ).fetchone()
        if not case:
            raise HTTPException(status_code=404, detail="Case not found.")
        rows = con.execute(
            """SELECT vt.*, u.full_name AS veterinarian_name, vp.registration_number,
                      vp.qualification
               FROM veterinary_consultations vt
               JOIN users u ON u.id=vt.veterinarian_id
               LEFT JOIN veterinarian_profiles vp ON vp.user_id=vt.veterinarian_id
               WHERE vt.case_id=? AND vt.farm_id=? ORDER BY vt.created_at DESC""",
            (case_id, farm_id),
        ).fetchall()
        return {"items": [dict(r) for r in rows]}
    finally:
        con.close()


@router.post("/cases/{case_id}/consultations")
def add_consultation(case_id: int, data: ConsultationCreate, current_user: dict = Depends(get_current_user)):
    _require_vet(current_user)
    farm_id = _farm_id(current_user)
    con = get_connection()
    try:
        case = con.execute(
            "SELECT * FROM veterinary_cases WHERE id=? AND farm_id=?", (case_id, farm_id)
        ).fetchone()
        if not case:
            raise HTTPException(status_code=404, detail="Case not found in your assigned farm.")
        profile = con.execute(
            "SELECT registration_number FROM veterinarian_profiles WHERE user_id=?",
            (current_user["id"],),
        ).fetchone()
        if not profile or not profile["registration_number"]:
            raise HTTPException(status_code=403, detail="A professional registration number is required before issuing clinical advice.")
        if data.issue_prescription and not (data.prescription and data.prescription.strip()):
            raise HTTPException(status_code=400, detail="Prescription details are required before issuing a prescription.")
        prescription_status = "ISSUED" if data.issue_prescription else "NOT_ISSUED"
        cur = con.execute(
            """INSERT INTO veterinary_consultations
               (farm_id, case_id, cow_tag, veterinarian_id, clinical_observations,
                assessment, advice, prescription, dosage, route, duration,
                withdrawal_period_milk, withdrawal_period_meat, follow_up_date,
                prescription_status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (farm_id, case_id, case["cow_tag"], current_user["id"],
             data.clinical_observations, data.assessment, data.advice, data.prescription,
             data.dosage, data.route, data.duration, data.withdrawal_period_milk,
             data.withdrawal_period_meat, data.follow_up_date, prescription_status),
        )
        con.execute(
            """INSERT INTO health_records
               (cow_tag, record_type, title, description, record_date, veterinarian,
                medication, next_due_date, farm_id)
               VALUES (?, 'veterinary_consultation', ?, ?, ?, ?, ?, ?, ?)""",
            (case["cow_tag"], data.assessment[:150],
             "Clinical observations: " + data.clinical_observations + "\nAdvice: " + data.advice,
             datetime.now(timezone.utc).date().isoformat(), current_user["full_name"],
             (data.prescription or "") + (" | Dosage: " + data.dosage if data.dosage else ""),
             data.follow_up_date, farm_id),
        )
        con.execute(
            "UPDATE veterinary_cases SET status='REVIEWED', updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (case_id,),
        )
        con.commit()
        return {"status": "SAVED", "consultation_id": cur.lastrowid,
                "prescription_status": prescription_status,
                "message": "Veterinary consultation saved to this cow's permanent health history."}
    except HTTPException:
        con.rollback()
        raise
    finally:
        con.close()
