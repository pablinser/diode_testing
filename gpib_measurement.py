import pyvisa
import pickle
import matplotlib.pyplot as plt
import numpy as np
import os
from datetime import datetime
import time
# array with the input voltages for the LED for measurement/calibrations
vstep = 0.01
n_meas = 25 # number of measurements to average
action = "measurement" # "calibration" or "measurement" or "leak_cal"
LED_color = "green" # "red", "green", "blue", or "amber"
PD_id = "BULK_6"

# voltage sweep in SMU
#V_PD = np.flip(np.arange(0.1, 1.21, 0.1))
V_PD = np.flip(np.array([0.3, 0.6, 0.9, 1.2]))
#V_PD = np.array([0.3, 0.6, 0.9, 1.2])

if LED_color == "red":
    max_current = 0.03
    lambda_peak = "0645"
    vmin = 1.25
    vmax = 2

elif LED_color == "green":
    max_current = 0.03
    lambda_peak = "0568"
    vmin = 1.5
    vmax = 2.1
elif LED_color == "blue":
    max_current = 0.03
    lambda_peak = "0470"
    vmin = 2
    vmax = 3.3
elif LED_color == "amber":
    max_current = 0.02
    lambda_peak = "0588"
    vmin = 1.25
    vmax = 2.1

v = np.flip(np.arange(vmin, vmax, vstep))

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

# Keithley 2400 SourceMeter setup
smu = rm.open_resource('GPIB0::20::INSTR')
smu.write_termination = '\n'  
smu.read_termination = '\n'  
smu.send_end = True
smu.timeout = 5000
print(f"Connected to: {smu.query('*IDN?')}")
# switch off display to avoid light pollution
#smu.write(":DISPlay:BRIGhtness 0")

if action == "calibration":
    # array to save optical power
    P = np.zeros(len(v))
    print("Calibration mode")
    OPM = rm.open_resource('GPIB0::2::INSTR')
    OPM.timeout = 5000
    
    # Newport 1830-C GPIB configuration with <NL><EOI>
    OPM.read_termination = '\r\n' #'\n'
    OPM.write_termination = '\r\n' #'\n'
    OPM.send_end = True
    OPM.baud_rate = 9600  # If using serial-GPIB converter

    def opm_write(cmd):
        """Write command to OPM with delay"""
        OPM.write(cmd)
        time.sleep(0.1)  # Increased delay for Newport 1830-C

    def opm_query(q):
        """Query OPM with proper response handling"""
        #response = OPM.query(q).strip()
        OPM.write(q)
        time.sleep(0.1)  # Increased delay
        response = OPM.read()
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
    opm_write("F2") # Set filter to slow (F1)
    opm_write("R0") # Enable autorange (R0)
    opm_write("U1") # Set units to Watts (U1)
    opm_write(f"W{lambda_peak}") # Set wavelength
    opm_query("W?")
    print("✓ Wavelength set to: ", opm_query("W?"), " nm") # Verify wavelength was set

    VS.write(f"VOLT 0.0")
    print(opm_query("D?"))
    time.sleep(1)
    print(opm_query("D?"))
    time.sleep(1)
    print(opm_query("D?"))
    time.sleep(1)
    print(OPM.read())
    time.sleep(1)
    print(OPM.read())
    time.sleep(1)
    print(OPM.read())
    time.sleep(1)
    # Calibration loop
    for idx, val in enumerate(v):
        VS.write(f"VOLT {val}")
        time.sleep(0.1)
        # vector to take n measurements to average
        P_meas = np.zeros(n_meas)
        print(opm_query("D?")) # we query twice because the first time it returns the previous value
        time.sleep(0.1)
        for i in range(n_meas):
            flag = True
            while flag:
                try:
                    a = opm_query("D?")
                    P_meas[i] = float(a)
                    if P_meas[i] > 5e-3:
                        print("power too high, probably OPM error")
                        raise ValueError("Power too high")
                    flag = False
                except Exception as e:
                    print(f"✗ error arised: {e}")
                    print("Retrying...")
        P[idx] = np.mean(P_meas)
        print(f"Voltage: {val} V, Power: {P[idx]} W")
        
    # turn off voltage source
    VS.write("VOLT 0.0") 
    VS.write("OUTP OFF")
    # save data
    data = np.column_stack((v, P))
    np.save(f"calibration_{LED_color}.npy", data)
    print(f"Calibration data saved to calibration_{LED_color}.npy")
    # plot data
    plt.plot(v, P)
    plt.xlabel("Voltage (V)")
    plt.ylabel("Power (W)")
    plt.title(f"Calibration data for {LED_color} LED")
    plt.show()
    
