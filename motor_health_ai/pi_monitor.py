import os
import sys
import time

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

import joblib
import pandas as pd

from motor_health_ai.pi_hardware import (
    Adxl345,
    DcMotorDriver,
    HD44780_20x4,
    MCP3008,
    cleanup_gpio,
    read_acs712_current,
    read_ds18b20_temp,
    setup_gpio,
    set_leds,
    setup_leds,
    beep_buzzer,
)

MODEL_PATH = "motor_rf_model.pkl"

STATUS_MAP = {
    0: "NORMAL",
    1: "WARNING",
    2: "FAULTY",
}


def load_model(path=MODEL_PATH):
    return joblib.load(path)


def build_input_dataframe(temperature, vibration, current):
    return pd.DataFrame({
        "Temperature": [temperature],
        "Vibration": [vibration],
        "Current": [current],
    })


def display_readings(lcd, temperature, vibration, current, status):
    lcd.clear()
    lcd.message(f"Temp:{temperature:.1f}C Vib:{vibration:.2f}\n")
    lcd.message(f"Cur:{current:.2f}A Status:{status}\n")
    lcd.message("Press button to refresh.")


def main():
    try:
        setup_gpio()

        adc = MCP3008(spi_bus=0, spi_device=0)
        adxl = Adxl345(bus=1)
        lcd = HD44780_20x4(rs=7, en=8, d4=25, d5=24, d6=23, d7=18)

        green_pin = 17
        yellow_pin = 27
        red_pin = 22
        buzzer_pin = 12

        setup_leds(green_pin, yellow_pin, red_pin)

        motor = DcMotorDriver(in1_pin=20, in2_pin=21, enable_pin=16)

        model = load_model(MODEL_PATH)

        while True:
            temperature = read_ds18b20_temp()
            vibration = adxl.read_vibration()
            current, voltage = read_acs712_current(
                channel=0,
                adc=adc,
                sensor_type="30A",
                vref=3.3,
                offset_voltage=1.65,
            )

            data_frame = build_input_dataframe(temperature, vibration, current)
            prediction = int(model.predict(data_frame)[0])
            status = STATUS_MAP.get(prediction, "UNKNOWN")

            set_leds(green_pin, yellow_pin, red_pin, status)
            if status == "FAULTY":
                beep_buzzer(buzzer_pin, duration=0.25)
                motor.stop()
            elif status == "WARNING":
                motor.forward(speed=40)
            else:
                motor.forward(speed=80)

            display_readings(lcd, temperature, vibration, current, status)
            print(
                f"Temperature={temperature:.2f}C, Vibration={vibration:.3f}g, Current={current:.2f}A, Status={status}"
            )
            time.sleep(2)

    except KeyboardInterrupt:
        print("Exiting Raspberry Pi monitor loop.")
    finally:
        if "motor" in locals():
            motor.stop()
            motor.cleanup()
        cleanup_gpio()


if __name__ == "__main__":
    main()
