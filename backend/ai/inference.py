
import os
import torch
import torch.nn.functional as F
import torchvision

from PIL import Image
from torchvision import transforms


BASE_DIR = os.path.dirname(os.path.abspath(__file__))

MODEL_PATH = os.path.join(
    BASE_DIR,
    "models",
    "navdhara_resnet50_metric_v2_best.pth"
)


class NavdharaMuzzleAI:

    def __init__(self):

        self.device = torch.device(
            "cuda" if torch.cuda.is_available() else "cpu"
        )

        if not os.path.exists(MODEL_PATH):
            raise FileNotFoundError(
                f"V2 model not found: {MODEL_PATH}"
            )

        self.model = torchvision.models.resnet50(
            weights=None
        )

        self.model.fc = torch.nn.Identity()

        checkpoint = torch.load(
            MODEL_PATH,
            map_location="cpu",
            weights_only=True
        )

        self.model.load_state_dict(
            checkpoint["model_state_dict"]
        )

        self.model.to(self.device)
        self.model.eval()

        self.embedding_dimensions = checkpoint[
            "embedding_dimensions"
        ]

        self.validation_accuracy = checkpoint.get(
            "validation_accuracy"
        )

        self.transform = transforms.Compose([
            transforms.Resize(256),
            transforms.CenterCrop(224),
            transforms.ToTensor(),
            transforms.Normalize(
                mean=[0.485, 0.456, 0.406],
                std=[0.229, 0.224, 0.225]
            )
        ])

        print("Navdhara V2 AI loaded successfully!")
        print("Device:", self.device)
        print("Embedding dimensions:", self.embedding_dimensions)
        print("Validation accuracy:", self.validation_accuracy)

    def extract_embedding(self, image_path):

        with Image.open(image_path) as image:
            image = image.convert("RGB")
            tensor = self.transform(image)
            tensor = tensor.unsqueeze(0).to(self.device)

        with torch.inference_mode():
            embedding = self.model(tensor)

            embedding = F.normalize(
                embedding,
                p=2,
                dim=1
            )

        result = embedding.cpu().numpy()[0]

        return result


# Initialize model
try:
    muzzle_ai = NavdharaMuzzleAI()
except FileNotFoundError as exc:
    print(f"Navdhara AI disabled: {exc}")
    muzzle_ai = None
