from fastapi import (
    APIRouter, HTTPException, UploadFile, File, Form, Depends
)
from fastapi.responses import FileResponse
from pydantic import BaseModel
from pathlib import Path
from uuid import uuid4

from backend.database.connection import get_connection
from backend.routes.auth_routes import get_current_user

import json
import numpy as np
from backend.ai.inference import muzzle_ai


router = APIRouter(prefix="/cows", tags=["Cow Registration"])

BASE_DIR = Path(__file__).resolve().parents[2]
UPLOAD_DIR = BASE_DIR / "uploads" / "cow_photos"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

MAX_PHOTO_SIZE = 5 * 1024 * 1024

ALLOWED_TYPES = {
    "image/jpeg": {".jpg", ".jpeg"},
    "image/png": {".png"}
}


class CowCreate(BaseModel):
    cow_tag: str
    name: str
    breed: str | None = None
    age: int | None = None
    gender: str | None = None


class CowUpdate(BaseModel):
    name: str
    breed: str | None = None
    age: int | None = None
    gender: str | None = None


# -----------------------------------------
# PERMISSIONS
# -----------------------------------------

def require_manager_or_owner(user: dict):
    role = str(user.get("role", "")).lower()

    if role not in ("owner", "manager"):
        raise HTTPException(
            status_code=403,
            detail="Only farm owners and managers can perform this action."
        )


def get_farm_id(user: dict) -> int:
    farm_id = user.get("farm_id")

    if farm_id is None:
        raise HTTPException(
            status_code=403,
            detail="No active farm selected."
        )

    return int(farm_id)


# -----------------------------------------
# REGISTER COW — PHOTO REQUIRED
# -----------------------------------------

@router.post("/register")
async def register_cow(
    cow_tag: str = Form(...),
    name: str = Form(...),
    breed: str | None = Form(None),
    age: str | None = Form(None),
    gender: str | None = Form(None),
    photo: UploadFile = File(...),
    current_user: dict = Depends(get_current_user)
):
    require_manager_or_owner(current_user)
    farm_id = get_farm_id(current_user)

    cow_tag = cow_tag.strip()
    name = name.strip()
    breed = (breed or "").strip() or None
    gender = (gender or "").strip() or None

    if not cow_tag or not name:
        raise HTTPException(
            status_code=400,
            detail="Cow tag and name are required."
        )

    age_value = None

    if age is not None and str(age).strip():
        try:
            age_value = int(str(age).strip())
        except (TypeError, ValueError):
            raise HTTPException(
                status_code=400,
                detail="Age must be a whole number."
            )

        if age_value < 0:
            raise HTTPException(
                status_code=400,
                detail="Age cannot be negative."
            )

    extension = Path(photo.filename or "").suffix.lower()

    if (
        photo.content_type not in ALLOWED_TYPES
        or extension not in ALLOWED_TYPES.get(photo.content_type, set())
    ):
        raise HTTPException(
            status_code=400,
            detail="Only JPG and PNG images are allowed."
        )

    contents = await photo.read(MAX_PHOTO_SIZE + 1)

    if not contents:
        raise HTTPException(
            status_code=400,
            detail="Uploaded image is empty."
        )

    if len(contents) > MAX_PHOTO_SIZE:
        raise HTTPException(
            status_code=400,
            detail="Image must be smaller than 5 MB."
        )

    connection = get_connection()
    new_file_path = None

    try:
        cursor = connection.cursor()

        # Cow Tag uniqueness is farm-specific.
        cursor.execute("""
            SELECT id
            FROM cows
            WHERE farm_id = ? AND cow_tag = ?
            LIMIT 1
        """, (farm_id, cow_tag))

        if cursor.fetchone():
            raise HTTPException(
                status_code=409,
                detail="This cow tag is already registered in your farm."
            )

        # Save photo temporarily.
        filename = f"{uuid4().hex}{extension}"
        new_file_path = UPLOAD_DIR / filename
        new_file_path.write_bytes(contents)

        # Generate AI muzzle embedding.
        embedding = muzzle_ai.extract_embedding(str(new_file_path))
        embedding = np.asarray(embedding, dtype=np.float32)

        if (
            embedding.shape != (2048,)
            or not np.isfinite(embedding).all()
        ):
            raise ValueError("Invalid muzzle embedding.")

        embedding_blob = embedding.tobytes()

        # Register cow.
        cursor.execute("""
            INSERT INTO cows (
                cow_tag, name, breed, age, gender, farm_id, photo_filename
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            cow_tag,
            name,
            breed,
            age_value,
            gender,
            farm_id,
            filename
        ))

        # Register AI reference in the same transaction.
        cursor.execute("""
            INSERT INTO cow_muzzle_embeddings (
                cow_tag,
                farm_id,
                embedding,
                embedding_dimensions,
                model_version,
                photo_filename
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            cow_tag,
            farm_id,
            embedding_blob,
            len(embedding),
            "navdhara_resnet50_metric_v2",
            filename
        ))

        connection.commit()

        return {
            "message": "Cow registered successfully with photograph and AI reference!",
            "cow_tag": cow_tag,
            "filename": filename,
            "embedding_dimensions": len(embedding),
            "model_version": "navdhara_resnet50_metric_v2"
        }

    except HTTPException:
        connection.rollback()

        if new_file_path and new_file_path.exists():
            new_file_path.unlink()

        raise

    except Exception as error:
        connection.rollback()
        print("Cow registration with photo error:", error)

        if new_file_path and new_file_path.exists():
            new_file_path.unlink()

        if "UNIQUE constraint failed" in str(error):
            raise HTTPException(
                status_code=409,
                detail="This cow tag is already registered in your farm."
            )

        raise HTTPException(
            status_code=500,
            detail="Cow registration or AI photo processing failed."
        )

    finally:
        await photo.close()
        connection.close()


