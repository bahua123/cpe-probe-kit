#!/usr/bin/env python3
"""
Industrial IoT Sensor Simulator — MQTT Edge Agent

Replicates a cooling device's sensor suite on an edge VPS node.
Publishes temperature, pressure, flow rate, vibration, and power data
via MQTT to a central InfluxDB-backed monitoring stack.

Usage:
    python3 sensor-agent.py --node jp1 --broker 82.152.161.19:1883
    python3 sensor-agent.py --node us2 --broker central-vps-ip:1883

Requires: paho-mqtt (pip install paho-mqtt)
"""
import argparse
import json
import random
import signal
import sys
import time
from datetime import datetime, timezone

try:
    import paho.mqtt.client as mqtt
except ImportError:
    print("ERROR: paho-mqtt not installed. Run: pip install paho-mqtt")
    sys.exit(1)


def parse_args():
    parser = argparse.ArgumentParser(description="Industrial IoT Sensor Simulator")
    parser.add_argument("--node", required=True, help="Node identifier (e.g. jp1, us2, au3, de5)")
    parser.add_argument("--broker", default="127.0.0.1:1883", help="MQTT broker address (host:port)")
    parser.add_argument("--interval", type=int, default=10, help="Publish interval in seconds")
    parser.add_argument("--device", default="chiller_01", help="Device name")
    parser.add_argument("--topic", default=None, help="MQTT topic (default: factory/{node}/sensors)")
    return parser.parse_args()


def generate_sensor_data(node: str, device: str) -> dict:
    """Generate realistic sensor readings with occasional anomalies."""
    # Normal operating range with occasional jump
    temp = round(random.gauss(38, 5), 1)
    # Simulate anomaly: 5% chance of temperature spike
    if random.random() < 0.05:
        temp = round(random.uniform(48, 55), 1)

    return {
        "node": node,
        "device": device,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "temperature": temp,
        "pressure": round(random.gauss(1.0, 0.2), 2),
        "flow_rate": round(random.gauss(7.5, 1.0), 1),
        "vibration": round(random.gauss(0.5, 0.15), 3),
        "power_kw": round(random.gauss(15, 3), 1),
    }


def main():
    args = parse_args()
    broker_host, broker_port = args.broker.split(":")
    broker_port = int(broker_port)
    topic = args.topic or f"factory/{args.node}/sensors"

    # Connect to MQTT broker
    client = mqtt.Client(client_id=f"sensor-{args.node}")
    try:
        client.connect(broker_host, broker_port, 60)
        client.loop_start()
        print(f"✅ Agent '{args.node}' connected to MQTT broker at {args.broker}")
        print(f"   Publishing to topic: {topic}")
        print(f"   Interval: {args.interval}s  (Ctrl+C to stop)")
    except Exception as e:
        print(f"❌ Failed to connect to MQTT broker: {e}")
        sys.exit(1)

    # Handle graceful shutdown
    running = True

    def shutdown(sig, frame):
        nonlocal running
        print("\nShutting down...")
        running = False

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    # Main loop
    while running:
        data = generate_sensor_data(args.node, args.device)
        payload = json.dumps(data)
        result = client.publish(topic, payload, qos=1)
        if result.rc == mqtt.MQTT_ERR_SUCCESS:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Published: {payload}")
        else:
            print(f"⚠️  Publish failed: {result}")
        time.sleep(args.interval)

    client.loop_stop()
    client.disconnect()
    print("Agent stopped.")


if __name__ == "__main__":
    main()