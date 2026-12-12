# Rideau Canal Skateway — IoT Sensor Simulator

## Overview

This repository contains a lightweight, beginner-readable Python IoT telemetry simulator for the **Rideau Canal Skateway Real-Time Monitoring System**. It simulates three ice-monitoring sensor stations along the Rideau Canal in Ottawa:

- **Dow's Lake**
- **Fifth Avenue**
- **NAC (National Arts Centre)**

Every **10 seconds**, the simulator generates realistic winter ice and weather readings for each station and transmits them as UTF-8 JSON messages to **three separate devices registered in Azure IoT Hub**. Each station uses tailored numeric ranges so downstream **Azure Stream Analytics** jobs naturally produce all three safety classifications (**Safe**, **Caution**, and **Unsafe**) during live demonstrations and testing.

### Technologies Used
- **Python 3** — Synchronous control flow (`while True` + `time.sleep(10)`, no `asyncio` or multithreading)
- **Azure IoT Device SDK for Python (`azure-iot-device`)** — Connects and streams device-to-cloud telemetry to Azure IoT Hub
- **`python-dotenv`** — Loads device connection strings securely from a local `.env` file
- **Python Standard Library** — `json`, `os`, `random`, `time`, and `datetime` (UTC ISO 8601 timestamps)

---

## Prerequisites

Before running the simulator, ensure you have:

- **Python 3.9 or higher** and `pip` installed
- An **Azure subscription** with an active **Azure IoT Hub**
- **3 IoT devices** registered in your Azure IoT Hub (one per canal location) and their **Primary Connection Strings**
- Outbound internet access on **TCP port 8883** (MQTT over TLS, used by the Azure IoT Device SDK)

---

## Installation

1. **Clone the repository:**
   ```bash
   git clone <your-sensor-repo-url>
   cd <your-sensor-repo-folder>
   ```

2. **Create and activate a virtual environment:**

   *Windows (PowerShell):*
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   *macOS / Linux:*
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

---

## Configuration

1. Copy the example environment template to `.env`:

   *Windows (PowerShell):*
   ```powershell
   Copy-Item .env.example .env
   ```

   *macOS / Linux:*
   ```bash
   cp .env.example .env
   ```

2. Open `.env` and replace the placeholder values with the **Primary Connection Strings** from your Azure IoT Hub devices:

   | Environment Variable | Station Location | Expected Safety Profile |
   | --- | --- | --- |
   | `IOT_HUB_CONN_DOWS_LAKE` | `Dow's Lake` | Mostly **Safe** |
   | `IOT_HUB_CONN_FIFTH_AVE` | `Fifth Avenue` | Mix of **Safe / Caution** |
   | `IOT_HUB_CONN_NAC` | `NAC` | Mix of **Caution / Unsafe** |

   Example `.env`:
   ```env
   IOT_HUB_CONN_DOWS_LAKE="HostName=your-iothub.azure-devices.net;DeviceId=dows-lake-sensor;SharedAccessKey=your-key-here"
   IOT_HUB_CONN_FIFTH_AVE="HostName=your-iothub.azure-devices.net;DeviceId=fifth-ave-sensor;SharedAccessKey=your-key-here"
   IOT_HUB_CONN_NAC="HostName=your-iothub.azure-devices.net;DeviceId=nac-sensor;SharedAccessKey=your-key-here"
   ```

> **Security Note:** `.env` is listed in `.gitignore` and must never be committed to source control.

---

## Usage

Start the simulator from the repository root (with your virtual environment activated):

```bash
python sensor_simulator.py
```

- On startup, the script validates all three connection strings and connects all three IoT Hub device clients.
- Every **10 seconds**, it generates and sends one telemetry message per station and prints an aligned summary line to the console.
- Transient network or SDK send errors are caught inside the loop so the simulator stays running during extended tests (30+ minutes).
- Press **`Ctrl+C`** at any time to trigger a graceful shutdown of all three IoT Hub clients.

---

## Code Structure

```text
.
├── sensor_simulator.py   # Main simulation script
├── requirements.txt      # Python dependencies (azure-iot-device, python-dotenv)
├── .env.example          # Template for the 3 IoT Hub device connection strings
├── .gitignore            # Excludes .env, .venv/, and Python caches
└── README.md             # Project documentation
```

### Main Components Explained
- **Configuration Constants (`SEND_INTERVAL_SECONDS`, `SNOW_RANGE`, `EXTERNAL_TEMP_RANGE`, `LOCATIONS`)**: Centralizes the 10-second send interval, shared weather ranges, environment variable mappings, and per-station sensor ranges at the top of `sensor_simulator.py`.
- **Synchronous Telemetry Loop**: Runs a straightforward `while True` loop with `time.sleep(10)` so every line is easy to trace and explain.
- **Fault Tolerance & Clean Shutdown**: Wraps individual `send_reading()` calls in `try/except Exception` so a single network blip does not stop the simulation, while an outer `try/except KeyboardInterrupt/finally` ensures `shutdown_clients()` always runs on exit.