# -----------------------------------------
# GET ALL COWS IN FARM
# -----------------------------------------

@router.get("/")
def get_all_cows(
    current_user: dict = Depends(get_current_user)
):
    farm_id = get_farm_id(current_user)
    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT *
            FROM cows
            WHERE farm_id = ?
            ORDER BY id DESC
        """, (farm_id,))

        return [dict(cow) for cow in cursor.fetchall()]

    finally:
        connection.close()


# -----------------------------------------
# COMPLETE COW OVERVIEW (PROFILE + LINKED DATA)
# -----------------------------------------

@router.get("/{cow_tag}/overview")
def get_cow_overview(
    cow_tag: str,
    current_user: dict = Depends(get_current_user)
):
    """Return all farm-scoped cow records plus correctly-scoped sensor context."""
    farm_id = get_farm_id(current_user)
    connection = get_connection()

    try:
        cow = connection.execute(
            "SELECT * FROM cows WHERE cow_tag=? AND farm_id=?",
            (cow_tag, farm_id),
        ).fetchone()
        if cow is None:
            raise HTTPException(status_code=404, detail="Cow not found.")

        milk = connection.execute(
            """SELECT * FROM milk_records
               WHERE cow_tag=? AND farm_id=?
               ORDER BY production_date DESC, id DESC""",
            (cow_tag, farm_id),
        ).fetchall()
        health = connection.execute(
            """SELECT * FROM health_records
               WHERE cow_tag=? AND farm_id=?
               ORDER BY record_date DESC, id DESC""",
            (cow_tag, farm_id),
        ).fetchall()
        sessions = connection.execute(
            """SELECT * FROM milking_sensor_sessions
               WHERE cow_tag=? AND farm_id=?
               ORDER BY recorded_at DESC, id DESC""",
            (cow_tag, farm_id),
        ).fetchall()

        # ESP32-1 is shared farm environment context, not a cow-specific sensor.
        environment_events = connection.execute(
            """SELECT device_id, payload_json, received_at
               FROM sensor_events
               WHERE device_id='navdhara_esp32_v2'
               ORDER BY id DESC LIMIT 120"""
        ).fetchall()
        environment = []
        for row in environment_events:
            try:
                payload = json.loads(row["payload_json"])
                if isinstance(payload, dict) and payload.get("data_source") == "LIVE_SENSOR":
                    environment.append({
                        "device_id": row["device_id"],
                        "received_at": row["received_at"],
                        **payload,
                    })
            except (TypeError, ValueError, json.JSONDecodeError):
                continue

        # ESP32-2 telemetry is attached only when the payload explicitly carries
        # this cow_tag (or a session_id belonging to this cow). Never infer identity.
        session_ids = {str(row["id"]) for row in sessions}
        dairy_rows = connection.execute(
            """SELECT device_id, payload_json, received_at
               FROM sensor_events
               WHERE device_id='navdhara_dairy_esp32'
               ORDER BY id DESC LIMIT 1000"""
        ).fetchall()
        dairy_events = []
        for row in dairy_rows:
            try:
                payload = json.loads(row["payload_json"])
                if not isinstance(payload, dict):
                    continue
            except (TypeError, ValueError, json.JSONDecodeError):
                continue
            event_cow = str(payload.get("cow_tag") or "")
            event_session = str(payload.get("session_id") or "")
            if event_cow == cow_tag or (event_session and event_session in session_ids):
                dairy_events.append({
                    "device_id": row["device_id"],
                    "received_at": row["received_at"],
                    **payload,
                })

        extra_photos = connection.execute(
            "SELECT photo_filename, created_at FROM cow_muzzle_photo_embeddings WHERE cow_tag=? AND farm_id=? ORDER BY id",
            (cow_tag, farm_id),
        ).fetchall()
        muzzle_photos = []
        if cow["photo_filename"]:
            muzzle_photos.append({"filename": cow["photo_filename"], "kind": "PRIMARY"})
        muzzle_photos.extend({"filename": row["photo_filename"], "kind": "ADDITIONAL_ANGLE", "created_at": row["created_at"]} for row in extra_photos)

        latest_environment = environment[0] if environment else None
        heat_stress = {
            "status": "NO_DATA",
            "label": "Waiting for environmental data",
            "thi": None,
            "scope": "SHARED_FARM_ENVIRONMENT",
            "notice": "Environmental heat-risk estimate only; not an individual cow physiological stress diagnosis.",
        }
        if latest_environment:
            try:
                temp = float(latest_environment.get("temperature_c"))
                humidity = float(latest_environment.get("humidity_percent"))
                if -20 <= temp <= 60 and 0 <= humidity <= 100:
                    thi = (1.8 * temp + 32) - (0.55 - 0.0055 * humidity) * (1.8 * temp - 26)
                    risk = "HIGH" if thi >= 80 else "MODERATE" if thi >= 72 else "MILD" if thi >= 68 else "LOW"
                    heat_stress = {
                        "status": risk,
                        "label": risk.title() + " environmental heat-stress risk",
                        "thi": round(thi, 1),
                        "temperature_c": round(temp, 1),
                        "humidity_percent": round(humidity, 1),
                        "received_at": latest_environment.get("received_at"),
                        "scope": "SHARED_FARM_ENVIRONMENT",
                        "notice": "Shared farm exposure context. This is not a cow-specific physiological stress diagnosis.",
                    }
            except (TypeError, ValueError):
                pass

        return {
            "cow": dict(cow),
            "muzzle_photos": muzzle_photos,
            "muzzle_photo_count": len(muzzle_photos),
            "heat_stress": heat_stress,
            "milk_records": [dict(row) for row in milk],
            "health_records": [dict(row) for row in health],
            "milking_sessions": [dict(row) for row in sessions],
            "environment": {
                "scope": "SHARED_FARM_ENVIRONMENT",
                "notice": "ESP32-1 readings are shared farm conditions, not individual cow body measurements.",
                "latest": environment[0] if environment else None,
                "history": list(reversed(environment)),
            },
            "dairy_sensor_events": dairy_events,
            "dairy_sensor_notice": "ESP32-2 raw telemetry is shown here only when it explicitly identifies this cow or one of its milking sessions. Session records are shown separately.",
            "counts": {
                "milk_records": len(milk),
                "health_records": len(health),
                "milking_sessions": len(sessions),
                "cow_linked_dairy_events": len(dairy_events),
            },
        }
    finally:
        connection.close()


# -----------------------------------------
# GET INDIVIDUAL COW
# -----------------------------------------

@router.get("/{cow_tag}")
def get_cow_by_tag(
    cow_tag: str,
    current_user: dict = Depends(get_current_user)
):
    farm_id = get_farm_id(current_user)
    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT *
            FROM cows
            WHERE cow_tag = ?
              AND farm_id = ?
        """, (cow_tag, farm_id))

        cow = cursor.fetchone()

        if cow is None:
            raise HTTPException(
                status_code=404,
                detail="Cow not found."
            )

        return dict(cow)

    finally:
        connection.close()


