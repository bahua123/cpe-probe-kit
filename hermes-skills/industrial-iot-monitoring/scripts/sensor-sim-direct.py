#!/usr/bin/env python3
"""
Industrial IoT Sensor Simulator — DIRECT InfluxDB Write (no MQTT needed)

For when the simulator runs ON the same machine as InfluxDB (central VPS).
Writes directly to InfluxDB v1 HTTP API. Simulates 8 edge nodes globally.

Usage:
    python3 sensor-sim-direct.py          # all 8 nodes, every 10s
    python3 sensor-sim-direct.py --nodes jp1,us1,de1  # specific nodes
    python3 sensor-sim-direct.py --interval 5          # faster interval

Requires: nothing beyond Python 3 stdlib (uses urllib)
"""
import urllib.request
import time
import random
import sys
from datetime import datetime

INFLUX_URL = "http://127.0.0.1:8086/write?db=factory_monitoring"
DEFAULT_NODES = ["jp1", "us1", "au1", "hk1", "de1", "sg1", "kr1", "uk1"]


def parse_args():
    import argparse
    p = argparse.ArgumentParser(description="Industrial IoT Sensor Simulator (Direct Write)")
    p.add_argument("--nodes", default=",".join(DEFAULT_NODES),
                   help="Comma-separated node list (default: all 8)")
    p.add_argument("--interval", type=int, default=10,
                   help="Publish interval in seconds")
    p.add_argument("--influx-url", default=INFLUX_URL,
                   help="InfluxDB write URL")
    return p.parse_args()


def generate_line(node: str) -> str:
    """Generate a line protocol string for InfluxDB v1."""
    # Normal temperature 35-42°C, 5% chance of anomaly spike
    temp = round(random.gauss(38, 3), 1)
    if random.random() < 0.05:
        temp = round(random.uniform(44, 50), 1)

    pressure = round(random.gauss(1.0, 0.15), 2)
    flow_rate = round(random.gauss(7.5, 1.0), 1)
    vibration = round(random.gauss(0.5, 0.12), 3)
    power = round(random.gauss(15, 2), 1)

    return (f"cooling,node={node},device=chiller_01 "
            f"temperature={temp},pressure={pressure},flow_rate={flow_rate},"
            f"vibration={vibration},power_kw={power}")


def main():
    args = parse_args()
    nodes = [n.strip() for n in args.nodes.split(",")]
    print(f"🚀 Sensor Simulator (Direct InfluxDB Write)")
    print(f"   Nodes: {', '.join(nodes)}")
    print(f"   Interval: {args.interval}s  (Ctrl+C to stop)")
    print("-" * 50)

    try:
        while True:
            print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Writing {len(nodes)} nodes...")
            for node in nodes:
                line = generate_line(node)
                try:
                    req = urllib.request.Request(args.influx_url, data=line.encode())
                    urllib.request.urlopen(req, timeout=3)
                    print(f"  ✓ {node}")
                except Exception as e:
                    print(f"  ✗ {node}: {e}")
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()