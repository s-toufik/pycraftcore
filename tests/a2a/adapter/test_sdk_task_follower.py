import asyncio

import pytest
from a2a.types.a2a_pb2 import (
    Artifact,
    Message,
    Part,
    StreamResponse,
    Task,
    TaskArtifactUpdateEvent,
    TaskState,
    TaskStatus,
    TaskStatusUpdateEvent,
)
from google.protobuf.struct_pb2 import Struct

from pycraftcore.a2a.adapter.sdk_task_follower import SdkTaskFollower, TaskReading, task_state
from pycraftcore.a2a.schema import A2aTaskState, A2aUpdate
from tests.messaging.adapter.kafka_fakes import RecordingLogger


def _status(state: int, text: str = "", metadata: dict | None = None) -> StreamResponse:
    status = TaskStatus(state=state)
    if text:
        status.message.CopyFrom(Message(parts=[Part(text=text)]))
    extra = Struct()
    extra.update(metadata or {})
    return StreamResponse(
        status_update=TaskStatusUpdateEvent(task_id="t-1", status=status, metadata=extra)
    )


def _artifact(text: str, append: bool = False) -> StreamResponse:
    return StreamResponse(
        artifact_update=TaskArtifactUpdateEvent(
            task_id="t-1", artifact=Artifact(parts=[Part(text=text)]), append=append
        )
    )


def test_a_completed_task_answers_with_its_artifacts() -> None:
    reading = TaskReading()

    reading.read(
        StreamResponse(task=Task(id="t-1", status=TaskStatus(state=TaskState.TASK_STATE_SUBMITTED)))
    )
    reading.read(_artifact("draft"))
    reading.read(_artifact("final"))
    reading.read(_artifact(" report", append=True))
    reading.read(_status(TaskState.TASK_STATE_COMPLETED))

    reply = reading.reply()
    assert (reply.task_id, reply.state, reply.text) == (
        "t-1",
        A2aTaskState.COMPLETED,
        "final\n report",
    )


def test_a_status_update_carries_its_message_and_metadata() -> None:
    reading = TaskReading()

    update = reading.read(_status(TaskState.TASK_STATE_WORKING, "reading logs", {"step": 2}))

    assert update is not None
    assert (update.task_id, update.state) == ("t-1", A2aTaskState.WORKING)
    assert update.status == ("reading logs",)
    assert update.metadata == {"step": 2.0}


def test_a_task_waiting_for_input_says_what_it_waits_for() -> None:
    reading = TaskReading()

    reading.read(_status(TaskState.TASK_STATE_INPUT_REQUIRED, "approve the plan?"))

    reply = reading.reply()
    assert reply.settled
    assert reply.text == "approve the plan?"


def test_an_unknown_state_is_unknown() -> None:
    assert task_state(99) is A2aTaskState.UNKNOWN
    assert not A2aTaskState.UNKNOWN.settled


class FakeClient:
    def __init__(self, responses: list[StreamResponse], hang: bool = False) -> None:
        self._responses = responses
        self._hang = hang
        self.cancelled: list[str] = []

    async def send_message(self, request):
        for response in self._responses:
            yield response
        if self._hang:
            await asyncio.Event().wait()

    async def cancel_task(self, request) -> None:
        self.cancelled.append(request.id)


def _working_task() -> StreamResponse:
    return StreamResponse(
        task=Task(id="t-9", status=TaskStatus(state=TaskState.TASK_STATE_WORKING))
    )


@pytest.mark.asyncio
async def test_following_reports_every_status_update_and_settles_with_the_reply() -> None:
    client = FakeClient(
        [_working_task(), _artifact("done"), _status(TaskState.TASK_STATE_COMPLETED)]
    )
    follower = SdkTaskFollower(client, "reporter", RecordingLogger())
    updates: list[A2aUpdate] = []

    async def listen(update: A2aUpdate) -> None:
        updates.append(update)

    reply = await follower.follow(Message(), listen)

    assert (reply.state, reply.text) == (A2aTaskState.COMPLETED, "done")
    assert [update.state for update in updates] == [A2aTaskState.COMPLETED]
    assert follower.settled


@pytest.mark.asyncio
async def test_releasing_an_unsettled_task_cancels_it_on_the_agent() -> None:
    client = FakeClient([_working_task()], hang=True)
    logger = RecordingLogger()
    follower = SdkTaskFollower(client, "reporter", logger)
    following = asyncio.create_task(follower.follow(Message(), None))
    await asyncio.sleep(0)

    await follower.release(following)

    assert client.cancelled == ["t-9"]
    with pytest.raises(asyncio.CancelledError):
        await following
    assert ("info", "Agent 'reporter' cancelled task t-9") in logger.lines


@pytest.mark.asyncio
async def test_a_settled_task_is_not_cancelled() -> None:
    client = FakeClient([_working_task(), _status(TaskState.TASK_STATE_COMPLETED)], hang=True)
    follower = SdkTaskFollower(client, "reporter", RecordingLogger())
    following = asyncio.create_task(follower.follow(Message(), None))
    await asyncio.sleep(0)

    await follower.release(following)

    assert client.cancelled == []
