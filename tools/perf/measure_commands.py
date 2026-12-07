# -*- coding: utf-8 -*-
import statistics, time, json
import httpx

BASE = "http://127.0.0.1:8000"
c = httpx.Client(base_url=BASE, timeout=15)
tok = c.post("/api/auth/login", json={"username": "admin", "password": "admin123"}).json()["access_token"]
h = {"Authorization": f"Bearer {tok}"}

devices = c.get("/api/devices", headers=h).json()
items = devices.get("items", devices) if isinstance(devices, dict) else devices
lights = [d for d in items if d.get("typeKey") == "light"]
ac = next(d for d in items if d.get("typeKey") == "ac")

lat = []
failures = 0
for i in range(40):
    d = lights[i % len(lights)]
    payload = {"capability": "power", "value": bool(i % 2 == 0), "requestId": f"perf-{int(time.time()*1000)}-{i}"}
    t0 = time.perf_counter()
    r = c.post(f"/api/devices/{d['id']}/commands", json=payload, headers=h)
    dt = (time.perf_counter() - t0) * 1000
    lat.append(dt)
    if r.status_code != 200 or r.json().get("status") not in ("ok", "failed"):
        failures += 1

lat.sort()
def pct(p):
    return lat[min(len(lat) - 1, int(len(lat) * p))]

print(json.dumps({
    "n": len(lat),
    "min_ms": round(lat[0], 1),
    "p50_ms": round(pct(0.5), 1),
    "p95_ms": round(pct(0.95), 1),
    "max_ms": round(lat[-1], 1),
    "mean_ms": round(statistics.mean(lat), 1),
    "over_1000ms": sum(1 for x in lat if x > 1000),
    "failures": failures,
}, ensure_ascii=False))
