import glob
import math
import os
import time

try:
    import RPi.GPIO as GPIO
except ImportError:
    GPIO = None

try:
    import spidev
except ImportError:
    spidev = None

try:
    from smbus2 import SMBus
except ImportError:
    SMBus = None


# -----------------------------------------------------------------------------
# GPIO helpers
# -----------------------------------------------------------------------------

def setup_gpio(mode=GPIO.BCM if GPIO else None):
    if GPIO is None:
        raise ImportError("RPi.GPIO is required for Raspberry Pi hardware control.")
    GPIO.setmode(mode)
    GPIO.setwarnings(False)


def cleanup_gpio():
    if GPIO is None:
        return
    GPIO.cleanup()


# -----------------------------------------------------------------------------
# 12V DC motor driver helpers
# -----------------------------------------------------------------------------

class DcMotorDriver:
    def __init__(self, in1_pin, in2_pin, enable_pin=None, pwm_frequency=1000):
        if GPIO is None:
            raise ImportError("RPi.GPIO is required for DcMotorDriver.")

        self.in1_pin = in1_pin
        self.in2_pin = in2_pin
        self.enable_pin = enable_pin
        self.pwm = None

        GPIO.setup(self.in1_pin, GPIO.OUT)
        GPIO.setup(self.in2_pin, GPIO.OUT)

        if self.enable_pin is not None:
            GPIO.setup(self.enable_pin, GPIO.OUT)
            self.pwm = GPIO.PWM(self.enable_pin, pwm_frequency)
            self.pwm.start(0)

        self.stop()

    def _set_speed(self, speed):
        if self.pwm is None:
            return
        speed = max(0, min(100, speed))
        self.pwm.ChangeDutyCycle(speed)

    def forward(self, speed=100):
        GPIO.output(self.in1_pin, GPIO.HIGH)
        GPIO.output(self.in2_pin, GPIO.LOW)
        self._set_speed(speed)

    def backward(self, speed=100):
        GPIO.output(self.in1_pin, GPIO.LOW)
        GPIO.output(self.in2_pin, GPIO.HIGH)
        self._set_speed(speed)

    def stop(self):
        GPIO.output(self.in1_pin, GPIO.LOW)
        GPIO.output(self.in2_pin, GPIO.LOW)
        self._set_speed(0)

    def cleanup(self):
        if self.pwm is not None:
            self.pwm.stop()


# -----------------------------------------------------------------------------
# DS18B20 temperature sensor
# -----------------------------------------------------------------------------

def read_ds18b20_temp(device_id=None):
    base_dir = "/sys/bus/w1/devices/"
    if device_id is None:
        device_folders = glob.glob(os.path.join(base_dir, "28-*"))
        if not device_folders:
            raise FileNotFoundError(
                "DS18B20 device not found. Enable w1-gpio/w1-therm and wire the sensor to GPIO4 with a 4.7k pull-up resistor."
            )
        device_path = device_folders[0]
    else:
        device_path = os.path.join(base_dir, device_id)

    raw_path = os.path.join(device_path, "w1_slave")
    with open(raw_path, "r") as f:
        lines = f.readlines()

    if len(lines) < 2 or "YES" not in lines[0]:
        raise RuntimeError("Invalid DS18B20 data; CRC check failed.")

    temp_pos = lines[1].find('t=')
    if temp_pos == -1:
        raise RuntimeError("Could not parse DS18B20 temperature.")

    temp_c = float(lines[1][temp_pos + 2:]) / 1000.0
    return temp_c


# -----------------------------------------------------------------------------
# ADXL345 vibration sensor (I2C)
# -----------------------------------------------------------------------------

class Adxl345:
    ADDRESS = 0x53
    REG_POWER_CTL = 0x2D
    REG_DATA_FORMAT = 0x31
    REG_BW_RATE = 0x2C
    REG_DATAX0 = 0x32

    def __init__(self, bus=1, address=ADDRESS):
        if SMBus is None:
            raise ImportError("smbus2 is required to use ADXL345.")
        self.bus = SMBus(bus)
        self.address = address
        self._initialize_sensor()

    def _initialize_sensor(self):
        self.bus.write_byte_data(self.address, self.REG_POWER_CTL, 0x08)
        self.bus.write_byte_data(self.address, self.REG_DATA_FORMAT, 0x08)
        self.bus.write_byte_data(self.address, self.REG_BW_RATE, 0x0A)

    @staticmethod
    def _convert_raw(value):
        if value & 0x8000:
            value = -((value ^ 0xFFFF) + 1)
        return value

    def read_acceleration(self):
        raw_data = self.bus.read_i2c_block_data(self.address, self.REG_DATAX0, 6)
        x = self._convert_raw(raw_data[1] << 8 | raw_data[0]) * 0.0039
        y = self._convert_raw(raw_data[3] << 8 | raw_data[2]) * 0.0039
        z = self._convert_raw(raw_data[5] << 8 | raw_data[4]) * 0.0039
        return x, y, z

    def read_vibration(self):
        x, y, z = self.read_acceleration()
        return math.sqrt(x * x + y * y + z * z)


# -----------------------------------------------------------------------------
# MCP3008 ADC helpers (required for ACS712 current sensor)
# -----------------------------------------------------------------------------

class MCP3008:
    def __init__(self, spi_bus=0, spi_device=0, max_speed_hz=1350000):
        if spidev is None:
            raise ImportError("spidev is required to use MCP3008 on Raspberry Pi.")
        self.spi = spidev.SpiDev()
        self.spi.open(spi_bus, spi_device)
        self.spi.max_speed_hz = max_speed_hz

    def read_channel(self, channel):
        if channel < 0 or channel > 7:
            raise ValueError("MCP3008 channel must be 0..7")
        request = [1, (8 + channel) << 4, 0]
        response = self.spi.xfer2(request)
        value = ((response[1] & 3) << 8) | response[2]
        return value

    def read_voltage(self, channel, vref=3.3):
        raw = self.read_channel(channel)
        return raw * vref / 1023.0