### Key Functions

| Function | Responsibility |
| --- | --- |
| `create_clients()` | Reads the 3 connection strings from environment variables, validates none are missing, creates and connects one `IoTHubDeviceClient` per location, and cleans up partial connections if startup fails. |
| `generate_sensor_reading(location)` | Generates a dictionary of realistic winter telemetry values rounded to 1 decimal place using the station's configured ranges and a UTC ISO 8601 timestamp (`YYYY-MM-DDTHH:MM:SSZ`). |
| `send_reading(client, reading)` | Serializes the dictionary to JSON, creates an Azure IoT `Message` with `content_type="application/json"` and `content_encoding="utf-8"`, sends it via `client.send_message()`, and logs a formatted console line. |
| `shutdown_clients(clients)` | Iterates through all connected clients and calls `client.shutdown()` inside a `try/except` block to release connections and SDK resources cleanly. |
| `main()` | Calls `load_dotenv()`, initializes clients via `create_clients()`, runs the 10-second loop across all 3 stations, catches transient errors, and handles `Ctrl+C` shutdown. |

---

## Sensor Data Format

Every message sent to Azure IoT Hub has `content_type = "application/json"` and `content_encoding = "utf-8"` so **Azure Stream Analytics** parses the payload automatically.

### JSON Schema

| Field | Type | Unit | Simulated Range |
| --- | --- | --- | --- |
| `location` | `string` | — | `"Dow's Lake"`, `"Fifth Avenue"`, or `"NAC"` |
| `iceThickness` | `number` | cm | Dow's Lake: `30.0–36.0` · Fifth Ave: `25.0–32.0` · NAC: `20.0–28.0` |
| `surfaceTemperature` | `number` | °C | Dow's Lake: `-8.0 to -2.5` · Fifth Ave: `-3.0 to 0.5` · NAC: `-1.0 to 2.0` |
| `snowAccumulation` | `number` | cm | `0.0–10.0` (all stations) |
| `externalTemperature` | `number` | °C | `-15.0 to 2.0` (all stations) |
| `timestamp` | `string` | UTC | ISO 8601 format (`YYYY-MM-DDTHH:MM:SSZ`) |

### Example JSON Payload

```json
{
  "location": "Dow's Lake",
  "iceThickness": 32.5,
  "surfaceTemperature": -4.2,
  "snowAccumulation": 2.1,
  "externalTemperature": -7.8,
  "timestamp": "2026-12-11T17:30:00Z"
}
```

### Example Console Output

```text
Connected to Azure IoT Hub for 'Dow's Lake'
Connected to Azure IoT Hub for 'Fifth Avenue'
Connected to Azure IoT Hub for 'NAC'

Simulation started. Sending telemetry every 10 seconds. Press Ctrl+C to stop.

[2026-12-11T17:30:00Z] Dow's Lake   | Ice: 32.5 cm | Surface:  -4.2 °C | Snow:  2.1 cm | External:  -7.8 °C
[2026-12-11T17:30:00Z] Fifth Avenue | Ice: 27.7 cm | Surface:  -1.4 °C | Snow:  6.4 cm | External:  -6.5 °C
[2026-12-11T17:30:00Z] NAC          | Ice: 23.8 cm | Surface:   0.6 °C | Snow:  8.2 cm | External:  -5.1 °C
```

---

## Troubleshooting

| Issue | Likely Cause | Fix |
| --- | --- | --- |
| `ValueError: Missing environment variable 'IOT_HUB_CONN_...'` | `.env` file does not exist or has a typo in a variable name. | Copy `.env.example` to `.env` in the same folder as `sensor_simulator.py` and confirm all 3 variable names match exactly. |
| `ModuleNotFoundError: No module named 'azure'` | Dependencies were not installed or the virtual environment is not activated. | Activate `.venv` and run `pip install -r requirements.txt`. |
| Connection fails with `UnauthorizedError` or `CredentialError` | Invalid, expired, or mistyped IoT Hub device connection string, or the device is disabled in Azure Portal. | Copy the **Primary connection string** directly from **IoT Hub → Devices → `<device>`** and verify the device status is **Enabled**. |
| `[ERROR] Failed to send reading...` or connection timeouts | Temporary internet drop or outbound MQTT port `8883` is blocked by a corporate/campus firewall. | The simulator automatically retries on the next 10-second cycle. If it never connects, verify outbound TCP port `8883` is open (or test on an unrestricted network). |
| Telemetry arrives in IoT Hub, but Stream Analytics reports deserialization errors | Stream Analytics input format mismatch. | Confirm the Stream Analytics IoT Hub input is configured for **JSON** serialization with **UTF-8** encoding (matching `content_type` and `content_encoding` in `send_reading()`). |
