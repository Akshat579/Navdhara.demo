# NAVDHARA AI VERSE
### An AI-assisted, IoT-connected dairy farm management and milking workflow platform

<p align="center">
  <strong>From the web dashboard to the cowshed â€” one connected view of farm operations.</strong>
</p>

> **Project status:** Academic / engineering prototype under active development. The repository contains working web and backend modules, AI inference integration, ESP32 firmware, MQTT ingestion, cow-wise milking-session logic and veterinary workflows. Not every physical sensor path is calibrated or production-validated. This README distinguishes implemented software from prototype or pending hardware capabilities.

---

## Project at a glance

Navdhara AI Verse is designed to bring four parts of dairy operations into one platform:

1. **The Web Zone** â€” farm-facing website, dashboard, accounts, cow profiles, records, reports and veterinary workspace.
2. **The Intelligence Zone** â€” muzzle-image feature extraction and similarity-based cow identification, plus the backend services that connect the modules.
3. **The Hardware & IoT Zone** â€” ESP32 sensor acquisition, local monitoring, Wi-Fi and secure MQTT telemetry into the backend.
4. **The Dairy Operations Zone** â€” cow-linked milking sessions, sensor-to-session assignment, milk records, quality screening, production analytics and veterinary workflows.

The core design principle is that **farm-wide environmental readings and cow-specific milking readings are not the same thing**. Environmental readings describe the shared barn or farm. Dairy readings become associated with a cow only after an operator starts a milking session for that cow.

## System architecture

![Navdhara end-to-end system architecture](docs/images/architecture.svg)

```text
                         NAVDHARA AI VERSE
â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚                         ZONE 1 â€” WEB                                â”‚
â”‚  Landing page Â· Login Â· Onboarding Â· Farm dashboard Â· Vet workspace â”‚
â”‚                 HTML / CSS / JavaScript                             â”‚
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
                               â”‚ HTTP / JSON
                               â-¼
â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚                    FASTAPI APPLICATION                              â”‚
â”‚ Auth Â· Cow records Â· AI routes Â· Health Â· Milk Â· Reports Â· Settings â”‚
â”‚ Dairy sessions Â· Sensor history Â· Veterinary workflows              â”‚
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
                   â”‚                             â”‚
                   â-¼                             â-¼
          â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”            â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
          â”‚ SQLite database â”‚            â”‚ Muzzle AI inference  â”‚
          â”‚ farms, users,   â”‚            â”‚ ResNet50 embeddings  â”‚
          â”‚ cows, sessions, â”‚            â”‚ cosine similarity    â”‚
          â”‚ telemetry, etc. â”‚            â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
          â””â”€â”€â”€â”€â”€â”€â”€â”€â-²â”€â”€â”€â”€â”€â”€â”€â”€â”˜
                   â”‚ MQTT subscriber
                   â”‚ MQTT over TLS
                   â-¼
          â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
          â”‚ EMQX Cloud broker   â”‚
          â””â”€â”€â”€â”€â”€â”€â”€â”€â-²â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
                   â”‚ Wi-Fi / MQTT
                   â-¼
          â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
          â”‚ ESP32 DevKit        â”‚
          â”‚ DHT11 Â· MQ135       â”‚
          â”‚ Turbidity Â· TDS     â”‚
          â”‚ pH input Â· DS18B20  â”‚
          â”‚ Weight: simulated   â”‚
          â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
```

---

# ZONE 1: THE WEB PLATFORM
## The farm-facing experience

The web layer is the human interface for Navdhara. It gives farm owners and authorized users a place to register cattle, review information, monitor incoming data and manage daily workflows.

### 1.1 Technology stack

| Layer | Technology | Responsibility |
|---|---|---|
| User interface | HTML5 | Landing, login, onboarding, dashboard and veterinary pages |
| Styling | CSS3 | Responsive layouts, dashboard components and visual presentation |
| Browser logic | Vanilla JavaScript | API calls, form handling, dashboard rendering and interactions |
| Backend API | Python + FastAPI | Request handling, validation, business logic and API documentation |
| Data exchange | HTTP + JSON | Browser-to-backend communication |
| Authentication | JWT-based API authentication | Authenticated access to protected operations |
| Database | SQLite | Local prototype persistence |

