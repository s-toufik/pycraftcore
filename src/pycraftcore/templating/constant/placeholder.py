import re

PLACEHOLDER_PATTERN: re.Pattern[str] = re.compile(r"\{\{\s*([\w.-]+)\s*\}\}")
PATH_SEPARATOR: str = "."
