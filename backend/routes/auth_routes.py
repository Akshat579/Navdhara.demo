
from datetime import datetime, timedelta, timezone
import os
import re

import jwt
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

from backend.database.connection import get_connection


router = APIRouter(prefix="/auth", tags=["Authentication"])

password_hash = PasswordHash.recommended()
security = HTTPBearer()

SECRET_KEY = os.getenv(
    "NAVDHARA_SECRET_KEY",
    "navdhara-local-development-key-change-before-deployment"
)

ALGORITHM = "HS256"
TOKEN_EXPIRE_MINUTES = 60 * 24


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=5, max_length=150)
    phone: str = Field(min_length=10, max_length=15)
    password: str = Field(min_length=8, max_length=128)
    farm_name: str = Field(min_length=2, max_length=150)
    farm_location: str = Field(min_length=2, max_length=255)
    cow_count: int = Field(ge=0)


class LoginRequest(BaseModel):
    email: str
    password: str


def create_access_token(user_id: int, farm_id: int | None = None):
    expires = datetime.now(timezone.utc) + timedelta(
        minutes=TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": str(user_id),
        "exp": expires
    }

    if farm_id is not None:
        payload["farm_id"] = farm_id

    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    try:
        payload = jwt.decode(
            credentials.credentials,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        user_id = int(payload.get("sub"))
        token_farm_id = payload.get("farm_id")

    except (InvalidTokenError, TypeError, ValueError):
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired authentication token"
        )

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT id, full_name, email, phone, is_active
            FROM users
            WHERE id = ?
        """, (user_id,))

        user = cursor.fetchone()

        if not user or not user["is_active"]:
            raise HTTPException(
                status_code=401,
                detail="User account is unavailable"
            )

        cursor.execute("""
            SELECT
                fm.farm_id,
                fm.role,
                f.farm_name,
                f.farm_location,
                f.cow_count
            FROM farm_members fm
            JOIN farms f ON f.id = fm.farm_id
            WHERE fm.user_id = ?
            ORDER BY fm.id ASC
        """, (user_id,))

        memberships = [dict(row) for row in cursor.fetchall()]

        if not memberships:
            raise HTTPException(
                status_code=403,
                detail="You do not belong to a farm."
            )

        selected = None

        if token_farm_id is not None:
            selected = next(
                (
                    membership for membership in memberships
                    if membership["farm_id"] == token_farm_id
                ),
                None
            )

            if selected is None:
                raise HTTPException(
                    status_code=403,
                    detail="You do not have access to this farm."
                )
        else:
            selected = memberships[0]

        return {
            **dict(user),
            "farm_id": selected["farm_id"],
            "role": selected["role"],
            "farm": selected,
            "memberships": memberships
        }

    finally:
        connection.close()


@router.post("/register")
def register(data: RegisterRequest):
    email = data.email.strip().lower()
    phone = data.phone.strip()

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(
            status_code=400,
            detail="Please enter a valid email address"
        )

    if not phone.isdigit():
        raise HTTPException(
            status_code=400,
            detail="Phone number must contain digits only"
        )

    if not data.full_name.strip() or not data.farm_name.strip():
        raise HTTPException(
            status_code=400,
            detail="Name and farm name cannot be empty"
        )

    hashed_password = password_hash.hash(data.password)

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO users (
                full_name, email, phone, password_hash
            )
            VALUES (?, ?, ?, ?)
        """, (
            data.full_name.strip(),
            email,
            phone,
            hashed_password
        ))

        user_id = cursor.lastrowid

        cursor.execute("""
            INSERT INTO farms (
                farm_name, farm_location, cow_count
            )
            VALUES (?, ?, ?)
        """, (
            data.farm_name.strip(),
            data.farm_location.strip(),
            data.cow_count
        ))

        farm_id = cursor.lastrowid

        cursor.execute("""
            INSERT INTO farm_members (user_id, farm_id, role)
            VALUES (?, ?, 'owner')
        """, (user_id, farm_id))

        connection.commit()

        token = create_access_token(user_id, farm_id)

        return {
            "status": "SUCCESS",
            "message": "Farm account created successfully",
            "access_token": token,
            "token_type": "bearer",
            "user": {
                "id": user_id,
                "full_name": data.full_name.strip(),
                "email": email
            },
            "farm": {
    "id": farm_id,
    "farm_name": data.farm_name.strip(),
    "farm_location": data.farm_location.strip(),
    "cow_count": data.cow_count,
    "role": "owner"
}
        }

    except Exception as error:
        connection.rollback()

        if "UNIQUE constraint failed: users.email" in str(error):
            raise HTTPException(
                status_code=409,
                detail="An account with this email already exists"
            )

        raise HTTPException(
            status_code=500,
            detail="Registration failed. Please try again."
        )

    finally:
        connection.close()


@router.post("/login")
def login(data: LoginRequest):
    email = data.email.strip().lower()

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT id, full_name, email, password_hash, is_active
            FROM users
            WHERE email = ?
        """, (email,))

        user = cursor.fetchone()

        if (
            not user
            or not password_hash.verify(
                data.password, user["password_hash"]
            )
            or not user["is_active"]
        ):
            raise HTTPException(
                status_code=401,
                detail="Invalid email or password"
            )

        cursor.execute("""
    SELECT
        fm.farm_id,
        fm.role,
        f.farm_name,
        f.farm_location,
        f.cow_count
    FROM farm_members fm
    JOIN farms f ON f.id = fm.farm_id
    WHERE fm.user_id = ?
    ORDER BY fm.id ASC
    LIMIT 1
""", (user["id"],))

        membership = cursor.fetchone()

        if not membership:
            raise HTTPException(
                status_code=403,
                detail="No farm membership found for this account."
            )

        token = create_access_token(
            user["id"], membership["farm_id"]
        )

        return {
            "status": "SUCCESS",
            "message": "Login successful",
            "access_token": token,
            "token_type": "bearer",
            "user": {
                "id": user["id"],
                "full_name": user["full_name"],
                "email": user["email"]
            },
            "farm": dict(membership)
        }

    finally:
        connection.close()


@router.get("/me")
def get_me(current_user: dict = Depends(get_current_user)):
    return {
        "status": "SUCCESS",
        "user": current_user
    }
