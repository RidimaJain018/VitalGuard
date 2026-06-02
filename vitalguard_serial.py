"""
VitalGuard — Arduino Serial + ML Prediction
============================================
Arduino (setup) does:
  1. 10 temperature readings via DS18B20 → avgTemp
  2. 10 BPM readings via pulse sensor    → avgBpm
  3. Sends:  RESULT|avgBpm|avgTemp  over Serial

This script:
  - Waits on the COM port, printing all Arduino Serial output live
  - Parses the RESULT line
  - Runs the trained Logistic Regression model
  - Prints the health alert

Usage:
  python vitalguard_serial.py              # auto-detect port
  python vitalguard_serial.py COM3         # Windows
  python vitalguard_serial.py /dev/ttyUSB0 # Linux/Mac
"""

import sys
import os
import time
import serial
import serial.tools.list_ports
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
import warnings
warnings.filterwarnings("ignore")

# Enable ANSI escape codes on Windows
if sys.platform == "win32":
    import ctypes
    kernel32 = ctypes.windll.kernel32
    kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)

BAUD_RATE   = 9600
TIMEOUT_SEC = 120          # max wait for RESULT line

BOLD  = "\033[1m"
RESET = "\033[0m"
ALERT_COLOR = {
    "NORMAL":   "\033[92m",
    "WARNING":  "\033[93m",
    "CRITICAL": "\033[91m",
}


# ─────────────────────────────────────────────
# 1. Train model (same as notebook)
# ─────────────────────────────────────────────

def build_model():
    rng = np.random.default_rng(42)
    n   = 10_000

    heart_rate = rng.integers(40, 180, size=n).astype(float)
    body_temp  = rng.uniform(35.5, 41.5, size=n)

    def label(hr, bt):
        if hr >= 120 or bt >= 39.5:
            return "CRITICAL"
        if hr >= 100 or bt >= 37.5:
            return "WARNING"
        return "NORMAL"

    labels = np.array([label(h, t) for h, t in zip(heart_rate, body_temp)])
    X = np.column_stack([heart_rate, body_temp])
    X_train, _, y_train, _ = train_test_split(X, labels, test_size=0.2, random_state=42)

    model = LogisticRegression(max_iter=1000)
    model.fit(X_train, y_train)
    return model


# ─────────────────────────────────────────────
# 2. Port detection
# ─────────────────────────────────────────────

def find_arduino_port():
    """Return the most likely Arduino COM port, or None."""
    ports = serial.tools.list_ports.comports()
    for p in ports:
        desc = (p.description or "").lower()
        if any(kw in desc for kw in ["arduino", "ch340", "cp210", "ftdi", "usb serial"]):
            return p.device
    # Fallback: first available port
    return ports[0].device if ports else None


# ─────────────────────────────────────────────
# 3. ML prediction + display
# ─────────────────────────────────────────────

def predict_and_display(model, avg_bpm, avg_temp):
    X_new   = np.array([[avg_bpm, avg_temp]])
    alert   = model.predict(X_new)[0]
    proba   = model.predict_proba(X_new)[0]
    classes = model.classes_
    color   = ALERT_COLOR.get(alert, "")

    print(f"\n  {'─'*48}")
    print(f"  {BOLD}VITALGUARD — PREDICTION RESULT{RESET}")
    print(f"  {'─'*48}")
    print(f"  Heart Rate   :  {avg_bpm} BPM")
    print(f"  Temperature  :  {avg_temp:.2f} °C")
    print(f"  {'─'*48}")
    print(f"  Alert Status :  {color}{BOLD}{alert}{RESET}")
    conf = {str(c): f"{p*100:.1f}%" for c, p in zip(classes, proba)}
    print(f"  Confidence   :  {conf}")
    print(f"  {'─'*48}\n")


# ─────────────────────────────────────────────
# 4. Serial listener
# ─────────────────────────────────────────────

def listen(port, model):
    print(f"\n  Connecting to Arduino on {BOLD}{port}{RESET} @ {BAUD_RATE} baud …")
    try:
        ser = serial.Serial(port, BAUD_RATE, timeout=1)
    except serial.SerialException as e:
        print(f"  [ERROR] Could not open port: {e}")
        sys.exit(1)

    # Small delay so Arduino resets after DTR toggle
    time.sleep(2)
    print(f"  Connected. Waiting for Arduino output …\n")

    deadline = time.monotonic() + TIMEOUT_SEC
    result_found = False

    try:
        while time.monotonic() < deadline:
            raw = ser.readline()
            if not raw:
                continue

            line = raw.decode("utf-8", errors="replace").strip()

            # Print everything Arduino sends, prefixed with [Arduino]
            print(f"  [Arduino] {line}")

            # Look for the RESULT handshake
            if line.startswith("RESULT|"):
                parts = line.split("|")
                if len(parts) == 3:
                    try:
                        avg_bpm  = int(parts[1])
                        avg_temp = float(parts[2])
                        result_found = True
                        predict_and_display(model, avg_bpm, avg_temp)
                        break
                    except ValueError:
                        print(f"  [ERROR] Could not parse RESULT line: {line}")

    except KeyboardInterrupt:
        print("\n  Interrupted by user.")
    finally:
        ser.close()

    if not result_found:
        print(f"\n  [TIMEOUT] No RESULT received within {TIMEOUT_SEC} s.")
        print("  Check: Is the Arduino running? Correct port? BAUD 9600?")


# ─────────────────────────────────────────────
# 5. Entry point
# ─────────────────────────────────────────────

if __name__ == "__main__":
    print(f"\n{BOLD}{'─'*52}{RESET}")
    print(f"{BOLD}  VitalGuard — Serial Monitor + ML Alert System{RESET}")
    print(f"{BOLD}{'─'*52}{RESET}")

    # Train
    print("  Training model …", end="", flush=True)
    model = build_model()
    print(" done ")

    # Port
    if len(sys.argv) > 1:
        port = sys.argv[1]
    else:
        port = find_arduino_port()
        if port is None:
            print("\n  [ERROR] No serial port found. Plug in the Arduino or pass port as argument.")
            print("  Example:  python vitalguard_serial.py COM3")
            sys.exit(1)
        print(f"  Auto-detected port: {BOLD}{port}{RESET}")

    listen(port, model)
