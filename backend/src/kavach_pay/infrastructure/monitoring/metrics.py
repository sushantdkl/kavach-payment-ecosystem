"""Prometheus metrics. Labels never hold an account, an address or a raw path."""

from prometheus_client import Counter, Gauge, Histogram

BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.15, 0.2, 0.3, 0.5, 0.75, 1, 2, 5, 10)

# Arrivals are the demand Kavach forecasts. Completions alone would hide overload.
ARRIVED = Counter("http_requests_arrived_total", "Requests received", ["method", "route"])
COMPLETED = Counter(
    "http_requests_completed_total", "Requests answered", ["method", "route", "status"]
)
DURATION = Histogram(
    "http_request_duration_seconds", "Time to answer", ["method", "route"], buckets=BUCKETS
)
IN_FLIGHT = Gauge("http_requests_in_flight", "Requests being handled now")
REFUSED = Counter("http_requests_refused_total", "Requests turned away by a limit", ["reason"])

HASH_SECONDS = Histogram("password_hash_seconds", "One Argon2id run", buckets=BUCKETS)
HASH_PENDING = Gauge("password_hash_pending", "Hashes running or waiting for a thread")

EVENTS = Counter("business_events_total", "What requests achieved", ["event", "outcome"])

DB_POOL = Gauge("db_pool_connections", "Database connections held by this process", ["state"])
DB_WAIT = Histogram("db_wait_seconds", "Time spent waiting for a connection", buckets=BUCKETS)
DB_SECONDS = Histogram("db_hold_seconds", "Time a connection was in use", buckets=BUCKETS)
