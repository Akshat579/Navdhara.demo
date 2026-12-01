import json

from fastapi import APIRouter, Depends, Query

from backend.database.connection import get_connection
from backend.routes.auth_routes import get_current_user

router = APIRouter(prefix="/sensors", tags=["Sensor Monitoring"])


def _decode_event(row):
    payload = json.loads(row["payload_json"])
    return {"device_id": row["device_id"], "received_at": row["received_at"], **payload}


def _get_live_events(connection, limit=500):
    rows = connection.execute(
        """SELECT device_id, payload_json, received_at
           FROM sensor_events ORDER BY id DESC LIMIT ?""",
        (limit,),
    ).fetchall()
    events = []
    for row in rows:
        try:
            event = _decode_event(row)
        except (TypeError, ValueError, json.JSONDecodeError):
            continue
        # Include explicitly labelled simulator events for dashboard integration tests.
        # Physical firmware events continue to use LIVE_SENSOR.
        if event.get("data_source") in ("LIVE_SENSOR", "SIMULATED"):
            events.append(event)
    return events


@router.get("/latest")
def get_latest_sensor_readings(current_user: dict = Depends(get_current_user)):
    connection = get_connection()
    try:
        events = _get_live_events(connection, 2000)
        latest_by_device = {}
        for event in events:
            device_id = event["device_id"]
            if device_id not in latest_by_device:
                latest_by_device[device_id] = event
        devices = list(latest_by_device.values())
        return {
            "devices": devices,
            "total_devices": len(devices),
        }
    finally:
        connection.close()


@router.get("/heat-stress")
def get_cow_heat_stress_profiles(current_user: dict = Depends(get_current_user)):
    """Show cow-wise profiles against the shared farm environment reading."""
    farm_id = current_user.get("farm_id")
    if farm_id is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=403, detail="No active farm selected.")

    connection = get_connection()
    try:
        cow_rows = connection.execute(
            """SELECT cow_tag, name, breed
               FROM cows WHERE farm_id = ? ORDER BY name COLLATE NOCASE""",
            (int(farm_id),),
        ).fetchall()
        events = _get_live_events(connection, 2000)
        latest = events[0] if events else None

        # Build a shared farm-environment timeline. It is deliberately copied
        # into each cow profile as exposure context, never as cow-specific sensing.
        from datetime import datetime
        timeline = []
        parsed_samples = []
        for event in reversed(events):
            try:
                temp_value = float(event.get("temperature_c"))
                humidity_value = float(event.get("humidity_percent"))
                if not (-20 <= temp_value <= 60 and 0 <= humidity_value <= 100):
                    continue
                sample_thi = (1.8 * temp_value + 32) - (0.55 - 0.0055 * humidity_value) * (1.8 * temp_value - 26)
                sample_risk = "HIGH" if sample_thi >= 80 else "MODERATE" if sample_thi >= 72 else "MILD" if sample_thi >= 68 else "LOW"
                stamp = datetime.fromisoformat(str(event.get("received_at")).replace("Z", "+00:00"))
                parsed_samples.append((stamp, {
                    "received_at": event.get("received_at"),
                    "temperature_c": round(temp_value, 1),
                    "humidity_percent": round(humidity_value, 1),
                    "thi": round(sample_thi, 1),
                    "risk": sample_risk,
                }))
            except (TypeError, ValueError):
                continue

        # Estimate exposure only across consecutive samples no more than 5 min apart;
        # large gaps are unknown and are not counted as continuous exposure.
        exposure_minutes = {"LOW": 0.0, "MILD": 0.0, "MODERATE": 0.0, "HIGH": 0.0}
        for index in range(1, len(parsed_samples)):
            previous_time, previous_sample = parsed_samples[index - 1]
            current_time, _ = parsed_samples[index]
            minutes = (current_time - previous_time).total_seconds() / 60
            if 0 < minutes <= 5:
                exposure_minutes[previous_sample["risk"]] += minutes
        timeline = [sample for _, sample in parsed_samples[-120:]]

        temperature = latest.get("temperature_c") if latest else None
        humidity = latest.get("humidity_percent") if latest else None
        thi = None
        risk = "NO_DATA"
        label = "Waiting for environmental data"

        if temperature is not None and humidity is not None:
            temperature = float(temperature)
            humidity = float(humidity)
            if -20 <= temperature <= 60 and 0 <= humidity <= 100:
                thi = (1.8 * temperature + 32) - (0.55 - 0.0055 * humidity) * (1.8 * temperature - 26)
                if thi >= 80:
                    risk, label = "HIGH", "High environmental heat-risk"
                elif thi >= 72:
                    risk, label = "MODERATE", "Moderate environmental heat-risk"
                elif thi >= 68:
                    risk, label = "MILD", "Mild environmental heat-risk"
                else:
                    risk, label = "LOW", "Low environmental heat-risk"

        return {
            "measurement_scope": "SHARED_FARM_ENVIRONMENT",
            "notice": "This is one shared farm-level environmental reading shown on each cow profile. It is not an individual cow body-temperature or physiological stress measurement.",
            "environment": {
                "temperature_c": temperature,
                "humidity_percent": humidity,
                "thi": round(thi, 1) if thi is not None else None,
                "risk": risk,
                "risk_label": label,
                "received_at": latest.get("received_at") if latest else None,
                "device_id": latest.get("device_id") if latest else None,
            },
            "profiles": [
                {
                    "cow_tag": row["cow_tag"],
                    "name": row["name"],
                    "breed": row["breed"],
                    "environmental_risk": risk,
                    "thi": round(thi, 1) if thi is not None else None,
                    "measurement_scope": "SHARED_FARM_ENVIRONMENT",
                    "history": timeline,
                    "estimated_exposure_minutes": {
                        key: round(value, 1) for key, value in exposure_minutes.items()
                    },
                }
                for row in cow_rows
            ],
            "history_window_samples": len(timeline),
            "exposure_estimate_note": "Exposure minutes are estimated only across consecutive valid samples no more than 5 minutes apart; longer data gaps are excluded. This is shared farm environmental exposure, not cow-specific physiological stress.",
            "total_cows": len(cow_rows),
        }
    finally:
        connection.close()


@router.get("/history")
def get_sensor_history(
    limit: int = Query(default=50, ge=1, le=200),
    current_user: dict = Depends(get_current_user),
):
    connection = get_connection()
    try:
        return {"items": _get_live_events(connection, 2000)[:limit]}
    finally:
        connection.close()