def read_acs712_current(channel, adc=None, sensor_type="30A", vref=3.3, offset_voltage=1.65):
    if adc is None:
        raise ValueError("An MCP3008 instance is required to read ACS712 current.")

    sensitivity_map = {
        "5A": 0.185,
        "20A": 0.100,
        "30A": 0.066,
    }
    if sensor_type not in sensitivity_map:
        raise ValueError("sensor_type must be one of: 5A, 20A, 30A")

    voltage = adc.read_voltage(channel, vref=vref)
    sensitivity = sensitivity_map[sensor_type]
    current = (voltage - offset_voltage) / sensitivity
    return current, voltage


# -----------------------------------------------------------------------------
# 20x4 LCD display helpers (HD44780 compatible)
# -----------------------------------------------------------------------------

class HD44780_20x4:
    LINE_ADDRESSES = [0x00, 0x40, 0x14, 0x54]

    def __init__(self, rs, en, d4, d5, d6, d7, cols=20, rows=4):
        if GPIO is None:
            raise ImportError("RPi.GPIO is required to use HD44780 display.")

        self.rs = rs
        self.en = en
        self.data_pins = [d4, d5, d6, d7]
        self.cols = cols
        self.rows = rows

        setup_gpio()
        GPIO.setup(self.rs, GPIO.OUT)
        GPIO.setup(self.en, GPIO.OUT)
        for pin in self.data_pins:
            GPIO.setup(pin, GPIO.OUT)
        self._initialize_display()

    def _pulse_enable(self):
        GPIO.output(self.en, False)
        time.sleep(0.000001)
        GPIO.output(self.en, True)
        time.sleep(0.000001)
        GPIO.output(self.en, False)
        time.sleep(0.0001)

    def _write4bits(self, value):
        for pin, mask in zip(self.data_pins, [0x08, 0x04, 0x02, 0x01]):
            GPIO.output(pin, bool(value & mask))
        self._pulse_enable()

    def _send(self, value, mode):
        GPIO.output(self.rs, mode)
        self._write4bits(value >> 4)
        self._write4bits(value)

    def _command(self, cmd):
        self._send(cmd, GPIO.LOW)

    def _write_character(self, char):
        self._send(ord(char), GPIO.HIGH)

    def _initialize_display(self):
        time.sleep(0.02)
        self._write4bits(0x03)
        time.sleep(0.005)
        self._write4bits(0x03)
        time.sleep(0.0002)
        self._write4bits(0x03)
        self._write4bits(0x02)
        self._command(0x28)
        self._command(0x0C)
        self._command(0x06)
        self.clear()

    def clear(self):
        self._command(0x01)
        time.sleep(0.002)

    def set_cursor(self, row, col):
        if row < 0 or row >= self.rows:
            raise ValueError("LCD row out of range")
        if col < 0 or col >= self.cols:
            raise ValueError("LCD column out of range")
        address = self.LINE_ADDRESSES[row] + col
        self._command(0x80 | address)

    def message(self, text, line=0):
        if line < 0 or line >= self.rows:
            raise ValueError("LCD line out of range")
        self.set_cursor(line, 0)
        for char in text:
            if char == "\n":
                line += 1
                if line >= self.rows:
                    break
                self.set_cursor(line, 0)
            else:
                self._write_character(char)


# -----------------------------------------------------------------------------
# LEDs, buzzer and buttons
# -----------------------------------------------------------------------------

def set_leds(green_pin, yellow_pin, red_pin, status):
    if GPIO is None:
        raise ImportError("RPi.GPIO is required to operate LEDs.")
    GPIO.output(green_pin, status == "NORMAL")
    GPIO.output(yellow_pin, status == "WARNING")
    GPIO.output(red_pin, status == "FAULTY")


def setup_leds(green_pin, yellow_pin, red_pin, active_low=False):
    if GPIO is None:
        raise ImportError("RPi.GPIO is required to setup LEDs.")
    for pin in (green_pin, yellow_pin, red_pin):
        GPIO.setup(pin, GPIO.OUT)
        GPIO.output(pin, GPIO.HIGH if active_low else GPIO.LOW)


def beep_buzzer(buzzer_pin, duration=0.15, frequency=1000):
    if GPIO is None:
        raise ImportError("RPi.GPIO is required to sound buzzer.")
    GPIO.setup(buzzer_pin, GPIO.OUT)
    pwm = GPIO.PWM(buzzer_pin, frequency)
    pwm.start(50)
    time.sleep(duration)
    pwm.stop()


def setup_button(button_pin, pull_up_down=GPIO.PUD_UP):
    if GPIO is None:
        raise ImportError("RPi.GPIO is required to setup buttons.")
    GPIO.setup(button_pin, GPIO.IN, pull_up_down=pull_up_down)


def button_pressed(button_pin):
    if GPIO is None:
        raise ImportError("RPi.GPIO is required to read buttons.")
    return GPIO.input(button_pin) == GPIO.LOW


if __name__ == "__main__":
    print("motor_health_ai.pi_hardware: quick self-test")
    if GPIO is None:
        print("RPi.GPIO not installed; hardware tests cannot run here.")
    else:
        print("RPi.GPIO appears available.")
    if SMBus is None:
        print("smbus2 not installed; ADXL345 support unavailable.")
    if spidev is None:
        print("spidev not installed; MCP3008/ACS712 support unavailable.")
    print("DS18B20 reading is available via /sys/bus/w1/devices.")
