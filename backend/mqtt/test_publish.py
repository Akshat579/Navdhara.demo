import getpass
import json
import os
from pathlib import Path

import paho.mqtt.client as mqtt
from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_DIR / ".env")

host = os.environ["EMQX_HOST"]
port = int(os.getenv("EMQX_PORT", "8883"))
username = "navdhara_esp32_v2"
password = getpass.getpass(f"Password for {username} (input hidden): ")

client = mqtt.Client(
    callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
    client_id="navdhara_mqtt_test_publisher",
    protocol=mqtt.MQTTv311,
)
client.username_pw_set(username, password)
client.tls_set(ca_certs=str(PROJECT_DIR / "backend" / "mqtt" / "certificates" / "emqxsl-ca.crt"))

topic = "navdhara/v1/devices/navdhara_esp32_v2/telemetry"
payload = {
    "event_id": "mqtt-connectivity-test-001",
    "device_id": "navdhara_esp32_v2",
    "sensor_type": "weight",
    "value": 23.5,
    "unit": "g",
    "data_source": "SIMULATED",
    "calibration_status": "NOT_CALIBRATED",
}

try:
    client.connect(host, port, keepalive=60)
    client.loop_start()
    info = client.publish(topic, json.dumps(payload), qos=1)
    info.wait_for_publish(timeout=10)
    if info.is_published():
        print(f"Published test message to: {topic}")
        print("Payload source: SIMULATED (not a real sensor reading)")
    else:
        print("Publish did not complete before timeout.")
finally:
    client.loop_stop()
    client.disconnect()
