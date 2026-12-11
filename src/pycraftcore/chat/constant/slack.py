SLACK_POST_MESSAGE_PATH: str = "/chat.postMessage"
SLACK_MAX_HEADER_LENGTH: int = 150
SLACK_MAX_SECTION_LENGTH: int = 3000
SLACK_MAX_MARKDOWN_LENGTH: int = 12000
SLACK_TRANSIENT_ERRORS: frozenset[str] = frozenset(
    {"ratelimited", "service_unavailable", "fatal_error", "internal_error", "request_timeout"}
)
ELLIPSIS: str = "…"
