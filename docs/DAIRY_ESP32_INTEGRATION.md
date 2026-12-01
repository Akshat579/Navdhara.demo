# Navdhara Dairy ESP32 Integration Contract

Status: software contract prepared; physical dairy ESP32 not yet connected or verified.

## Device identity and MQTT route

- Device ID: navdhara_esp32
- Publish topic: navdhara/v1/devices/navdhara_esp32/telemetry
- Broker: use the same EMQX Cloud endpoint and credentials already configured for the Navdhara backend.
- Transport: MQTT over TLS, port 8883.
- Backend subscription: navdhara/v1/devices/+/telemetry

All five sensor groups share this one physical ESP32 and one device ID. Environmental values remain farm-wide; pH, turbidity and weight are attached to a cow only during an explicitly started milking session.

## Required telemetry JSON

Publish one JSON object per sample. Use a unique event_id for every message.

    {
      "event_id": "navdhara_esp32-unique-sequence",
      "device_id": "navdhara_esp32",
      "milk_weight_kg": 1.25,
      "milk_ph": 6.72,
      "turbidity_ntu": 14.5,
      "data_source": "LIVE_SENSOR",
      "calibration_status": "NOT_CALIBRATED"
    }

Fields:
- milk_weight_kg: milk mass in kilograms. Backend also accepts weight_kg, or sensor_type=weight with value and unit=g / kg.
- milk_ph: pH value from the calibrated pH sensor. Backend also accepts ph.
- turbidity_ntu: turbidity value in NTU. Backend also accepts turbidity.
- data_source: use LIVE_SENSOR only for actual sensor readings. Simulations must use SIMULATED_TEST.
- calibration_status: report the actual calibration state; do not mark a sensor calibrated merely because a calibration record exists.

For staged sensor bring-up, a message may contain only the fields that are currently available. The backend retains the latest valid value per measurement in the active session. A session cannot be finished until a valid positive milk weight is received. Missing pH/turbidity remains visibly incomplete.

## One-board telemetry design

Publish one combined JSON payload per sampling cycle with environmental and dairy keys. During an active milking session, the backend extracts dairy measurements for that session; environmental values remain shared farm telemetry. Do not create a second device ID for the dairy sensors.

## Assignment safety

1. The operator selects a cow and starts a milking session.
2. The backend binds incoming telemetry from this physical device to that active session.
3. If there is no active session, telemetry is stored as UNASSIGNED.
4. The operator finishes the session; the backend saves a separate cow-wise session record.
5. Never infer a cow from the device ID or an AI similarity score.

A physical device may have only one active session across all farms. Cow tags are farm-scoped.

## Sensor electrical safety ? verify before connecting

- ESP32 GPIO/ADC inputs are not 5 V tolerant.
- PH-4502C analog output and common turbidity modules can exceed 3.3 V depending on supply and module adjustment. Measure/condition the output before connecting it to an ESP32 ADC pin.
- HX711 logic and load-cell wiring must be verified against the exact board/module; do not guess E+/E-/A+/A- wire colours.
- Establish the exact GPIO map and ADC attenuation only after checking the physical board and wiring.
- Use a stable, suitable power supply and common ground where required.

## Current readiness and verification

- The existing sketch is only the DHT11 + MQ135 baseline; it must be extended to read pH, turbidity and HX711 on the same board before hardware deployment.
- Backend telemetry assignment and measurement-normalisation tests run against an isolated temporary SQLite database.
- The test suite must not publish fake data to the live broker or write fake samples to the real farm database.
- Hardware upload, sensor calibration, live MQTT delivery, and physical measurement accuracy remain unverified until the dairy ESP32 is available.
