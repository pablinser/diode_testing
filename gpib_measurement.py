import pyvisa
import pickle
import matplotlib.pyplot as plt
import numpy as np
import os
from datetime import datetime
import time

action = "calibration" # "calibration" or "measurement"
LED_color = "amber" # "red", "green", "blue", or "amber"

if LED_color == "red":
    max_current = 0.03
    lambda_peak = "0645"
elif LED_color == "green":
    max_current = 0.03
    lambda_peak = "0568"
elif LED_color == "blue":
    max_current = 0.03
    lambda_peak = "0470"
elif LED_color == "amber":
    max_current = 0.02
    lambda_peak = "0588"

# Initialize PyVISA Resource Manager
rm = pyvisa.ResourceManager()

VS = rm.open_resource('GPIB0::6::INSTR')
VS.timeout = 5000
print(f"Connected to: {VS.query('*IDN?')}")

# basic voltage source setup (Agilent E3642A)
VS.write("*RST")
VS.write("VOLT:RANG LOW")
VS.write(f"CURR {max_current}")
VS.write("VOLT 0.0")
VS.write("OUTP ON")
print("Agilent Voltage Source output enabled.")

if action == "calibration":
    print("Calibration mode")
    OPM = rm.open_resource('GPIB0::2::INSTR')
    OPM.timeout = 5000
    
    # Newport 1830-C GPIB configuration with <NL><EOI>
    OPM.read_termination = '\n'
    OPM.write_termination = '\n'
    OPM.send_end = True
    OPM.baud_rate = 9600  # If using serial-GPIB converter

    def opm_write(cmd):
        """Write command to OPM with delay"""
        OPM.write(cmd)
        time.sleep(0.1)  # Increased delay for Newport 1830-C

    def opm_query(q):
        """Query OPM with proper response handling"""
        response = OPM.query(q).strip()
        time.sleep(0.1)  # Increased delay
        return response

    # Clear OPM completely
    print("Clearing OPM...")
    OPM.write("C")
    time.sleep(0.5)

    # Verify connection
    try:
        opm_query('B?')
        device_id = opm_query('B?')
        print(f"✓ Connected to OPM: {device_id}")
    except Exception as e:
        print(f"✗ Failed to connect to OPM: {e}")

    # OPM Setup sequence
    opm_write("G1") # set opm to go
    opm_write("K0") # Turn off display light
    opm_write("A0") # Turn off attenuator (A0)
    opm_write("F1") # Set filter to slow (F1)
    opm_write("R0") # Enable autorange (R0)
    opm_write("U1") # Set units to Watts (U1)
    opm_write(f"W{lambda_peak}") # Set wavelength
    opm_query("W?")
    print("✓ Wavelength set to: ", opm_query("W?"), " nm") # Verify wavelength was set
    

if action == "measurement":
    print("Measurement mode")
    smu = rm.open_resource('GPIB0::20::INSTR')
    smu.timeout = 5000
    print(f"Connected to: {smu.query('*IDN?')}")

    # Basic SMU Setup
    smu.write("*RST")
    smu.write(":SOUR:FUNC VOLT")
    smu.write(":SOUR:VOLT:PROT 0.015")
    smu.write(":SENS:FUNC 'CURR'")
    smu.write(":SENS:CURR:RANG:AUTO ON")
    smu.write(":OUTP OFF")