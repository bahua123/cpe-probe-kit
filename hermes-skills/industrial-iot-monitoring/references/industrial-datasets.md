# Open-Source Industrial Time-Series Datasets

Curated list of freely available industrial datasets compatible with the InfluxDB + Grafana monitoring stack. Useful for replacing simulated sensor data with real-world data for demos, benchmarks, and ML anomaly detection experiments.

## Pick One — Quick Reference

| Dataset | Size | Domain | Best For | Source |
|---------|------|--------|----------|--------|
| **Data Center Cold Source Control** | 538KB (3498 rows) | Data center cooling | **Most relevant** — directly about cooling system control | Kaggle |
| **AI4I 2020 Predictive Maintenance** | ~0.2MB (10K rows) | Manufacturing | Lightweight, labelled failures, good for ML demos | UCI / OpenML |
| **SKAB (Skoltech Anomaly Benchmark)** | ~3MB (35 CSV files) | Testbed sensors | Has temperature + flow rate, pre-labeled anomalies | GitHub (waico/SKAB) |
| **Pneumatic Pressure + Current** | ~5MB | Discrete manufacturing | Real factory floor data, pressure + current signals | Mendeley Data |
| **Industrial Boiler Operations** | ~20MB | Boiler/thermal | Temperature, pressure, flow rate, O₂ levels | Kaggle / Nature |
| **NASA C-MAPSS** | ~500MB | Aerospace | Run-to-failure simulation, predictive maintenance classic | NASA Prognostics |
| **SWaT / WADI** | ~50-100MB | Water treatment | Cybersecurity + anomaly detection for critical infrastructure | iTrust (SUTD) |
| **ETDataset (Electricity Transformer)** ⭐ 新增 | ~3MB (70K rows) | Power distribution | **Oil temperature (OT)** + 6 power load features, Chinese power grid, 2016-2018 minute-level data | GitHub (zhouhaoyi/ETDataset) |
| **CIC IIoT Dataset 2025** ❄️ 最新 | ~220MB | IIoT security | Real sensor telemetry from 40 devices, synchronized with network data, attack-labeled | Kaggle (mryoussefmahdi/cic-iiot-dataset-unb) |
| **IoT-Integrated Predictive Maintenance** | ~5MB | Manufacturing | Time-series sensor readings from industrial machines, normal + fault conditions | Kaggle (ziya07/iot-integrated-predictive-maintenance-dataset) |
| **Figshare IoT Sensors 2025** | ~2-3MB/day | Environmental | ESP32: temperature, humidity, light, pH, EC, daily 17K-row CSV | figshare.com (#28667981) |

## Details

### Data Center Cold Source Control ⭐ Recommended — ✅ Deployed & tested
- **Source:** Kaggle (programmer3/data-center-cold-source-control-dataset)
- **Content:** 3498 time-series rows (Jan–May 2025, hourly) from a modern data center cooling system
- **Fields:** Timestamp, Server_Workload(%), Inlet_Temperature(°C), Outlet_Temperature(°C), Ambient_Temperature(°C), Cooling_Unit_Power_Consumption(kW), Chiller_Usage(%), AHU_Usage(%), Total_Energy_Cost($), Temperature_Deviation(°C), Cooling_Strategy_Action, Output
- **Download via kagglehub (no API key needed for public datasets):**
  ```bash
  uv pip install kagglehub
  uv run python3 -c "
  import kagglehub
  path = kagglehub.dataset_download('programmer3/data-center-cold-source-control-dataset')
  print(path)  # → /root/.cache/kagglehub/.../versions/2/cold_source_control_dataset.csv
  "
  ```
- **Import into InfluxDB v1:** See the [Import Script](#importing-into-influxdb) section below for a working batch-write script.
- **Measurement name:** `datacenter_cooling`
- **Tags:** `strategy` (cooling strategy action), `output` (category)
- **Fields:** All 10 numeric sensor columns

### AI4I 2020 Predictive Maintenance
- **Source:** UCI ML Repository | OpenML ID 42890
- **Content:** 10,000 rows, 14 features, 5 failure modes
- **Fields:** Air temperature [K], Process temperature [K], Rotational speed [rpm], Torque [Nm], Tool wear [min]
- **Why it fits:** Labelled failures make it easy to demonstrate anomaly detection in Grafana. Small file size (~200KB).

### SKAB (Skoltech Anomaly Benchmark)
- **Source:** GitHub waico/SKAB (v0.9 — 35 CSV files)
- **Content:** Multivariate time series from a testbed with a circulation pump
- **Fields:** Current (A), Temperature (°C), Thermocouple (°C), RateRMS (L/min), anomaly label (0/1)
- **Why it fits:** The RateRMS field maps directly to your flow_rate. Temperature is compatible. Has ground-truth anomaly labels for model evaluation.

### Awesome-Industrial-Datasets (Meta-Index)
- **Source:** GitHub jonathanwvd/awesome-industrial-datasets
- **Content:** Catalog of 176 industrial datasets across sectors (chemical, mechanical, oil & gas, manufacturing, energy)
- **Why it fits:** Browse for any future dataset need. Filter by "Time-Series" + "Real" for highest-quality matches.

### ETDataset (Electricity Transformer Oil Temperature) ⭐ Recommended for temperature demos
- **Source:** GitHub (zhouhaoyi/ETDataset), also used in Informer (AAAI 2021 Best Paper)
- **Content:** 2 years of Chinese power transformer data (Jul 2016 – Jul 2018), minute-level
- **Fields:** OT (Oil Temperature) + 6 power load features (HUFL, HULL, MUFL, MULL, LUFL, LULL)
- **Versions:** ETT-small-m1/m2 (minute, 70K rows each), ETT-small-h1/h2 (hourly, downsample)
- **Why it fits:** Oil temperature is directly analogous to industrial cooling monitoring. Has 70K data points per region, making dashboards look lively. GitHub download, no authentication needed.
- **Storage (InfluxDB):** ~2-3MB per 70K rows. Import as a separate measurement `transformer_oil` for clean separation.
- **Download:**
  ```bash
  cd /tmp && wget https://raw.githubusercontent.com/zhouhaoyi/ETDataset/main/ETT-small/ETTm1.csv
  ```

### CIC IIoT Dataset 2025 (DataSense) ❄️ Newest available
- **Source:** Canadian Institute for Cybersecurity (UNB), also on Kaggle (mryoussefmahdi/cic-iiot-dataset-unb)
- **Content:** Real IIoT sensor data from 40 devices in a dedicated lab, Jan–Feb 2025
- **Fields:** Temperature, humidity, pressure + network traffic — synchronized
- **Size:** ~220MB (attack_samples_10sec.csv + other files)
- **Why it fits:** Very recent (2025), real sensors, large volume. Built for anomaly/attack detection research — has ground-truth labels.
- **Note:** Primarily a cybersecurity dataset; sensor telemetry is secondary. Extract the temperature/humidity columns for Grafana dashboards.

### Figshare IoT Sensors 2025
- **Source:** figshare.com (#28667981)
- **Content:** ESP32 microcontroller integrating temperature, humidity, light, pH, and electrical conductivity (EC) sensors
- **Format:** Daily CSV files with ~17,280 rows/day, saved automatically by the server
- **Why it fits:** Real sensor data from 2025, directly usable temperature/humidity. Continuous daily collection produces nice temporal trends.
- **Note:** figshare pages may load slowly via headless browser. If API is unresponsive, use direct figshare download link format: `https://figshare.com/ndownloader/files/<file_id>`.

### IoT-Integrated Predictive Maintenance Dataset
- **Source:** Kaggle (ziya07/iot-integrated-predictive-maintenance-dataset)
- **Content:** Time-series sensor readings from multiple industrial machines on a production line
- **Features:** Normal and fault operating conditions
- **Why it fits:** Industrial machine context, compatible time-series format, labelled for anomaly detection use cases.

## Importing into InfluxDB

### Working Pattern 2: ETDataset (Transformer Oil Temperature) — Verified ✅

Batch import script that was successfully used to load 139,360 rows from ETTm1/ETTm2 into InfluxDB v1 with distinct `region` tags:

```python
#!/usr/bin/env python3
"""Import ETDataset CSV into InfluxDB v1."""
import csv, requests, time

INFLUX_URL = "http://127.0.0.1:8086/write?db=factory_monitoring"
BATCH_SIZE = 5000

def parse_and_import(filename, region_tag):
    total = 0
    batch = []
    with open(filename) as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Parse timestamp: "2016-07-01 00:00:00"
            ts = int(time.mktime(time.strptime(row['date'], '%Y-%m-%d %H:%M:%S')))
            line = (f'transformer_oil,region={region_tag} '
                    f'HUFL={row["HUFL"]},HULL={row["HULL"]},'
                    f'MUFL={row["MUFL"]},MULL={row["MULL"]},'
                    f'LUFL={row["LUFL"]},LULL={row["LULL"]},'
                    f'OT={row["OT"]} '
                    f'{ts}000000000')  # nanosecond precision
            batch.append(line)
            total += 1
            if len(batch) >= BATCH_SIZE:
                requests.post(INFLUX_URL, data='\n'.join(batch))
                batch = []
    if batch:
        requests.post(INFLUX_URL, data='\n'.join(batch))
    return total

t1 = parse_and_import('/tmp/ETTm1.csv', 'm1')
t2 = parse_and_import('/tmp/ETTm2.csv', 'm2')
print(f"✅ {t1 + t2} rows imported")
```

**Key details:**
- Download from: `https://raw.githubusercontent.com/zhouhaoyi/ETDataset/main/ETT-small/ETTm1.csv`
- Measurement name: `transformer_oil` (separate from `datacenter_cooling` to avoid confusion)
- Tag: `region=m1` or `region=m2` (the two Chinese power grid regions)
- Fields: `OT` (oil temperature), `HUFL`, `HULL`, `MUFL`, `MULL`, `LUFL`, `LULL` (power load features)
- Timestamp: `time.mktime` treats input as local time; the ETDataset uses CST (UTC+8), so timestamps shift by -8h when the server is UTC — functionally fine for trend visualization
- Batch size 5000 worked well; total import time ~10 seconds for 70K rows per region

This is the actual import script used in a real deployment. It handles batch writing, timestamp parsing, and InfluxDB line protocol formatting:

```python
#!/usr/bin/env python3
"""Import CSV dataset into InfluxDB v1 — with batch writes"""
import csv
import urllib.request
from datetime import datetime

CSV_PATH = "/path/to/dataset.csv"
INFLUX_URL = "http://127.0.0.1:8086/write?db=factory_monitoring"

with open(CSV_PATH) as f:
    reader = csv.DictReader(f)
    rows = list(reader)

print(f"共 {len(rows)} 行数据")

batch = []
for i, row in enumerate(rows):
    # Parse timestamp from CSV
    ts = datetime.strptime(row["Timestamp"], "%Y-%m-%d %H:%M:%S")
    ts_ns = int(ts.timestamp() * 1_000_000_000)  # nanoseconds

    # Build line protocol: measurement,tag1=val1,tag2=val2 field1=val1,field2=val2 timestamp
    strategy = row["Cooling_Strategy_Action"].replace(" ", "_")
    line = (
        f"datacenter_cooling,strategy={strategy},output={row['Output']} "
        f"inlet_temp={row['Inlet_Temperature(°C)']},"
        f"outlet_temp={row['Outlet_Temperature(°C)']},"
        f"ambient_temp={row['Ambient_Temperature(°C)']},"
        f"chiller_usage={row['Chiller_Usage(%)']},"
        f"ahu_usage={row['AHU_Usage(%)']},"
        f"energy_cost={row['Total_Energy_Cost($)']} "
        f"{ts_ns}"
    )
    batch.append(line)

    # Batch write every 500 rows for performance
    if len(batch) >= 500:
        data = "\n".join(batch).encode()
        req = urllib.request.Request(INFLUX_URL, data=data)
        urllib.request.urlopen(req, timeout=10)
        print(f"  Wrote {i+1}/{len(rows)}")
        batch = []

# Flush remaining
if batch:
    data = "\n".join(batch).encode()
    req = urllib.request.Request(INFLUX_URL, data=data)
    urllib.request.urlopen(req, timeout=10)
```

### Key Points

- **Batch writes**: Never write one data point per HTTP request. Batch 500+ per call for performance
- **Timestamp precision**: InfluxDB v1 defaults to nanosecond precision. Convert seconds to ns via `* 1_000_000_000`
- **Tags vs Fields**: Use tags for dimensions you'll filter/group by (node, strategy, device); use fields for numeric metrics. Tags take less space but should have bounded cardinality
- **No-timestamp datasets**: For datasets without timestamps (e.g., AI4I 2020), generate sequential timestamps: `now - (N - i) * interval` to spread data over a realistic time range
- **Kaggle datasets**: Use `kagglehub` (Python package) to download public datasets without API key or CLI. Install via `uv pip install kagglehub`, then `kagglehub.dataset_download("user/dataset-name")`
- **Size impact**: A 538KB CSV (3498 rows × 10 fields) adds only ~0.9MB to InfluxDB disk. Memory impact is negligible — InfluxDB v1 doesn't grow memory with data volume

## Notes

- All datasets listed are freely downloadable without paywalls or API keys (Kaggle requires free registration)
- Dataset sizes are for raw CSV; InfluxDB compression typically reduces storage by 5-10×
- Importing a 15MB CSV adds ~2-5MB to InfluxDB disk usage — negligible on any VPS
- InfluxDB v1 memory usage does NOT grow with data volume — 3000 or 300K data points both stay at ~300-600MB
- For interview demos: showing real data (even from a public dataset) is more credible than simulated data