if action == "leak_cal":
     # Basic SMU Setup
    smu.write("*RST")
    smu.write(":SOUR:FUNC VOLT")
    smu.write(":SOUR:VOLT:ILIM 0.0015")
    smu.write(":SENS:FUNC \"CURR\"")
    smu.write(":SENS:CURR:RANG:AUTO ON")
    smu.write(":OUTP OFF")

    leakage_current = np.zeros(len(V_PD))
    for idx, val_pd in enumerate(V_PD):
        smu.write(f":SOUR:VOLT {val_pd}")
        smu.write(":OUTP ON")
        time.sleep(0.1)
        current = np.zeros(n_meas)
        for i in range(n_meas):
            current[i] = float(smu.query(":READ?"))
        leakage_current[idx] = np.mean(current)
        smu.write(":OUTP OFF")
    
    # save data
    data = {'PD_V': V_PD, 'leakage_current': leakage_current}
    with open(f"leakage_current.pkl", "wb") as f:
        pickle.dump(data, f)
    print(f"Leakage current data saved to leakage_current.pkl")
    # plot data
    plt.plot(V_PD, leakage_current)
    plt.xlabel("Photodiode Voltage (V)")
    plt.ylabel("Coax Leakage Current (A)")
    plt.title(f"Coax Leakage current data")
    plt.show()
    

# matrix to save data
I_PD = np.zeros([len(v), len(V_PD)])

if action == "measurement":
    print("Measurement mode")
    
    # Basic SMU Setup
    smu.write("*RST")
    smu.write(":SOUR:FUNC VOLT")
    smu.write(":SOUR:VOLT:ILIM 0.0015")
    smu.write(":SENS:FUNC \"CURR\"")
    smu.write(":SENS:CURR:RANG:AUTO ON")
    smu.write(":OUTP OFF")

    # measurement loop
    for idx, val in enumerate(v):
        VS.write(f"VOLT {val}")
        time.sleep(0.1)
        smu.write(":SOUR:VOLT 0")
        smu.write(":OUTP ON")
        for jdx, val_pd in enumerate(V_PD):
            smu.write(f":SOUR:VOLT {val_pd}")
            current = np.zeros(n_meas)
            for i in range(n_meas):
                current[i] = float(smu.query(":READ?"))
            I_PD[idx, jdx] = np.mean(current)
    smu.write(":OUTP OFF")
    VS.write("VOLT 0.0") 

    # save data with pickle
    data ={'color': LED_color, 'PD_id': PD_id, 'LED_V': v, 'PD_V': V_PD, 'I_PD': I_PD, 'n_meas': n_meas}
    with open(f"measurement_{LED_color}_{PD_id}.pkl", "wb") as f:
        pickle.dump(data, f)
    print(f"Measurement data saved to measurement_{LED_color}_{PD_id}.pkl")

    # plot data
    for idx, val in enumerate(V_PD):
        plt.plot(v, I_PD[:, idx])
        plt.xlabel("LED Voltage (V)")
        plt.ylabel("Photodiode Current (A)")
        plt.legend([f"PD Voltage: {val} V" for val in V_PD])
        plt.title(f"Measurement data for {LED_color} LED and ")
    
    plt.show()
        
    
            
            
        
        