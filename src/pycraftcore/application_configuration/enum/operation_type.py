from enum import Enum


class OperationType(Enum):
    api = "api"
    file = "file"
    mcp = "mcp"
    a2a = "a2a"
    database = "database"
    topic = "topic"
