
import os
import tempfile

import numpy as np

from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from backend.ai.inference import muzzle_ai
from backend.database.connection import get_connection
from backend.routes.auth_routes import get_current_user


router = APIRouter(
    prefix="/ai",
    tags=["AI Muzzle Recognition"]
)

MAX_PHOTO_SIZE = 5 * 1024 * 1024

ALLOWED_TYPES = {
    "image/jpeg",
    "image/png"
}

MODEL_VERSION = "navdhara_resnet50_metric_v2"


@router.post("/identify")
async def identify_cow(
    photo: UploadFile = File(...),
    current_user: dict = Depends(get_current_user)
):
    if muzzle_ai is None:
        raise HTTPException(status_code=503, detail="Muzzle AI checkpoint is not installed on this server.")

    farm_id = current_user.get("farm_id")

    if farm_id is None:
        raise HTTPException(
            status_code=403,
            detail="No active farm selected."
        )

    if photo.content_type not in ALLOWED_TYPES:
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

    suffix = (
        ".png"
        if photo.content_type == "image/png"
        else ".jpg"
    )

    temp_path = None
    connection = None

    try:
        # Save temporary image for model inference
        with tempfile.NamedTemporaryFile(
            suffix=suffix,
            delete=False
        ) as temp_file:
            temp_file.write(contents)
            temp_path = temp_file.name

        # Generate query embedding
        query_embedding = np.asarray(
            muzzle_ai.extract_embedding(temp_path),
            dtype=np.float32
        )

        if (
            query_embedding.shape != (2048,)
            or not np.isfinite(query_embedding).all()
        ):
            raise ValueError("Invalid query embedding.")

        query_norm = np.linalg.norm(query_embedding)

        if query_norm == 0:
            raise ValueError("Empty query embedding.")

        query_embedding = query_embedding / query_norm

        # Retrieve references belonging ONLY to active farm
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                e.cow_tag,
                e.embedding,
                e.embedding_dimensions,
                e.model_version,
                c.name,
                c.breed
            FROM (
                SELECT cow_tag, farm_id, embedding, embedding_dimensions, model_version FROM cow_muzzle_embeddings
                UNION ALL
                SELECT cow_tag, farm_id, embedding, embedding_dimensions, model_version FROM cow_muzzle_photo_embeddings
            ) e
            JOIN cows c
              ON c.cow_tag = e.cow_tag
             AND c.farm_id = e.farm_id
            WHERE e.farm_id = ?
              AND e.model_version = ?
              AND e.embedding_dimensions = 2048
        """, (int(farm_id), MODEL_VERSION))

        references = cursor.fetchall()

        if not references:
            return {
                "status": "NO_REFERENCES",
                "message": "No AI reference photos are registered for this farm.",
                "matches": []
            }

        # Compare query against each registered cow
        matches = []

        for reference in references:
            stored_embedding = np.frombuffer(
                reference["embedding"],
                dtype=np.float32
            )

            if (
                stored_embedding.shape != (2048,)
                or not np.isfinite(stored_embedding).all()
            ):
                continue

            stored_norm = np.linalg.norm(stored_embedding)

            if stored_norm == 0:
                continue

            stored_embedding = stored_embedding / stored_norm

            similarity = float(
                np.dot(query_embedding, stored_embedding)
            )

            matches.append({
                "cow_tag": reference["cow_tag"],
                "cow_name": reference["name"],
                "breed": reference["breed"],
                "similarity": round(similarity, 4)
            })

        best_by_cow = {}
        for match in matches:
            tag = match["cow_tag"]
            if tag not in best_by_cow or match["similarity"] > best_by_cow[tag]["similarity"]:
                best_by_cow[tag] = match
        matches = list(best_by_cow.values())
        matches.sort(
            key=lambda item: item["similarity"],
            reverse=True
        )

        if not matches:
            return {
                "status": "NO_VALID_REFERENCES",
                "message": "No valid AI reference embeddings were found.",
                "matches": []
            }

        return {
            "status": "CANDIDATES_FOUND",
            "decision": "REVIEW_REQUIRED",
            "message": (
                "AI candidates generated. "
                "Identity is not automatically confirmed."
            ),
            "model_version": MODEL_VERSION,
            "matches": matches[:3]
        }

    except HTTPException:
        raise

    except Exception as error:
        print("Muzzle identification error:", error)

        raise HTTPException(
            status_code=500,
            detail="Unable to process muzzle identification."
        )

    finally:
        if connection:
            connection.close()

        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)

        await photo.close()