# -----------------------------------------
# UPDATE COW
# -----------------------------------------

@router.put("/{cow_tag}")
def update_cow(
    cow_tag: str,
    cow: CowUpdate,
    current_user: dict = Depends(get_current_user)
):
    require_manager_or_owner(current_user)
    farm_id = get_farm_id(current_user)
    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            UPDATE cows
            SET name = ?,
                breed = ?,
                age = ?,
                gender = ?
            WHERE cow_tag = ?
              AND farm_id = ?
        """, (
            cow.name.strip(),
            cow.breed,
            cow.age,
            cow.gender,
            cow_tag,
            farm_id
        ))

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="Cow not found."
            )

        connection.commit()

        return {
            "message": "Cow updated successfully!",
            "cow_tag": cow_tag
        }

    except HTTPException:
        connection.rollback()
        raise

    except Exception:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to update cow."
        )

    finally:
        connection.close()


# -----------------------------------------
# DELETE COW
# -----------------------------------------

@router.delete("/{cow_tag}")
def delete_cow(
    cow_tag: str,
    current_user: dict = Depends(get_current_user)
):
    require_manager_or_owner(current_user)
    farm_id = get_farm_id(current_user)
    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT photo_filename
            FROM cows
            WHERE cow_tag = ?
              AND farm_id = ?
        """, (cow_tag, farm_id))

        cow = cursor.fetchone()

        if cow is None:
            raise HTTPException(
                status_code=404,
                detail="Cow not found."
            )

        photo_filename = cow["photo_filename"]

        cursor.execute("""
            DELETE FROM cows
            WHERE cow_tag = ?
              AND farm_id = ?
        """, (cow_tag, farm_id))

        connection.commit()

        if photo_filename:
            photo_path = UPLOAD_DIR / Path(photo_filename).name

            if photo_path.is_file():
                photo_path.unlink()

        return {
            "message": "Cow deleted successfully!",
            "cow_tag": cow_tag
        }

    except HTTPException:
        connection.rollback()
        raise

    except Exception:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to delete cow."
        )

    finally:
        connection.close()


