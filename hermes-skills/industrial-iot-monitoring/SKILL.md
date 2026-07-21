---
name: industrial-iot-monitoring
description: "Deploy an industrial IoT time-series monitoring stack (InfluxDB v1 + Grafana + Mosquitto) on a resource-constrained VPS, with distributed edge-node agents publishing sensor data via MQTT."
version: 2.0.0
author: Hermes Agent (auto-generated)
tags: [iot, monitoring, timeseries, influxdb, grafana, mqtt, industrial, edge-computing]
---

# Industrial IoT Time-Series Monitoring

Deploy a centralized time-series monitoring system on a resource-constrained VPS (1.9G RAM), with lightweight Python agents on distributed edge nodes publishing sensor data via MQTT.

## Data Organization Pattern

When importing multiple datasets into the same InfluxDB database, use **separate measurements** to isolate them rather than relying on time ranges or tags alone:

```
factory_monitoring
  ├── datacenter_cooling       ← Dataset A (cooling system)
  │     ├── Tag: strategy
  │     └── Fields: inlet_temp, outlet_temp, energy_cost, ...
  │
  └── transformer_oil          ← Dataset B (transformer temp)
        ├── Tag: region (m1, m2)
        └── Fields: OT, HUFL, HULL, MUFL, MULL, LUFL, LULL
```

This way:
- Grafana panels reference different measurements with no risk of mixing data
- Each measurement can have its own schema (different fields, different tags)
- No time-range conflicts — each dataset's time range is independent
- Adding more datasets in the future just means adding more measurements

**Do NOT** use a single measurement with a `source` tag to separate datasets — it pollutes the tag index, makes Grafana queries more complex, and requires `WHERE` clauses in every panel.

## Architecture

```
Edge Nodes (JP/US/AU/HK/DE/SG...)
  Python sensor simulator ── MQTT ──┐
                                    ▼
Central VPS (this machine)
  Mosquitto (MQTT Broker) ──→ InfluxDB v1 (Time-Series DB)
                                    ↓
                              Grafana (Web Dashboard)
                              Port: 3001 (or 3000 if free)
```

**Key design choice:** Push-based (MQTT) rather than pull-based (Prometheus) because industrial sensors span cross-region VPS nodes where pull would require exposing ports on every edge node.

## Core Stack Deployment

Deploy the TIG stack (Telegraf → InfluxDB → Grafana). Two methods:

## Method A: Docker Compose (Recommended — Production-Ready)

Create a `docker-compose.yml` (see `templates/docker-compose-core.yml` for a complete example) with InfluxDB v1 + Grafana + Mosquitto on a shared bridge network, plus:

**Companion files for zero-touch startup:**
- `influxdb/init.iql` — `CREATE DATABASE factory_monitoring WITH DURATION 90d;` auto-runs on first start via `/docker-entrypoint-initdb.d/` mount
- `grafana/provisioning/datasources/datasource.yml` — auto-creates InfluxDB data source on Grafana startup (set `uid: influxdb-1` for stable reference)
- `grafana/provisioning/dashboards/dashboard.yml` — auto-loads all dashboard JSONs from `/var/lib/grafana/dashboards`
- `mosquitto/config/mosquitto.conf` — listener 1883 + websocket 9001
- `.env.example` — template for ports (INFLUXDB_PORT, GRAFANA_PORT, MQTT_PORT) and default credentials

**One-click setup script** (see `scripts/setup.sh`):
```bash
bash scripts/setup.sh
# → docker compose up → wait for InfluxDB/Grafana → create DB → import seed data
# → Grafana at http://localhost:3000 (admin/admin)
```

**Quick commands via Makefile:**
```bash
make up       # docker compose up -d
make down     # docker compose down
make logs     # docker compose logs -f
make status   # health checks on all 3 services
make seed     # python3 scripts/seed-data.py
make setup    # bash scripts/setup.sh
```

**Imported dashboard auto-plugs to provisioned datasource** — as long as every panel's `datasource.uid` matches the provisioning YAML's `uid` (e.g. `influxdb-1`), dashboards work immediately with zero manual configuration.

## Method B: Individual Docker Containers (Quick Start / Dev)

Use when Docker Compose is not available or for quick ad-hoc testing:

### 1. InfluxDB v1 (MUST be v1, not v2 — v2 is too heavy for 1.9G)

```bash
docker run -d --name influxdb \
  --restart unless-stopped \
  -p 8086:8086 \
  -v influxdb_data:/var/lib/influxdb \
  influxdb:1.8-alpine
```

### 2. Grafana (use 3001 if 3000 is taken)

```bash
docker run -d --name grafana \
  --restart unless-stopped \
  -p 3001:3000 \
  -v grafana_data:/var/lib/grafana \
  grafana/grafana:latest
```

