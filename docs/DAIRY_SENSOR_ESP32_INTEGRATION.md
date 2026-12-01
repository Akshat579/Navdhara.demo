# Navdhara Dairy Sensor ESP32 #2 — integration and calibration notes

## Device/topic contract
- Device ID: navdhara_dairy_esp32
- MQTT topic: navdhara/v1/devices/navdhara_dairy_esp32/telemetry
- Publish data_source as LIVE_SENSOR.
- Include event_id, device_id, uptime_seconds, sensor health flags and calibration IDs.
- Do not associate a milk reading with a cow until a milking session has selected cow_tag and milking_period.
- Keep these measurements separate from shared farm DHT11/MQ135 readings.

Suggested payload fields:
- ph_raw_adc, milk_ph
- turbidity_raw_adc, turbidity_ntu (only after validated NTU calibration)
- hx711_raw, milk_weight_kg
- cow_tag, milking_period, session_id
- ph_calibration_status, turbidity_calibration_status, load_cell_calibration_status

## Safe wiring — confirm exact ESP32 board and module pinout before powering
- PH-4502C: analog PO to an ADC1-capable input (example GPIO34). Verify PO voltage with a multimeter. Never allow an ESP32 ADC pin to exceed 3.3 V. Use a correctly designed divider/buffer if needed. Confirm the module's supply specification.
- Generic analog turbidity module: analog output to a separate ADC1 input (example GPIO35). Verify output voltage range and supply requirements first; do not assume it is 3.3 V safe.
- HX711: DT and SCK to free GPIOs (example GPIO32 and GPIO33). Confirm breakout logic/supply compatibility. Connect load-cell wires according to terminal labels; wire colours are not universal.
- Use a stable regulated supply, common signal ground, insulated terminals and strain relief. Keep analog cables away from motors/relays. Do not power pumps from ESP32 GPIO.
- Keep electronics dry; only suitable probes contact the sample. Do not connect/disconnect the load cell while HX711 is powered.

## Calibration procedure
### pH
1. Use fresh certified pH 7.00 and 4.00 buffer solutions (optionally pH 10.00), observing buffer temperature.
2. Rinse with distilled/deionized water and gently blot; do not wipe the glass bulb.
3. Record stable raw ADC/voltage in each buffer, derive slope/offset and verify with an independent buffer.
4. Save date, buffer values, temperature, raw values and calibration coefficients.
5. Use a milk-compatible electrode and follow its cleaning/storage instructions.

### Turbidity
1. Generic turbidity modules are not automatically NTU-calibrated and may be designed for water rather than opaque milk.
2. Use certified turbidity standards only if supported by the manufacturer.
3. Validate optical geometry, container, milk opacity range, sample temperature and cleaning protocol.
4. Until multi-point traceable calibration and independent milk-sample validation are successful, store raw ADC/voltage only. Do not label it NTU.

### Load cell + HX711
1. Mount in the actual container load path; prevent side-load and frame contact.
2. Tare with the empty clean container installed.
3. Apply multiple known reference masses across the expected operating range; record raw HX711 counts.
4. Calculate counts-per-kg and verify using a separate check mass.
5. Check repeatability, tare drift and hysteresis. Keep kg as primary measurement; do not convert to litres without a justified milk-density assumption.

## Data quality
- All three channels begin UNCALIBRATED.
- A saved calibration form is a record, not proof that hardware calibration succeeded.
- Missing, unstable or out-of-range values must be null/invalid, not zero.
- pH/turbidity alone cannot diagnose mastitis, adulteration or disease; use veterinary/laboratory confirmation.