The frontend is a separate static website under `frontend/`; the API is served by FastAPI under `backend/`. During local development, serve the frontend separately and point its API configuration to the FastAPI server.

### 1.2 Website pages

| Page | File | Purpose |
|---|---|---|
| Public landing page | `frontend/index.html` | Introduces Navdhara and its platform capabilities |
| Login | `frontend/login.html` | User sign-in |
| Onboarding | `frontend/onboarding.html` | Farm/user onboarding flow |
| Main dashboard | `frontend/dashboard.html` | Cow directory, farm monitoring and management workflows |
| Veterinary join | `frontend/veterinarian-join.html` | Veterinarian invitation acceptance |
| Veterinary workspace | `frontend/veterinarian.html` | Assigned-farm clinical workspace |

Browser-side behavior is organized in `frontend/js/`:
- `app.js` â€” main dashboard behavior and API-driven views.
- `auth.js` â€” authentication-related browser logic.
- `landing.js` â€” landing-page interactions.
- `translations.js` â€” language text and translation support.
- `veterinarian.js` â€” veterinary dashboard interactions.
- `veterinarian-join.js` â€” invitation acceptance flow.

### 1.3 Cow and farm management

The cow directory is intended to keep records organized at an individual-animal level. Backend cow routes support operations including:

- Registering a cow with a farm-scoped tag and profile information.
- Listing cows belonging to the authenticated farm.
- Retrieving an individual cow and its overview.
- Updating and deleting cow records subject to role permissions.
- Uploading a cow profile photograph.
- Adding muzzle reference photographs for AI identification.
- Retrieving the cow photograph through a backend route.

A cow tag is interpreted within its farm context; the same tag string should not be treated as a globally unique identity across every farm.

### 1.4 Dashboard and records

The backend exposes modules for:
- **Health records** â€” create, list, retrieve, update and delete cow health records.
- **Milk records** â€” record and query milk-production entries, including cow-wise history.
- **Reports** â€” summary, cattle, milk and health reporting endpoints.
- **Settings** â€” farm and notification settings.
- **Sensor views** â€” latest sensor events, event history and heat-stress profiles.
- **Dairy sensor workflows** â€” calibration records, active sessions, session history and production analytics.

### 1.5 Veterinary workspace

Navdhara includes a separate veterinary-facing page rather than treating clinical workflows as an ordinary farm-owner screen.

The implemented veterinary backend supports:
1. A farm owner creating an invitation for a veterinarian.
2. The veterinarian accepting the invitation and completing their profile details.
3. The veterinarian viewing the assigned farm dashboard.
4. Farm users submitting health cases with symptoms, severity and observations.
5. The veterinarian reviewing cases and adding consultation notes.
6. Consultation records and prescription details being stored against the case.
7. Farm owners revoking a veterinarian's access.

The veterinary workspace is scoped to the assigned farm. It is a record-management and communication tool, not an emergency service or a replacement for an in-person examination.

---

# ZONE 2: THE INTELLIGENCE & BACKEND
## AI identity, API orchestration and data persistence

This zone connects the website, cow records, AI inference and incoming IoT data.

### 2.1 FastAPI backend

The application entry point is:

```text
backend/main.py
```

At startup, the application:
- Loads local environment configuration from `.env`.
- Creates the core database tables.
- Creates the dairy sensor/session tables.
- Starts the MQTT subscriber when the required broker configuration and CA certificate are available.
- Registers the API routers.
- Stops the MQTT subscriber during application shutdown.

Interactive API documentation is provided by FastAPI at:

```text
http://127.0.0.1:8000/docs
```

### 2.2 API module map

| Router module | Main responsibility |
|---|---|
| `auth_routes.py` | Registration, login, current-user identity and token handling |
| `cow_routes.py` | Cow registration, directory, profile, photo and muzzle-photo operations |
| `ai_routes.py` | Image-based cow identification |
| `health_routes.py` | Cow health records |
| `milk_routes.py` | Milk-production records |
| `reports_routes.py` | Farm, cattle, milk and health reports |
| `settings_routes.py` | Farm and notification settings |
| `sensor_routes.py` | Latest sensor data, history and heat-stress profiles |
| `dairy_sensor_routes.py` | Dairy calibration, milking sessions, session readings and production analytics |
| `veterinary_routes.py` | Veterinary invitations, assigned-farm dashboard, cases and consultations |

