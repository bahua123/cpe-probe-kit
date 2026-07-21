# Deployment Notes — Industrial IoT Monitoring Stack

## Session Context

Deployed on a Debian 12 VPS (2C, 1.9G RAM, 20G disk) running Docker 29.5.2.
User has 8 VPS nodes across JP/US/AU/HK/DE/SG regions — used as distributed edge nodes.

## Port Allocation

| Port | Service | Notes |
|------|---------|-------|
| 8086 | InfluxDB v1 | HTTP API for writes + Grafana queries |
| 3001 | Grafana | Port 3000 was taken by open-webSearch service |
| 1883 | Mosquitto | Standard MQTT port |
| 9001 | Mosquitto WebSocket | Optional browser-based MQTT |

## Grafana API Setup (Faster than Browser)

Use the Grafana REST API instead of clicking through the UI. All calls use basic auth `admin:admin` (base64).

### Create Data Source
```python
import json, urllib.request, base64
auth = base64.b64encode(b"admin:admin").decode()

ds = {
    "name": "InfluxDB", "type": "influxdb", "access": "proxy",
    "url": "http://172.17.0.1:8086",  # Docker gateway, NOT 127.0.0.1
    "database": "factory_monitoring", "user": "grafana",
    "password": "grafana2024", "isDefault": True
}
req = urllib.request.Request(
    "http://127.0.0.1:3001/api/datasources",
    data=json.dumps(ds).encode(),
    headers={"Content-Type": "application/json", "Authorization": f"Basic {auth}"},
    method="POST"
)
resp = json.loads(urllib.request.urlopen(req).read())
# resp["datasource"]["uid"] → save this for dashboard creation
```

### Create Dashboard
```python
dashboard = {"dashboard": { ... panel definitions ... }, "overwrite": True}
req = urllib.request.Request(
    "http://127.0.0.1:3001/api/dashboards/db",
    data=json.dumps(dashboard).encode(),
    headers={"Content-Type": "application/json", "Authorization": f"Basic {auth}"},
    method="POST"
)
resp = json.loads(urllib.request.urlopen(req).read())
# resp["status"] → "success", resp["url"] → dashboard slug
```

### CRUD Operations
```bash
# List all data sources
curl -u admin:admin http://127.0.0.1:3001/api/datasources

# Delete a datasource by UID
curl -u admin:admin -X DELETE http://127.0.0.1:3001/api/datasources/uid/{uid}

# Update a dashboard (fetch → modify → re-POST with overwrite=true)
```

### Dashboard Panel Query Patterns (InfluxQL)
- **Time series**: `SELECT "temperature" FROM "cooling" WHERE $timeFilter`
- **Latest value**: `SELECT "temperature" FROM "cooling" WHERE node='jp1' AND $timeFilter ORDER BY time DESC LIMIT 1`
- **Alert table**: `SELECT time, node, device, temperature FROM "cooling" WHERE temperature > 40 AND $timeFilter ORDER BY time DESC LIMIT 20`

## Docker Networking Fix (Critical)

**Problem:** When Grafana runs in a Docker container and tries to query InfluxDB at `http://127.0.0.1:8086`, it fails with "connection refused" — because `127.0.0.1` inside the Grafana container points to the container's own loopback, NOT the host machine.

**Fix: Use the Docker bridge gateway IP**
```bash
docker network inspect bridge --format '{{(index .IPAM.Config 0).Gateway}}'
# Returns: 172.17.0.1
```
Set the InfluxDB data source URL to `http://172.17.0.1:8086`.

**Why not use the VPS public IP?** If the cloud firewall blocks the port from self-connections (hairpin NAT), the public IP won't work either. `172.17.0.1` is always reachable from any container on the default bridge network.

## InfluxDB Schema

Database: `factory_monitoring`
Measurement: `cooling`
Tags: `node` (string), `device` (string)
Fields: `temperature` (float), `pressure` (float), `flow_rate` (float), `vibration` (float), `power_kw` (float)

## Migration from Docker Run to Compose

The initial deployment used separate `docker run` commands. For production, convert to `docker-compose.yml` with:
- Named volumes instead of anonymous
- Environment variables for auto-config (InfluxDB env vars auto-create DB and user)
- `restart: unless-stopped` on all services

## Grafana Notes

- Grafana latest image at time of deploy: based on the digest pulled in June 2026
- If port 3000 is free, use `-p 3000:3000` for standard access
- Dashboard ID search on grafana.com for "Industrial IoT" or "MQTT" yields usable templates
- For the scale (8 nodes, 5 metrics each), a simple panel with `SELECT temperature FROM cooling WHERE $__timeFilter` and group by `node(tag)` works well

## Telegraf Alternative

Instead of a Python script, edge nodes could use Telegraf docker container with:
- `[[inputs.mqtt_consumer]]` to receive local data
- `[[outputs.influxdb]]` to forward to central VPS

But the Python script is more flexible for simulating sensor data with realistic anomalies.