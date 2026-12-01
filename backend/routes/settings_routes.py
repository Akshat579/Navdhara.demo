
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from backend.database.connection import get_connection
from backend.routes.auth_routes import get_current_user


router = APIRouter(
    prefix="/settings",
    tags=["Farm Settings"]
)


# =====================================
# REQUEST MODELS
# =====================================

class FarmSettingsUpdate(BaseModel):
    farm_name: Optional[str] = None
    farm_location: Optional[str] = None
    farm_owner: Optional[str] = None


class NotificationSettingsUpdate(BaseModel):
    health_notifications: Optional[bool] = None
    milk_notifications: Optional[bool] = None
    device_notifications: Optional[bool] = None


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
            detail="Only owners and managers can update settings."
        )


# =====================================
# GET FARM SETTINGS
# =====================================

@router.get("/farm")
def get_farm_settings(
    current_user: dict = Depends(get_current_user)
):
    farm_id = get_farm_id(current_user)

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT *
            FROM farm_settings_by_farm
            WHERE farm_id = ?
        """, (farm_id,))

        settings = cursor.fetchone()

        if not settings:
            return {
                "farm_name": current_user["farm"]["farm_name"],
                "farm_location": current_user["farm"]["farm_location"],
                "farm_owner": current_user["full_name"]
            }

        return dict(settings)

    finally:
        connection.close()


# =====================================
# UPDATE FARM SETTINGS
# =====================================

@router.put("/farm")
def update_farm_settings(
    settings: FarmSettingsUpdate,
    current_user: dict = Depends(get_current_user)
):
    require_manager_or_owner(current_user)
    farm_id = get_farm_id(current_user)

    updates = settings.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="No settings provided."
        )

    allowed_fields = {
        "farm_name",
        "farm_location",
        "farm_owner"
    }

    if not set(updates).issubset(allowed_fields):
        raise HTTPException(
            status_code=400,
            detail="Invalid settings fields."
        )

    for field in ("farm_name", "farm_location", "farm_owner"):
        if field in updates and updates[field] is not None:
            updates[field] = updates[field].strip()

            if not updates[field]:
                raise HTTPException(
                    status_code=400,
                    detail=f"{field} cannot be empty."
                )

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            INSERT OR IGNORE INTO farm_settings_by_farm (
                farm_id,
                farm_name,
                farm_location,
                farm_owner
            )
            VALUES (?, '', '', '')
        """, (farm_id,))

        set_clause = ", ".join(
            f"{field} = ?" for field in updates
        )

        cursor.execute(
            f"""
            UPDATE farm_settings_by_farm
            SET {set_clause},
                updated_at = CURRENT_TIMESTAMP
            WHERE farm_id = ?
            """,
            list(updates.values()) + [farm_id]
        )

        # Keep the main farms table synchronized.
        farm_updates = {
            key: value
            for key, value in updates.items()
            if key in ("farm_name", "farm_location")
        }

        if farm_updates:
            farm_set_clause = ", ".join(
                f"{key} = ?" for key in farm_updates
            )

            cursor.execute(
                f"""
                UPDATE farms
                SET {farm_set_clause}
                WHERE id = ?
                """,
                list(farm_updates.values()) + [farm_id]
            )

        connection.commit()

        cursor.execute("""
            SELECT *
            FROM farm_settings_by_farm
            WHERE farm_id = ?
        """, (farm_id,))

        return {
            "status": "SUCCESS",
            "message": "Farm settings updated successfully",
            "settings": dict(cursor.fetchone())
        }

    except HTTPException:
        connection.rollback()
        raise

    except Exception:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to update farm settings."
        )

    finally:
        connection.close()


# =====================================
# GET NOTIFICATION SETTINGS
# =====================================

@router.get("/notifications")
def get_notification_settings(
    current_user: dict = Depends(get_current_user)
):
    farm_id = get_farm_id(current_user)

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT *
            FROM notification_settings_by_farm
            WHERE farm_id = ?
        """, (farm_id,))

        settings = cursor.fetchone()

        if not settings:
            return {
                "health_notifications": True,
                "milk_notifications": True,
                "device_notifications": True
            }

        result = dict(settings)

        for field in (
            "health_notifications",
            "milk_notifications",
            "device_notifications"
        ):
            result[field] = bool(result[field])

        return result

    finally:
        connection.close()


# =====================================
# UPDATE NOTIFICATION SETTINGS
# =====================================

@router.put("/notifications")
def update_notification_settings(
    settings: NotificationSettingsUpdate,
    current_user: dict = Depends(get_current_user)
):
    require_manager_or_owner(current_user)
    farm_id = get_farm_id(current_user)

    updates = settings.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="No notification preferences provided."
        )

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            INSERT OR IGNORE INTO notification_settings_by_farm (
                farm_id,
                health_notifications,
                milk_notifications,
                device_notifications
            )
            VALUES (?, 1, 1, 1)
        """, (farm_id,))

        set_clause = ", ".join(
            f"{field} = ?" for field in updates
        )

        values = [
            int(value) if value is not None else None
            for value in updates.values()
        ]

        cursor.execute(
            f"""
            UPDATE notification_settings_by_farm
            SET {set_clause},
                updated_at = CURRENT_TIMESTAMP
            WHERE farm_id = ?
            """,
            values + [farm_id]
        )

        connection.commit()

        cursor.execute("""
            SELECT *
            FROM notification_settings_by_farm
            WHERE farm_id = ?
        """, (farm_id,))

        result = dict(cursor.fetchone())

        for field in (
            "health_notifications",
            "milk_notifications",
            "device_notifications"
        ):
            result[field] = bool(result[field])

        return {
            "status": "SUCCESS",
            "message": "Notification settings updated successfully",
            "settings": result
        }

    except HTTPException:
        connection.rollback()
        raise

    except Exception:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to update notification settings."
        )

    finally:
        connection.close()
