from backend.routes.dairy_sensor_routes import _normalise_milking_readings
payload = {
    "turbRaw": 3282, "turbVoltage": 2.77, "tdsRaw": 0, "tdsVoltage": 0.14,
    "tdsEstimate": 12.3, "dhtTempC": 24.5, "dhtTempF": 76.1, "humidity": 65.0,
    "heatIndexC": 25.2, "heatIndexF": 77.4, "dewPoint": 17.2, "mqRaw": 1234,
    "mqVoltage": 1.02, "dsConnected": True, "dsTempC": 23.4, "dsTempF": 74.1,
    "dsTempK": 296.55,
}
r = _normalise_milking_readings([payload])
assert r["turbidity_raw_adc"] == 3282
assert r["turbidity_voltage_v"] == 2.77
assert r["tds_raw_adc"] == 0
assert r["dht_temperature_c"] == 24.5
assert r["humidity_percent"] == 65.0
assert r["mq135_raw_adc"] == 1234
assert r["ds18b20_connected"] is True
assert r["ds18b20_temperature_c"] == 23.4
print("NORMALIZER_PASS", r)
