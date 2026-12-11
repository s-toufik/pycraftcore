import asyncio

import httpx
from a2a.client import A2ACardResolver, ClientConfig, create_client
from a2a.helpers import new_text_message
from a2a.types.a2a_pb2 import AgentCard, Message, Role

from pycraftcore.a2a.adapter.sdk_task_follower import SdkTaskFollower
from pycraftcore.a2a.port.a2a_client import A2aUpdateListener
from pycraftcore.a2a.schema.a2a_card import A2aCard, A2aSkill
from pycraftcore.a2a.schema.a2a_message import A2aMessage
from pycraftcore.a2a.schema.a2a_reply import A2aReply
from pycraftcore.application_configuration.model import A2aConnector
from pycraftcore.logger.port import Logger


class SdkA2aClient:
    def __init__(
        self,
        connector: A2aConnector,
        logger: Logger,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        if not connector.base_url.strip():
            raise ValueError(f"A2A connector {connector.name!r} needs a base_url")
        self._connector = connector
        self._logger = logger
        self._http: httpx.AsyncClient | None = http_client
        self._agent_card: AgentCard | None = None
        self._releases: set[asyncio.Task[None]] = set()

    @property
    def name(self) -> str:
        return self._connector.name

    async def card(self) -> A2aCard:
        card = await self._fetch_card()
        if card.name != self._connector.name:
            self._logger.warning(
                f"Agent '{self._connector.name}' calls itself '{card.name}' in its card"
            )
        return A2aCard(
            name=card.name,
            description=card.description,
            skills=tuple(
                A2aSkill(
                    id=skill.id,
                    name=skill.name,
                    description=skill.description,
                    tags=tuple(skill.tags),
                    examples=tuple(skill.examples),
                )
                for skill in card.skills
            ),
        )

    async def send(
        self, message: A2aMessage, on_update: A2aUpdateListener | None = None
    ) -> A2aReply:
        card: AgentCard = self._agent_card or await self._fetch_card()
        config = ClientConfig(httpx_client=self._http_client(), streaming=True)
        task = SdkTaskFollower(
            await create_client(card, client_config=config), self._connector.name, self._logger
        )
        following = asyncio.create_task(task.follow(_sdk_message(message), on_update))
        try:
            await asyncio.wait({following})
        finally:
            if not task.settled:
                await self._release(task, following)
        return following.result()

    async def close(self) -> None:
        if self._releases:
            await asyncio.wait(self._releases)
        if self._http is not None:
            await self._http.aclose()
            self._http = None

    async def _fetch_card(self) -> AgentCard:
        resolver = A2ACardResolver(self._http_client(), self._connector.base_url.rstrip("/"))
        self._agent_card = await resolver.get_agent_card()
        return self._agent_card

    async def _release(self, task: SdkTaskFollower, following: asyncio.Task[A2aReply]) -> None:
        releasing = asyncio.create_task(task.release(following))
        self._releases.add(releasing)
        releasing.add_done_callback(self._releases.discard)
        await asyncio.wait({releasing})

    def _http_client(self) -> httpx.AsyncClient:
        if self._http is None:
            self._http = httpx.AsyncClient(timeout=float(self._connector.timeout))
        return self._http


def _sdk_message(message: A2aMessage) -> Message:
    sdk_message = new_text_message(message.text, role=Role.ROLE_USER)
    if message.context_id is not None:
        sdk_message.context_id = message.context_id
    if message.metadata:
        sdk_message.metadata.update(dict(message.metadata))
    return sdk_message
