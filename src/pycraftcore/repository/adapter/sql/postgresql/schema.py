from psycopg.conninfo import make_conninfo
from pydantic import BaseModel, Field


class PostgresConnector(BaseModel):
    host: str
    port: int
    database: str
    user: str | None
    password: str | None = Field(repr=False)
    connect_timeout: int
    min_pool_size: int
    max_pool_size: int

    @property
    def conninfo(self) -> str:
        return make_conninfo(
            host=self.host,
            port=self.port,
            dbname=self.database,
            user=self.user,
            password=self.password,
            connect_timeout=self.connect_timeout,
        )
