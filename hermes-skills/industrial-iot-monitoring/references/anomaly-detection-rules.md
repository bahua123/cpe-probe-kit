# Anomaly Detection Rules Reference

## Datasets Monitored

| Measurement | Type | Records | Time Range |
|------------|------|---------|-----------|
| `datacenter_cooling` | Server/data center cooling | 3,498 | 2025-05 |
| `transformer_oil` | Power transformer oil temp | 139,360 | 2016-07 ~ 2018-06 |

## Script Location

`~/.hermes/scripts/anomaly-detector.py`

## Detection Layers

### Layer 1: Fixed Thresholds

#### datacenter_cooling

| Rule | Field | Condition | Severity |
|------|-------|-----------|----------|
| 冷却入风超温 | `inlet_temp` | > 40°C | HIGH |
| 温度异常突变 | `temp_deviation` | > 5°C | HIGH |
| 冷却出风超温 | `outlet_temp` | > 45°C | HIGH |
| 服务器负载过高 | `server_workload` | > 95% | MEDIUM |
| 能耗异常高 | `energy_cost` | > $0.15 | MEDIUM |

#### transformer_oil

| Rule | Field | Condition | Severity |
|------|-------|-----------|----------|
| 变压器油温过高 | `OT` | > 50°C | HIGH |
| 变压器油温过低 | `OT` | < -2°C | HIGH |

### Layer 2: Dynamic 3σ

| Dataset | Fields Monitored | Lookback | σ |
|---------|-----------------|----------|---|
| `datacenter_cooling` | `inlet_temp`, `outlet_temp`, `ambient_temp`, `temp_deviation`, `server_workload` | 168h (7d) | 3 |
| `transformer_oil` | `OT` | 168h (7d) | 3 |

## InfluxDB Query Primitives

### Latest values (across all time)
```sql
SELECT last(*) FROM datacenter_cooling
SELECT last(*) FROM transformer_oil GROUP BY region
```

### Statistical baseline
```sql
SELECT MEAN(field), STDDEV(field) FROM measurement
  WHERE time >= '2016-01-01T00:00:00Z'
```

### Threshold comparison
```sql
SELECT count(*) FROM datacenter_cooling WHERE temp_deviation > 3
SELECT MEAN(OT) FROM transformer_oil WHERE OT > 50 AND time >= '2016-01-01T00:00:00Z'
```

## Expected Normal Ranges

### datacenter_cooling
- inlet_temp: 15–28°C (mean 21.5, std 2.2)
- temp_deviation: 0–10.4°C (mean 2.3, but data contains labeled anomalies)
- server_workload: 10–100 (mean 65.2)
- energy_cost: $0.03–$0.16 (mean $0.087)

### transformer_oil
- m1: -4.2°C to 46.0°C (mean 13.3, std 10.0)
- m2: -2.7°C to 58.9°C (mean 26.6, std 11.9)

## Cron Schedule Recommendations

| Phase | Interval | Repeat | Purpose |
|-------|----------|--------|---------|
| Test | 2 min | 3 | Verify script + cron works |
| Moderate | 30 min | forever | Active monitoring |
| Final | 1h | forever | Production stability |

## Adding a New Rule

```python
# 1. Add to FIXED_RULES in anomaly-detector.py
"measurement_name": [
    {"name": "描述性规则名", "field": "column_name", "op": ">",
     "value": THRESHOLD, "unit": "°C", "desc": "human description"},
]

# 2. Optionally add to SIGMA_RULES
"measurement_name": {
    "fields": ["field1", "field2"],
    "lookback_hours": 168,
    "sigma": 3
}
```

## Related Cron Jobs

```
Anomaly Detector (Test)  — 2m × 3, agent mode
```