# -----------------------------------------
# UPLOAD / CHANGE COW PHOTO
# -----------------------------------------

@router.post("/{cow_tag}/upload-photo")
async def upload_cow_photo(
    cow_tag: str,
    photo: UploadFile = File(...),
    current_user: dict = Depends(get_current_user)
):
    require_manager_or_owner(current_user)
    farm_id = get_farm_id(current_user)

    connection = get_connection()
    new_file_path = None

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT photo_filename
            FROM cows
            WHERE cow_tag = ?
              AND farm_id = ?
        """, (cow_tag, farm_id))

        cow = cursor.fetchone()

        if cow is None:
            raise HTTPException(
                status_code=404,
                detail="Cow not found."
            )

        extension = Path(photo.filename or "").suffix.lower()

        if (
            photo.content_type not in ALLOWED_TYPES
            or extension not in ALLOWED_TYPES.get(photo.content_type, set())
        ):
            raise HTTPException(
                status_code=400,
                detail="Only JPG and PNG images are allowed."
            )

        contents = await photo.read(MAX_PHOTO_SIZE + 1)

        if not contents:
            raise HTTPException(
                status_code=400,
                detail="Uploaded image is empty."
            )

        if len(contents) > MAX_PHOTO_SIZE:
            raise HTTPException(
                status_code=400,
                detail="Image must be smaller than 5 MB."
            )

        filename = f"{uuid4().hex}{extension}"
        new_file_path = UPLOAD_DIR / filename
        new_file_path.write_bytes(contents)

        embedding = muzzle_ai.extract_embedding(str(new_file_path))
        embedding = np.asarray(embedding, dtype=np.float32)

        if (
            embedding.shape != (2048,)
            or not np.isfinite(embedding).all()
        ):
            raise ValueError("Invalid muzzle embedding.")

        embedding_blob = embedding.tobytes()
        old_filename = cow["photo_filename"]

        cursor.execute("""
            UPDATE cows
            SET photo_filename = ?
            WHERE cow_tag = ?
              AND farm_id = ?
        """, (filename, cow_tag, farm_id))

        cursor.execute("""
            INSERT INTO cow_muzzle_embeddings (
                cow_tag,
                farm_id,
                embedding,
                embedding_dimensions,
                model_version,
                photo_filename
            )
            VALUES (?, ?, ?, ?, ?, ?)

            ON CONFLICT(farm_id, cow_tag)
            DO UPDATE SET
                embedding = excluded.embedding,
                embedding_dimensions = excluded.embedding_dimensions,
                model_version = excluded.model_version,
                photo_filename = excluded.photo_filename,
                created_at = CURRENT_TIMESTAMP
        """, (
            cow_tag,
            farm_id,
            embedding_blob,
            len(embedding),
            "navdhara_resnet50_metric_v2",
            filename
        ))

        connection.commit()

        if old_filename:
            old_path = UPLOAD_DIR / Path(old_filename).name

            if old_path.is_file():
                old_path.unlink()

        return {
            "message": "Cow photo uploaded and AI reference registered successfully!",
            "cow_tag": cow_tag,
            "filename": filename,
            "embedding_dimensions": len(embedding),
            "model_version": "navdhara_resnet50_metric_v2",
            "photo_url": f"/cows/{cow_tag}/photo"
        }

    except HTTPException:
        connection.rollback()

        if new_file_path and new_file_path.exists():
            new_file_path.unlink()

        raise

    except Exception as error:
        connection.rollback()
        print("AI photo registration error:", error)

        if new_file_path and new_file_path.exists():
            new_file_path.unlink()

        raise HTTPException(
            status_code=500,
            detail="Photo upload or AI registration failed."
        )

    finally:
        await photo.close()
        connection.close()



# -----------------------------------------
# ADD UNLIMITED ADDITIONAL MUZZLE ANGLES
# -----------------------------------------

@router.post("/{cow_tag}/muzzle-photos")
async def add_cow_muzzle_photos(
    cow_tag: str,
    photos: list[UploadFile] = File(...),
    current_user: dict = Depends(get_current_user),
):
    require_manager_or_owner(current_user)
    farm_id = get_farm_id(current_user)
    if not photos:
        raise HTTPException(status_code=400, detail="Select at least one muzzle photo.")

    connection = get_connection()
    saved_paths = []
    try:
        cow = connection.execute(
            "SELECT 1 FROM cows WHERE cow_tag=? AND farm_id=?",
            (cow_tag, farm_id),
        ).fetchone()
        if not cow:
            raise HTTPException(status_code=404, detail="Cow not found.")

        for photo in photos:
            extension = Path(photo.filename or "").suffix.lower()
            if photo.content_type not in ALLOWED_TYPES or extension not in ALLOWED_TYPES.get(photo.content_type, set()):
                raise HTTPException(status_code=400, detail="Only JPG and PNG images are allowed.")
            contents = await photo.read(MAX_PHOTO_SIZE + 1)
            if not contents or len(contents) > MAX_PHOTO_SIZE:
                raise HTTPException(status_code=400, detail="Each photo must be non-empty and smaller than 5 MB.")

            filename = f"{uuid4().hex}{extension}"
            file_path = UPLOAD_DIR / filename
            file_path.write_bytes(contents)
            saved_paths.append(file_path)

            embedding = np.asarray(muzzle_ai.extract_embedding(str(file_path)), dtype=np.float32)
            if embedding.shape != (2048,) or not np.isfinite(embedding).all():
                raise ValueError("Invalid muzzle embedding.")

            connection.execute(
                """INSERT INTO cow_muzzle_photo_embeddings
                   (cow_tag, farm_id, embedding, embedding_dimensions, model_version, photo_filename)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (cow_tag, farm_id, embedding.tobytes(), 2048,
                 "navdhara_resnet50_metric_v2", filename),
            )

        connection.commit()
        total = connection.execute(
            """SELECT
                 (SELECT COUNT(*) FROM cow_muzzle_embeddings WHERE cow_tag=? AND farm_id=?) +
                 (SELECT COUNT(*) FROM cow_muzzle_photo_embeddings WHERE cow_tag=? AND farm_id=?)""",
            (cow_tag, farm_id, cow_tag, farm_id),
        ).fetchone()[0]
        return {
            "message": "Additional muzzle angles saved and added to AI recognition.",
            "cow_tag": cow_tag,
            "photos_added": len(saved_paths),
            "total_reference_photos": total,
        }
    except HTTPException:
        connection.rollback()
        for path in saved_paths:
            if path.exists():
                path.unlink()
        raise
    except Exception as error:
        connection.rollback()
        for path in saved_paths:
            if path.exists():
                path.unlink()
        print("Additional muzzle photo upload failed:", error)
        raise HTTPException(status_code=500, detail="Additional muzzle photos could not be processed.")
    finally:
        for photo in photos:
            await photo.close()
        connection.close()


# -----------------------------------------
# GET COW PHOTO - AUTHENTICATED
# -----------------------------------------

@router.get("/{cow_tag}/photo")
def get_cow_photo(
    cow_tag: str,
    current_user: dict = Depends(get_current_user)
):
    farm_id = get_farm_id(current_user)
    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT photo_filename
            FROM cows
            WHERE cow_tag = ?
              AND farm_id = ?
        """, (cow_tag, farm_id))

        cow = cursor.fetchone()

        if cow is None:
            raise HTTPException(
                status_code=404,
                detail="Cow not found."
            )

        filename = cow["photo_filename"]

        if not filename:
            raise HTTPException(
                status_code=404,
                detail="No photo uploaded for this cow."
            )

        photo_path = UPLOAD_DIR / Path(filename).name

        if not photo_path.is_file():
            raise HTTPException(
                status_code=404,
                detail="Cow photo file not found."
            )

        return FileResponse(photo_path)

    finally:
        connection.close()