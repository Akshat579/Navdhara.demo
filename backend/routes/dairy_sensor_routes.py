import json
from datetime import datetime
from typing import Optional, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from backend.database.connection import get_connection
from backend.routes.auth_routes import get_current_user

router = APIRouter(prefix="/dairy-sensors", tags=["Dairy Sensor Sessions"])

def farm_id_for(user):
    farm_id = user.get("farm_id")
    if farm_id is None:
        raise HTTPException(status_code=403, detail="No active farm selected.")
    return int(farm_id)

def manager_only(user):
    if str(user.get("role", "")).lower() not in ("owner", "manager"):
        raise HTTPException(status_code=403, detail="Only owners and managers can record or calibrate dairy sensors.")

class CalibrationCreate(BaseModel):
    device_id: str = Field(min_length=2, max_length=100)
    sensor_type: Literal["ph", "turbidity", "load_cell", "dht11_temperature", "dht11_humidity", "mq135"]
    reference_value: float
    measured_value: Optional[float] = None
    unit: str = Field(min_length=1, max_length=30)
    method: str = Field(min_length=5, max_length=500)
    calibration_factor: Optional[float] = None
    verified: bool = False
    notes: Optional[str] = None

class MilkingSessionStart(BaseModel):
    cow_tag: str = Field(min_length=1, max_length=50)
    milking_period: Literal["morning", "afternoon", "evening"]
    device_id: str = Field(min_length=2, max_length=100)
    sample_type: Literal["fresh_raw", "pasteurised"] = "fresh_raw"
    milk_category: Literal["cow", "buffalo", "mixed_cow_buffalo"] = "mixed_cow_buffalo"


class MilkingSessionCreate(BaseModel):
    cow_tag: str = Field(min_length=1, max_length=50)
    milking_period: Literal["morning", "afternoon", "evening"]
    sample_type: Literal["fresh_raw", "pasteurised"] = "fresh_raw"
    milk_category: Literal["cow", "buffalo", "mixed_cow_buffalo"] = "mixed_cow_buffalo"
    milk_weight_kg: float = Field(gt=0, le=200)
    milk_ph: Optional[float] = Field(default=None, ge=0, le=14)
    turbidity_ntu: Optional[float] = Field(default=None, ge=0, le=10000)
    device_id: str = Field(min_length=2, max_length=100)
    notes: Optional[str] = None