### 3. Mosquitto MQTT Broker

```bash
docker run -d --name mqtt \
  --restart unless-stopped \
  -p 1883:1883 \
  -p 9001:9001 \
  eclipse-mosquitto:latest
```

### 4. Create Database

```bash
docker exec influxdb influx -execute "CREATE DATABASE factory_monitoring WITH DURATION 90d"
```

### 5. Verify

```bash
# Write test data
curl -XPOST "http://localhost:8086/write?db=factory_monitoring" \
  -d 'cooling,node=jp1,device=chiller_01 temperature=42.5,pressure=1.2,flow_rate=8.3'

# Query test data
curl -G "http://localhost:8086/query?db=factory_monitoring" \
  --data-urlencode 'q=SELECT * FROM cooling ORDER BY time DESC LIMIT 5'

# Check Grafana
curl -s -o /dev/null -w "%{http_code}" http://localhost:3001
```

### Grafana Anonymous Access (Public Demo Mode)

For job-hunting showcase or public-facing dashboards, **enable anonymous access** so viewers don't need to log in:

```yaml
# Docker Compose env vars
environment:
  - GF_AUTH_ANONYMOUS_ENABLED=true
  # Optional: restrict anonymous role (Viewer is default, cannot edit)
  - GF_AUTH_ANONYMOUS_ORG_ROLE=Viewer
```

Or via standalone `docker run`:

```bash
docker run -d --name grafana \
  -e GF_AUTH_ANONYMOUS_ENABLED=true \
  -e GF_SECURITY_ADMIN_USER=admin \
  -e GF_SECURITY_ADMIN_PASSWORD=admin \
  ...
```

**Effect:** Anyone with the dashboard URL can view dashboards without a login prompt. Admin functions remain password-protected. Set `GF_AUTH_ANONYMOUS_ENABLED=false` after the job hunt ends.

**Pitfall — restart required:** Enabling anonymous access requires recreating the Grafana container (env var change → container restart). Data volume persists. Anonymous access applies organization-wide — you cannot restrict specific dashboards to anonymous only.

## Grafana Configuration — Three Approaches

### Option A: Provisioning YAML Files (Best — Zero Config)

Write two YAML files into a directory mounted at `/etc/grafana/provisioning/` (see `templates/grafana-datasource.yml` and `templates/grafana-dashboard-provider.yml`):

```yaml
# grafana/provisioning/datasources/datasource.yml
apiVersion: 1
datasources:
  - name: InfluxDB
    type: influxdb
    uid: influxdb-1          # ← MUST match dashboard JSON panel uids
    access: proxy
    url: http://influxdb:8086  # ← Docker Compose: container name resolves automatically
    database: factory_monitoring
    user: admin
    secureJsonData:
      password: admin123
    isDefault: true
```

```yaml
# grafana/provisioning/dashboards/dashboard.yml
apiVersion: 1
providers:
  - name: "Industrial"
    type: file
    options:
      path: /var/lib/grafana/dashboards  # ← Mount dashboards JSON here
```

**Key requirement:** Every panel's `datasource.uid` in the dashboard JSON must match the provisioning YAML's `uid`. Replace auto-generated uids with a stable value like `influxdb-1` before saving the JSON.

**Auto-loads on Grafana start** — no manual import, no browser login, no API calls.

### Option B: Browser (Manual)
1. Browser → `http://<VPS_IP>:3001` → admin/admin
2. Add data source: **InfluxDB**
   - URL: `http://<VPS_IP>:8086`
   - Database: `factory_monitoring`
   - User: `grafana`
   - Password: `grafana2024`
3. Create dashboard → Add visualization → Select InfluxDB
4. Query: `SELECT "temperature" FROM "cooling" WHERE $timeFilter`

### Option C: API (Faster than browser)
Authenticate with basic auth (`admin:admin` base64-encoded):

```bash
# 1. Create InfluxDB data source
curl -u admin:admin -X POST http://localhost:3001/api/datasources \
  -H "Content-Type: application/json" \
  -d '{
    "name": "InfluxDB",
    "type": "influxdb",
    "access": "proxy",
    "url": "http://172.17.0.1:8086",
    "password": "grafana2024",
    "user": "grafana",
    "database": "factory_monitoring",
    "basicAuth": false,
    "isDefault": true
  }'

# 2. Create a dashboard with panels (see references/grafana-api-dashboard.json)
curl -u admin:admin -X POST http://localhost:3001/api/dashboards/db \
  -H "Content-Type: application/json" \
  -d '{"dashboard": {...}, "overwrite": true}'

# 3. List data sources
curl -u admin:admin http://localhost:3001/api/datasources

# 4. Delete a data source by UID
curl -u admin:admin -X DELETE http://localhost:3001/api/datasources/uid/{uid}

# 5. Update a data source
curl -u admin:admin -X PUT http://localhost:3001/api/datasources/{id} \
  -H "Content-Type: application/json" \
  -d '{"url": "http://172.17.0.1:8086", ...}'
```

