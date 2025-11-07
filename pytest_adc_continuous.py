# # SPDX-FileCopyrightText: 2021-2025 Espressif Systems (Shanghai) CO LTD
# # SPDX-License-Identifier: CC0-1.0
# import pytest
# from pytest_embedded.dut import Dut
# from pytest_embedded_idf.utils import idf_parametrize


# @pytest.mark.adc
# @idf_parametrize(
#     'target',
#     ['esp32', 'esp32s2', 'esp32s3', 'esp32c3', 'esp32c6', 'esp32h2', 'esp32c5', 'esp32p4', 'esp32c61'],
#     indirect=['target'],
# )
# def test_adc_continuous(dut: Dut) -> None:
#     res = dut.expect(r'TASK: ret is 0, ret_num is (\d+) bytes')
#     num = res.group(1).decode('utf8')
#     assert int(num) == 256


# === THEORETICAL ===
# import numpy as np
# import matplotlib.pyplot as plt

# # ADC configuration
# VREF = 3.3
# ADC_BITS = 12
# ADC_MAX = (1 << ADC_BITS) - 1

# def adc_quantize(voltage: np.ndarray) -> np.ndarray:
#     voltage_clipped = np.clip(voltage, 0, VREF)
#     digital = np.round((voltage_clipped / VREF) * ADC_MAX).astype(int)
#     return digital

# # Test Signal Generation
# fs = 20000   # sample rate, 20 kHz like in ESP-IDF code
# t = np.linspace(0, 0.01, fs//100, endpoint=False)  # 10 ms duration

# # Example test signals
# sine_wave = 1.65 + 1.65 * np.sin(2 * np.pi * 500 * t)  # sine between 0~3.3 V
# ramp = np.linspace(0, VREF, len(t))                    # ramp 0~3.3 V
# noise = np.random.uniform(0, VREF, len(t))             # random noise between 0~3.3 V

# sine_digital = adc_quantize(sine_wave)
# ramp_digital = adc_quantize(ramp)
# noise_digital = adc_quantize(noise)

# # Visualization (dual y-axes)
# fig, axes = plt.subplots(3, 1, figsize=(12, 8), sharex=True)

# # Sine
# ax1 = axes[0]
# ax2 = ax1.twinx()
# ax1.plot(t, sine_wave, 'r-', label="Analog Sine (V)")
# ax2.step(t, sine_digital, 'b-', label="ADC Step")
# ax1.set_ylabel("Voltage (V)", color='r')
# ax2.set_ylabel("ADC Step", color='b')
# ax1.set_title("Sine Wave ADC Simulation")

# # Ramp
# ax1 = axes[1]
# ax2 = ax1.twinx()
# ax1.plot(t, ramp, 'r-', label="Analog Ramp (V)")
# ax2.step(t, ramp_digital, 'b-', label="ADC Step")
# ax1.set_ylabel("Voltage (V)", color='r')
# ax2.set_ylabel("ADC Step", color='b')
# ax1.set_title("Ramp Signal ADC Simulation")

# # Noise
# ax1 = axes[2]
# ax2 = ax1.twinx()
# ax1.plot(t, noise, 'r-', label="Analog Noise (V)")
# ax2.step(t, noise_digital, 'b-', label="ADC Step")
# ax1.set_ylabel("Voltage (V)", color='r')
# ax2.set_ylabel("ADC Step", color='b')
# ax1.set_title("Noise Signal ADC Simulation")
# ax1.set_xlabel("Time (s)")

# plt.tight_layout()
# plt.show()

# # Logging output
# for i in range(10):
#     print(f"Unit: ADC1, Channel: 6, Value: {sine_digital[i]:04d}")


# === ACTUAL ===
import serial
import re
import matplotlib.pyplot as plt

# UART Configuration
SERIAL_PORT = "COM3"
BAUD_RATE = 115200
TIMEOUT = 1

# Regex to capture ADC logs
log_pattern = re.compile(r"Unit: (\w+), Channel: (\d+), Voltage: ([\d.]+) V \(([\d.]+)%\)")

adc_values = []

def read_from_esp32():
    with serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=TIMEOUT) as ser:
        print(f"Connected to {SERIAL_PORT} at {BAUD_RATE} baud.")
        print("Press Ctrl+C to stop logging...\n")

        try:
            while True:
                line = ser.readline().decode(errors="ignore").strip()
                if line:
                    match = log_pattern.search(line)
                    if match:
                        unit, channel, voltage, percent = match.groups()
                        adc_values.append(float(percent))
                        print(f"{unit} | CH {channel} | Value: {voltage} V ({percent}%)")
        except KeyboardInterrupt:
            print("\nStopped logging.")
            return adc_values

# Visualization
def plot_adc(values):
    plt.figure(figsize=(10, 4))
    plt.plot(values, label="Voltage Percentage (%)")
    plt.title("ESP32 ADC Readings")
    plt.xlabel("Sample Index")
    plt.ylabel("Voltage Percentage (%)")
    plt.legend()
    plt.grid(True)
    plt.show()


if __name__ == "__main__":
    values = read_from_esp32()
    if values:
        plot_adc(values)