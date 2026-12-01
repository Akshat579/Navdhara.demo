# Navdhara AI Verse

**An AI-assisted smart dairy farm monitoring and management platform.**

Navdhara combines a web dashboard, FastAPI backend, cow muzzle-image recognition, veterinary workflows, milking-session records, and ESP32 sensor telemetry over MQTT.

> Project status: active development / prototype. Hardware measurements and AI outputs must be validated before operational or animal-health decisions.

## Highlights

- Cow registration and cow record management
- Muzzle-image upload and ResNet50-based embedding inference
- Farm and veterinary workflows
- Milking-session tracking and sensor-event history
- ESP32 telemetry ingestion through MQTT over TLS
- Browser dashboard for live sensor monitoring
- SQLite-backed local development database

## Architecture

```text
ESP32 + sensors
   | MQTT over TLS
   v
EMQX Cloud broker
   | MQTT subscriber
   v
FastAPI backend ---- SQLite
   | REST API
   v
Web frontend (HTML / CSS / JavaScript)
   |
   +-- Cow and farm workflows
   +-- Muzzle AI inference
   +-- Dairy / milking monitoring
   +-- Veterinary interface
```

## Repository layout

- `backend/` — FastAPI application, API routes, database layer, AI inference and MQTT subscriber
- `frontend/` — dashboard, landing page, authentication and veterinary pages
- `firmware/` — ESP32 Arduino sketches and sensor/MQTT integration
- `docs/` — hardware and telemetry integration notes
- `tests/` — backend workflow and telemetry tests

Local databases, uploaded cow photos, credentials, generated firmware builds, logs, backups, and model checkpoints are intentionally excluded from Git.

## Requirements

- Python 3.10+ (use a version supported by your installed PyTorch and torchvision builds)
- Git
- Arduino IDE / Arduino CLI for ESP32 firmware
- ESP32 DevKit V1 and the sensors used by the selected firmware
- An MQTT broker if cloud telemetry is required

## Backend setup

1. Clone the repository and enter its directory.
2. Create and activate a virtual environment.
3. Install dependencies.
4. Copy `.env.example` to `.env` and add your own MQTT configuration.
5. Place the EMQX CA certificate at the path configured by `EMQX_CA_CERT`.
6. Provide the AI checkpoint described below if you want muzzle recognition enabled.

Example on Windows PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

The API documentation is available at `http://127.0.0.1:8000/docs`.

Serve the `frontend/` directory with a local static server (for example, VS Code Live Server). Configure the frontend API base URL for your local backend if needed. The current development setup has used Live Server on port 5500.

## AI model checkpoint

The muzzle-recognition inference code expects:

`backend/ai/models/navdhara_resnet50_metric_v2_best.pth`

Model checkpoints are excluded from this repository because they are large binary artifacts. Obtain the checkpoint from the project maintainer and place it at the expected path. Do not commit private datasets, cow photographs, or trained weights unless you have the rights to redistribute them. The AI inference module currently expects the V2 checkpoint at startup.

## ESP32 firmware setup

1. Open the selected sketch under `firmware/` in Arduino IDE.
2. Copy the matching `navdhara_secrets.example.h` to `navdhara_secrets.h`.
3. Enter your own Wi-Fi and MQTT credentials in the local secrets header.
4. Install the Arduino libraries required by the sketch.
5. Select the ESP32 DevKit V1 board and the correct serial port, then compile and flash.

The active multi-sensor firmware uses DHT11, MQ135, DS18B20, turbidity and TDS analog inputs. Check the pin definitions in the sketch and verify your actual wiring before powering the board.

## Sensor data notes

- The load cell is currently unavailable in the prototype firmware; weight values are simulated and explicitly marked `SIMULATED`.
- Turbidity and TDS readings require sensor-specific calibration. A water-based TDS estimate is not a validated milk-quality measurement.
- MQ135 analog output is not a calibrated gas concentration in ppm.
- Do not use prototype readings as the sole basis for food-safety, veterinary, or animal-health decisions.

## Tests

Run the available Python tests from the repository root:

```powershell
python -m unittest discover -s tests -v
```

Some integration features require local configuration and hardware/broker services. Tests should be run against isolated test data, not production farm records.

## Security

- Never commit `.env`, `navdhara_secrets.h`, database files, uploads, or private certificates/keys.
- Rotate any credential that has previously been exposed in source code, logs, or shared screenshots.
- Use a unique, strong ESP32 access-point password and MQTT credentials.
- The current firmware uses an insecure TLS certificate-validation setting for development; configure CA validation before production use.
- Restrict CORS origins and use HTTPS when deploying the backend.

## Disclaimer

Navdhara is a prototype under active development. Validate model performance, sensor calibration, electrical safety, data privacy, and security before deployment on a live farm.