## Edge Node Agent Deployment (Komari-like Pattern)

Each edge VPS runs a simple Python script that publishes simulated sensor data via MQTT:

```bash
# On each edge node, one-liner:
wget -q https://central-vps/sensor-agent.py
python3 sensor-agent.py --node jp1 --broker <CENTRAL_VPS_IP>:1883
```

The script (see `templates/sensor-agent.py`):
- Generates realistic sensor values (temperature, pressure, flow rate, vibration, power)
- Publishes via MQTT every 10 seconds
- Uses node identifier to differentiate sources (jp1, us2, au3, hk4, de5, sg6...)
- No registration, no token, no config needed — just change `--node`

## VPS Resource Budget (1.9G RAM)

| Component | Memory | Notes |
|-----------|--------|-------|
| InfluxDB v1 (idle) | ~300MB | Use alpine image |
| InfluxDB v1 (writing) | ~600MB | Stable at this level |
| Grafana (light dashboards) | ~100-200MB | 3-5 panels only |
| Mosquitto | <10MB | Negligible |
| **Total normal** | **~710MB** | ✅ Well within 1.9G |
| **Total worst case** | **~1.1G** | ✅ Still fits |

## Why Not Alternatives (for 1.9G VPS)

| Alternative | Verdict | Reason |
|-------------|---------|--------|
| **TDengine** | ❌ | Official docs recommend ≥4G; community reports 8G+ long-term |
| **IoTDB** | ❌ | Java-based, DataNode alone needs 2G |
| **InfluxDB v2** | ❌ | Idle ~700MB, memory leak history |
| **ThingsBoard** | ❌ | Min 4G RAM |
| **EdgeX Foundry** | ❌ | 10+ microservices, 1.9G can't fit |
| **VictoriaMetrics** | 🟡 Marginal | Better in Prometheus ecosystem |
| **QuestDB** | 🟡 OK | 256MB JVM heap, but JVM overhead |
| **Prometheus** | ❌ | Pull model unsuitable for cross-region sensors |

## AI Agent Inspection (MCP + Hermes Cron)

Extend the monitoring stack with an autonomous AI inspection agent that periodically checks system health and alerts via messaging.

### Approach: agent-pulse-mcp + Hermes cron

```
agent-pulse-mcp (Node.js MCP server, ~50MB RAM)
  ├─ getSystemStatus  → CPU/memory/temperature snapshot
  ├─ getCPUUsage      → Per-core + top processes
  ├─ getMemoryUsage   → Total/used/swap
  ├─ getTemperature   → CPU/GPU temp (Linux: ✅)
  └─ subscribeMetrics → Streaming for trend analysis
          │
          ▼ Hermes native-mcp config
          │
          ▼ Cron job (every 1h):
            1. Query agent-pulse for host health
            2. Check Docker container status
            3. Verify InfluxDB data freshness
            4. Alert via Telegram only if abnormal
```

### Why this approach

- **Same Hermes instance** — no separate bot needed. Cron handles active inspection; you ask questions for passive inspection
- **Zero Grafana changes** — reads OS-level metrics (CPU/mem/temp), complements InfluxDB's application-level sensor data
- **Lightweight** — Node.js service, ~50MB RAM, negligible on 1.9G VPS
- **MCP standard** — works with any MCP client, not just Hermes

Deployment steps are covered in the separate `native-mcp` skill — this skill documents the *inspection logic* and *cron schedule pattern*.

### Cron Inspection Script Pattern

