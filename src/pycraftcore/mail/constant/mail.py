import re

MAIL_ADDRESS_PATTERN: re.Pattern[str] = re.compile(r"[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+")
SMTP_PERMANENT_CODE: int = 500
HTML_LAYOUT: str = (
    "<!DOCTYPE html>\n"
    '<html><head><meta charset="utf-8"><title>{subject}</title></head>\n'
    '<body style="font-family: -apple-system, Segoe UI, Roboto, sans-serif; '
    'line-height: 1.5; color: #1f2937; max-width: 640px; margin: 0 auto; padding: 24px;">\n'
    "{body}\n"
    "</body></html>\n"
)
