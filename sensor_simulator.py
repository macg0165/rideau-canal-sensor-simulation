"""Rideau Canal Skateway IoT Sensor Simulator.

Simulates 3 ice-monitoring sensor stations along the Rideau Canal and sends
JSON telemetry to Azure IoT Hub every 10 seconds.
"""

import json
import os
import random
import time
from datetime import datetime, timezone

from azure.iot.device import IoTHubDeviceClient, Message
from dotenv import load_dotenv

# How often (in seconds) each station sends a telemetry reading
SEND_INTERVAL_SECONDS = 10

# Shared winter weather ranges across all 3 stations
SNOW_RANGE = (0.0, 10.0)            # cm
EXTERNAL_TEMP_RANGE = (-15.0, 2.0)  # °C

# Sensor configuration for each Rideau Canal location.
# Ranges are chosen so Stream Analytics naturally receives Safe, Caution, and Unsafe data.
LOCATIONS = {
    "Dow's Lake": {
        "env_var": "IOT_HUB_CONN_DOWS_LAKE",
        "ice_range": (30.0, 36.0),          # Mostly Safe
        "surface_temp_range": (-8.0, -2.5),
    },
    "Fifth Avenue": {
        "env_var": "IOT_HUB_CONN_FIFTH_AVE",
        "ice_range": (25.0, 32.0),          # Mix of Safe / Caution
        "surface_temp_range": (-3.0, 0.5),
    },
    "NAC": {
        "env_var": "IOT_HUB_CONN_NAC",
        "ice_range": (20.0, 28.0),          # Mix of Caution / Unsafe
        "surface_temp_range": (-1.0, 2.0),
    },
}


def create_clients():
    """Create and connect one Azure IoT Hub device client for each location."""
    clients = {}

    try:
        for location, config in LOCATIONS.items():
            env_var = config["env_var"]
            conn_str = os.getenv(env_var)

            # Fail early with a clear message if a connection string is missing from .env
            if not conn_str:
                raise ValueError(
                    f"Missing environment variable '{env_var}'. "
                    "Copy .env.example to .env and add your Azure IoT Hub connection strings."
                )

            # Each physical sensor station uses its own IoT Hub device identity
            client = IoTHubDeviceClient.create_from_connection_string(conn_str)
            client.connect()
            clients[location] = client
            print(f"Connected to Azure IoT Hub for '{location}'")
    except Exception:
        # Clean up any clients that already connected before the error occurred
        shutdown_clients(clients)
        raise

    return clients


def generate_sensor_reading(location):
    """Generate one realistic winter telemetry dictionary for the given location."""
    config = LOCATIONS[location]
    ice_min, ice_max = config["ice_range"]
    surf_min, surf_max = config["surface_temp_range"]
    snow_min, snow_max = SNOW_RANGE
    ext_min, ext_max = EXTERNAL_TEMP_RANGE

    # Use UTC ISO 8601 format ("YYYY-MM-DDTHH:MM:SSZ") for Stream Analytics & Cosmos DB
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    return {
        "location": location,
        "iceThickness": round(random.uniform(ice_min, ice_max), 1),
        "surfaceTemperature": round(random.uniform(surf_min, surf_max), 1),
        "snowAccumulation": round(random.uniform(snow_min, snow_max), 1),
        "externalTemperature": round(random.uniform(ext_min, ext_max), 1),
        "timestamp": timestamp,
    }


def send_reading(client, reading):
    """Serialize a reading to JSON, send it to Azure IoT Hub, and log it to the console."""
    payload = json.dumps(reading)
    message = Message(payload)

    # Set content metadata so Azure Stream Analytics parses the JSON automatically
    message.content_type = "application/json"
    message.content_encoding = "utf-8"

    client.send_message(message)

    print(
        f"[{reading['timestamp']}] {reading['location']:<12} | "
        f"Ice: {reading['iceThickness']:4.1f} cm | "
        f"Surface: {reading['surfaceTemperature']:5.1f} °C | "
        f"Snow: {reading['snowAccumulation']:4.1f} cm | "
        f"External: {reading['externalTemperature']:5.1f} °C"
    )


def shutdown_clients(clients):
    """Cleanly disconnect and shut down all connected IoT Hub device clients."""
    for location, client in clients.items():
        try:
            # shutdown() closes the connection and cleans up background SDK resources
            client.shutdown()
            print(f"Disconnected '{location}'")
        except Exception as exc:
            print(f"[WARNING] Error shutting down '{location}': {exc}")


def main():
    """Load configuration, connect devices, and run the 10-second telemetry loop."""
    # Load device connection strings from the local .env file into environment variables
    load_dotenv()

    clients = create_clients()
    print(
        f"\nSimulation started. Sending telemetry every {SEND_INTERVAL_SECONDS} seconds. "
        "Press Ctrl+C to stop.\n"
    )

    try:
        while True:
            for location, client in clients.items():
                reading = generate_sensor_reading(location)
                try:
                    send_reading(client, reading)
                except Exception as exc:
                    # Catch transient network/SDK errors so the simulator keeps running
                    # (KeyboardInterrupt is not caught here, so Ctrl+C still stops cleanly)
                    print(f"[ERROR] Failed to send reading for '{location}': {exc}")

            print()
            time.sleep(SEND_INTERVAL_SECONDS)
    except KeyboardInterrupt:
        print("\nStopping simulator...")
    finally:
        shutdown_clients(clients)


if __name__ == "__main__":
    main()