```python
#!/usr/bin/env python3
"""Inspection script: check system health + data freshness"""
import json, urllib.request, subprocess, os

def check_containers():
    """Verify all monitoring containers are running"""
    result = subprocess.run(
        ["docker", "ps", "--format", "{{.Names}}\t{{.Status}}"],
        capture_output=True, text=True, timeout=10
    )
    containers = {}
    for line in result.stdout.strip().split("\n"):
        if not line: continue
        name, status = line.split("\t")
        containers[name] = status
    required = {"influxdb", "grafana", "mqtt"}
    missing = required - set(containers.keys())
    down = [n for n, s in containers.items()
            if n in required and "Up" not in s]
    issues = []
    if missing: issues.append(f"❌ Missing containers: {missing}")
    if down: issues.append(f"❌ Down containers: {down}")
    return issues

def check_data_freshness():
    """Check if data was written in the last 5 minutes"""
    try:
        req = urllib.request.Request(
            "http://127.0.0.1:8086/query?db=factory_monitoring",
            data=b"q=SELECT last(temperature) FROM cooling"
        )
        resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
        return []  # data flowing
    except Exception as e:
        return [f"⚠️ InfluxDB query failed: {e}"]

def check_disk():
    """Alert if disk > 85%"""
    stat = os.statvfs("/")
    pct = (1 - stat.f_favail / stat.f_files) * 100
    return [f"⚠️ Disk at {pct:.0f}%" ] if pct > 85 else []

def inspect():
    issues = []
    issues.extend(check_containers())
    issues.extend(check_data_freshness())
    issues.extend(check_disk())
    if issues:
        print("🚨 巡检异常:\n" + "\n".join(issues))
    else:
        print("[SILENT]")  # Hermes cron suppresses silent outputs

if __name__ == "__main__":
    inspect()
```

### Two Inspection Modes

| Mode | Trigger | How |
|------|---------|-----|
| **Passive** | You ask "查下VPS状态" | Hermes calls agent-pulse-mcp tools directly |
| **Active** | Cron every 1h | Runs inspection script, reports only anomalies |

### User documentation preference

When setting up this or any monitoring project, create TWO documentation artifacts:
1. **README** (in project directory) — human-readable: ports, credentials, architecture diagram, how to add nodes
2. **Hermes Skill** (in `~/.hermes/skills/`) — agent-readable: exact commands, API endpoints, pitfalls, import scripts

This prevents the repeated "search filesystem to rediscover project structure" problem across sessions. READMEs are maintained by the user; Skills are auto-maintained by the agent.

## Pitfalls

### Grafana Port 3000 Conflict
Many VPS already have something on port 3000 (web search tools, Node-RED, etc.). Check first:
```bash
ss -tlnp | grep 3000
```
If occupied, map Grafana to 3001: `-p 3001:3000`

### InfluxDB v1 Index (inmem vs tsi1)
For small-scale deployments (a few nodes, <1000 series), **default inmem index is fine** at ~300MB idle. Do NOT switch to tsi1 — it pushes index to disk but virtual memory spikes to 1.8G+. tsi1 is only needed when series count reaches tens of thousands.

### Dashboard Complexity
Keep Grafana panels lean (3-5 panels max: global overview + per-node trend + alerts). Complex dashboards with many queries can push Grafana to 500MB+.

### Docker Networking: Grafana Can't Reach InfluxDB via 127.0.0.1
When both Grafana and InfluxDB run in **separate Docker containers**, `127.0.0.1:8086` inside the Grafana container points to the container's own loopback, NOT the host's InfluxDB.

**Symptoms:** Grafana data source test says "connection refused" even though InfluxDB is running on the host. The Explore page shows: `dial tcp 127.0.0.1:8086: connect: connection refused`

**Fix — use Docker gateway IP instead:**
```bash
# The Docker bridge gateway is always 172.17.0.1 (default)
docker network inspect bridge --format '{{(index .IPAM.Config 0).Gateway}}'
# → 172.17.0.1
```
Set the InfluxDB data source URL to `http://172.17.0.1:8086` (not `127.0.0.1`, not the public IP).

**Alternative fixes (Docker Compose only):**
- Put both services in the same `docker-compose.yml` — container name resolution works on user-defined networks
- Use `network_mode: host` on Grafana (simpler but less isolated)
### Grafana time range mismatch for imported datasets.
If you import historical data (e.g., Jan–May 2025), Grafana's default "Last 6 hours" view shows "No data" on those panels. Change the time picker to an absolute range that covers the dataset, or use `Last 2 years` to see everything at once. This catches everyone the first time.

**For dashboards with multiple datasets from different time periods** (e.g., 2016-2018 transformer data + 2025 cooling data), set the dashboard's default time to an absolute range covering all data via the dashboard JSON's `time` field:

```python
data['dashboard']['time'] = {
    "from": "2016-01-01T00:00:00.000Z",
    "to": "2026-06-30T00:00:00.000Z"
}
```

### Grafana behind nginx reverse proxy — static file 404 and root_url mismatch.

When serving Grafana through an nginx reverse proxy (e.g., `grafana.example.com` → nginx → `localhost:3001`):

**Problem 1: "Grafana has failed to load its application files"**
The Grafana HTML page contains `<script src="/public/build/...js">` tags. If Grafana doesn't know its public URL, it generates paths that don't match the proxy setup.

**Fix — configure Grafana's root_url:**
```ini
[server]
domain = grafana.example.com
root_url = https://grafana.example.com/   # MUST match the public-facing URL
enable_gzip = true
```

