TABLE_NAME_PATTERN: str = r"^[a-z_][a-z0-9_]*(\.[a-z_][a-z0-9_]*)?$"
MAX_ERROR_LENGTH: int = 2000
MAX_RELAY_BACKOFF_SECONDS: float = 60.0
OUTBOX_COLUMNS: str = (
    "id, topic, key, event, status, attempts, last_error, trace_context, created_at, published_at"
)
