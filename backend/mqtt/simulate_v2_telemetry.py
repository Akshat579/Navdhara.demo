"""Publish clearly labelled synthetic telemetry for the Navdhara v2 dashboard test."""
import json
import os
import random
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import paho.mqtt.client as mqtt
from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_DIR / ".env")

DEVICE_ID = "navdhara_esp32_v2"
TOPIC = f"navdhara/v1/devices/{DEVICE_ID}/telemetry"
required = ("EMQX_HOST", "EMQX_USERNAME", "EMQX_PASSWORD", "EMQX_CA_CERT")
missing = [key for key in required if not os.getenv(key)]
if missing:
    raise SystemExit("Missing MQTT settings: " + ", ".join(missing))

ca_path = Path(os.getenv("EMQX_CA_CERT"))
if not ca_path.is_absolute():
    ca_path = PROJECT_DIR / ca_path
if not ca_path.is_file():
    raise SystemExit(f"MQTT CA certificate not found: {ca_path}")

connected = threading.Event()
failed = []

def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        connected.set()
        print("MQTT connected to broker.", flush=True)
    else:
        failed.append(str(reason_code))
        print(f"MQTT connection rejected: {reason_code}", flush=True)

client = mqtt.Client(
    callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
    client_id="navdhara_v2_dashboard_simulator",
    protocol=mqtt.MQTTv311,
)
client.username_pw_set(os.environ["EMQX_USERNAME"], os.environ["EMQX_PASSWORD"])
client.tls_set(ca_certs=str(ca_path))
client.on_connect = on_connect

try:
    client.connect(os.environ["EMQX_HOST"], int(os.getenv("EMQX_PORT", "8883")), keepalive=60)
    client.loop_start()
    if not connected.wait(15):
        raise SystemExit("MQTT connection timed out. Check broker credentials/network.")
    index = 0
    while True:
        temperature = round(random.uniform(24.0, 29.0), 2)
        humidity = round(random.uniform(45.0, 68.0), 1)
        # Synthetic pH value and sensor voltage for dashboard testing only.
        milk_ph = round(random.uniform(6.60, 6.80), 2)
        milk_ph_voltage_v = round(random.uniform(1.736, 1.862), 3)
        weight_g = random.randint(10, 30)
        payload = {
            "event_id": f"{DEVICE_ID}-SIM-{int(time.time())}-{index}",
            "device_id": DEVICE_ID,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data_source": "SIMULATED",
            "simulation_mode": True,
            "simulation_notice": "Synthetic test data; not measured by physical sensors.",
            "temperature_c": temperature,
            "humidity_percent": humidity,
            "mq135_corrected_resistance_ohms": round(random.uniform(32000, 58000), 1),
            "mq135_warmup_seconds": 900,
            "turbidity_raw": random.randint(900, 1800),
            "turbidity_voltage_v": round(random.uniform(1.0, 1.9), 3),
            "milk_ph": milk_ph,
            "milk_ph_voltage_v": milk_ph_voltage_v,
            "tds_raw": random.randint(700, 1400),
            "tds_voltage_v": round(random.uniform(0.8, 1.5), 3),
            "tds_ppm": round(random.uniform(90, 260), 1),
            "milk_weight_kg": round(weight_g / 1000.0, 3),
            "weight_source": "SIMULATED",
            "ds18b20_connected": True,
            "ds18b20_temperature_c": round(random.uniform(24.0, 28.0), 2),
            "sensor_values_simulated": True,
        }
        info = client.publish(TOPIC, json.dumps(payload), qos=1)
        info.wait_for_publish(timeout=8)
        if not info.is_published():
            raise RuntimeError(f"Publish timed out for sample {index + 1}")
        print(f"Published simulated sample {index + 1} | temp={temperature} C | humidity={humidity}% | weight={weight_g} g", flush=True)
        index += 1
        time.sleep(5)
finally:
    client.loop_stop()
    client.disconnect()