@router.post("/sessions/start")
def start_milking_session(data: MilkingSessionStart, current_user: dict = Depends(get_current_user)):
    manager_only(current_user)
    farm_id = farm_id_for(current_user)
    con = get_connection()
    try:
        cow = con.execute(
            "SELECT cow_tag FROM cows WHERE cow_tag=? AND farm_id=?",
            (data.cow_tag, farm_id),
        ).fetchone()
        if not cow:
            raise HTTPException(status_code=404, detail="Cow not found in your active farm.")
        # A physical ESP32 can belong to only one active session across all farms.
        # Cow tags remain farm-scoped, while device IDs are globally unique hardware IDs.
        existing = con.execute(
            """SELECT id, farm_id, cow_tag, device_id FROM active_milking_sessions
               WHERE status='ACTIVE' AND (device_id=? OR (farm_id=? AND cow_tag=?))""",
            (data.device_id, farm_id, data.cow_tag),
        ).fetchone()
        if existing:
            # One physical device can feed only one cow session at a time.
            # Multiple historical sessions per cow are allowed after each session is finished.
            raise HTTPException(
                status_code=409,
                detail=(
                    f"ESP32 {existing['device_id']} is currently assigned to "
                    f"{existing['cow_tag']} (active session #{existing['id']}). "
                    "Finish that session to save its readings before starting another cow. "
                    "A cow can have unlimited completed sessions across dates and milking periods."
                ),
            )
        cur = con.execute(
            """INSERT INTO active_milking_sessions
               (farm_id, cow_tag, device_id, milking_period, sample_type, milk_category, started_by)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (farm_id, data.cow_tag, data.device_id, data.milking_period,
             data.sample_type, data.milk_category, current_user.get("id")),
        )
        con.commit()
        return {"status": "ACTIVE", "active_session_id": cur.lastrowid,
                "cow_tag": data.cow_tag, "device_id": data.device_id}
    finally:
        con.close()


def _build_milk_quality_comparison(milk_category, milk_ph, turbidity_ntu):
    """
    Build an honest comparison against Indian milk-composition minimums.
    Fat/SNF are reference-only until a suitable analyser or lab result is supplied.
    pH band remains provisional; turbidity has no validated threshold here.
    """
    standards = {
        "cow": {"fat_min_percent": 3.2, "snf_min_percent": 8.3},
        "buffalo": {"fat_min_percent": 5.0, "snf_min_percent": 9.0},
        "mixed_cow_buffalo": {"fat_min_percent": 4.5, "snf_min_percent": 8.5},
    }
    reference = standards.get(milk_category, standards["mixed_cow_buffalo"])
    ph_status = (
        "NOT_MEASURED" if milk_ph is None else
        "WITHIN_PROVISIONAL_REFERENCE" if 6.6 <= float(milk_ph) <= 6.8 else
        "OUTSIDE_PROVISIONAL_REFERENCE"
    )
    turbidity_status = "MEASURED_REFERENCE_NOT_VALIDATED" if turbidity_ntu is not None else "NOT_MEASURED"
    return {
        "milk_category": milk_category,
        "reference_basis": "FSSAI compositional minimum benchmark; applicability depends on the milk/product standard.",
        "fat": {"measured_percent": None, "minimum_percent": reference["fat_min_percent"], "status": "NOT_MEASURED"},
        "snf": {"measured_percent": None, "minimum_percent": reference["snf_min_percent"], "status": "NOT_MEASURED"},
        "ph": {"measured": milk_ph, "reference_range": "6.6-6.8 (provisional)", "status": ph_status},
        "turbidity": {"measured_ntu": turbidity_ntu, "reference": "No validated threshold configured", "status": turbidity_status},
        "overall_status": (
            "FLAG_FOR_REVIEW" if ph_status == "OUTSIDE_PROVISIONAL_REFERENCE" else
            "INCOMPLETE_NOT_ENOUGH_PARAMETERS" if milk_ph is None or turbidity_ntu is None else
            "PARTIAL_SCREENING_ONLY"
        ),
        "notice": "Fat and SNF are not measured by the connected sensors. pH range is provisional; turbidity reference is not validated. This comparison is not a food-safety or regulatory compliance certificate."
    }


def _normalise_milking_readings(payloads):
    latest = {
        "milk_weight_kg": None, "milk_ph": None, "turbidity_ntu": None,
        "turbidity_raw_adc": None, "turbidity_voltage_v": None,
        "tds_ppm": None, "milk_temperature_c": None,
        "tds_raw_adc": None, "tds_voltage_v": None,
        "dht_temperature_c": None, "dht_temperature_f": None,
        "humidity_percent": None, "heat_index_c": None, "heat_index_f": None,
        "dew_point_c": None, "mq135_raw_adc": None, "mq135_voltage_v": None,
        "ds18b20_connected": None, "ds18b20_temperature_c": None,
        "ds18b20_temperature_f": None, "ds18b20_temperature_k": None,
    }
    for payload in payloads:
        # Prefer explicit, already-normalised fields from the ESP32 firmware.
        candidates = {
            "milk_weight_kg": payload.get("milk_weight_kg", payload.get("weight_kg")),
            "milk_ph": payload.get("milk_ph", payload.get("ph")),
            "turbidity_ntu": payload.get("turbidity_ntu", payload.get("turbidity")),
            "turbidity_raw_adc": payload.get("turbidity_raw_adc", payload.get("turbRaw", payload.get("turbidity_raw"))),
            "turbidity_voltage_v": payload.get("turbidity_voltage_v", payload.get("turbVoltage", payload.get("turbidity_voltage", payload.get("turbidity_v")))),
            "tds_ppm": payload.get("tds_ppm", payload.get("tdsEstimate", payload.get("tds"))),
            "milk_temperature_c": payload.get("milk_temperature_c", payload.get("dsTempC", payload.get("ds18b20_temperature_c"))),
            "tds_raw_adc": payload.get("tdsRaw", payload.get("tds_raw_adc")),
            "tds_voltage_v": payload.get("tdsVoltage", payload.get("tds_voltage_v")),
            "dht_temperature_c": payload.get("dhtTempC", payload.get("temperature_c")),
            "dht_temperature_f": payload.get("dhtTempF"),
            "humidity_percent": payload.get("humidity", payload.get("humidity_percent")),
            "heat_index_c": payload.get("heatIndexC"),
            "heat_index_f": payload.get("heatIndexF"),
            "dew_point_c": payload.get("dewPoint", payload.get("dew_point_c")),
            "mq135_raw_adc": payload.get("mqRaw", payload.get("mq135_raw_adc")),
            "mq135_voltage_v": payload.get("mqVoltage", payload.get("mq135_voltage_v")),
            "ds18b20_connected": payload.get("dsConnected", payload.get("ds18b20_connected")),
            "ds18b20_temperature_c": payload.get("dsTempC", payload.get("ds18b20_temperature_c")),
            "ds18b20_temperature_f": payload.get("dsTempF", payload.get("ds18b20_temperature_f")),
            "ds18b20_temperature_k": payload.get("dsTempK", payload.get("ds18b20_temperature_k")),
        }
        sensor_type = str(payload.get("sensor_type", "")).lower()
        if payload.get("value") is not None:
            if sensor_type in ("weight", "load_cell", "hx711", "milk_weight"):
                value = payload.get("value")
                unit = str(payload.get("unit", "")).lower()
                try:
                    value = float(value)
                    if unit in ("g", "gram", "grams"):
                        value /= 1000
                    elif unit not in ("kg", "kilogram", "kilograms"):
                        value = None
                except (TypeError, ValueError):
                    value = None
                candidates["milk_weight_kg"] = candidates["milk_weight_kg"] if candidates["milk_weight_kg"] is not None else value
            elif sensor_type in ("ph", "milk_ph", "ph_sensor"):
                candidates["milk_ph"] = candidates["milk_ph"] if candidates["milk_ph"] is not None else payload.get("value")
            elif sensor_type in ("turbidity", "turbidity_ntu"):
                candidates["turbidity_ntu"] = candidates["turbidity_ntu"] if candidates["turbidity_ntu"] is not None else payload.get("value")
        for key, value in candidates.items():
            if latest[key] is not None or value is None:
                continue
            if key == "ds18b20_connected":
                latest[key] = bool(value)
                continue
            try:
                number = float(value)
            except (TypeError, ValueError):
                continue
            if key in ("turbidity_raw_adc", "tds_raw_adc", "mq135_raw_adc") and not (0 <= number <= 4095):
                continue
            if key.endswith("_voltage_v") and not (0 <= number <= 5):
                continue
            if key == "milk_weight_kg" and not (0 < number <= 200):
                continue
            if key == "milk_ph" and not (0 <= number <= 14):
                continue
            if key == "turbidity_ntu" and not (0 <= number <= 10000):
                continue
            if key == "turbidity_raw_adc" and not (0 <= number <= 4095):
                continue
            if key == "turbidity_voltage_v" and not (0 <= number <= 5):
                continue
            if key == "tds_ppm" and not (0 <= number <= 5000):
                continue
            if key == "milk_temperature_c" and not (-20 <= number <= 100):
                continue
            latest[key] = number
    return latest


@router.get("/sessions/active/{active_session_id}/readings")
def get_active_milking_readings(active_session_id: int, current_user: dict = Depends(get_current_user)):
    farm_id = farm_id_for(current_user)
    con = get_connection()
    try:
        active = con.execute(
            "SELECT id FROM active_milking_sessions WHERE id=? AND farm_id=? AND status='ACTIVE'",
            (active_session_id, farm_id),
        ).fetchone()
        if not active:
            raise HTTPException(status_code=404, detail="Active milking session not found.")
        rows = con.execute(
            """SELECT e.payload_json, e.received_at FROM milking_session_telemetry t
               JOIN sensor_events e ON e.id=t.sensor_event_id
               WHERE t.active_session_id=? AND t.assignment_status='ASSIGNED'
               ORDER BY t.received_at DESC LIMIT 100""",
            (active_session_id,),
        ).fetchall()
        payloads = []
        for row in rows:
            try:
                payloads.append(json.loads(row["payload_json"]))
            except (TypeError, ValueError):
                continue
        return {"active_session_id": active_session_id,
                "readings": _normalise_milking_readings(payloads),
                "last_received_at": rows[0]["received_at"] if rows else None,
                "message_count": len(rows)}
    finally:
        con.close()


@router.get("/sessions/active")
def get_active_milking_sessions(current_user: dict = Depends(get_current_user)):
    farm_id = farm_id_for(current_user)
    con = get_connection()
    try:
        rows = con.execute(
            """SELECT a.*, c.name AS cow_name FROM active_milking_sessions a
               JOIN cows c ON c.farm_id=a.farm_id AND c.cow_tag=a.cow_tag
               WHERE a.farm_id=? AND a.status='ACTIVE' ORDER BY a.started_at DESC""",
            (farm_id,),
        ).fetchall()
        return {"items": [dict(row) for row in rows]}
    finally:
        con.close()


@router.post("/sessions/{active_session_id}/finish")
def finish_milking_session(active_session_id: int, current_user: dict = Depends(get_current_user)):
    manager_only(current_user)
    farm_id = farm_id_for(current_user)
    con = get_connection()
    try:
        active = con.execute(
            """SELECT * FROM active_milking_sessions
               WHERE id=? AND farm_id=? AND status='ACTIVE'""",
            (active_session_id, farm_id),
        ).fetchone()
        if not active:
            raise HTTPException(status_code=404, detail="Active milking session not found.")
        rows = con.execute(
            """SELECT e.payload_json FROM milking_session_telemetry t
               JOIN sensor_events e ON e.id=t.sensor_event_id
               WHERE t.active_session_id=? AND t.assignment_status='ASSIGNED'
               ORDER BY t.received_at DESC LIMIT 100""",
            (active_session_id,),
        ).fetchall()
        payloads = []
        for row in rows:
            try:
                payloads.append(json.loads(row["payload_json"]))
            except (TypeError, ValueError):
                continue
        readings = _normalise_milking_readings(payloads)
        weight = readings["milk_weight_kg"]
        ph = readings["milk_ph"]
        turbidity = readings["turbidity_ntu"]
        if weight is None:
            raise HTTPException(
                status_code=409,
                detail="No valid milk_weight_kg/weight_kg reading found for this session. Session remains active; check the load-cell payload."
            )
        ph_screening = (
            "NOT_RECORDED" if ph is None else
            "WITHIN_PROVISIONAL_REFERENCE" if 6.6 <= ph <= 6.8 else
            "OUTSIDE_PROVISIONAL_REFERENCE"
        )
        turbidity_screening = "MEASURED_THRESHOLD_NOT_VALIDATED" if turbidity is not None else "NOT_RECORDED"
        overall_screening = (
            "FLAG_FOR_REVIEW" if ph_screening == "OUTSIDE_PROVISIONAL_REFERENCE" else
            "INCOMPLETE" if ph is None or turbidity is None else
            "REVIEW_REQUIRED"
        )
        calibration_rows = con.execute(
            """SELECT sensor_type FROM dairy_sensor_calibrations
               WHERE farm_id=? AND device_id=? AND verified=1
               GROUP BY sensor_type""",
            (farm_id, active["device_id"]),
        ).fetchall()
        calibrated = {row["sensor_type"] for row in calibration_rows}
        # Preserve the actual sensor output even when NTU calibration is unavailable.
        existing_columns = {row[1] for row in con.execute("PRAGMA table_info(milking_sensor_sessions)")}
        if "turbidity_raw_adc" not in existing_columns:
            con.execute("ALTER TABLE milking_sensor_sessions ADD COLUMN turbidity_raw_adc REAL")
        if "turbidity_voltage_v" not in existing_columns:
            con.execute("ALTER TABLE milking_sensor_sessions ADD COLUMN turbidity_voltage_v REAL")
        cur = con.execute(
            """INSERT INTO milking_sensor_sessions
               (farm_id, cow_tag, device_id, milking_period, sample_type, milk_category,
                milk_weight_kg, milk_ph, turbidity_ntu, turbidity_raw_adc, turbidity_voltage_v,
                ph_calibration_status, turbidity_calibration_status, load_cell_calibration_status,
                ph_screening_status, turbidity_screening_status, overall_screening_status, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (farm_id, active["cow_tag"], active["device_id"], active["milking_period"],
             active["sample_type"], active["milk_category"], weight, ph, turbidity,
             readings["turbidity_raw_adc"], readings["turbidity_voltage_v"],
             "RECORDED" if "ph" in calibrated else "UNCALIBRATED",
             "RECORDED" if "turbidity" in calibrated else "UNCALIBRATED",
             "RECORDED" if "load_cell" in calibrated else "UNCALIBRATED",
             ph_screening, turbidity_screening, overall_screening,
             "Automatically captured from assigned ESP32 telemetry. Raw turbidity ADC/voltage retained; NTU requires calibration. pH band is provisional."),
        )
        con.execute(
            """UPDATE active_milking_sessions SET status='COMPLETED',
               ended_at=CURRENT_TIMESTAMP, final_session_id=? WHERE id=? AND farm_id=?""",
            (cur.lastrowid, active_session_id, farm_id),
        )
        con.commit()
        quality_comparison = _build_milk_quality_comparison(active["milk_category"], ph, turbidity)
        return {"status": "COMPLETED", "active_session_id": active_session_id,
                "session_id": cur.lastrowid, "cow_tag": active["cow_tag"],
                "milk_weight_kg": weight, "milk_ph": ph, "turbidity_ntu": turbidity,
                "turbidity_raw_adc": readings["turbidity_raw_adc"],
                "turbidity_voltage_v": readings["turbidity_voltage_v"],
                "screening": {
                    "ph_status": ph_screening,
                    "ph_reference": "Provisional 6.6–6.8",
                    "turbidity_status": turbidity_screening,
                    "overall_status": overall_screening,
                    "notice": "Screening aid only. Turbidity threshold is not validated; this is not a food-safety certification."
                },
                "quality_comparison": quality_comparison}
    finally:
        con.close()


@router.get("/calibrations")
def list_calibrations(current_user: dict = Depends(get_current_user)):
    farm_id = farm_id_for(current_user)
    con = get_connection()
    try:
        rows = con.execute(
            "SELECT * FROM dairy_sensor_calibrations WHERE farm_id=? ORDER BY calibrated_at DESC LIMIT 200",
            (farm_id,),
        ).fetchall()
        return {"items": [dict(row) for row in rows]}
    finally:
        con.close()

@router.post("/calibrations")
def create_calibration(data: CalibrationCreate, current_user: dict = Depends(get_current_user)):
    manager_only(current_user)
    farm_id = farm_id_for(current_user)
    con = get_connection()
    try:
        cur = con.execute(
            """INSERT INTO dairy_sensor_calibrations
            (farm_id, device_id, sensor_type, reference_value, measured_value, unit,
             method, calibration_factor, verified, notes, calibrated_by)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (farm_id, data.device_id, data.sensor_type, data.reference_value,
             data.measured_value, data.unit, data.method, data.calibration_factor,
             int(data.verified), data.notes, current_user.get("id")),
        )
        con.commit()
        return {"status": "RECORDED", "calibration_id": cur.lastrowid,
                "message": "Calibration record saved. This does not automatically calibrate the physical sensor."}
    finally:
        con.close()

@router.get("/sessions")
def list_sessions(
    cow_tag: Optional[str] = None,
    limit: int = Query(default=100, ge=1, le=500),
    current_user: dict = Depends(get_current_user),
):
    farm_id = farm_id_for(current_user)
    con = get_connection()
    try:
        sql = """SELECT s.*, c.name AS cow_name
                 FROM milking_sensor_sessions s
                 JOIN cows c ON c.cow_tag=s.cow_tag AND c.farm_id=s.farm_id
                 WHERE s.farm_id=?"""
        args = [farm_id]
        if cow_tag:
            sql += " AND s.cow_tag=?"
            args.append(cow_tag)
        sql += " ORDER BY s.recorded_at DESC LIMIT ?"
        args.append(limit)
        items = []
        for row in con.execute(sql, args).fetchall():
            item = dict(row)
            item["quality_comparison"] = _build_milk_quality_comparison(
                item.get("milk_category", "mixed_cow_buffalo"),
                item.get("milk_ph"), item.get("turbidity_ntu")
            )
            items.append(item)
        return {"items": items}
    finally:
        con.close()

@router.post("/sessions")
def create_session(data: MilkingSessionCreate, current_user: dict = Depends(get_current_user)):
    manager_only(current_user)
    farm_id = farm_id_for(current_user)
    con = get_connection()
    try:
        cow = con.execute(
            "SELECT cow_tag FROM cows WHERE cow_tag=? AND farm_id=?",
            (data.cow_tag, farm_id),
        ).fetchone()
        if not cow:
            raise HTTPException(status_code=404, detail="Cow not found in your active farm.")
        calibration_rows = con.execute(
            """SELECT sensor_type, MAX(calibrated_at) AS calibrated_at
               FROM dairy_sensor_calibrations WHERE farm_id=? AND device_id=? AND verified=1
               GROUP BY sensor_type""",
            (farm_id, data.device_id),
        ).fetchall()
        calibrated = {row["sensor_type"] for row in calibration_rows}
        cur = con.execute(
            """INSERT INTO milking_sensor_sessions
            (farm_id, cow_tag, device_id, milking_period, sample_type, milk_category,
             milk_weight_kg, milk_ph, turbidity_ntu, ph_calibration_status,
             turbidity_calibration_status, load_cell_calibration_status, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (farm_id, data.cow_tag, data.device_id, data.milking_period,
             data.sample_type, data.milk_category, data.milk_weight_kg, data.milk_ph, data.turbidity_ntu,
             "RECORDED" if "ph" in calibrated else "UNCALIBRATED",
             "RECORDED" if "turbidity" in calibrated else "UNCALIBRATED",
             "RECORDED" if "load_cell" in calibrated else "UNCALIBRATED",
             data.notes),
        )
        con.commit()
        return {"status": "RECORDED", "session_id": cur.lastrowid,
                "calibration_status": {
                    "ph": "RECORDED" if "ph" in calibrated else "UNCALIBRATED",
                    "turbidity": "RECORDED" if "turbidity" in calibrated else "UNCALIBRATED",
                    "load_cell": "RECORDED" if "load_cell" in calibrated else "UNCALIBRATED",
                }}
    finally:
        con.close()


@router.get("/analytics/production")
def production_analytics(current_user: dict = Depends(get_current_user)):
    """Farm-wide production summaries from completed milking sessions."""
    farm_id = farm_id_for(current_user)
    con = get_connection()
    try:
        totals = con.execute(
            """SELECT COUNT(*) AS session_count, COALESCE(SUM(milk_weight_kg),0) AS total_kg,
                      COUNT(DISTINCT cow_tag) AS producing_cows
               FROM milking_sensor_sessions WHERE farm_id=?""", (farm_id,)
        ).fetchone()
        daily = con.execute(
            """SELECT DATE(recorded_at) AS day, COUNT(*) AS sessions,
                      ROUND(SUM(milk_weight_kg),3) AS milk_kg
               FROM milking_sensor_sessions WHERE farm_id=?
                 AND DATE(recorded_at)>=DATE('now','-13 days')
               GROUP BY DATE(recorded_at) ORDER BY day""", (farm_id,)
        ).fetchall()
        cows = con.execute(
            """SELECT c.cow_tag,c.name,COUNT(s.id) AS session_count,
                      ROUND(COALESCE(SUM(s.milk_weight_kg),0),3) AS total_kg,
                      ROUND(COALESCE(AVG(s.milk_weight_kg),0),3) AS avg_session_kg,
                      MAX(s.recorded_at) AS last_milked_at
               FROM cows c LEFT JOIN milking_sensor_sessions s
                 ON s.cow_tag=c.cow_tag AND s.farm_id=c.farm_id
               WHERE c.farm_id=? GROUP BY c.cow_tag,c.name
               ORDER BY total_kg DESC,c.name COLLATE NOCASE""", (farm_id,)
        ).fetchall()
        recent = con.execute(
            """SELECT cow_tag,
                      SUM(CASE WHEN DATE(recorded_at)>=DATE('now','-6 days') THEN milk_weight_kg ELSE 0 END) AS recent_7d,
                      SUM(CASE WHEN DATE(recorded_at)>=DATE('now','-13 days')
                                AND DATE(recorded_at)<DATE('now','-6 days') THEN milk_weight_kg ELSE 0 END) AS previous_7d
               FROM milking_sensor_sessions WHERE farm_id=? GROUP BY cow_tag""", (farm_id,)
        ).fetchall()
        cow_map = {row["cow_tag"]: row["name"] for row in cows}
        alerts = []
        for row in recent:
            previous = float(row["previous_7d"] or 0)
            current = float(row["recent_7d"] or 0)
            if previous > 0 and current < previous * 0.8:
                alerts.append({
                    "cow_tag": row["cow_tag"], "cow_name": cow_map.get(row["cow_tag"], row["cow_tag"]),
                    "type": "PRODUCTION_DROP_REVIEW", "recent_7d_kg": round(current,3),
                    "previous_7d_kg": round(previous,3),
                    "change_percent": round((current-previous)/previous*100,1),
                    "message": "Production is over 20% lower than the previous 7-day period. Review milking completeness, feed, environment and health records."
                })
        return {
            "totals": {"completed_sessions": int(totals["session_count"] or 0),
                       "lifetime_milk_kg": round(float(totals["total_kg"] or 0),3),
                       "producing_cows": int(totals["producing_cows"] or 0)},
            "daily": [dict(row) for row in daily],
            "cow_leaderboard": [dict(row) for row in cows],
            "alerts": alerts, "quantity_unit": "kg",
            "notice": "Completed sessions only; active sessions are excluded until saved. Alerts are review prompts, not veterinary diagnoses."
        }
    finally:
        con.close()