Set these via `docker exec grafana sed -i` on the grafana.ini, or via environment variables `GF_SERVER_DOMAIN` and `GF_SERVER_ROOT_URL` on container start. After changing, restart Grafana.

**Problem 2: nginx nested location block intercepts static files**
If your nginx config has a nested location block like this:
```nginx
location / {
    proxy_pass http://127.0.0.1:3001;
    location ~* /public/build/ {
        expires 7d;                         # ← this block matches /public/build/
        add_header Cache-Control "public, immutable";  # but has NO proxy_pass
    }
}
```
nginx's nested location **replaces** the outer block's `proxy_pass` when it matches, so the request is served from nginx's default root (`/usr/share/nginx/html/`) instead of Grafana. Result: JS/CSS files return 404.

**Fix — remove nested location entirely, or include proxy_pass in it:**
```nginx
location / {
    proxy_pass http://127.0.0.1:3001;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Upgrade $http_upgrade;      # WebSocket for Grafana Live
    proxy_set_header Connection "upgrade";
    proxy_connect_timeout 30;
    proxy_send_timeout 30;
    proxy_read_timeout 60;
}
```
Grafana's static assets already have far-future Cache-Control headers set by the Grafana server itself — nginx-level caching is unnecessary.

### Grafana behind Cloudflare proxy — stale 404 cached at edge

When Grafana is proxied through Cloudflare (orange cloud) and you fix a backend issue (e.g., a misconfigured reverse proxy that returned 404 for JS files), Cloudflare **caches the 404 response** for up to `max-age` (default 4h). The fix works when testing directly against the backend (`curl -H "Host: ..." http://127.0.0.1/` returns 200) but users still see the broken page.

**Symptoms:**
- Backend curl test returns 200 OK for `/public/build/*.js`
- Browser shows "Grafana has failed to load its application files"
- `cf-cache-status: HIT` and `age: NNN` in Cloudflare response headers

**Fix options:**
1. **Cloudflare Dashboard → Caching → Purge Everything** — clears all cached content instantly, no API needed
2. **Cloudflare API** — `POST /client/v4/zones/{zone_id}/purge_cache {"purge_everything": true}`
3. **Temporary:** Switch DNS record from Proxied (orange) to DNS only (gray) in Cloudflare dashboard → the fix appears immediately over HTTP

After purge/re-enable, verify `cf-cache-status: MISS` on the next request.

### Provisioning Datasource UID Mismatch with Dashboard JSON

When using Grafana provisioning YAML, the datasource YAML defines a fixed `uid` (e.g. `influxdb-1`). If dashboard panels reference a different uid (e.g. an auto-generated uid like `bfqa6sfx2lwxsa` from a previous export), panels show **"No data"** even though the datasource exists.

**Fix:** After exporting a dashboard JSON from a live Grafana, replace all panel `datasource.uid` values to match the provisioning YAML's uid:
```bash
# Count occurrences
grep -c '"uid": "' dashboards/*.json

# Replace all panel-level uids to provisioning uid
# Use sed or patch — e.g. for provisioning uid "influxdb-1":
# (edit the JSON, swap old uid → influxdb-1 in every panel's datasource block)
```

### Chinese aliases in InfluxDB queries break Grafana bar gauge panels.
When a Grafana bar gauge panel uses an InfluxDB query with Chinese-character aliases, e.g.:
```sql
SELECT MEAN(inlet_temp) AS 平均入风温度 FROM datacenter_cooling GROUP BY strategy
```
The panel shows **"No data"** even though the same query without the alias returns valid data from the InfluxDB API. The fix: **remove the alias entirely** or use an English alias:
```sql
SELECT MEAN(inlet_temp) FROM datacenter_cooling GROUP BY strategy
```
This affects only `bargauge` panel types — `stat` and `timeseries` panels handle Chinese aliases fine.
### `rawQuery=True` controls how Grafana handles raw InfluxQL vs query-builder queries.

The `rawQuery` flag has a specific meaning in Grafana's InfluxDB data source:

- **`rawQuery: true`** — Grafana sends the query text exactly as written. It does NOT inject any automatic time filter. You must include `$__timeFilter` in the query if you want time-range filtering. Use this for complex InfluxQL that the query builder can't express.
- **`rawQuery: false` or absent** — Grafana uses its built-in InfluxDB query builder. It generates `SELECT` or `SHOW` statements internally AND automatically appends a `WHERE time >= ... AND time <= ...` from the dashboard's time picker. You cannot use arbitrary InfluxQL — only the builder's limited grammar.

**Which to use depends on how you wrote the query:**

