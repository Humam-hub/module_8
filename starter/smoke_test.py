"""Smoke test for a RUNNING server (local or Docker). Usage: python smoke_test.py [http://127.0.0.1:8000]"""
import sys
import httpx  # HTTP client

base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"  # server address
key = {"X-API-Key": "demo-key-123"}  # demo reader key
checks = []  # (name, passed)

with httpx.Client(base_url=base, timeout=10) as c:  # one client for all calls
    checks.append(("GET /health is 200", c.get("/health").status_code == 200))
    checks.append(("GET /ready is 200", c.get("/ready").status_code == 200))
    checks.append(("no key -> 401", c.post("/v1/questions", json={"text": "leave"}).status_code == 401))
    r = c.post("/v1/questions", json={"text": "How many days of annual leave?"}, headers=key)
    checks.append(("ask -> 201 with answer", r.status_code == 201 and bool(r.json().get("answer"))))

for name, ok in checks:  # print the report
    print(("PASS" if ok else "FAIL"), name)
sys.exit(0 if all(ok for _, ok in checks) else 1)  # non-zero exit when something failed
