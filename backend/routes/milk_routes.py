
from datetime import date
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from backend.database.connection import get_connection
from backend.routes.auth_routes import get_current_user


router = APIRouter(
    prefix="/milk",
    tags=["Milk Production"]
)


# =====================================
# REQUEST MODELS
# =====================================

class MilkRecordCreate(BaseModel):
    cow_tag: str
    production_date: date
    morning_litres: float = Field(default=0, ge=0)
    afternoon_litres: float = Field(default=0, ge=0)
    evening_litres: float = Field(default=0, ge=0)
    notes: Optional[str] = None


class MilkRecordUpdate(BaseModel):
    production_date: Optional[date] = None
    morning_litres: Optional[float] = Field(default=None, ge=0)
    afternoon_litres: Optional[float] = Field(default=None, ge=0)
    evening_litres: Optional[float] = Field(default=None, ge=0)
    notes: Optional[str] = None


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
            detail="Only owners and managers can modify milk records."
        )


# =====================================
# CREATE MILK RECORD
# =====================================

@router.post("/")
def create_milk_record(
    record: MilkRecordCreate,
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

        total = (
            record.morning_litres
            + record.afternoon_litres
            + record.evening_litres
        )

        cursor.execute("""
            INSERT INTO milk_records (
                cow_tag,
                production_date,
                morning_litres,
                afternoon_litres,
                evening_litres,
                total_litres,
                notes,
                farm_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            record.cow_tag,
            record.production_date.isoformat(),
            record.morning_litres,
            record.afternoon_litres,
            record.evening_litres,
            total,
            record.notes,
            farm_id
        ))

        record_id = cursor.lastrowid
        connection.commit()

        return {
            "status": "SUCCESS",
            "message": "Milk record created successfully",
            "record_id": record_id,
            "total_litres": total
        }

    except HTTPException:
        connection.rollback()
        raise

    except Exception as error:
        connection.rollback()

        if "UNIQUE constraint failed" in str(error):
            raise HTTPException(
                status_code=409,
                detail="A milk record already exists for this cow and date."
            )

        raise HTTPException(
            status_code=500,
            detail="Unable to create milk record."
        )

    finally:
        connection.close()


# =====================================
# GET ALL MILK RECORDS
# =====================================

@router.get("/")
def get_all_milk_records(
    current_user: dict = Depends(get_current_user)
):
    farm_id = get_farm_id(current_user)

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT mr.*
            FROM milk_records mr
            INNER JOIN cows c
                ON c.cow_tag = mr.cow_tag
               AND c.farm_id = mr.farm_id
            WHERE mr.farm_id = ?
            ORDER BY mr.production_date DESC
        """, (farm_id,))

        return [dict(row) for row in cursor.fetchall()]

    finally:
        connection.close()


# =====================================
# GET MILK RECORDS FOR ONE COW
# =====================================

@router.get("/cow/{cow_tag}")
def get_cow_milk_records(
    cow_tag: str,
    current_user: dict = Depends(get_current_user)
):
    farm_id = get_farm_id(current_user)

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT mr.*
            FROM milk_records mr
            INNER JOIN cows c
                ON c.cow_tag = mr.cow_tag
               AND c.farm_id = mr.farm_id
            WHERE mr.cow_tag = ?
              AND mr.farm_id = ?
            ORDER BY mr.production_date DESC
        """, (cow_tag, farm_id))

        return [dict(row) for row in cursor.fetchall()]

    finally:
        connection.close()


# =====================================
# GET ONE MILK RECORD
# =====================================

@router.get("/{record_id}")
def get_milk_record(
    record_id: int,
    current_user: dict = Depends(get_current_user)
):
    farm_id = get_farm_id(current_user)

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT mr.*
            FROM milk_records mr
            INNER JOIN cows c
                ON c.cow_tag = mr.cow_tag
               AND c.farm_id = mr.farm_id
            WHERE mr.id = ?
              AND mr.farm_id = ?
        """, (record_id, farm_id))

        record = cursor.fetchone()

        if not record:
            raise HTTPException(
                status_code=404,
                detail="Milk record not found."
            )

        return dict(record)

    finally:
        connection.close()


# =====================================
# UPDATE MILK RECORD
# =====================================

@router.put("/{record_id}")
def update_milk_record(
    record_id: int,
    record: MilkRecordUpdate,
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
        "production_date",
        "morning_litres",
        "afternoon_litres",
        "evening_litres",
        "notes"
    }

    if not set(updates).issubset(allowed_fields):
        raise HTTPException(
            status_code=400,
            detail="Invalid update fields."
        )

    if (
        "production_date" in updates
        and updates["production_date"] is not None
    ):
        updates["production_date"] = (
            updates["production_date"].isoformat()
        )

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT mr.*
            FROM milk_records mr
            INNER JOIN cows c
                ON c.cow_tag = mr.cow_tag
               AND c.farm_id = mr.farm_id
            WHERE mr.id = ?
              AND mr.farm_id = ?
        """, (record_id, farm_id))

        existing = cursor.fetchone()

        if not existing:
            raise HTTPException(
                status_code=404,
                detail="Milk record not found."
            )

        morning = updates.get(
            "morning_litres", existing["morning_litres"]
        )
        afternoon = updates.get(
            "afternoon_litres", existing["afternoon_litres"]
        )
        evening = updates.get(
            "evening_litres", existing["evening_litres"]
        )

        updates["total_litres"] = (
            morning + afternoon + evening
        )

        set_clause = ", ".join(
            f"{field} = ?" for field in updates
        )

        values = list(updates.values()) + [record_id, farm_id]

        cursor.execute(
            f"""
            UPDATE milk_records
            SET {set_clause}
            WHERE id = ?
              AND farm_id = ?
            """,
            values
        )

        connection.commit()

        return {
            "status": "SUCCESS",
            "message": "Milk record updated successfully",
            "total_litres": morning + afternoon + evening
        }

    except HTTPException:
        connection.rollback()
        raise

    except Exception:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to update milk record."
        )

    finally:
        connection.close()


# =====================================
# DELETE MILK RECORD
# =====================================

@router.delete("/{record_id}")
def delete_milk_record(
    record_id: int,
    current_user: dict = Depends(get_current_user)
):
    require_manager_or_owner(current_user)
    farm_id = get_farm_id(current_user)

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            DELETE FROM milk_records
            WHERE id = ?
              AND farm_id = ?
              AND EXISTS (
                  SELECT 1
                  FROM cows c
                  WHERE c.cow_tag = milk_records.cow_tag
                    AND c.farm_id = milk_records.farm_id
              )
        """, (record_id, farm_id))

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="Milk record not found."
            )

        connection.commit()

        return {
            "status": "SUCCESS",
            "message": "Milk record deleted successfully"
        }

    except HTTPException:
        connection.rollback()
        raise

    except Exception:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to delete milk record."
        )

    finally:
        connection.close()
