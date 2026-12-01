
from datetime import date
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from backend.database.connection import get_connection
from backend.routes.auth_routes import get_current_user


router = APIRouter(
    prefix="/health",
    tags=["Health Records"]
)


# =====================================
# REQUEST MODELS
# =====================================

class HealthRecordCreate(BaseModel):
    cow_tag: str
    record_type: str
    title: str
    description: Optional[str] = None
    record_date: date
    veterinarian: Optional[str] = None
    medication: Optional[str] = None
    next_due_date: Optional[date] = None


class HealthRecordUpdate(BaseModel):
    record_type: Optional[str] = None
    title: Optional[str] = None
    description: Optional[str] = None
    record_date: Optional[date] = None
    veterinarian: Optional[str] = None
    medication: Optional[str] = None
    next_due_date: Optional[date] = None


# =====================================
# FARM ACCESS AND PERMISSIONS
# =====================================

def get_farm_id(user: dict) -> int:
    farm_id = user.get("farm_id")

    if farm_id is None:
        raise HTTPException(
            status_code=403,
            detail="No active farm selected."
        )

    return int(farm_id)


def require_manager_or_owner(user: dict):
    role = str(user.get("role", "")).lower()

    if role not in ("owner", "manager"):
        raise HTTPException(
            status_code=403,
            detail="Only owners and managers can modify health records."
        )


# =====================================
# REGISTER HEALTH RECORD
# =====================================

@router.post("/")
def create_health_record(
    record: HealthRecordCreate,
    current_user: dict = Depends(get_current_user)
):
    require_manager_or_owner(current_user)
    farm_id = get_farm_id(current_user)

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT cow_tag
            FROM cows
            WHERE cow_tag = ?
              AND farm_id = ?
        """, (record.cow_tag, farm_id))

        if not cursor.fetchone():
            raise HTTPException(
                status_code=404,
                detail="Cow not found in your farm."
            )

        cursor.execute("""
            INSERT INTO health_records (
                cow_tag,
                record_type,
                title,
                description,
                record_date,
                veterinarian,
                medication,
                next_due_date,
                farm_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            record.cow_tag,
            record.record_type,
            record.title,
            record.description,
            record.record_date.isoformat(),
            record.veterinarian,
            record.medication,
            record.next_due_date.isoformat()
            if record.next_due_date else None,
            farm_id
        ))

        record_id = cursor.lastrowid
        connection.commit()

        return {
            "status": "SUCCESS",
            "message": "Health record created successfully",
            "record_id": record_id
        }

    except HTTPException:
        connection.rollback()
        raise

    except Exception:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to create health record."
        )

    finally:
        connection.close()


# =====================================
# GET ALL HEALTH RECORDS
# =====================================

@router.get("/")
def get_all_health_records(
    current_user: dict = Depends(get_current_user)
):
    farm_id = get_farm_id(current_user)

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT hr.*
            FROM health_records hr
            INNER JOIN cows c
                ON c.cow_tag = hr.cow_tag
               AND c.farm_id = hr.farm_id
            WHERE hr.farm_id = ?
            ORDER BY hr.record_date DESC
        """, (farm_id,))

        return [dict(row) for row in cursor.fetchall()]

    finally:
        connection.close()


# =====================================
# GET HEALTH RECORDS FOR ONE COW
# =====================================

@router.get("/cow/{cow_tag}")
def get_cow_health_records(
    cow_tag: str,
    current_user: dict = Depends(get_current_user)
):
    farm_id = get_farm_id(current_user)

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT hr.*
            FROM health_records hr
            INNER JOIN cows c
                ON c.cow_tag = hr.cow_tag
               AND c.farm_id = hr.farm_id
            WHERE hr.cow_tag = ?
              AND hr.farm_id = ?
            ORDER BY hr.record_date DESC
        """, (cow_tag, farm_id))

        return [dict(row) for row in cursor.fetchall()]

    finally:
        connection.close()


# =====================================
# GET ONE HEALTH RECORD
# =====================================

@router.get("/{record_id}")
def get_health_record(
    record_id: int,
    current_user: dict = Depends(get_current_user)
):
    farm_id = get_farm_id(current_user)

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT hr.*
            FROM health_records hr
            INNER JOIN cows c
                ON c.cow_tag = hr.cow_tag
               AND c.farm_id = hr.farm_id
            WHERE hr.id = ?
              AND hr.farm_id = ?
        """, (record_id, farm_id))

        record = cursor.fetchone()

        if not record:
            raise HTTPException(
                status_code=404,
                detail="Health record not found."
            )

        return dict(record)

    finally:
        connection.close()


# =====================================
# UPDATE HEALTH RECORD
# =====================================

@router.put("/{record_id}")
def update_health_record(
    record_id: int,
    record: HealthRecordUpdate,
    current_user: dict = Depends(get_current_user)
):
    require_manager_or_owner(current_user)
    farm_id = get_farm_id(current_user)

    updates = record.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="No update fields provided."
        )

    allowed_fields = {
        "record_type",
        "title",
        "description",
        "record_date",
        "veterinarian",
        "medication",
        "next_due_date"
    }

    if not set(updates).issubset(allowed_fields):
        raise HTTPException(
            status_code=400,
            detail="Invalid update fields."
        )

    for field in ("record_date", "next_due_date"):
        if field in updates and updates[field] is not None:
            updates[field] = updates[field].isoformat()

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT hr.id
            FROM health_records hr
            INNER JOIN cows c
                ON c.cow_tag = hr.cow_tag
               AND c.farm_id = hr.farm_id
            WHERE hr.id = ?
              AND hr.farm_id = ?
        """, (record_id, farm_id))

        if not cursor.fetchone():
            raise HTTPException(
                status_code=404,
                detail="Health record not found."
            )

        set_clause = ", ".join(
            f"{field} = ?" for field in updates
        )

        values = list(updates.values()) + [record_id, farm_id]

        cursor.execute(
            f"""
            UPDATE health_records
            SET {set_clause}
            WHERE id = ?
              AND farm_id = ?
            """,
            values
        )

        connection.commit()

        return {
            "status": "SUCCESS",
            "message": "Health record updated successfully"
        }

    except HTTPException:
        connection.rollback()
        raise

    except Exception:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to update health record."
        )

    finally:
        connection.close()


# =====================================
# DELETE HEALTH RECORD
# =====================================

@router.delete("/{record_id}")
def delete_health_record(
    record_id: int,
    current_user: dict = Depends(get_current_user)
):
    require_manager_or_owner(current_user)
    farm_id = get_farm_id(current_user)

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            DELETE FROM health_records
            WHERE id = ?
              AND farm_id = ?
              AND EXISTS (
                  SELECT 1
                  FROM cows c
                  WHERE c.cow_tag = health_records.cow_tag
                    AND c.farm_id = health_records.farm_id
              )
        """, (record_id, farm_id))

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="Health record not found."
            )

        connection.commit()

        return {
            "status": "SUCCESS",
            "message": "Health record deleted successfully"
        }

    except HTTPException:
        connection.rollback()
        raise

    except Exception:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to delete health record."
        )

    finally:
        connection.close()