The dairy sensor router uses the `/dairy-sensors` prefix. The exact request/response schemas should be inspected in the route files or generated API documentation when integrating another client.

### 2.3 Muzzle-based cow identification

Navdhara includes a muzzle-image recognition pipeline based on a ResNet50 feature extractor.

**Inference implementation:** `backend/ai/inference.py`
**Embedding comparison:** `backend/ai/recognition.py`
**API integration:** `backend/routes/ai_routes.py`

The inference path is:

1. Receive an uploaded muzzle image.
2. Open the image and convert it to RGB.
3. Resize to 256 pixels and center-crop to 224 Ã- 224.
4. Convert the image to a tensor.
5. Normalize using ImageNet channel means and standard deviations.
6. Run the image through the ResNet50 backbone with the classification head replaced by an identity layer.
7. L2-normalize the resulting feature vector.
8. Compare the query embedding with registered reference embeddings using cosine similarity.
9. Return candidate match information for the application to present.

The current inference module expects a checkpoint at:

```text
backend/ai/models/navdhara_resnet50_metric_v2_best.pth
```

The checkpoint is intentionally not included in this Git repository. The model loader reads the model state dictionary and checkpoint metadata, including embedding dimensions and any stored validation-accuracy value. If the checkpoint is absent, the AI module logs that AI is disabled rather than silently inventing a model.

**Important identity rule:** a similarity score is evidence for a candidate match, not proof of identity. The milking-session workflow must use the cow explicitly selected by the operator. The system must never infer which cow is being milked solely from an ESP32 device ID or an AI score.

### 2.4 Database and persistence

The current local persistence layer uses SQLite. Database connection and schema logic live under:

```text
backend/database/
```

The project initializes the main application schema and a separate dairy sensor schema. Conceptually, the data is divided into:

- User and farm membership information.
- Farm-scoped cow profiles.
- Cow health and milk-production records.
- Sensor event history.
- Active milking sessions.
- Links between telemetry events and active milking sessions.
- Completed sensor-backed milking records.
- Dairy sensor calibration records.
- Veterinary invitations, cases and consultations.

The database files themselves are excluded from Git. A fresh clone initializes a new local database; it does not contain the maintainer's farm records.

### 2.5 Authentication and access boundaries

Protected API routes use the authenticated user context. Farm-scoped route logic derives the farm from that context rather than trusting an arbitrary farm identifier supplied by the browser. Owner/manager-only operations and veterinarian-only operations are checked by their respective route modules.

Before public deployment:
- Set a long, random JWT signing secret.
- Use HTTPS.
- Restrict CORS to the deployed frontend origin.
- Review role permissions and farm isolation.
- Add database backup and migration procedures.
- Use a production database appropriate to the expected concurrency and reliability requirements.

---

# ZONE 3: THE HARDWARE & IoT
## ESP32, sensors, Wi-Fi and MQTT telemetry

This zone connects physical farm measurements to the software platform.

### 3.1 Hardware platform

![ESP32 multi-sensor hardware overview](docs/images/hardware-overview.svg)

The repository includes ESP32 firmware for a multi-sensor monitoring prototype. The tracked firmware sketch is:

```text
firmware/NAVDHARA_Exact_OfflinePlus_MQTT/
  NAVDHARA_Exact_OfflinePlus_MQTT.ino
```

The project has also retained other development sketches and historical variants. **Do not assume every sketch uses the same pin map, device ID, MQTT topic or sensor payload.** Use the pin definitions and topic inside the exact sketch you compile and flash.

The multi-sensor firmware currently documents these signal assignments:

