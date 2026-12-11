import httpx
from a2a.helpers import new_task_from_user_message
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore, TaskUpdater
from a2a.types.a2a_pb2 import (
    AgentCapabilities,
    AgentCard,
    AgentInterface,
    AgentSkill,
    Part,
    TaskState,
)
from starlette.applications import Starlette

from pycraftcore.application_configuration.enum.connector_type import ConnectorType
from pycraftcore.application_configuration.model import A2aConnector
from pycraftcore.authentication.model.no_auth import NoAuth

BASE_URL = "http://agent"
RPC_PATH = "/a2a"


def card(name: str = "reporter") -> AgentCard:
    return AgentCard(
        name=name,
        description="writes reports",
        version="1.0.0",
        supported_interfaces=[
            AgentInterface(
                url=f"{BASE_URL}{RPC_PATH}", protocol_binding="JSONRPC", protocol_version="1.0"
            )
        ],
        capabilities=AgentCapabilities(streaming=True),
        default_input_modes=["text/plain"],
        default_output_modes=["text/plain"],
        skills=[
            AgentSkill(
                id="report",
                name="Report",
                description="inspects and reports",
                tags=["ops"],
                examples=["inspect the cluster"],
            )
        ],
    )


class EchoExecutor(AgentExecutor):
    def __init__(self) -> None:
        self.metadata: list[dict] = []

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        message = context.message
        assert message is not None
        self.metadata.append(dict(message.metadata))
        task = context.current_task or new_task_from_user_message(message)
        await event_queue.enqueue_event(task)
        updater = TaskUpdater(event_queue, task.id, task.context_id)
        await updater.update_status(TaskState.TASK_STATE_WORKING, metadata={"step": "reading"})
        text = "".join(part.text for part in message.parts)
        await updater.add_artifact([Part(text=f"echo: {text}")])
        await updater.complete()

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None: ...


def agent_app(executor: AgentExecutor, agent_card: AgentCard | None = None) -> Starlette:
    served = agent_card or card()
    handler = DefaultRequestHandler(
        agent_executor=executor, task_store=InMemoryTaskStore(), agent_card=served
    )
    return Starlette(
        routes=[
            *create_agent_card_routes(served),
            *create_jsonrpc_routes(handler, rpc_url=RPC_PATH),
        ]
    )


def http_client(app: Starlette) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=BASE_URL)


def connector(name: str = "reporter", base_url: str = BASE_URL) -> A2aConnector:
    return A2aConnector(
        name=name, type=ConnectorType.a2a, auth=NoAuth(), base_url=base_url, timeout=5
    )
