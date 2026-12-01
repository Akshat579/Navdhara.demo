
import torch
import torch.nn.functional as F

from backend.ai.inference import muzzle_ai


def compare_embeddings(embedding_a, embedding_b):
    """Compare two 2048-dimensional embeddings."""

    vector_a = torch.as_tensor(
        embedding_a, dtype=torch.float32
    ).reshape(1, -1)

    vector_b = torch.as_tensor(
        embedding_b, dtype=torch.float32
    ).reshape(1, -1)

    if vector_a.shape != vector_b.shape:
        raise ValueError("Embedding dimensions do not match.")

    if not torch.isfinite(vector_a).all():
        raise ValueError("Embedding A contains invalid values.")

    if not torch.isfinite(vector_b).all():
        raise ValueError("Embedding B contains invalid values.")

    similarity = F.cosine_similarity(vector_a, vector_b)

    return float(similarity.item())


def compare_images(image_a_path, image_b_path):
    """Extract embeddings and compare two muzzle images."""

    embedding_a = muzzle_ai.extract_embedding(image_a_path)
    embedding_b = muzzle_ai.extract_embedding(image_b_path)

    score = compare_embeddings(embedding_a, embedding_b)

    return {
        "embedding_dimensions": len(embedding_a),
        "cosine_similarity": round(score, 6)
    }


if __name__ == "__main__":

    image_a = r"C:\Users\Umar\OneDrive\Pictures\Screenshots\Screenshot 2026-10-31 235943.png"
    image_b = r"C:\Users\Umar\OneDrive\Pictures\Screenshots\Screenshot 2026-10-31 235935.png"

    result = compare_images(image_a, image_b)

    print("\n========== NAVDHARA AI ==========")
    print("Embedding dimensions:", result["embedding_dimensions"])
    print("Cosine similarity:", result["cosine_similarity"])
    print("=================================")