| Component | ESP32 signal | Role |
|---|---:|---|
| DHT11 | GPIO 4 | Ambient temperature and relative humidity |
| MQ135 analog output | GPIO 35 | Air-quality sensor raw/voltage/resistance-derived signal |
| Turbidity analog output | GPIO 34 | Raw ADC and voltage measurement |
| TDS analog output | GPIO 32 | Raw ADC, voltage and water-formula estimate |
| DS18B20 data | GPIO 18 | Temperature probe |
| pH module analog output | GPIO 33 in the alternate multi-sensor sketch | Raw ADC/voltage input; check the selected sketch |

The pH signal pin is not interchangeable across sketches. Verify the exact selected firmware before wiring. The currently tracked `NAVDHARA_Exact_OfflinePlus_MQTT` sketch defines turbidity, TDS, DHT11, MQ135 and DS18B20 pins; inspect that sketch before adding or changing any sensor wiring.

### 3.2 What each sensor contributes

**DHT11 â€” barn environment**
- Reads ambient temperature and relative humidity.
- Supports environmental monitoring and heat-stress context.
- DHT11 is a low-cost sensor with limited accuracy and resolution; readings should be treated accordingly.

**MQ135 â€” air-quality proxy**
- Reads the analog output from the MQ135 module.
- Firmware may derive voltage and resistance-related values.
- It is not a calibrated ppm instrument by default. Gas concentration claims require calibration against known reference conditions and the relevant gas response.

**Turbidity sensor â€” optical sample signal**
- Captures raw ADC and voltage values.
- A generic water turbidity module is not automatically calibrated for opaque milk.
- Do not label a voltage as NTU without a validated calibration method for the actual sample, geometry and sensor.

**TDS meter â€” dissolved-solids estimate**
- Captures raw ADC and voltage.
- The firmware applies a conventional water-oriented conversion formula to estimate ppm.
- This is a water-based estimate, not a validated milk TDS or milk adulteration measurement.

**DS18B20 â€” probe temperature**
- Reads temperature from a digital 1-Wire probe.
- Firmware checks whether the device returns a plausible connected reading.
- The measured point depends on where the probe is physically installed.

**Milk weight / load cell**
- The project has a planned load-cell/HX711 measurement path.
- The currently tracked firmware explicitly marks the weight value as simulated because the load cell is unavailable in this prototype.
- The sketch generates a value from 10 g through 30 g and marks its source as `SIMULATED`.
- This value is test/demo data and must never be represented as an actual milk yield measurement.

### 3.3 Local device dashboard and Wi-Fi

The firmware contains a local browser dashboard and Wi-Fi setup workflow. The ESP32 can expose a setup access point so an operator can enter the local Wi-Fi SSID and password. After configuration, the board can connect to the farm network and publish telemetry to the cloud broker.

The exact local access-point name, password policy, dashboard address and connection behavior are defined in the selected firmware and its local secrets header. Change default credentials before use.

### 3.4 MQTT telemetry pipeline

The intended cloud path is:

```text
Sensors
  â†“
ESP32 firmware samples and normalizes signals
  â†“
JSON telemetry payload
  â†“
Wi-Fi
  â†“
EMQX Cloud (MQTT over TLS, commonly port 8883)
  â†“
FastAPI MQTT subscriber (Paho MQTT)
  â†“
Validate topic + parse JSON
  â†“
SQLite sensor_events
  â†“
Session assignment (if a session is active)
  â†“
Dashboard / dairy session API
```

The backend MQTT subscriber is implemented in:

```text
backend/mqtt/mqtt_client.py
```

It:
- Reads broker settings from environment variables.
- Requires host, username, password and CA certificate path.
- Connects using MQTT over TLS.
- Subscribes to the configured topic (default wildcard: `navdhara/v1/devices/+/telemetry`).
- Accepts JSON-object payloads on the expected Navdhara telemetry topic structure.
- Extracts the device ID from the topic.
- Stores the original JSON payload as a sensor event.
- Links the event to the active milking session for that device, if one exists.
- Stores the event as unassigned if no active session exists.

### 3.5 Telemetry contract

A representative dairy-session payload can look like this:

```json
{
  "event_id": "device-unique-sequence",
  "device_id": "navdhara_esp32",
  "milk_weight_kg": 1.25,
  "milk_ph": 6.72,
  "turbidity_ntu": 14.5,
  "data_source": "LIVE_SENSOR",
  "calibration_status": "NOT_CALIBRATED"
}
```

