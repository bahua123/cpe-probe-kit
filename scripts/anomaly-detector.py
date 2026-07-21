#!/usr/bin/env python3
"""
工业温控异常检测脚本
定时扫描 InfluxDB，检测冷却系统 + 变压器油温异常
支持固定阈值 + 动态 3σ 统计检测
"""
import json, urllib.request, urllib.parse, datetime, sys, os

INFLUX_URL = "http://127.0.0.1:8086/query?db=factory_monitoring"
FIXED_RULES = {
    "datacenter_cooling": [
        {"name": "冷却入风超温", "field": "inlet_temp", "op": ">", "value": 40, "unit": "°C"},
        {"name": "温度异常突变", "field": "temp_deviation", "op": ">", "value": 5, "unit": "°C"},
        {"name": "服务器负载过高", "field": "server_workload", "op": ">", "value": 95, "unit": "%"},
    ],
    "transformer_oil": [
        {"name": "变压器油温过高", "field": "OT", "op": ">", "value": 50, "unit": "°C"},
        {"name": "变压器油温过低", "field": "OT", "op": "<", "value": -2, "unit": "°C"},
    ]
}
SIGMA_RULES = {
    "datacenter_cooling": {"fields": ["inlet_temp", "outlet_temp", "ambient_temp", "temp_deviation", "server_workload"], "lookback_hours": 168, "sigma": 3},
    "transformer_oil": {"fields": ["OT"], "lookback_hours": 168, "sigma": 3}
}

def query_influx(q):
    with urllib.request.urlopen(f"{INFLUX_URL}&q={urllib.parse.quote(q)}", timeout=10) as r:
        return json.loads(r.read())

def get_latest():
    r = query_influx("SELECT last(*) FROM datacenter_cooling")
    data = {}
    for s in r.get("results",[{}])[0].get("series",[]):
        cols, vals = s["columns"], s["values"][0]
        data["datacenter_cooling"] = {c.replace("last_",""): vals[i] for i,c in enumerate(cols) if vals[i] is not None and c != "time"}
    r = query_influx("SELECT last(*) FROM transformer_oil GROUP BY region")
    for s in r.get("results",[{}])[0].get("series",[]):
        k = f"transformer_oil_{s['tags']['region']}"
        cols, vals = s["columns"], s["values"][0]
        data[k] = {c.replace("last_",""): vals[i] for i,c in enumerate(cols) if vals[i] is not None and c != "time"}
    return data

def check_fixed(data):
    alerts = []
    for key, rules in FIXED_RULES.items():
        for r in rules:
            v = data.get(key,{}).get(r["field"])
            if v is None: continue
            if (r["op"] == ">" and v > r["value"]) or (r["op"] == "<" and v < r["value"]):
                alerts.append(f'🔴 {r["name"]}: {v:.1f}{r["unit"]} ({r["op"]} {r["value"]}{r["unit"]})')
    return alerts

def check_sigma(data):
    alerts = []
    now = datetime.datetime.utcnow()
    for src, cfg in SIGMA_RULES.items():
        for f in cfg["fields"]:
            v = data.get(src,{}).get(f)
            if v is None: continue
            t = (now - datetime.timedelta(hours=cfg["lookback_hours"])).strftime("%Y-%m-%dT%H:%M:%SZ")
            r = query_influx(f"SELECT MEAN({f}), STDDEV({f}) FROM {src} WHERE time >= '{t}'")
            try:
                s = r["results"][0]["series"][0]["values"][0]
                mean, std = (s[1] or 0), (s[2] or 0)
            except: continue
            if std == 0: continue
            up, lo = mean + cfg["sigma"]*std, mean - cfg["sigma"]*std
            if v > up: alerts.append(f'⚠️ {f} 高温异常: {v:.2f} > 上界 {up:.2f}')
            elif v < lo: alerts.append(f'⚠️ {f} 低温异常: {v:.2f} < 下界 {lo:.2f}')
    return alerts

def run():
    print(f"🔍 温控异常检测 - {datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}")
    data = get_latest()
    for k in sorted(data):
        d = data[k]
        if "inlet_temp" in d: print(f"📊 {k}: 入风{d['inlet_temp']:.1f}°C 出风{d.get('outlet_temp',0):.1f}°C")
        if "OT" in d: print(f"📊 {k}: 油温{d['OT']:.1f}°C")
    fixed = check_fixed(data)
    sigma = check_sigma(data)
    print(f"\n固定阈值: {'✅ 全部正常' if not fixed else '' }")
    for a in fixed: print(f"  {a}")
    print(f"动态3σ: {'✅ 全部正常' if not sigma else ''}")
    for a in sigma: print(f"  {a}")
    t = len(fixed)+len(sigma)
    print(f"\n{'✅ 全部正常' if t==0 else f'⚠️ {t} 条异常'}")
    return 0 if t==0 else 1

if __name__ == "__main__":
    sys.exit(run())