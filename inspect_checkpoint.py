import torch

path = "backend/ai/models/navdhara_resnet50_metric_v2_best.pth"

checkpoint = torch.load(
    path,
    map_location="cpu",
    weights_only=True
)

print("Checkpoint type:", type(checkpoint))

if isinstance(checkpoint, dict):
    print("Checkpoint keys:", list(checkpoint.keys()))

    state = checkpoint.get("model_state_dict", checkpoint)

    print("State dict entries:", len(state))
    print("First 5 keys:", list(state.keys())[:5])
    print("Last 5 keys:", list(state.keys())[-5:])