This is an example of the backend's dairy-session contract, **not a claim that the currently tracked firmware produces all these calibrated values**. The current tracked sketch sends raw/voltage sensor fields, sets `milk_ph` to null / uncalibrated in its telemetry variant, and marks the generated weight as simulated. It does not provide a validated milk NTU measurement.

Use:
- A unique `event_id` for each sample.
- `LIVE_SENSOR` only for values physically measured by a sensor.
- `SIMULATED` or `SIMULATED_TEST` for generated/demo values.
- Null or missing values for unavailable measurements; do not substitute zero.
- Explicit calibration status for each measurement.

### 3.6 Electrical and installation safety

ESP32 ADC inputs are **not 5 V tolerant**. Before connecting any sensor:
- Check the exact module supply and output voltage.
- Measure analog output with a multimeter.
- Use a properly designed divider or buffer if an output can exceed the ESP32 input range.
- Verify common ground and power-supply requirements.
- Confirm HX711 and load-cell terminals from the module markings; wire colours are not universal.
- Keep electronics dry and physically separated from wet sample areas.
- Use strain relief and insulated connections.
- Do not drive pumps, motors or other high-current loads directly from GPIO pins.

Never copy a pin number from a different firmware variant without checking the selected sketch.

---

# ZONE 4: THE DAIRY OPERATIONS
## Cow-wise milking sessions, milk records, screening and veterinary context

This zone brings the cow record and the physical dairy workflow together. It is the part of Navdhara where correct attribution matters most: measurements must belong to the right cow and the right milking event.

### 4.1 Why a milking session exists

![Cow-wise milking session workflow](docs/images/milking-workflow.svg)

A sensor device can report measurements, but a device alone does not know which cow is being milked. Navdhara therefore uses an explicit session lifecycle:

1. An authorized operator selects a cow.
2. The operator selects the device and milking context.
3. The operator starts a milking session.
4. The backend creates an active session containing the farm, cow tag, device ID, milking period, sample type and milk category.
5. Telemetry received from that device while the session is active is linked to that session.
6. The operator finishes the session.
7. The backend normalizes the readings and stores a completed cow-wise milking record.

The backend prevents a device's telemetry from being automatically assigned to a cow when there is no active session. Such events are retained with an `UNASSIGNED` status.

### 4.2 Session context

The session models include the following context:

| Field | Meaning |
|---|---|
| Cow tag | The selected cow's farm-scoped identifier |
| Device ID | ESP32 device publishing the telemetry |
| Milking period | The milking period, such as morning or evening |
| Sample type | `fresh_raw` or `pasteurised` |
| Milk category | `cow`, `buffalo` or `mixed_cow_buffalo` |
| Status | Active or completed lifecycle state |
| Start / end time | Session timing |
| Telemetry links | Sensor events assigned to the active session |

The backend supports active-session listing and reading retrieval, session completion, historical sessions and production analytics.

### 4.3 Measurement normalization

Incoming payloads can express supported measurements using a small set of accepted names and units. The backend normalizes values such as:
- Weight in kilograms, or weight supplied in grams and converted to kilograms.
- Milk pH.
- Turbidity measurement when a valid NTU value is actually supplied.
- Other supported session measurements such as TDS estimate and temperature where present.

Invalid or physically implausible values are ignored rather than silently treated as valid readings. A session cannot be completed without a valid positive milk-weight value. Missing pH or turbidity remains incomplete rather than being fabricated.

### 4.4 Milk quality screening â€” what the software does and does not claim

The backend has a milk-category comparison helper for cow, buffalo and mixed cow/buffalo milk. It can compare available values against configured reference fields and return statuses for the operator.

The current code is explicit about limitations:
- pH uses a **provisional** reference band in the code; it is not a certified quality verdict.
- Turbidity is marked as measured but not validated when a value exists.
- Fat and SNF are not measured by the current sensor set; the comparison response reports them as `NOT_MEASURED`.
- A TDS water-formula estimate is not a milk-quality result.
- Raw sensor voltage is not equivalent to calibrated NTU or calibrated milk pH.

