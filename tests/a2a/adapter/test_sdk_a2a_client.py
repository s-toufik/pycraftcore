import pytest

from pycraftcore.a2a.adapter import SdkA2aClient
from pycraftcore.a2a.schema import A2aMessage, A2aTaskState, A2aUpdate
from tests.a2a.adapter.a2a_agent import (
    EchoExecutor,
    agent_app,
    card,
    connector,
    http_client,
)
from tests.messaging.adapter.kafka_fakes import RecordingLogger

pytestmark = pytest.mark.asyncio


async def test_the_card_describes_the_agent_and_its_skills() -> None:
    client = SdkA2aClient(connector(), RecordingLogger(), http_client(agent_app(EchoExecutor())))

    described = await client.card()

    assert (described.name, described.description) == ("reporter", "writes reports")
    [skill] = described.skills
    assert (skill.id, skill.tags, skill.examples) == ("report", ("ops",), ("inspect the cluster",))
    await client.close()


async def test_a_card_under_another_name_is_reported() -> None:
    logger = RecordingLogger()
    app = agent_app(EchoExecutor(), card("writer"))
    client = SdkA2aClient(connector(), logger, http_client(app))

    await client.card()

    assert ("warning", "Agent 'reporter' calls itself 'writer' in its card") in logger.lines
    await client.close()


async def test_a_message_is_answered_and_its_updates_arrive_on_the_way() -> None:
    executor = EchoExecutor()
    client = SdkA2aClient(connector(), RecordingLogger(), http_client(agent_app(executor)))
    updates: list[A2aUpdate] = []

    async def listen(update: A2aUpdate) -> None:
        updates.append(update)

    reply = await client.send(
        A2aMessage("inspect", context_id="ctx-1", metadata={"auto": True}), listen
    )

    assert reply.state is A2aTaskState.COMPLETED
    assert reply.text == "echo: inspect"
    assert reply.task_id
    assert executor.metadata == [{"auto": True}]
    assert updates[0].state is A2aTaskState.WORKING
    assert updates[0].metadata == {"step": "reading"}
    await client.close()


async def test_a_connector_without_a_url_is_refused() -> None:
    with pytest.raises(ValueError, match="needs a base_url"):
        SdkA2aClient(connector(base_url=" "), RecordingLogger())
