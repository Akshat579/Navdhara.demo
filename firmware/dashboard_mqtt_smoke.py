import os, json, time, ssl, uuid, sqlite3
from pathlib import Path
from dotenv import load_dotenv
import paho.mqtt.client as mqtt
root=Path(__file__).resolve().parents[1]
load_dotenv(root/'.env')
required=['EMQX_HOST','EMQX_USERNAME','EMQX_PASSWORD','EMQX_CA_CERT']
missing=[k for k in required if not os.getenv(k)]
if missing: raise SystemExit('Missing MQTT config: '+','.join(missing))
ca=Path(os.getenv('EMQX_CA_CERT')); ca=ca if ca.is_absolute() else root/ca
if not ca.is_file(): raise SystemExit('CA certificate missing')
received=[]
topic='navdhara/v1/devices/navdhara_esp32_v2/telemetry'
payload={'event_id':'dashboard-smoke-'+uuid.uuid4().hex[:10],'device_id':'navdhara_esp32_v2','data_source':'SIMULATED_TEST','weight_source':'SIMULATED','milk_weight_kg':0.023,'temperature_c':24.5,'humidity_percent':55.0,'mq135_corrected_resistance_ohms':42000,'turbidity_raw':3588,'turbidity_voltage_v':2.89,'tds_raw':120,'tds_voltage_v':0.10,'tds_ppm':58.5,'ds18b20_connected':True,'ds18b20_temperature_c':22.35,'calibration_status':'NOT_CALIBRATED'}
def on_connect(c,u,f,reason,props):
 if reason==0: c.subscribe(topic, qos=1)
def on_message(c,u,m): received.append(m.payload.decode())
client=mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id='navdhara_dashboard_smoke_sub_'+uuid.uuid4().hex[:6], protocol=mqtt.MQTTv311)
client.username_pw_set(os.getenv('EMQX_USERNAME'),os.getenv('EMQX_PASSWORD')); client.tls_set(ca_certs=str(ca)); client.on_connect=on_connect; client.on_message=on_message
client.connect(os.getenv('EMQX_HOST'),int(os.getenv('EMQX_PORT','8883')),60); client.loop_start(); time.sleep(2)
pub=mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id='navdhara_dashboard_smoke_pub_'+uuid.uuid4().hex[:6], protocol=mqtt.MQTTv311)
pub.username_pw_set(os.getenv('EMQX_USERNAME'),os.getenv('EMQX_PASSWORD')); pub.tls_set(ca_certs=str(ca)); pub.connect(os.getenv('EMQX_HOST'),int(os.getenv('EMQX_PORT','8883')),60); pub.loop_start(); info=pub.publish(topic,json.dumps(payload),qos=1); info.wait_for_publish(timeout=8); time.sleep(3)
print('BROKER_PUBLISH', 'OK' if info.rc==0 and info.is_published() else 'FAILED')
print('BROKER_LOOPBACK', 'OK' if received else 'NOT_CONFIRMED')
print('EVENT_ID',payload['event_id'])
con=sqlite3.connect(root/'backend'/'database'/'navdhara.db'); row=con.execute('select id,received_at,payload_json from sensor_events where payload_json like ? order by id desc limit 1',('%'+payload['event_id']+'%',)).fetchone(); print('BACKEND_DB', 'RECEIVED' if row else 'NOT_RECEIVED');
if row: print('STORED',row[0],row[1],row[2])
con.close(); pub.loop_stop(); pub.disconnect(); client.loop_stop(); client.disconnect()
