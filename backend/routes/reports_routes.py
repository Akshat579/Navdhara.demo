
from datetime import date
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Depends

from backend.database.connection import get_connection
from backend.routes.auth_routes import get_current_user


router = APIRouter(
    prefix="/reports",
    tags=["Reports & Analytics"]
)


# =====================================
# FARM ACCESS
# =====================================

def get_farm_id(user: dict) -> int:
    farm_id = user.get("farm_id")

    if farm_id is None:
        raise HTTPException(
            status_code=403,
            detail="No active farm selected."
        )

    return int(farm_id)


def validate_dates(start_date, end_date):
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=400,
            detail="Start date cannot be after end date"
        )


# =====================================
# DASHBOARD REPORT SUMMARY
# =====================================

@router.get("/summary")
def get_report_summary(
    current_user: dict = Depends(get_current_user)
):
    farm_id = get_farm_id(current_user)

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT COUNT(*)
            FROM cows
            WHERE farm_id = ?
        """, (farm_id,))

        total_cows = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COUNT(*)
            FROM health_records h
            WHERE h.farm_id = ?
              AND EXISTS (
                  SELECT 1
                  FROM cows c
                  WHERE c.cow_tag = h.cow_tag
                    AND c.farm_id = h.farm_id
              )
        """, (farm_id,))

        total_health_records = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COALESCE(SUM(m.total_litres), 0)
            FROM milk_records m
            WHERE m.farm_id = ?
              AND EXISTS (
                  SELECT 1
                  FROM cows c
                  WHERE c.cow_tag = m.cow_tag
                    AND c.farm_id = m.farm_id
              )
        """, (farm_id,))

        total_milk = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COUNT(DISTINCT m.cow_tag)
            FROM milk_records m
            WHERE m.farm_id = ?
              AND EXISTS (
                  SELECT 1
                  FROM cows c
                  WHERE c.cow_tag = m.cow_tag
                    AND c.farm_id = m.farm_id
              )
        """, (farm_id,))

        cows_with_milk_records = cursor.fetchone()[0]

        return {
            "total_cows": total_cows,
            "total_health_records": total_health_records,
            "total_milk_litres": total_milk,
            "cows_with_milk_records": cows_with_milk_records,
            "total_identifications": None,
            "message": "AI identification statistics will be available after AI backend integration"
        }

    finally:
        connection.close()


# =====================================
# CATTLE REPORT
# =====================================

@router.get("/cattle")
def get_cattle_report(
    current_user: dict = Depends(get_current_user)
):
    farm_id = get_farm_id(current_user)

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                cow_tag,
                name,
                breed,
                age,
                gender,
                registration_date
            FROM cows
            WHERE farm_id = ?
            ORDER BY registration_date DESC
        """, (farm_id,))

        return [dict(row) for row in cursor.fetchall()]

    finally:
        connection.close()


# =====================================
# MILK PRODUCTION REPORT
# =====================================

@router.get("/milk")
def get_milk_report(
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    cow_tag: Optional[str] = Query(default=None),
    current_user: dict = Depends(get_current_user)
):
    validate_dates(start_date, end_date)
    farm_id = get_farm_id(current_user)

    connection = get_connection()

    try:
        cursor = connection.cursor()

        query = """
            SELECT
                m.id,
                m.cow_tag,
                c.name AS cow_name,
                m.production_date,
                m.morning_litres,
                m.afternoon_litres,
                m.evening_litres,
                m.total_litres,
                m.notes
            FROM milk_records m
            INNER JOIN cows c
                ON c.cow_tag = m.cow_tag
               AND c.farm_id = m.farm_id
            WHERE m.farm_id = ?
        """

        params = [farm_id]

        if start_date:
            query += " AND m.production_date >= ?"
            params.append(start_date.isoformat())

        if end_date:
            query += " AND m.production_date <= ?"
            params.append(end_date.isoformat())

        if cow_tag:
            query += " AND m.cow_tag = ?"
            params.append(cow_tag)

        query += " ORDER BY m.production_date DESC"

        cursor.execute(query, params)

        records = [dict(row) for row in cursor.fetchall()]

        total_litres = sum(
            record["total_litres"] or 0
            for record in records
        )

        return {
            "total_records": len(records),
            "total_litres": total_litres,
            "records": records
        }

    finally:
        connection.close()


# =====================================
# HEALTH REPORT
# =====================================

@router.get("/health")
def get_health_report(
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    cow_tag: Optional[str] = Query(default=None),
    current_user: dict = Depends(get_current_user)
):
    validate_dates(start_date, end_date)
    farm_id = get_farm_id(current_user)

    connection = get_connection()

    try:
        cursor = connection.cursor()

        query = """
            SELECT
                h.id,
                h.cow_tag,
                c.name AS cow_name,
                h.record_type,
                h.title,
                h.description,
                h.record_date,
                h.veterinarian,
                h.medication,
                h.next_due_date
            FROM health_records h
            INNER JOIN cows c
                ON c.cow_tag = h.cow_tag
               AND c.farm_id = h.farm_id
            WHERE h.farm_id = ?
        """

        params = [farm_id]

        if start_date:
            query += " AND h.record_date >= ?"
            params.append(start_date.isoformat())

        if end_date:
            query += " AND h.record_date <= ?"
            params.append(end_date.isoformat())

        if cow_tag:
            query += " AND h.cow_tag = ?"
            params.append(cow_tag)

        query += " ORDER BY h.record_date DESC"

        cursor.execute(query, params)

        records = [dict(row) for row in cursor.fetchall()]

        return {
            "total_records": len(records),
            "records": records
        }

    finally:
        connection.close()