A screening status such as `REVIEW_REQUIRED` is a prompt for review, not a laboratory conclusion. Do not use this prototype to certify milk safety, detect adulteration, diagnose mastitis or replace laboratory testing.

### 4.5 Calibration records

The dairy sensor API supports recording and listing calibration records. These records can include sensor type, measured value, unit, method, factor, verification state, notes and operator context.

**Saving a calibration record does not physically calibrate a sensor.** The hardware must be calibrated with appropriate reference materials and independently verified. Calibration status should reflect the actual state of the instrument.

Recommended validation work before operational use:

- **pH:** use fresh certified buffer solutions, record temperature and stable raw readings, calculate slope/offset, verify with an independent buffer, and use an electrode suitable for milk samples.
- **Turbidity:** validate the optical method for milk's opacity and the actual sample container; do not assume a generic water turbidity sensor gives traceable NTU in milk.
- **Weight:** install the load cell in the real load path, tare the empty container, apply multiple known masses, calculate the scale factor and verify with a separate check mass.
- **Temperature:** compare the probe with a traceable thermometer at relevant temperatures.
- **Environmental sensors:** validate placement, warm-up and repeatability; document MQ135 limitations.

### 4.6 Cow-wise production history and analytics

Completed milking records are associated with the selected cow and farm. This supports:
- Individual cow production history.
- Session-by-session review.
- Morning/evening and period-based organization where recorded.
- Farm-level production analytics.
- Correlation of dairy events with the cow's wider profile and health records.

A simulated weight sample is useful for testing the session lifecycle and dashboard behavior, but it must be filtered or clearly labelled in any real production report.

### 4.7 Veterinary and animal-care connection

The veterinary workspace complements dairy records by providing a controlled path for farm health concerns:
- The farm can invite a veterinarian.
- The veterinarian joins through an invitation workflow.
- The veterinarian sees the assigned farm's cows and cases.
- A farm user can create a case with symptoms, severity and observations.
- The veterinarian can add clinical observations, assessment, advice and prescription details.
- Consultation history is attached to the case and cow context.

Sensor readings can provide context for a human review, but they are not a diagnosis. Clinical decisions remain with a qualified veterinarian.

---

# REPOSITORY MAP

```text
Navdhara ai verse/
â”œâ”€â”€ backend/
â”‚   â”œâ”€â”€ ai/                 # ResNet50 muzzle inference and embedding comparison
â”‚   â”œâ”€â”€ database/           # SQLite connection, schema and migrations
â”‚   â”œâ”€â”€ mqtt/               # EMQX MQTT subscriber and telemetry utilities
â”‚   â”œâ”€â”€ routes/              # FastAPI routers for all platform modules
â”‚   â””â”€â”€ main.py              # FastAPI application entry point
â”œâ”€â”€ frontend/
â”‚   â”œâ”€â”€ css/                 # Landing, dashboard, auth and onboarding styles
â”‚   â”œâ”€â”€ js/                  # Browser logic and API integration
â”‚   â”œâ”€â”€ index.html           # Public landing page
â”‚   â”œâ”€â”€ login.html           # Login
â”‚   â”œâ”€â”€ onboarding.html      # Onboarding
â”‚   â”œâ”€â”€ dashboard.html       # Farm dashboard
â”‚   â””â”€â”€ veterinarian*.html   # Veterinary workspace and join page
â”œâ”€â”€ firmware/
â”‚   â”œâ”€â”€ NAVDHARA_Exact_OfflinePlus_MQTT/
â”‚   â”‚   â”œâ”€â”€ *.ino            # Tracked ESP32 multi-sensor firmware variant
â”‚   â”‚   â””â”€â”€ navdhara_secrets.example.h
â”‚   â””â”€â”€ ...                  # Supporting diagnostics and firmware tests
â”œâ”€â”€ docs/                    # ESP32, telemetry and calibration notes
â”œâ”€â”€ tests/                   # Backend telemetry and veterinary workflow tests
â”œâ”€â”€ .env.example             # Backend configuration template
â”œâ”€â”€ requirements.txt         # Python dependencies
â””â”€â”€ README.md
```

---

# GETTING STARTED

## 1. Prerequisites