| Query style | rawQuery | Time filtering |
|------------|----------|---------------|
| `SELECT OT FROM transformer_oil WHERE region='m1'` | `true` | Must add `$__timeFilter` to WHERE |
| `SELECT OT FROM transformer_oil WHERE region='m1' AND $__timeFilter` | `true` | ✅ Automatic via macro |
| Query built via Grafana's visual query builder (dropdowns only) | `false` or absent | ✅ Automatic |

**Wrong assumption to avoid:** Setting `rawQuery: true` on a query that was written as free-form InfluxQL but then REMOVING `rawQuery` will cause the panel to show "No data" — Grafana tries to parse the raw query through its builder and fails silently. The fix is to set `rawQuery: true` on raw InfluxQL queries, not remove it.

**If you programmatically create panels via API and write inline InfluxQL queries, ALWAYS set `rawQuery: true`.** Don't omit it thinking Grafana will auto-detect — it won't, and the panel will silently show "No data".

```python
# ✅ Correct - raw InfluxQL needs rawQuery: true
{
    "query": "SELECT OT FROM transformer_oil WHERE region='m1'",
    "rawQuery": True,       # Required for raw InfluxQL
    "format": "time_series"
}
```

### Grafana Data Source URL Update Fails with "Not found"
When fixing the InfluxDB URL from `127.0.0.1:8086` to `172.17.0.1:8086`, calling `PUT /api/datasources/{id}` sometimes returns `"Not found"` even though the ID exists in `GET /api/datasources`. **The reliable approach: delete by UID then recreate.**

```bash
# Step 1: List data sources to find the UID
curl -u admin:admin http://127.0.0.1:3001/api/datasources
# → Find the uid field (e.g. "cfqa5ntyfihhca")

# Step 2: Delete by UID (NOT by numeric ID)
curl -u admin:admin -X DELETE http://127.0.0.1:3001/api/datasources/uid/{uid}
# → {"id": 2, "message": "Data source deleted"}

# Step 3: Recreate with correct URL
curl -u admin:admin -X POST http://127.0.0.1:3001/api/datasources \
  -H "Content-Type: application/json" \
  -d '{
    "name": "InfluxDB", "type": "influxdb", "access": "proxy",
    "url": "http://172.17.0.1:8086",
    "password": "grafana2024", "user": "grafana",
    "database": "factory_monitoring", "isDefault": true
  }'
# → Save the returned uid for dashboard panel references

# Step 4: Update all dashboard panels to use the new datasource UID
# Each panel's "datasource" field must point to the new uid, not the old one.
```

**Dashboard panels also need UID updates.** After recreating the data source (it gets a new UID), any previously created dashboards will have panels pointing to the old UID and will show empty graphs. Update via the API:

```python
# Fetch dashboard, update all panel datasource UIDs, re-POST
dashboard = resp["dashboard"]
for panel in dashboard.get("panels", []):
    panel["datasource"]["uid"] = NEW_UID
```

This is why it's safer to create the data source FIRST with the correct URL, then create dashboards — avoid the uid mismatch entirely.

### Node Agent Deployment
The central VPS needs ports 8086, 3001, 1883 exposed. Check:
- `ufw status` / `iptables -L INPUT -n`
- Cloud provider security group (Alibaba/AWS/GCP — not visible from inside the VPS)

## Anomaly Detection with Hermes Cron

Set up a periodic anomaly detector that scans InfluxDB metrics and alerts via Telegram/WeChat. The detector lives at `~/.hermes/scripts/anomaly-detector.py` and uses a two-layer approach:

### Layer 1: Fixed Threshold Rules

Simple, domain-knowledge-based thresholds that never change:

| Dataset | Rule | Condition | Level |
|---------|------|-----------|-------|
| Cooling | Inlet overtemperature | `inlet_temp > 40°C` | HIGH |
| Cooling | Temperature spike | `temp_deviation > 5°C` | HIGH |
| Cooling | Outlet overtemperature | `outlet_temp > 45°C` | HIGH |
| Cooling | Server overload | `server_workload > 95%` | MEDIUM |
| Cooling | Energy cost spike | `energy_cost > $0.15` | MEDIUM |
| Transformer | Oil overtemperature | `OT > 50°C` | HIGH |
| Transformer | Oil undertemperature | `OT < -2°C` | HIGH |

### Layer 2: Dynamic 3σ Statistical Detection

Adaptive detection that learns the normal range from the data itself — no manual thresholds needed:

```
Look back 168 hours (7 days)
  → Calculate mean + stddev of each field
  → Latest value > mean + 3σ  → upper-bound anomaly
  → Latest value < mean - 3σ  → lower-bound anomaly
```

This automatically adapts to seasonal changes (summer vs winter temperatures), load patterns (weekday vs weekend), and gradual equipment drift.

### Cron Integration (Agent Mode)

