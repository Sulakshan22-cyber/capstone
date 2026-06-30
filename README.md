STEP 1

Install Libraries

pip install -r requirements.txt

STEP 2

Train Model

python motor_random_forest.py

STEP 3

Test Prediction

python predict_motor.py

STEP 4

Launch Dashboard

streamlit run dashboard.py

Dashboard URL

http://localhost:8501

STEP 5

Raspberry Pi Hardware Integration

Install Raspberry Pi dependencies from `motor_health_ai/requirements.txt`:

```bash
pip install -r motor_health_ai/requirements.txt
```

Run the real-time hardware monitor script:

```bash
python motor_health_ai/pi_monitor.py
```

The new Pi module supports:
- `DS18B20` temperature sensor (1-Wire)
- `ADXL345` vibration sensor (I2C)
- `ACS712` current sensor via `MCP3008` ADC (SPI)
- `HD44780` 20x4 LCD display (GPIO 4-bit mode)
- LED status indicators, buzzer alerts, and button input
- 12V DC motor driver control

Enable I2C, SPI, and 1-Wire in `raspi-config` before running the script.