- Windows, macOS or Linux.
- Git.
- Python 3.10 or newer, using a version compatible with the installed PyTorch and torchvision wheels.
- Arduino IDE / Arduino CLI for ESP32 firmware work.
- ESP32 DevKit and the sensors supported by the selected sketch.
- EMQX Cloud credentials and CA certificate for cloud telemetry.
- The Navdhara AI checkpoint if muzzle identification is required.

## 2. Clone the repository

```bash
git clone https://github.com/Akshat579/Navdhara.demo.git
cd Navdhara.demo
```

## 3. Create the Python environment

**Windows PowerShell**

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 4. Configure the backend

Copy the example environment file:

```powershell
Copy-Item .env.example .env
```

Set your own values in `.env`:

| Variable | Purpose |
|---|---|
| `EMQX_HOST` | EMQX Cloud broker hostname |
| `EMQX_PORT` | MQTT TLS port (example: 8883) |
| `EMQX_USERNAME` | MQTT username |
| `EMQX_PASSWORD` | MQTT password |
| `EMQX_CA_CERT` | Path to the broker CA certificate |
| `EMQX_SUBSCRIBE_TOPIC` | Backend subscription topic; default is the Navdhara device wildcard |
| `JWT_SECRET` | Long, random secret used for signing authentication tokens |

The backend can still start without MQTT credentials; the MQTT subscriber is simply not started. For cloud telemetry, configure all required values and ensure the CA certificate exists at the configured path.

## 5. Add the AI checkpoint (optional)

Place the maintainer-provided checkpoint at:

```text
backend/ai/models/navdhara_resnet50_metric_v2_best.pth
```

The model file is not distributed in this repository. Do not substitute an unrelated ResNet50 checkpoint and assume it will work with the trained model's architecture and state dictionary.

## 6. Start the backend

From the repository root:

```bash
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

Check:
- API root: `http://127.0.0.1:8000/`
- Interactive API documentation: `http://127.0.0.1:8000/docs`

Database tables are initialized by the application startup/import path. Use isolated test databases for tests; do not run test fixtures against real farm records.

## 7. Serve the frontend

Serve the `frontend/` directory using a static development server such as VS Code Live Server. The project's local development configuration has used ports 5500 and 5501. Confirm the frontend API base URL and FastAPI CORS allowlist match the origin actually serving the page.

## 8. Flash the ESP32 (optional)

1. Choose the exact firmware sketch you intend to use.
2. Read its pin definitions and wiring comments.
3. Copy `navdhara_secrets.example.h` to `navdhara_secrets.h` in that sketch folder.
4. Enter your own Wi-Fi and MQTT credentials locally.
5. Install the Arduino libraries required by that sketch.
6. Select the correct ESP32 board and serial port.
7. Verify analog voltage levels and wiring before connecting sensors.
8. Flash the board and inspect serial output.
9. Confirm the device publishes to the topic configured in that sketch.
10. Confirm the backend subscribes to that topic and stores the events.

The firmware topic/device ID can differ between retained sketches. The backend wildcard subscription is designed to accept device IDs under the Navdhara topic structure, but confirm the actual topic before expecting data to appear.

---

# TESTING

Run the backend unit tests from the repository root:

```bash
python -m unittest discover -s tests -v
```

The repository includes tests for:
- MQTT payload validation and event persistence.
- Assigned versus unassigned telemetry.
- Weight-unit normalization and invalid-value handling.
- Starting a milking session, attaching telemetry and completing a cow-wise record.
- Milk-category comparison behavior and unmeasured fields.
- Veterinary invitation acceptance, case/consultation workflows and farm scoping.

These tests use temporary SQLite databases and mocks. Passing software tests does not prove that physical sensors are wired correctly, calibrated, connected to the broker or accurate on milk samples.

---

# CONFIGURATION, SECURITY & DATA HYGIENE

This repository is public. Treat every public file as visible to anyone.

