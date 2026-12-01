# Muzzle AI model checkpoint

The application expects the trained checkpoint at:

`navdhara_resnet50_metric_v2_best.pth`

The checkpoint is not committed because it is a large trained artifact and may contain information derived from private animal images. Obtain it from the project maintainer through an approved private channel. The API starts without it, but the `/ai/identify` endpoint returns HTTP 503 until the checkpoint is installed.

Do not commit the training dataset, reference cow photographs, embeddings, or model weights without confirming redistribution rights.