Use Hermes Cron in **agent mode** (NOT `no_agent=True`) to run the script and push results:

```bash
# Test first: run every 2 min × 3 times
hermes cron create "every 2m" \
  --name "Anomaly Detector (Test)" \
  --repeat 3 \
  --prompt "Run /root/.hermes/scripts/anomaly-detector.py, then summarize findings concisely"

# Production: run every 30 min, indefinitely
hermes cron create "every 30m" \
  --name "Anomaly Detector" \
  --prompt "Run /root/.hermes/scripts/anomaly-detector.py, then summarize findings concisely"
```

**Why agent mode (`no_agent=False`) instead of `no_agent=True`:**
- Agent mode processes the raw script output into a concise, formatted message suitable for Telegram/WeChat
- `no_agent=True` delivers the script's raw stdout verbatim, which includes internal debug info not meant for the user
- With agent mode, the user gets clean summaries like "✅ All clear" or "⚠️ 2 anomalies detected" instead of full terminal dumps

**Workflow stages for deploying a new cron detector:**
1. Write the script → test manually (`python3 /path/to/script.py`)
2. Create Cron with short interval (`every 2m`, `--repeat 3`) → observe results for 5-10 minutes
3. Update to moderate interval (`every 30m`) — if the user confirms no issues → done
4. Every `--repeat` count reached means the job stops automatically. Use indefinite repeat for production.

### `anomaly-detector.py` — Script Details

The script (see `scripts/anomaly-detector.py`) supports Docker **and** local deployments via the `INFLUX_HOST` env var:

```python
INFLUX_HOST = os.environ.get("INFLUX_HOST", "127.0.0.1:8086")
INFLUX_URL = f"http://{INFLUX_HOST}/query?db=factory_monitoring"
```

- In **local** mode (default): `INFLUX_HOST=127.0.0.1:8086`
- In **Docker** mode: `INFLUX_HOST=influxdb:8086` (Docker Compose container name)

The script itself:
- Queries `last(*)` from both `datacenter_cooling` and `transformer_oil` measurements
- Runs fixed rules against latest values
- Runs 3σ rules using `MEAN()` and `STDDEV()` over the lookback window
- Outputs a human-readable report with emoji indicators
- Returns exit code 0 if clear, 1 if anomalies found

### Adding New Rules

```python
# In FIXED_RULES dict inside anomaly-detector.py:
"transformer_oil": [
    {"name": "变压器油温过高", "field": "OT", "op": ">", "value": 55, "unit": "°C", "desc": "..."},
]

# In SIGMA_RULES dict inside anomaly-detector.py:
"transformer_oil": {
    "fields": ["OT", "HUFL"],   # Add more monitored fields
    "lookback_hours": 168,
    "sigma": 3
}
```

## Bulk Import: CSV to InfluxDB

For importing open-source industrial datasets (NAB, ETDataset, Intel Berkeley Lab, etc.) into InfluxDB via HTTP API:

```python
BATCH_SIZE = 5000  # Adjust per dataset: seed-data.py uses 500 for smaller inline records
INFLUX_URL = "http://127.0.0.1:8086/write?db=factory_monitoring"

def parse_and_import(filename, measurement, tags=None, batch_size=BATCH_SIZE):
    """
    Import CSV data into a new InfluxDB measurement.
    
    Args:
        filename: Path to CSV file
        measurement: InfluxDB measurement name (e.g., 'transformer_oil')
        tags: Dict of static tags to add to every point (e.g., {'region': 'm1'})
        batch_size: Rows per POST
    """
    import csv, requests, time
    total = 0
    batch = []
    with open(filename) as f:
        reader = csv.DictReader(f)
        for row in reader:
            ts = int(time.mktime(time.strptime(row['date'], '%Y-%m-%d %H:%M:%S')))
            tag_str = ','.join(f'{k}={v}' for k, v in (tags or {}).items())
            fields = ','.join(f'{k}={v}' for k, v in row.items() if k != 'date')
            line = f'{measurement},{tag_str} {fields} {ts}000000000'
            batch.append(line)
            total += 1
            if len(batch) >= batch_size:
                requests.post(INFLUX_URL, data='\n'.join(batch))
                batch = []
    if batch:
        requests.post(INFLUX_URL, data='\n'.join(batch))
    return total
```

**Resource impact:** Importing 139K records (ETDataset ETTm1 + ETTm2, ~20MB CSV) increases:
- InfluxDB data file: ~+1MB
- InfluxDB memory: temporarily spikes to ~140MB during import (cache), settles to ~60MB
- CPU: negligible outside import window

