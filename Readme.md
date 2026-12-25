# pycraftcore

A shared technical foundation for Python services: configuration, logging, telemetry, resilient HTTP, HTTP APIs on Litestar, FastAPI or BlackSheep, OpenID Connect tokens, database repositories and migrations, Kafka events with a transactional outbox, MCP and A2A, safe SQL and a sandbox for running untrusted Python. Small, swappable building blocks rather than a framework — every module is an interface (a port) plus the implementations behind it (adapters).

**[Using pycraftcore](#using-pycraftcore)** — install it and use each module in your service.
**[Working on pycraftcore](#working-on-pycraftcore)** — how it is organised and how to release it.

```text
  your service (orders-api, billing-worker, …)
        │
        ▼
  ┌─ pycraftcore ─────────────────────────────────────────────────────────────┐
  │                                                                           │
  │  set up      application_configuration · logger · telemetry · context     │
  │  talk out    http · resilient_http (retry + circuit_breaker) · a2a · mcp  │
  │  identity    jwt · oidc (JWKS verifier, client-credentials tokens)        │
  │  events      messaging (Kafka) · outbox (PostgreSQL → Kafka)              │
  │  serve       web: ASGI APIs on Litestar, FastAPI or BlackSheep            │
  │  store       repository: SQLite · PostgreSQL · MongoDB · SQLAlchemy       │
  │              migration: pycraftcore-migrate (PostgreSQL)                  │
  │  run safely  query_language (read-only SQL) · runtime (Python sandbox)    │
  │  utilities   file_handler · serializer · computation_engine · profiler    │
  │  …           new modules, same port + adapter shape                       │
  │                                                                           │
  └───────────────────────────────────────────────────────────────────────────┘
```

---

## Using pycraftcore

### Install

Requires Python 3.14. Each module's third-party dependencies sit behind an extra of the same name, so a service installs only what it uses:

```bash
uv add "pycraftcore[http,repository]"     # or: pip install "pycraftcore[http,repository]"
uv add "pycraftcore[all]"                 # every module
```

A bare `pycraftcore` installs no third-party packages: only `authentication`, `context` and `logger` work without an extra. For any other module, importing its adapters without the extra fails with `ModuleNotFoundError`.

| Extra | Third-party packages | Also brings in |
|---|---|---|
| `authentication`, `context`, `logger`, `dag`, `templating` | none | — |
| `profiler` | pyinstrument | — |
| `query_language` | sqlglot | — |
| `computation_engine` | numpy, scipy | — |
| `serializer` | orjson, msgpack, pydantic | — |
| `file_handler` | orjson, pyyaml, openpyxl, xlrd, pyarrow | — |
| `jwt` | pyjwt | — |
| `oidc` | pyjwt[crypto], httpx | `jwt` |
| `migration` | psycopg | — |
| `mcp` | pydantic | — |
| `runtime` | pydantic | — |
| `runtime-sandbox` | pandas, numpy, matplotlib, python-dateutil | `runtime` |
| `runtime-remote` | httpx | `runtime` |
| `circuit_breaker` | aiobreaker | `logger` |
| `retry` | tenacity | `logger` |
| `http` | aiohttp, httpx, orjson | `context`, `logger` |
| `web` | none | `context` |
| `web_fastapi`, `web_litestar`, `web_blacksheep`, `web_starlette` | fastapi, litestar, blacksheep, starlette (one each) | `web` |
| `mcp_sdk` | mcp (the official MCP SDK) | `mcp`, `application_configuration`, `authentication`, `context`, `logger`, `web_starlette` |
| `application_configuration` | omegaconf, pydantic, python-dotenv | `http`, `logger`, `authentication` |
| `telemetry` | opentelemetry 1.46 or later (api, sdk, otlp exporter, logging instrumentation) | `application_configuration`, `context` |
| `resilient_http` | aiohttp, httpx | `circuit_breaker`, `http`, `retry`, `telemetry` |
| `repository` | aiosqlite, pymongo, psycopg, psycopg-pool, sqlalchemy, orjson, pydantic | `application_configuration`, `authentication` |
| `messaging` | aiokafka, opentelemetry-api | `application_configuration`, `authentication`, `context`, `logger` |
| `outbox` | none | `messaging`, `repository` |
| `a2a` | a2a-sdk, httpx, protobuf | `application_configuration`, `logger` |
| `scheduling` | cronsim | `logger` |
| `work_queue` | none | `repository` |
| `chat` | httpx | `application_configuration`, `authentication` |
| `mail` | aiosmtplib, markdown-it-py | `application_configuration`, `authentication` |

List every module your code imports, even when one extra already brings in another. That way your service stays correct if these links change. For the Python sandbox, use `runtime-sandbox` rather than `runtime`: the sandboxed code runs on your service's interpreter, so the libraries it may import (pandas, numpy, matplotlib, dateutil) must be installed there. To run it in a sandbox service of its own instead, use `runtime-remote`: `RemoteCodeFactory.at("http://<host>:<port>")` sends each run over HTTP to that service's `SandboxServer`, so only the sandbox service needs `runtime-sandbox`.

Snapshots (tags on `develop` such as `v5.1.0-snapshot.1`, published as `5.1.0.dev1`) go to TestPyPI; use them for testing only. Their dependencies come from PyPI, so add it as an extra index, and name the version, since pip skips development releases otherwise:

```bash
pip install -i https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ "pycraftcore[http]==5.1.0.dev1"
```

### What's inside

Each module stands on its own: use the ones you need. The modules today (new ones follow the same shape, see [Working on pycraftcore](#working-on-pycraftcore)):

| Package | What it gives you |
|---|---|
| `application_configuration` | YAML configuration (connectors, operations, servers and the log level) driven by environment variables, loaded into typed objects |
| `authentication` | The auth models a connector can use: none, basic, token |
| `mcp` | MCP without a library: `McpClient` and `ToolServer` ports, `RemoteTool`, `CallResult`, `ServedTool`, and `model_from_schema` (a JSON Schema as a pydantic model) |
| `mcp_sdk` | Those ports on the official MCP SDK: `SdkMcpClient`, `SdkToolServer`, `create_server`, `create_app` |
| `jwt` | Signed tokens: `TokenIssuer` and `TokenVerifier` ports, `TokenClaims` (subject, username, roles, groups), and `PyJwtTokens` (HMAC, PyJWT) |
| `oidc` | Tokens from an OpenID Connect provider: `JwksTokenVerifier` checks a caller's token against the provider's keys, `ClientCredentialsTokenProvider` and `AccessTokenAuth` get and send the service's own |
| `migration` | `pycraftcore-migrate <dir>`: applies a directory's SQL migrations to `DATABASE_URL`, once each, in order |
| `logger` | One log format for the whole process, with the request id on every line |
| `context` | `request_id_context`, the request id shared by logs, telemetry and outgoing calls |
| `telemetry` | OpenTelemetry traces, metrics and logs, exported to an OTLP collector (or nothing) |
| `http` | Async HTTP clients (httpx, aiohttp) and retry policies |
| `web` | The framework-free parts of an HTTP API: `ApiSettings` (title, version, base path, docs, CORS), the actuator, `RequestIDMiddleware`, `BearerTokenMiddleware`, `RootPathMiddleware`, server-sent events with heartbeats |
| `web_litestar`, `web_fastapi`, `web_blacksheep`, `web_starlette` | One toolkit per framework: build the app with pycraftcore's conventions and write your routes with the framework's own features |
| `resilient_http` | An HTTP transport with retries and a circuit breaker built in |
| `retry`, `circuit_breaker` | The two policies on their own, for any async call |
| `repository` | Async repositories built from a database connector — today SQLite (pooled), PostgreSQL, MongoDB (with TTL indexes kept to a set expiry), and SQLAlchemy (PostgreSQL or SQLite, for libraries that need an engine) |
| `messaging` | Events on Kafka: an `Event` envelope (CloudEvents fields), `EventPublisher` and `EventConsumer` ports, Kafka adapters with retries, a dead-letter topic and trace context in the headers, and in-memory adapters for tests |
| `outbox` | The transactional outbox: write an event in the same PostgreSQL transaction as your data, and `OutboxRelay` publishes it to Kafka afterwards |
| `a2a` | Talk to A2A agents: the `A2aClient` port and `SdkA2aClient` (official SDK), which streams a task's updates and cancels it when you stop waiting |
| `chat` | Post to a chat: the `ChatClient` port, `ChatMessage` (markdown or text) and `SlackChatClient`; a `ChatDeliveryException` says whether trying again can help |
| `mail` | Send mail: the `MailClient` port, `MailMessage` and `SmtpMailClient`, which sends markdown as text with an HTML alternative; a `MailDeliveryException` says whether trying again can help |
| `scheduling` | `CronSchedule` (five-field cron in a time zone) and `PeriodicJob`, a task that runs a piece of work every few seconds until stopped |
| `work_queue` | `PostgresWorkQueue`: workers claim rows with `SKIP LOCKED` and a lease they renew, and expired leases are found for a reaper |
| `dag` | `Dag`: nodes joined through named ports, checked for cycles, with roots and the order to run them in |
| `templating` | `{{ path }}` placeholders resolved against a context, and `path_value` to read a dotted path |
| `query_language` | Checks that a SQL statement is read-only, and translates between dialects, before it reaches a database |
| `runtime` | Runs untrusted Python in a separate process with memory, time and module limits; optionally lets it call your functions |
| `file_handler` | Read and write files by extension (today csv, json, yml, md, txt, svg, xlsx, xls (read-only), parquet); a new format is a new reader/writer pair |
| `serializer` | JSON, dict and binary (msgpack) serialisation of dataclasses |
| `computation_engine` | Numerical helpers: financial arithmetic, integration, interpolation |
| `profiler` | `@profiled`, an async profiling decorator |

### Configuration

A service's configuration is a folder of YAML files, with values taken from environment variables (`${oc.env:NAME}`):

| Path | What it holds |
|---|---|
| `root.yml` | The environment, the log level and the list of connectors, operations and servers in use |
| `<env>/connector/*.yml` | Where things are and how to reach them: APIs, databases, files, MCP servers, A2A agents, message brokers, mail servers, telemetry |
| `<env>/operation/*.yml` | What you do with them: which database, tables and TTL, which endpoint, which topic, which parameters; each operation points at a connector |
| `<env>/server/*.yml` | How the service itself is served: base path, API documentation, CORS origins, and your own `parameters` |

```yaml
# <env>/connector/api.yml
connector:
  weather:
    name: weather
    type: api
    base_url: https://<api-host>
    timeout: 5
    retry: 3
    auth:
      type: token
      key_name: apikey
      key_value: ${oc.env:WEATHER_API_KEY}
```

```yaml
# <env>/operation/weather.yml
operation:
  forecast:
    name: forecast
    type: api
    connector: ${connector.weather}
    endpoint: /forecast
    method: GET
    parameters:
      days: 3
```

A connector holds only what every operation needs to reach the system; an operation holds what one use does there. Databases follow the same split:

```yaml
# <env>/connector/database.yml
connector:
  postgresql:
    name: postgresql
    type: database
    engine: postgresql
    host: ${oc.env:DB_HOST}
    port: 5432
    timeout: 5          # seconds to reach the server
    pool:
      min: 1
      max: 10
    auth:
      type: basic
      username: ${oc.env:DB_USER}
      password: ${oc.env:DB_PASSWORD}
```

```yaml
# <env>/operation/database.yml
operation:
  orders:
    name: orders
    type: database
    connector: ${connector.postgresql}
    database: shop
    collections:        # role → name: tables in SQL, collections in MongoDB
      orders: orders
      events: order_events
    ttl: 604800         # seconds the data is kept, for the code that enforces it
```

| Goes in the connector | Goes in the operation |
|---|---|
| `engine`, `host`, `port`, `auth` | `database`: the database, the SQLite file name or the MongoDB database |
| `timeout`: how long to wait to reach the server (default 5 s) | `collections`: the tables or collections it uses, by role (`operation.collection("events")`) |
| `pool`: `min` and `max` connections only (default 1 and 1) | `ttl`: how long its data is kept (seconds, optional) |
| | `parameters`: anything else, passed through |

Every connector, operation and server refuses keys it doesn't know, so a misplaced or misspelled setting fails at load with its path (`connector.database.postgresql.database.pool.ttl`) instead of being ignored.

An A2A connector describes an A2A agent's endpoint, whether the service calls it or serves it; an A2A operation holds what one use of it needs:

```yaml
connector:
  agent:
    name: agent
    type: a2a
    base_url: http://<agent-host>:8000/a2a
    timeout: 60
    binding: JSONRPC    # or HTTP+JSON, GRPC
    auth:
      type: none

operation:
  ask_agent:
    name: ask_agent
    type: a2a
    connector: ${connector.agent}
    parameters:
      skill: orders-assistant
```

An MCP operation says which tools one use of an MCP server offers. Each entry in `tools` is either a tool name, or a tool published under a name of its own, built on another tool, with some of its arguments fixed:

```yaml
operation:
  catalog:
    name: catalog
    type: mcp
    connector: ${connector.tools}
    prefix: catalog                  # optional: put before the names of the server's tools
    tools:
      - python_executor              # a name (or a pattern, if your service reads it as one)
      - name: products_table         # the name it is published under
        tool: get_object_details     # the tool it is built on
        description: Show the products table.   # optional: replaces the tool's own description
        arguments:                   # always sent with these values; the caller can't change them
          schema_name: catalog
          object_name: products
```

`operation.listed_tools` gives the names, `operation.wrapped_tools` the `McpTool` entries, both in the order written. pycraftcore checks their shape:

- `name`, `tool` and `prefix` are 1 to 128 letters, digits, `_`, `-` or `.`.
- A listed entry is kept as written, since your service may read it as a pattern; a blank one, or one that starts or ends with spaces, is refused.
- A name used twice in one operation, listed or wrapped, is refused. A wrapped tool may keep the name of the tool it is built on.
- An MCP operation and its tools refuse keys they don't know, with the path in the message (`operation.catalog.mcp.tools.1.McpTool.args`).

Which tools `tool` can name, and whether a listed name is read as a pattern, is up to your service. Fixed `arguments` are sent as written; a value from `oc.env` is a string, so wrap it in `oc.decode` for a number or a boolean: `limit: ${oc.decode:${oc.env:CATALOG_LIMIT,20}}`.

```yaml
# <env>/server/asgi.yml
server:
  weather-api:
    name: weather-api
    type: asgi
    base_path: ${oc.env:WEB_BASE_PATH,""}
    docs: ${oc.env:WEB_DOCS,false}
    cors_origins: ["*"]
    parameters:
      max_forecast_days: ${oc.env:MAX_FORECAST_DAYS,7}
```

```yaml
# root.yml
application_configuration:
  env: ${oc.env:APP_ENV,debug}
  run: async
  log: ${oc.env:LOG_LEVEL,INFO}
  server:
    asgi:
      weather-api: ${server.weather-api}
  connector:
    api:
      weather: ${connector.weather}
  operation:
    forecast: ${operation.forecast}
```

```python
from pathlib import Path

from pycraftcore.application_configuration.adapter import (
    LoadApplicationConfiguration,
    OmegaConfigurationReader,
)
from pycraftcore.application_configuration.enum import RunTypeEnvironment
from pycraftcore.logger.adapter import StandardLogger

reader = OmegaConfigurationReader(RunTypeEnvironment.debug, Path("config"))
config = LoadApplicationConfiguration(reader, StandardLogger()).load()

connector = config.connector.api("weather")  # ApiConnector
operation = config.operation.api("forecast")  # ApiOperation
server = config.server.asgi("weather-api")  # AsgiServer
```

`config.connector` returns typed connectors per kind (`.api()`, `.database()`, `.file()`, `.mcp()`, `.a2a()`, `.telemetry()`), `config.operation` typed operations (`.api()`, `.file()`, `.mcp()`, `.a2a()`, `.database()`) and `config.server` typed servers (`.asgi()`); the `type` field of each entry decides which fields it takes.

- `log` is a `LogLevel` (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`, upper case): pass it to `configure_logging(config.log)`.
- A server holds `base_path`, `docs` and `cors_origins`: turn them into the web toolkit's `ApiSettings` (see [Serving an HTTP API](#serving-an-http-api)). Which framework serves the API is a choice made in code, not in the configuration.
- An MCP connector can hold a `refresh` block (`connector.refresh.delay_after(failures)` gives the wait before the next read: `interval` while it answers, then `retry_delay` doubled up to `max_retry_delay`) for clients that re-read the server's tools in the background: `interval` (seconds between reads while it answers, default 60), `retry_delay` (the first wait after a failure, default 5, doubled each time) and `max_retry_delay` (the longest wait, default 60). Leave it out to keep the defaults.
- `parameters` is yours: pycraftcore passes it through untouched. `oc.env` always gives strings, so convert the values where you read them.
- `log` and `server` are required, like `connector` and `operation`. A service that serves no HTTP API writes `server: {}`.

#### Mail servers

A `mail` connector describes an SMTP server; read it with `config.connector.mail("mail")`:

```yaml
# <env>/connector/mail.yml
connector:
  mail:
    name: mail
    type: mail
    engine: smtp
    host: ${oc.env:SMTP_HOST}
    port: ${oc.env:SMTP_PORT,587}
    security: starttls
    sender: orders-api@example.com
    timeout: 30
    auth:
      type: basic
      username: ${oc.env:SMTP_USERNAME}
      password: ${oc.env:SMTP_PASSWORD}
```

`security` is `starttls` (default), `tls` (implicit TLS, usually port 465) or `none`. pycraftcore holds the settings only: sending is your service's adapter.

#### Reading another YAML tree

`OmegaTreeReader` is the loading the configuration uses, for any other tree of YAML files: a root file, folders whose `*.yml` files are merged under it (in name order, the root file last so it wins), and `${oc.env:…}` and `${…}` references resolved.

```python
from pathlib import Path

from pycraftcore.application_configuration.adapter import OmegaTreeReader

agent = Path("agents/chat")
tree = OmegaTreeReader(agent / "agent.yml", [agent / "skills"]).read("agent")  # a dict
```

- `read(key)` returns the section under `key` as plain data, to validate with your own pydantic model.
- A missing root file, a missing key, a key that isn't a mapping or an environment variable that isn't set raises at once, with the file or the key in the message.
- A folder that doesn't exist counts as no files.

#### Upgrading from 7.x

8.0.0 makes the configuration stricter and its models plain:

1. Every connector, operation and server refuses keys it doesn't know, not only the database and MCP ones. Remove a stray key, or move your own under the operation's or server's `parameters`; the error names its path.
2. The configuration models are plain dataclasses with no pydantic in them. Code that relied on `__pydantic_config__` or pydantic validators on a model must check its rules in `__post_init__` instead.
3. A misspelled MCP tool key is reported under `McpTool` (`operation.catalog.mcp.tools.1.McpTool.args`), where 7.x said `wrapper`.

#### Upgrading from 6.x

7.0.0 gives MCP operations typed fields and one import path for the models:

1. Move `prefix`, `tools` and `headers` (or `header`) out of an MCP operation's `parameters` to the operation itself. Read them as `operation.prefix`, `operation.listed_tools`, `operation.wrapped_tools` and `operation.headers`.
2. An MCP operation now refuses keys it doesn't know; anything of your own goes in `parameters`, which is now optional.
3. Import every model from `pycraftcore.application_configuration.model` (`from pycraftcore.application_configuration.model import McpConnector, McpOperation`). `model.connector`, `model.operation` and `model.server` are now packages with one module per model, and don't re-export them.

A 6.x MCP operation fails to load and names the key to move (`move parameters.tools to the operation itself`).

#### Upgrading from 5.x

6.0.0 moves what a database connector held for one use into a database operation:

1. Move `default_name` from each database connector to a new `type: database` operation, as `database`.
2. Move `pool.timeout_ms` to the connector's `timeout`, in seconds (`3000` → `3`).
3. Move `pool.ttl` to the operation's `ttl`, and collection or table names to its `collections`.
4. List the operations in `root.yml`, and build settings mappers from `config.operation.database(name)` instead of `config.connector.database(name)`.
5. The settings models' `default_name` is now `database`; `PostgresConnector` also takes `connect_timeout`.

A 5.x connector fails to load and names the key to move.

### Logging and the request id

```python
from pycraftcore.logger import configure_logging
from pycraftcore.logger.adapter import StandardLogger

configure_logging("INFO")
logger = StandardLogger()
logger.info("booted")
```

```text
2026-09-27 10:06:17.679 | INFO     | 1bddfefb-… | controller:execute:51 - stream request accepted
```

- The third column is `request_id_context`. In a web service, `RequestIDMiddleware` (`pycraftcore.web.middleware`, added for you by the web toolkits) sets it from the `X-Request-ID` header; every line logged during that request shows it, `-` otherwise. Don't write it in your messages.
- Uvicorn's and Granian's worker logs use the same format; chatty libraries (httpx, mcp, pymongo…) stay at `WARNING`.
- Calling `configure_logging` again replaces the handler rather than adding a second one.

### Telemetry

```python
from pycraftcore.application_configuration.enum import RunTypeEnvironment
from pycraftcore.telemetry.adapter import OpenTelemetryProvider

telemetry = OpenTelemetryProvider(
    service_name="my-service",
    environment=RunTypeEnvironment.debug,
    otlp_endpoint="<collector-host>:<port>",  # None: nothing is exported
)
tracer = telemetry.tracer("my-service")
```

Spans and log records carry the request id as an attribute, so logs and traces line up in Grafana.

### Resilient HTTP

A transport that retries what is worth retrying and stops calling a backend that keeps failing:

```python
from pycraftcore.circuit_breaker.configuration import CircuitBreakerSettings
from pycraftcore.http.configuration import HttpClientSettings, LimitsSettings
from pycraftcore.http.policy.http_error_policy import is_business_error, is_retryable
from pycraftcore.resilient_http.adapter import ResilientTransportFactory
from pycraftcore.resilient_http.configuration import ResilientHttpSettings
from pycraftcore.retry.configuration import RetrySettings

settings = ResilientHttpSettings(
    http=HttpClientSettings(limits=LimitsSettings(timeout=10)),
    retry=RetrySettings(
        retry_count=3, retry_delay=1, max_retry_delay=20, should_retry=is_retryable
    ),
    circuit_breaker=CircuitBreakerSettings(
        failure_threshold=3, recovery_timeout=30, is_excluded=is_business_error, name="weather"
    ),
)
client = ResilientTransportFactory(
    settings=settings, trace_manager=tracer, logger=logger
).create_async_client()
```

`client` is an `httpx.AsyncClient`: pass it to any library that accepts one.

### Tokens

#### Tokens you sign yourself (JWT)

```python
from datetime import timedelta

from pycraftcore.jwt.adapter import PyJwtTokens
from pycraftcore.web.middleware import BearerTokenMiddleware

tokens = PyJwtTokens(key)  # HS256 by default; HS384, HS512
token = tokens.issue("you", timedelta(hours=5))
never = tokens.issue("orders-worker", None)  # no `exp` claim: it never expires
claims = tokens.verify(token)  # TokenClaims(subject, issued_at, expires_at, …)

app.add_middleware(BearerTokenMiddleware, verifier=tokens, protected=["/mcp"])
```

- `PyJwtTokens` signs with HMAC only, and refuses a key shorter than its hash (32 bytes for HS256, 48 for HS384, 64 for HS512), as RFC 7518 asks. `verify` accepts only its own algorithm, so an unsigned (`alg: none`) or differently signed token is refused.
- `verify` raises `InvalidTokenException` for a forged, malformed or expired token, or one without `sub` and `iat`.

#### Tokens from an OpenID Connect provider

A service that trusts a provider such as Keycloak checks each caller's token against the provider's published keys, and gets its own token, for the services it calls, with the client-credentials grant:

```python
import httpx

from pycraftcore.oidc import (
    AccessTokenAuth,
    ClientCredentialsSettings,
    ClientCredentialsTokenProvider,
    JwksTokenVerifier,
    ResourceServerSettings,
)

http = httpx.AsyncClient(timeout=5)
verifier = JwksTokenVerifier.of(
    ResourceServerSettings.of(server.parameters["resource_server"]), http
)
app.add_middleware(
    BearerTokenMiddleware, verifier=verifier, protected=["/v1"], required_role="orders:use"
)

tokens = ClientCredentialsTokenProvider.of(
    ClientCredentialsSettings.of(server.parameters["client"]), http
)
billing = httpx.AsyncClient(base_url="http://billing-api", auth=AccessTokenAuth(tokens))
```

```yaml
# <env>/server/asgi.yml, under the server's parameters
resource_server:
  issuer: ${oc.env:OIDC_ISSUER}
  jwks_url: ${oc.env:OIDC_JWKS_URL}
  audience: ${oc.env:OIDC_AUDIENCE,orders-api}
  required_role: ${oc.env:APP_REQUIRED_ROLE,""}
client:
  token_url: ${oc.env:OIDC_TOKEN_URL}
  client_id: ${oc.env:OIDC_CLIENT_ID}
  client_secret: ${oc.env:OIDC_CLIENT_SECRET}
```

- `JwksTokenVerifier` accepts a token signed by one of the provider's keys (RS256, ES256 or PS256), from `issuer`, for `audience`, not expired, with `sub`, `iat`, `exp`, `iss` and `aud`. It keeps the key set for 10 minutes and reads it again sooner, at most every 30 s, when a token names a key it does not know, so a key rotation needs no restart.
- The claims carry `subject`, `username` (`preferred_username`), `roles` (`realm_access.roles` by default, `roles_claim`) and `groups` (`groups`, `groups_claim`). `claims.principal` is the username, else the subject; `has_role` and `in_group` check one.
- `ClientCredentialsTokenProvider` keeps its token until shortly before it expires, then asks again; `AccessTokenAuth` puts it in each request's `Authorization` header. A provider that cannot be reached raises `TokenRequestException`.

#### The middleware

- `BearerTokenMiddleware` is plain ASGI, so it works with Starlette, FastAPI, Litestar or BlackSheep, with any `TokenVerifier`. A request to a protected path (the path itself or anything under it) without a valid `Authorization: Bearer <token>` gets `401` with `{"detail": …}` and `WWW-Authenticate: Bearer`; with a `required_role` the token lacks, `403`. The other paths pass untouched.
- The claims are left in the request state, `request.state.token_claims` (`TOKEN_CLAIMS_STATE` in `pycraftcore.web.constant`).

### Chat and mail

Two connector types reach people: `chat` (engine `slack`) and `mail` (engine `smtp`). Both clients take a message with a format (`markdown` or `text`) and raise a delivery exception whose `permanent` flag says whether trying again can help.

```yaml
connector:
  slack:                                  smtp:
    name: slack                             name: smtp
    type: chat                              type: mail
    engine: slack                           engine: smtp
    base_url: https://slack.com/api         host: ${oc.env:SMTP_HOST}
    timeout: 10                             port: 587
    auth:                                   sender: orders-api@example.com
      type: token                           security: starttls      # tls or none
      key_name: Authorization               auth:
      key_value: Bearer <bot-token>           type: basic
                                              username: ${oc.env:SMTP_USERNAME}
                                              password: ${oc.env:SMTP_PASSWORD}
```

```python
from pycraftcore.chat import ChatDeliveryException, ChatMessage
from pycraftcore.chat.adapter import SlackChatClient
from pycraftcore.mail import MailMessage
from pycraftcore.mail.adapter import SmtpMailClient

slack = SlackChatClient.of(configuration.connector.chat("slack"))
await slack.post(ChatMessage("#alerts", "Nightly report", "*3 orders* waiting"))

mail = SmtpMailClient.of(configuration.connector.mail("smtp"))
await mail.send(MailMessage(("you@example.com",), "Nightly report", "**3 orders** waiting"))
```

- A Slack target is `#channel-name` or a conversation id; the bot must be invited to the channel. Rate limits and server errors are transient; anything Slack refuses is permanent.
- Markdown mail is sent as text with an HTML alternative; raw HTML in the markdown is escaped. An SMTP code of 500 or more, or refused recipients, is permanent; a 4xx code or a connection failure is transient.

### MCP

`pycraftcore.mcp` says what an MCP client and an MCP server do, without importing an MCP library; `pycraftcore.mcp_sdk` does it with the official SDK. Code that depends on the ports can change library by changing only where it builds them.

```python
from pycraftcore.mcp import ServedTool, ToolCallError
from pycraftcore.mcp_sdk import SdkMcpClient, SdkToolServer, create_app, create_server, mcp_path

client = SdkMcpClient(connector, operation, logger)  # McpClient
tools = await client.list_tools()  # [RemoteTool(name, description, input_schema, output_schema)]
result = await client.call_tool("find", {"limit": 5})  # CallResult; result.text joins its text

server = create_server(name="orders-tools", version="1.0.0")
SdkToolServer(server).add_tool(ServedTool("echo", "Repeat text.", EchoInput, EchoOutput, handler))
app = create_app(api, {mcp_path(connector): server}, connector, routes=[actuator_router(actuator)])
```

- `SdkMcpClient` opens a session per call over the connector's transport (`streamable_http` or `sse`), with the connector's auth, the operation's `headers` and the request id. It retries the connection (3 attempts, 0.5 s doubling to 5 s by default) and raises `McpUnavailableException`, naming the causes, when the server can't be reached.
- A `ServedTool`'s schemas come from its pydantic models; its handler gets the arguments as a dict and raises `ToolCallError` for an error the client should see.
- A tool parameter whose name is not a Python identifier (`from`, `filter-query`) keeps its name in the schema the client sees, and reaches the handler under that name.
- `create_server` makes the SDK's spans skip notifications. `create_app` serves each server at its path (stateless, JSON answers), accepts only the connector's host and `allowed_hosts`, and adds gzip, the request id and your `routes`, `middleware` and `lifespan` (entered after the servers').
- `model_from_schema(name, schema)` keeps enum, const, unions, bounds, patterns (Python's `re`; one it can't compile is skipped), `$ref` and nested objects (as TypedDicts, sent back as given); it never validates more strictly than the schema.

### Events on Kafka

An event is an `Event`: `id`, `type`, `source`, `time` (with a timezone), `data` (a JSON object, read-only) and an optional `subject`. On the wire it is CloudEvents JSON. The broker is a connector and each topic an operation:

```yaml
# <env>/connector/broker.yml
connector:
  kafka:
    name: kafka
    type: broker
    engine: kafka
    servers:
      - ${oc.env:KAFKA_SERVERS}
    client_id: orders-api
    timeout: 10
    auth:
      type: none
```

```yaml
# <env>/operation/topics.yml
operation:
  orders:
    name: orders
    type: topic
    connector: ${connector.kafka}
    topic: orders
    group: billing-worker
    dead_letter_topic: orders.dlq
    max_poll_interval: 300
    retries: 3
    retry_delay: 1.0
```

Write `servers` as a block list: `[${oc.env:…}]` is not valid YAML.

```python
from pycraftcore.messaging import Event, ReceivedEvent
from pycraftcore.messaging.adapter import KafkaEventConsumer, KafkaEventPublisher

publisher = KafkaEventPublisher(config.connector.broker("kafka"), logger)
await publisher.start()
await publisher.publish("orders", Event.new("order.placed", "orders-api", {"id": "o-1"}), key="o-1")


async def handle(received: ReceivedEvent) -> None: ...


consumer = KafkaEventConsumer(config.operation.topic("orders"), logger)
await consumer.run(handle)
```

| Adapter | Does |
|---|---|
| `KafkaEventPublisher` | Waits for every replica (`acks=all`) with an idempotent producer. A `PRODUCER` span is opened per event, and the trace context and request id go in the headers |
| `KafkaEventConsumer` | Commits an offset only after your handler returns. A failing handler is retried `retries` times (`retry_delay` doubling, at most 30 s), then the record goes to `dead_letter_topic` with the reason in its headers, or is dropped with a warning when there is none. A record that isn't an event, or whose content your handler rejects by raising `MalformedEventException`, goes there at once Each event runs in a `CONSUMER` span under the producer's trace, with the request id from the headers |
| `InMemoryEventPublisher`, `InMemoryEventConsumer` | The same ports for tests: `published`, `events(topic)`, `deliver(received)`, `handled`, `failed` |

Delivery is at least once: a handler must accept the same event twice (use `event.id`). Set `max_poll_interval` above the longest a handler may take, or the broker gives its partitions to another consumer. A `basic` auth on the connector is SASL PLAIN.

### Transactional outbox

Publishing after a commit loses the event if the process dies in between; publishing before it announces data that may never exist. The outbox writes the event in the same transaction as the data, and a relay publishes it afterwards:

```text
  use case ──► repository.transaction() ──► INSERT orders + INSERT outbox ──► COMMIT
                                                                   │
  OutboxRelay ◄── claim PENDING rows (FOR UPDATE SKIP LOCKED) ◄────┘
       │
       └──► EventPublisher ──► Kafka ──► row PUBLISHED (or attempts + 1, FAILED at max_attempts)
```

```python
from pycraftcore.outbox import RelaySettings
from pycraftcore.outbox.adapter import PostgresOutbox
from pycraftcore.outbox.service import OutboxRelay

outbox = PostgresOutbox(repository, "orders.outbox")
async with repository.transaction() as transaction:
    await transaction.execute("INSERT INTO orders.orders …")
    await outbox.append(transaction, "orders", event, key=order_id)

relay = OutboxRelay(
    outbox, publisher, logger, RelaySettings(batch_size=100, interval=1.0, max_attempts=10)
)
await relay.run()
```

The table, in your migrations:

```sql
CREATE TABLE orders.outbox (
  id text PRIMARY KEY,
  topic text NOT NULL,
  key text,
  event jsonb NOT NULL,
  status text NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'PUBLISHED', 'FAILED')),
  attempts integer NOT NULL DEFAULT 0,
  last_error text,
  trace_context jsonb NOT NULL DEFAULT '{}',
  created_at timestamptz NOT NULL DEFAULT now(),
  published_at timestamptz
);
CREATE INDEX outbox_pending ON orders.outbox (created_at) WHERE status = 'PENDING';
```

- Events leave in the order they were written. The relay stops a batch at the first failure and waits (`interval` doubling, at most 60 s), so a later event never overtakes an earlier one.
- Several replicas can run the relay: `SKIP LOCKED` gives each row to one of them.
- The trace context is saved with the row, so the published event continues the trace of the request that wrote it.
- `find(OutboxQuery(status=…, topic=…, event_type=…, before=…, limit=…))` and `get(event_id)` show what was sent; `purge(published_before)` deletes published rows.
- `PostgresRepository.transaction()` (the `AsyncTransactionalRepository` port) gives a repository bound to one connection, committed when the block ends and rolled back if it raises.

### A2A agents

```python
from pycraftcore.a2a import A2aMessage
from pycraftcore.a2a.adapter import SdkA2aClient

agent = SdkA2aClient(config.connector.a2a("reporter"), logger)
card = await agent.card()  # A2aCard(name, description, skills)
reply = await agent.send(A2aMessage("inspect the cluster", context_id=…, metadata={…}), on_update)
reply.state, reply.text  # A2aTaskState.COMPLETED, the answer
await agent.close()
```

- `send` streams the task. Every status update reaches `on_update` as an `A2aUpdate` (state, status text and the update's metadata), and the reply holds the final state: the artifacts' text when the task completed, the status message otherwise (for example what an `input_required` task waits for).
- If you stop waiting (the call is cancelled) before the task settles, the client cancels the task on the agent.
- Pass `http_client` to use your own `httpx.AsyncClient`, for example one on `httpx.ASGITransport` in tests.

### Serving an HTTP API

Pick a framework and write your routes with its own features: msgspec Structs and dependency injection with Litestar, pydantic and `Depends` with FastAPI, BlackSheep's binders and services. pycraftcore gives every framework the same toolkit, so what each service would otherwise repeat is done once: the request id, CORS, the API documentation, one base path for everything, `{"detail": …}` errors, the actuator, and server-sent events that stop when the client leaves.

```python
import msgspec
from litestar import get, post
from litestar.params import JSONBody
from litestar.response import Stream

from pycraftcore.web.actuator import Actuator
from pycraftcore.web.schema import ApiSettings
from pycraftcore.web.sse import EVENT_STREAM_MEDIA_TYPE, with_heartbeat
from pycraftcore.web_litestar import actuator_router, create_app, detail_handler, event_stream


class Order(msgspec.Struct):
    reference: str


@post("/v1/orders", status_code=200)
async def place(data: JSONBody[Order]) -> Order:
    return await orders.place(data)


@get("/v1/orders/updates", media_type=EVENT_STREAM_MEDIA_TYPE)
async def updates() -> Stream:
    return event_stream(with_heartbeat(orders.updates(), every=15.0))


api = ApiSettings(
    title="orders-api", version="1.4.0", base_path="/orders-api", docs=True, cors_origins=("*",)
)
actuator = Actuator("orders-api", "1.4.0", "staging", "team@example.com", is_ready=lambda: ready)

app = create_app(
    api,
    routes=[place, updates, actuator_router(actuator)],
    lifespan=boot_and_shutdown,
    exception_handlers={OutOfStock: detail_handler(503)},
    debug=False,
)
```

An actuator can also report what the service depends on: `Actuator(..., dependencies=lambda: {"mongodb": DependencyReport(HealthStatus.DOWN, since, "refused")})` adds a `dependencies` block to `/actuator/health`; without it the answer stays `{"status": "UP"}`.

`pycraftcore.web_starlette` is smaller: `create_app` and `actuator_router` only, for apps built on Starlette itself, such as the MCP SDK's (see [MCP](#mcp)).

Each toolkit — `pycraftcore.web_litestar`, `web_fastapi`, `web_blacksheep` — has the same four functions, with the framework's own types:

| Function | What it gives you |
|---|---|
| `create_app(api, routes=…, lifespan=…, middleware=…, exception_handlers=…, **options)` | The framework's app: your routes under `api.base_path`, `RequestIDMiddleware` first, CORS from `api.cors_origins`, and when `api.docs` is on Swagger UI at `{base_path}/docs` and the schema at `{base_path}/docs/openapi.json` (no documentation otherwise). Every other option (above, `debug`) goes to the framework unchanged and wins over pycraftcore's defaults |
| `actuator_router(actuator)` | `/actuator/health`, `/health/liveness`, `/health/readiness` (503 until `is_ready()` is true) and `/info`, as a native router |
| `event_stream(frames)` | A native `text/event-stream` response with the stream headers. When the client leaves, the stream stops and your generator's `finally` runs |
| `detail_handler(status_code)` | A native exception handler answering `{"detail": "<message>"}` with that status |

- **`routes`** takes what the framework mounts: Litestar route handlers, controllers and routers; FastAPI `APIRouter`s; BlackSheep `Router`s.
- **`lifespan`** is a plain async context manager (start and stop your pools and clients); routes get what it builds through the framework's dependency injection.
- **`base_path`** (empty by default) puts every route under a prefix, the actuator and the documentation included: above, `POST /orders-api/v1/orders`. Use it when a proxy forwards a path prefix without removing it. It starts with `/` and does not end with one, otherwise `ApiSettings` raises `ValueError`.
- **`RootPathMiddleware(app, root_path)`** is for a proxy that strips its prefix: it sets the ASGI `root_path` only on requests whose path carries the prefix, so the documentation's links work behind the proxy while the same app still answers unprefixed calls from inside the network.
- **From the configuration**: a server in `<env>/server/*.yml` gives `ApiSettings(title=server.name, version=…, base_path=server.base_path, docs=server.docs, cors_origins=server.cors_origins)`.
- **Invalid bodies** are answered the framework's way: FastAPI 422, Litestar and BlackSheep 400.

What each framework asks of your routes:

- **Litestar**: declare the body as `data: JSONBody[Model]`, and give event-stream routes `media_type=EVENT_STREAM_MEDIA_TYPE` so the documentation shows it. A POST answers 201 unless you set `status_code`.
- **FastAPI**: give event-stream routes `response_class=EventStreamResponse` (from `pycraftcore.web_fastapi`) so the documentation shows `text/event-stream`.
- **BlackSheep**: document statuses and media types with BlackSheep's `@docs(...)` from `openapi_handler(api)`, and pass that handler to `create_app(openapi=…)`. `event_stream(frames, request)` also takes the request: BlackSheep does not stop a stream when its client leaves, so the stream waits for the client's disconnect and stops itself then, at no cost per frame. `/docs` redirects to `/docs/`. `create_app` returns the app wrapped in `RequestIDMiddleware`, so configure the application through `create_app`'s arguments.

Long silences in an event stream make proxies close the connection. `with_heartbeat` (`pycraftcore.web.sse`) sends an SSE comment (`: heartbeat`) whenever the stream has been quiet for `every` seconds; clients ignore it. It is built on `with_idle_ticks(source, every)` (`pycraftcore.web.streaming`), which yields the source's items plus an `IDLE` marker each time nothing arrived in time. Closing it closes the source, even while it is waiting.

For a framework that does not stop a stream when its client leaves, `cancel_on_disconnect(source, disconnected)` (`pycraftcore.web.streaming`) passes the source's items through until `disconnected()` returns, then ends the stream and closes the source, even while it is waiting for its next item. One watcher task per stream does the waiting, so frames pass through without any extra work. BlackSheep's `event_stream` is built on it.

### Databases

Repositories are built from a database connector and share one interface, `AsyncRepository.execute(statement)`:

```python
from pycraftcore.repository.adapter import SqliteRepositoryFactory, SqliteSettingsMapper

factory = SqliteRepositoryFactory(SqliteSettingsMapper(config.operation.database("users"))())
repository = await factory.connect()
rows = await repository.execute("SELECT id, email FROM users LIMIT 10")
await factory.disconnect()
```

`PostgresRepositoryFactory` / `PostgresSettingsMapper` and `MongoRepositoryFactory` / `MongoSettingsMapper` work the same way, and so will any database added later: a factory, a settings mapper and a repository behind the same `AsyncRepository` port.

A settings mapper takes a database operation: the connection comes from its connector (host, port, credentials, `timeout`, `pool`), the database from the operation. PostgreSQL gives up connecting after `timeout` seconds; MongoDB waits that long to find the server. MongoDB's client keeps its own pool, so `pool` doesn't apply to it.

Every factory has three methods: `connect()` gives the `AsyncRepository`, `connection()` gives the driver's own client, and `disconnect()` closes both. Use `connection()` to hand the database to a library that brings its own code, such as LangGraph's checkpointers (`MongoClient`, an aiosqlite connection).

#### MongoDB TTL indexes

A TTL index makes MongoDB delete each document a set time after the date in one of its fields. MongoDB refuses to create the same index again with another expiry, so a changed retention would otherwise mean dropping the index by hand. `MongoTtlIndex` takes the field and the expiry, and `ensure(collection)` makes the collection match:

```python
from pycraftcore.repository.adapter import MongoTtlIndex, TtlIndexChange

client = await factory.connection()  # a MongoRepositoryFactory
change = await MongoTtlIndex("created_at", 604800).ensure(client["app"]["events"])
```

| The collection has | `ensure` | Returns |
|---|---|---|
| no single-field index on the field | creates it, with the expiry | `TtlIndexChange.CREATED` |
| one with the same expiry | does nothing | `TtlIndexChange.UNCHANGED` |
| one with another expiry, or none (a plain index) | changes it in place with `collMod`: no rebuild, the documents stay | `TtlIndexChange.UPDATED` |

- Run it before a library that creates its own TTL index (LangGraph's `MongoDBSaver` with `ttl`): the library then finds the index as it wants it and leaves it alone.
- Changing an index needs the `collMod` action (the `dbAdmin` role, or root); creating one needs `createIndex` (`readWrite`).
- The expiry is checked when the object is built: 0 to 2147483647 seconds, as MongoDB accepts.
- A compound index that starts with the field isn't a TTL index, so it's not taken for one.

#### SQLAlchemy

For a library that asks for a SQLAlchemy engine, `SqlAlchemyRepositoryFactory` manages one: it builds it once, checks it answers, and disposes of it. How the engine is built is injected, as an engine builder made from the existing PostgreSQL or SQLite settings, so the factory never knows which database it's on:

```python
from pycraftcore.repository.adapter import (
    PostgresEngineBuilder,
    PostgresSettingsMapper,
    SqlAlchemyRepositoryFactory,
    SqliteEngineBuilder,
    SqliteSettingsMapper,
)

postgres = PostgresEngineBuilder(PostgresSettingsMapper(config.operation.database("tasks"))())
sqlite = SqliteEngineBuilder(SqliteSettingsMapper(config.operation.database("tasks_fallback"))())

factory = SqlAlchemyRepositoryFactory(postgres)  # or sqlite: same factory
await factory.ping()  # raises when the database can't be reached
engine = await factory.connection()  # an AsyncEngine, for the library
await factory.disconnect()  # disposes the engine
```

| Builder | Settings | Engine |
|---|---|---|
| `PostgresEngineBuilder` | `PostgresConnector` | `postgresql+psycopg`, a pool of `pool.max` connections checked before use (`pool_pre_ping`), so a database restart doesn't leave dead connections, and the connector's `timeout` as connect timeout |
| `SqliteEngineBuilder` | `SqliteConnector` | `sqlite+aiosqlite` on the file `SqliteDatabaseFile` prepares (`<connector host>/<operation database>.db`, folder created); every connection it opens gets the same PRAGMAs as `SqliteRepositoryFactory` (WAL, a 5-second busy timeout, `synchronous=NORMAL`) |

- Both builders use the drivers the other adapters use, so there's no other driver to install.
- Another database is another class with a `build() -> AsyncEngine` method (the `SqlAlchemyEngineBuilder` protocol); the factory doesn't change.
- `connect()` also gives an `AsyncRepository`. Its `execute(query, parameters)` takes the driver's own placeholders, as the other SQL adapters do: `%s` for PostgreSQL, `?` for SQLite. Each call runs in its own transaction.
- The factory builds the engine and nothing else: tables belong to the code that owns them, through its own models or migrations.

### Database migrations

A directory of numbered SQL files, each with an up part:

```sql
-- migrate:up
CREATE SCHEMA orders;
CREATE TABLE orders.item (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, name text NOT NULL);

-- migrate:down
DROP SCHEMA orders CASCADE;
```

```bash
DATABASE_URL=postgresql://orders:<password>@<host>:5432/orders uv run pycraftcore-migrate migrations
```

- Files run in name order, each once and in its own transaction. A file's version is its name up to the first `_` (`002_add_index.sql` is `002`), and two files may not share one. The applied versions are kept in `public.schema_migrations`, an advisory lock keeps two runs from overlapping, and the command answers `applied 002, 003` or `the database is up to date`.
- A failing file stops the run with `migration failed: <reason>`, and the exit status is not 0, so a deployment job fails visibly.
- The command needs only the `migration` extra, so a migration job can run from the service's own image.

### Read-only SQL

```python
from pycraftcore.query_language.adapter import SqlHandlerFactory

statement = SqlHandlerFactory()("SELECT * FROM users", dialect="sqlite").transpile()
```

`transpile()` raises when the statement writes, deletes or changes the schema, so only reads reach the database.

### Running untrusted Python

```python
from pycraftcore.runtime.adapter import PythonSafeCodeFactory
from pycraftcore.runtime.schema import CodeResult, SafeCodeSettings

factory = PythonSafeCodeFactory(settings=SafeCodeSettings(code_timeout=30, max_memory_mb=256))
output = await factory(code="import math\nresult = math.sqrt(2)").execute()
print(CodeResult.from_stdout(output.stdout).value)  # 1.4142135623730951
```

- The code runs in its own process; only the modules in `PYTHON_ALLOWLIST` can be imported (pandas, numpy, matplotlib, datetime…).
- `working_directory` in `SafeCodeSettings` confines file access to one folder.
- `inputs` hands the code named values, decoded from JSON: `factory(code="result = rows[0]", inputs={"rows": rows})`. Names must be public Python identifiers.
- With a `HostBridgeServer`, the code can call functions of your service as if they were local — for example, a tool service can let sandboxed code call its other tools.
- When the code fails, `output.stderr` holds its traceback, limited to the code's own lines: each frame with its line number and source line, then the error. Internal frames (the sandbox runner, the libraries it calls) are left out. Whatever the code printed before failing stays in `output.stdout`.

  ```text
  Traceback (most recent call last):
    File "<sandbox>", line 3, in <module>
      value = rows[5]
              ~~~~^^^
  IndexError: list index out of range
  ```

---

## Working on pycraftcore

### How a module is organised

Every package follows the same shape, so a new backend is a new adapter, never a change for the services that use the port:

```text
  pycraftcore/<module>/
  ├── port/            Protocols the services depend on (AsyncRepository, Code, Logger…)
  ├── adapter/         Implementations (SqliteRepository, PythonSafeCode, StandardLogger…)
  ├── configuration/   Pydantic settings objects (RetrySettings, CircuitBreakerSettings…)
  ├── schema/          Data passed across the port (CodeResult, SafeCodeSettings…)
  └── enum/            Fixed choices (ConnectorType, HttpMethod…)
```

Not every module needs every folder: add a folder when it has something to hold.

### Design rules

- Services import the **port** and receive an adapter; they never construct a third-party client themselves.
- Adapters are thin: they translate between the port and the library, and keep library types out of the port.
- Configuration models are plain dataclasses that check their own rules in `__post_init__`; the loader's schema parses the YAML into them and refuses unknown keys; an import-linter contract keeps pydantic out of the models. Nothing reads environment variables except the configuration loader.
- Every public module is typed: `ty` runs in strict mode.

### Adding a module or an adapter

1. Define the protocol in `<module>/port/`.
2. Implement it in `<module>/adapter/`, with its settings in `configuration/` and the data it exchanges in `schema/`.
3. Export the public names from the package's `__init__.py`.
4. Declare its third-party packages as an extra named after the module in `[project.optional-dependencies]` (pull in other modules with `pycraftcore[<module>]`). Then add it to `all`, to the [Install](#install) table, and to the `extras` matrix in `.github/workflows/ci.yml`, which installs each extra alone and imports every module of its package. When an adapter gets an extra of its own inside another module's package (like `runtime-remote`'s `runtime.adapter.remote`), give it its own entry and list that adapter under `skip` in the module's entries.
5. Add tests under `tests/<module>/`, and the module to [What's inside](#whats-inside) — with a short example under Using pycraftcore if services will use it directly.

### Adding a web framework

1. Create `pycraftcore/web_<name>/` with the modules the other toolkits have, using the framework's own types: `app_factory.create_app`, `actuator_router`, `event_stream` and `detail_handler`. `create_app` puts the routes under `api.base_path`, adds `RequestIDMiddleware`, CORS and the documentation from `ApiSettings`, runs the `lifespan`, and passes every other option to the framework.
2. Add the extra `web_<name> = ["<framework>", "pycraftcore[web]"]`, then add it to `all`, to the [Install](#install) table and to the CI `extras` matrix.
3. Write the test orders app in the framework's own style in `tests/web/apps/<name>_orders.py` (start from one of the others) and add it to `EVERY_TOOLKIT` in `tests/web/apps/__init__.py`. The shared tests then check it like the others: routes and bodies, request id, statuses, errors, event streams and client disconnect, CORS, base path, documentation, actuator and lifespan.

### Tests and checks

```bash
make install_dev    # uv sync --group dev --all-extras
make check          # ruff + import contracts + ty + pytest
make imports        # uv run lint-imports .importlinter, contracts in .importlinter: ports and schemas never import adapters, configuration models stay plain
make test
make lint / make fix / make format / make typecheck
uv run pytest --cov=pycraftcore --cov-report=term-missing   # coverage per module
```

Pre-commit runs the test suite before every commit and push:

```bash
uv run pre-commit install --hook-type pre-commit --hook-type pre-push
```

### Releasing

Every push and pull request runs the checks; only a tag publishes, and its form decides where:

```text
 feature/…  ──PR──►  develop  ──PR──►  main
                        │                │
           tag vX.Y.Z-snapshot.N    tag vX.Y.Z
                        ▼                ▼
                    TestPyPI           PyPI
```

| Event | CI (`.github/workflows/ci.yml`) | Publishes |
|---|---|---|
| Pull request or push to `develop` or `main` | checks, each extra installed alone | nothing |
| Tag `vX.Y.Z-snapshot.N` on `develop` | the same, then build and publish | `X.Y.Z.devN` on TestPyPI |
| Tag `vX.Y.Z` on `main` | the same, then build and publish | `X.Y.Z` on PyPI |
| Any other tag, or a tag on the wrong branch | the version job fails | nothing |

- Publishing uses trusted publishing (the `pypi` and `testpypi` environments): no token is stored in the repository.
- PyPI and TestPyPI refuse a version they already have, so a tag name is used once.

Release it:

1. Bump `version` in `pyproject.toml` on `develop`, then merge `develop` into `main`; CI is green.
2. Tag `main`:

   ```bash
   git fetch origin && git tag v5.1.0 origin/main && git push origin v5.1.0
   ```

3. In the services that need the change, raise the minimum version (`pycraftcore[<extras>]>=5.1.0`), then:

   ```bash
   uv lock --upgrade-package pycraftcore --refresh-package pycraftcore
   ```

`make publish_dev` and `make publish` publish a local `make build` by hand, with `TEST_PYPI_TOKEN` or `RELEASE_PYPI_TOKEN`.

To work on pycraftcore and a service at the same time, point the service at your checkout with an editable path dependency in its `pyproject.toml`: `pycraftcore = { path = "../pycraftcore", editable = true }` under `[tool.uv.sources]`.
