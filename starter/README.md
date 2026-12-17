# Orbit Docs AI API — STARTER (your work)

This is the solution project with **six blocks removed**. Each is marked `# TODO (student): <hint>` followed by `raise NotImplementedError`.
Replace the `raise` line with your code. The tests tell you what is missing.

| # | File | Function | Hint idea |
|---|---|---|---|
| 1 | aiapi/security.py | `require_caller` | loop over keys, `hmac.compare_digest`, return `Caller` or 401 |
| 2 | aiapi/security.py | `RateLimiter.check` | sliding window of timestamps, 429 |
| 3 | aiapi/services.py | `call_provider` | timeout → retry, crash → 502, end → 504 |
| 4 | aiapi/services.py | `save_upload` | extension allow-list 415, size 413, empty 422 |
| 5 | aiapi/services.py | `create_report_job` | idempotency key: same key → same job |
| 6 | aiapi/routers/health.py | `ready` | database check → 503 or ready |

## Work loop
```text
pip install -r requirements.txt
python -m pytest -x --tb=short        # fix the first failure, repeat
python -m pytest                      # goal: 30 passed
uvicorn aiapi.main:app --reload       # then: python smoke_test.py
```
Rules: every code line gets a `#` comment. Do not edit the tests.
Stretch goals: add `GET /v1/me` (returns caller name and role); log a line when a job fails; add a `max_length` check for upload names.
