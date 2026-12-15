from contextvars import ContextVar

# Set once per HTTP request, so that every log line can name the request it belongs to.
request_id: ContextVar[str | None] = ContextVar("request_id", default=None)