- Never commit `.env`, `navdhara_secrets.h`, passwords, private keys or access tokens.
- Keep local database files and real cow photographs out of source control.
- Keep trained model checkpoints and private training datasets outside the repository unless redistribution rights are clear.
- Use strong, unique Wi-Fi, MQTT and JWT secrets.
- Rotate any credential that may have been exposed in an earlier commit, terminal output or screenshot.
- Validate TLS certificate verification in firmware and backend deployments; do not disable certificate validation to make a connection work.
- Restrict CORS and deploy the API behind HTTPS.
- Back up the database and document schema migrations before using real farm data.
- Apply appropriate access controls and retention rules to animal, farm and veterinary records.

The repository's ignore rules are intended to exclude local secrets, databases, uploads, virtual environments, build artifacts and other generated files. Always inspect `git status` before committing.

---

# CURRENT IMPLEMENTATION STATUS

| Area | Repository status |
|---|---|
| Public website and static frontend pages | Present |
| FastAPI backend and route modules | Present |
| SQLite schema initialization | Present |
| Cow registration, profiles and photo routes | Present |
| Muzzle-image inference integration | Present; trained checkpoint must be supplied separately |
| Veterinary invitations, cases and consultations | Present |
| MQTT subscriber and telemetry persistence | Present |
| ESP32 firmware variants | Present; select and verify the intended sketch |
| Cow-wise active milking-session lifecycle | Present in backend |
| Session telemetry assignment | Present; active-session association is device-based |
| Calibration record APIs | Present; records do not physically calibrate sensors |
| Live calibrated milk pH / NTU | Not established by the tracked firmware |
| Physical HX711 milk weighing | Not active in the tracked sketch; weight is simulated |
| Production-grade milk safety/adulteration certification | Not implemented |

## Known integration caveats

1. **Firmware variants differ.** Historical and alternate sketches use different sensor sets, device IDs, MQTT topics and payload shapes. Use the tracked sketch you actually compile and verify its topic.
2. **The dairy API contract is ahead of some hardware outputs.** The backend can consume normalized dairy fields, but the tracked firmware currently reports raw/voltage sensor values, leaves `milk_ph` uncalibrated/null in its telemetry path and simulates milk weight.
3. **Turbidity voltage is not NTU.** Do not pass a raw voltage or ADC count as a calibrated NTU measurement.
4. **TDS is a water-oriented estimate.** It is not a validated milk TDS measurement.
5. **One device, one active session assumption.** The current telemetry assignment logic finds the active session by device ID. The operator must select the correct cow and start/finish the session carefully; do not run concurrent cow sessions on the same device.
6. **AI is not the milking-session selector.** Human confirmation and explicit cow selection remain essential.
7. **Local prototype is not a hosted production service.** Deployment, database operations, monitoring, security hardening and physical validation remain separate work.

---

# ROADMAP

The following are logical next steps, not claims that they are already complete:

- Consolidate the firmware variants into one documented release sketch and one versioned telemetry schema.
- Complete and validate the pH signal path with a milk-compatible probe and calibration buffers.
- Validate turbidity methodology on real milk samples before producing NTU values.
- Install and calibrate the HX711/load-cell assembly for real milk mass measurement.
- Add sensor-health, stale-data and calibration-expiry indicators.
- Ensure simulated readings are excluded from real production analytics by default.
- Add deployment configuration, automated tests and CI checks.
- Move from local SQLite to a managed database when multi-user production deployment requires it.
- Add monitoring, backups, audit logs and stronger production security controls.

---

## Documentation

- `docs/DAIRY_ESP32_INTEGRATION.md` â€” dairy ESP32 telemetry contract and session-assignment notes.
- `docs/DAIRY_SENSOR_ESP32_INTEGRATION.md` â€” sensor integration, wiring precautions and calibration guidance.
- `backend/ai/models/README.md` â€” AI checkpoint placement and model notes.
- `/docs` â€” interactive FastAPI route documentation when the backend is running.

## Disclaimer

Navdhara AI Verse is a software and hardware prototype. Sensor readings depend on correct wiring, installation, calibration and validation. AI similarity is not guaranteed identity. Milk screening is not laboratory certification. Environmental readings are not veterinary diagnoses. Do not use this prototype as the sole basis for food-safety, treatment, animal-health or commercial quality decisions.

---

<p align="center">
  <strong>NAVDHARA AI VERSE</strong><br/>
  <em>From the web to the cowshed. Every cow, every session, one connected record.</em>
</p>
