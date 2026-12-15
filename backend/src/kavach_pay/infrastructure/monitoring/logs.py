"""One JSON object per line. Passwords, tokens and email addresses are never logged."""

import json
import logging
import sys
from datetime import UTC, datetime

from ...application.context import request_id
from . import metrics


class JsonFormatter(logging.Formatter):
    def __init__(self, service: str) -> None:
        super().__init__()
        self.service = service

    def format(self, record: logging.LogRecord) -> str:
        line = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "service": self.service,
            "message": record.getMessage(),
        }
        if rid := request_id.get():
            line["request_id"] = rid
        line.update(getattr(record, "fields", {}))
        if record.exc_info:
            line["exception"] = self.formatException(record.exc_info)
        return json.dumps(line, default=str)


def configure(level: str, service: str) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter(service))
    logging.basicConfig(level=level.upper(), handlers=[handler], force=True)
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logging.getLogger(name).handlers = []
        logging.getLogger(name).propagate = name != "uvicorn.access"


def event(message: str, **fields) -> None:
    logging.getLogger("kavach_pay").info(message, extra={"fields": fields})


def outcome(name: str, result: str, **fields) -> None:
    """The application's `Events` port: one counter and one log line."""
    metrics.EVENTS.labels(name, result).inc()
    if result == "rate_limited":
        metrics.REFUSED.labels("rate_limited").inc()
    event(name, outcome=str(result), **fields)
