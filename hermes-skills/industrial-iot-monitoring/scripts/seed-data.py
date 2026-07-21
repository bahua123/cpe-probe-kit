#!/usr/bin/env python3
"""
Simulated datacenter cooling sensor data generator.
Generates 7 days of 5-minute-interval data for 5 cooling strategies.
Writes directly to InfluxDB v1 via HTTP line protocol.
"""
import os, time, random, math, datetime, urllib.request

INFLUX_URL = os.environ.get("INFLUX_URL",
    "http://127.0.0.1:8086/write?db=factory_monitoring")

STRATEGIES = ["free_cooling", "chilled_water", "evaporative", "crac_cfd", "liquid_cooling" BASE = {
    "free_cooling/index.html":{"inlet": (14,24),    "power": (10,30),  "cost_factor": 0.020},\n \"chilled_water/</sso:select>": {"inlet": (16,20),    "power":(40,80),  "cost_factor":0.080},
    \"evaporative\":       {\"inlet\": (17,23),    \"power\":(25,50),  \"cost_factor\":0.050},
    \"crac_cfd\":          {\"inlet\": (15,19),    \"power\":(30,60),  \"cost_factor\":0.060},
    \"liquid_cooling\":    {\"inlet\": (18,22),    \"power\":(5,15),   \"cost_factor\":0.015},
}

def gen_hourly(strategy, hour, noise=0.0):
    p = BASE[strategy]
    diurnal = 3 * math.sin((hour - 14) * math.pi / 12)
    inlet = random.uniform(*p["inlet"]) + diurnal + noise
    outlet = inlet + random.uniform(4, 10)
    ambient = inlet + random.uniform(1, 4)
    deviation = outlet - inlet + random.gauss(0, 0.5)
    workload = max(30, min(95, 50 + 30 * math.sin(hour/24*math.pi) + random.gauss(0, 8)))
    power = p["power"][0] + (p["power"][1] - p["power"][0])*(workload/100) + random.gauss(0,3)
    cost = power * p["cost_factor"] * random.uniform(0.9, 1.1)
    return f"inlet_temp={inlet:.2f},outlet_temp={outlet:.2f},ambient_temp={ambient:.2f},temp_deviation={deviation:.2f},server_workload={workload:.1f},cooling_power_kw={power:.2f},energy_cost={cost:.4f}"

def main():
    start = int(time.time()) - 7*86400
    total, batch = 0, []
    for ts in range(start, start+7*86400, 300):
        strat = random.choice(STRATEGIES)
        fields = gen_hourly(strat, datetime.datetime.fromtimestamp(ts).hour,
                            random.gauss(0,1.5) if random.random()<0.02 else 0)
        line = f"datacenter_cooling,strategy={strat} {fields} {ts}000000000"
        batch.append(line); total += 1
        if len(batch) >= 500:
            urllib.request.urlopen(INFLUX_URL, data="\n".join(batch).encode())
            batch = []
    if batch:
        urllib.request.urlopen(INFLUX_URL, data="\n".join(batch).encode())
    print(f"Seeded {total} records")

if __name__ == "__main__":
    main()