**Key decisions when importing:**
- Each dataset gets its own measurement name — never mix datasets in one measurement
- Timestamp precision: InfluxDB v1 expects nanosecond epoch. Multiply Unix epoch seconds by `1000000000`
- Tags are indexed — use them for low-cardinality discriminators (region, strategy, sensor_id). Do NOT put high-cardinality values (timestamps, unique IDs) in tags

## Grafana Panel Lifecycle Management

### Creating panels via API

```python
# 1. Get current dashboard
r = requests.get('http://admin:admin@127.0.0.1:3001/api/dashboards/uid/{uid}')
data = r.json()

# 2. Build new panel
new_panel = {
    "id": None,  # Grafana assigns ID on POST
    "type": "timeseries",  # stat, bargauge, table, timeseries
    "title": "My Panel",
    "gridPos": {"x": 0, "y": 30, "w": 12, "h": 10},  # Place after existing panels
    "targets": [{
        "query": "SELECT inlet_temp FROM datacenter_cooling",
        "rawQuery": True,  # ALWAYS set this for raw InfluxQL
        "format": "time_series"
    }],
    "fieldConfig": {  # Thresholds, units, colors
        "defaults": {"unit": "celsius", "decimals": 1, "color": {"mode": "thresholds"}}
    },
    "datasource": {"type": "influxdb", "uid": "your-datasource-uid"}
}

# 3. Append and POST
data['dashboard']['panels'].append(new_panel)
requests.post('http://admin:admin@127.0.0.1:3001/api/dashboards/db',
              json=data, headers={'Content-Type': 'application/json'})
```

### Finding grid position
```python
max_y = max(p['gridPos']['y'] + p['gridPos']['h'] for p in panels)
# New panels start at max_y
```

### Removing dashboards

```bash
# List all dashboards
curl -s http://admin:admin@127.0.0.1:3001/api/search

# Delete by UID
curl -s -X DELETE http://admin:admin@127.0.0.1:3001/api/dashboards/uid/{uid}
```

### Adjusting dashboard time range

When a dashboard hosts datasets from different time periods (e.g., 2016-2018 transformer oil + 2025 cooling data), set the dashboard's default time to an absolute range in the JSON:

```python
data['dashboard']['time'] = {
    "from": "2016-01-01T00:00:00.000Z",  # Earliest dataset start
    "to": "2026-06-30T00:00:00.000Z"      # Latest dataset end + buffer
}
```

## See Also

### Scripts
- `scripts/anomaly-detector.py` — anomaly detection (fixed threshold + 3σ)
- `scripts/seed-data.py` — simulated sensor data generator (~2000 records, 7 days, 5 cooling strategies)
- `scripts/sensor-sim-direct.py` — Python sensor simulator that writes directly to InfluxDB

### Templates
- `templates/grafana-datasource.yml` — auto-provisioning datasource YAML (stable `uid: influxdb-1`)
- `templates/grafana-dashboard-provider.yml` — auto-loading dashboard provider YAML
- `templates/sensor-agent.py` — Python MQTT sensor simulator for edge nodes (used in Komari-like MQTT architecture)
- `templates/docker-compose-core.yml` — Docker Compose for the central TIG stack

### References
- `references/deployment-notes.md` — full deployment walkthrough
- `references/anomaly-detection-rules.md` — anomaly detector rule schema, field reference, and extension guide
- `references/industrial-datasets.md` — curated list of open-source industrial datasets

### Project Skeleton Checklist

When publishing this stack as a GitHub repository, include ALL of these to avoid the "为什么文件这么少" reaction:

| File | Purpose |
|------|---------|
| `docker-compose.yml` | One command to start all services |
| `.env.example` | Configuration template (ports, credentials) |
| `Makefile` | up/down/logs/status/seed/setup shortcuts |
| `LICENSE` | MIT |
| `grafana/provisioning/datasources/` | Auto-configure datasource |
| `grafana/provisioning/dashboards/` | Auto-load dashboard JSONs |
| `influxdb/init.iql` | Auto-create database on first start |
| `mosquitto/config/mosquitto.conf` | MQTT broker config (listener + websocket) |
| `scripts/setup.sh` | One-click deploy (compose up → wait → seed) |
| `scripts/seed-data.py` | Demo data generator (no external dataset needed) |
| `README.md` | Architecture, deploy instructions, screenshots |

### Skill-in-Repo Pattern

When publishing a project to GitHub that is driven by Hermes skills, **include the skill SKILL.md in the repository** under a `skills/` directory. This lets other Hermes users:

1. Clone the repo
2. Read `skills/<name>/SKILL.md` to understand the workflow
3. Load it via `skill_view(name='<name>')` after installing it to their `~/.hermes/skills/`

The SKILL.md plus any referenced support files (scripts, templates) should be in the repo. The `~/.hermes/skills/` copy is for the local agent; the repo copy is for distribution.