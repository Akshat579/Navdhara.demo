import json
import logging
import os
from pathlib import Path

import paho.mqtt.client as mqtt

from backend.database.connection import get_connection

logger = logging.getLogger(__name__)

PROJECT_DIR = Path(__file__).resolve().parents[2]


def _store_message(topic: str, payload: bytes) -> None:
    """Persist the original MQTT payload without assuming sensor semantics."""
    try:
        payload_text = payload.decode("utf-8")
        parsed_payload = json.loads(payload_text)
        if not isinstance(parsed_payload, dict):
            raise ValueError("MQTT payload must be a JSON object")

        topic_parts = topic.split("/")
        if (
            len(topic_parts) != 5
            or topic_parts[0] != "navdhara"
            or topic_parts[1] != "v1"
            or topic_parts[2] != "devices"
            or topic_parts[4] != "telemetry"
        ):
            logger.warning("Ignoring message with unexpected topic: %s", topic)
            return

        device_id = topic_parts[3]
        connection = get_connection()
        try:
            cursor = connection.execute(
                """
                INSERT INTO sensor_events (device_id, topic, payload_json)
                VALUES (?, ?, ?)
                """,
                (device_id, topic, json.dumps(parsed_payload, separators=(",", ":"))),
            )
            event_id = cursor.lastrowid
            active = connection.execute(
                """
                SELECT id, farm_id, cow_tag FROM active_milking_sessions
                WHERE device_id=? AND status='ACTIVE'
                ORDER BY started_at DESC LIMIT 1
                """,
                (device_id,),
            ).fetchone()
            if active:
                connection.execute(
                    """
                    INSERT INTO milking_session_telemetry
                    (active_session_id, farm_id, cow_tag, device_id, sensor_event_id, assignment_status)
                    VALUES (?, ?, ?, ?, ?, 'ASSIGNED')
                    """,
                    (active["id"], active["farm_id"], active["cow_tag"], device_id, event_id),
                )
            else:
                connection.execute(
                    """
                    INSERT INTO milking_session_telemetry
                    (active_session_id, farm_id, cow_tag, device_id, sensor_event_id, assignment_status)
                    VALUES (NULL, NULL, NULL, ?, ?, 'UNASSIGNED')
                    """,
                    (device_id, event_id),
                )
            connection.commit()
        finally:
            connection.close()

        logger.info("Stored MQTT telemetry from device %s", device_id)

    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        logger.warning("Rejected invalid MQTT message on %s: %s", topic, exc)
    except Exception:
        logger.exception("Could not store MQTT message from topic %s", topic)


def _on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        topic = userdata["subscribe_topic"]
        result, mid = client.subscribe(topic, qos=1)
        if result == mqtt.MQTT_ERR_SUCCESS:
            logger.info("Connected to EMQX; subscription request sent for %s (mid=%s)", topic, mid)
        else:
            logger.error("Could not request MQTT subscription for %s; result=%s", topic, result)
    else:
        logger.error("MQTT connection failed with reason code %s", reason_code)


def _on_subscribe(client, userdata, mid, reason_code_list, properties):
    for reason_code in reason_code_list:
        if reason_code.is_failure:
            logger.error("MQTT subscription rejected: %s", reason_code)
        else:
            logger.info("MQTT subscription acknowledged: %s", reason_code)


def _on_message(client, userdata, message):
    logger.info(
        "MQTT message received | topic=%s | qos=%s | bytes=%s",
        message.topic,
        message.qos,
        len(message.payload),
    )
    _store_message(message.topic, message.payload)


def start_mqtt_client():
    """Start the MQTT subscriber; leave the API available if MQTT is not configured."""
    required = ("EMQX_HOST", "EMQX_USERNAME", "EMQX_PASSWORD", "EMQX_CA_CERT")
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        logger.warning("MQTT subscriber not started; missing settings: %s", ", ".join(missing))
        return None

    ca_path = Path(os.getenv("EMQX_CA_CERT"))
    if not ca_path.is_absolute():
        ca_path = PROJECT_DIR / ca_path
    if not ca_path.is_file():
        logger.error("MQTT CA certificate not found: %s", ca_path)
        return None

    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id="navdhara_backend_subscriber",
        protocol=mqtt.MQTTv311,
        userdata={
            "subscribe_topic": os.getenv(
                "EMQX_SUBSCRIBE_TOPIC",
                "navdhara/v1/devices/+/telemetry",
            )
        },
    )
    client.username_pw_set(
        os.getenv("EMQX_USERNAME"),
        os.getenv("EMQX_PASSWORD"),
    )
    client.tls_set(ca_certs=str(ca_path))
    client.on_connect = _on_connect
    client.on_subscribe = _on_subscribe
    client.on_message = _on_message

    try:
        client.connect(
            os.getenv("EMQX_HOST"),
            int(os.getenv("EMQX_PORT", "8883")),
            keepalive=60,
        )
        client.loop_start()
        return client
    except Exception:
        logger.exception("Unable to start EMQX MQTT subscriber")
        try:
            client.disconnect()
        except Exception:
            pass
        return None


def stop_mqtt_client(client) -> None:
    if client is not None:
        client.loop_stop()
        client.disconnect()
        logger.info("Disconnected from EMQX")
