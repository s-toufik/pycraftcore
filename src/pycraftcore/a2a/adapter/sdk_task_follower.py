import asyncio
from dataclasses import dataclass, field
from typing import Any

from a2a.client import Client
from a2a.types.a2a_pb2 import (
    CancelTaskRequest,
    Message,
    SendMessageRequest,
    StreamResponse,
    Task,
    TaskState,
)
from google.protobuf import json_format

from pycraftcore.a2a.constant.a2a_client import RELEASE_TIMEOUT_SECONDS
from pycraftcore.a2a.port.a2a_client import A2aUpdateListener
from pycraftcore.a2a.schema.a2a_reply import A2aReply
from pycraftcore.a2a.schema.a2a_task_state import A2aTaskState
from pycraftcore.a2a.schema.a2a_update import A2aUpdate
from pycraftcore.logger.port import Logger

STATES: dict[int, A2aTaskState] = {
    TaskState.TASK_STATE_SUBMITTED: A2aTaskState.SUBMITTED,
    TaskState.TASK_STATE_WORKING: A2aTaskState.WORKING,
    TaskState.TASK_STATE_INPUT_REQUIRED: A2aTaskState.INPUT_REQUIRED,
    TaskState.TASK_STATE_AUTH_REQUIRED: A2aTaskState.AUTH_REQUIRED,
    TaskState.TASK_STATE_COMPLETED: A2aTaskState.COMPLETED,
    TaskState.TASK_STATE_CANCELED: A2aTaskState.CANCELED,
    TaskState.TASK_STATE_FAILED: A2aTaskState.FAILED,
    TaskState.TASK_STATE_REJECTED: A2aTaskState.REJECTED,
}


def task_state(value: int) -> A2aTaskState:
    return STATES.get(value, A2aTaskState.UNKNOWN)


class SdkTaskFollower:
    def __init__(self, client: Client, agent: str, logger: Logger) -> None:
        self._client = client
        self._agent = agent
        self._logger = logger
        self._reading = TaskReading()
        self._identified: asyncio.Future[str] = asyncio.get_running_loop().create_future()

    @property
    def settled(self) -> bool:
        return self._reading.state.settled

    async def follow(self, message: Message, on_update: A2aUpdateListener | None) -> A2aReply:
        async for response in self._client.send_message(SendMessageRequest(message=message)):
            update: A2aUpdate | None = self._reading.read(response)
            if self._reading.task_id and not self._identified.done():
                self._identified.set_result(self._reading.task_id)
            if update is not None and on_update is not None:
                await on_update(update)
        return self._reading.reply()

    async def release(self, following: asyncio.Task[A2aReply]) -> None:
        task_id: str = await self._task_id(following)
        following.cancel()
        if task_id and not self.settled:
            await self._cancel(task_id)

    async def _task_id(self, following: asyncio.Task[A2aReply]) -> str:
        done, _ = await asyncio.wait(
            {self._identified, following},
            timeout=RELEASE_TIMEOUT_SECONDS,
            return_when=asyncio.FIRST_COMPLETED,
        )
        if not done:
            self._logger.warning(
                f"Agent '{self._agent}' named no task within {RELEASE_TIMEOUT_SECONDS:g}s,"
                " so none was cancelled"
            )
        return self._reading.task_id

    async def _cancel(self, task_id: str) -> None:
        try:
            async with asyncio.timeout(RELEASE_TIMEOUT_SECONDS):
                await self._client.cancel_task(CancelTaskRequest(id=task_id))
        except Exception as exception:
            self._logger.warning(f"Agent '{self._agent}' kept task {task_id}: {exception}")
        else:
            self._logger.info(f"Agent '{self._agent}' cancelled task {task_id}")


@dataclass
class TaskReading:
    task_id: str = ""
    state: A2aTaskState = A2aTaskState.UNKNOWN
    answer: list[str] = field(default_factory=list)
    status: list[str] = field(default_factory=list)

    def read(self, response: StreamResponse) -> A2aUpdate | None:
        if response.HasField("task"):
            self._take_task(response.task)
        elif response.HasField("artifact_update"):
            update = response.artifact_update
            self.task_id = self.task_id or update.task_id
            if not update.append:
                self.answer.clear()
            self.answer.extend(part.text for part in update.artifact.parts)
        elif response.HasField("status_update"):
            update = response.status_update
            self.task_id = self.task_id or update.task_id
            self.state = task_state(update.status.state)
            if update.status.HasField("message"):
                self.status = [part.text for part in update.status.message.parts]
            return A2aUpdate(
                task_id=self.task_id,
                state=self.state,
                status=tuple(self.status),
                metadata=_metadata(update.metadata),
            )
        return None

    def reply(self) -> A2aReply:
        return A2aReply(
            task_id=self.task_id,
            state=self.state,
            answer=tuple(self.answer),
            status=tuple(self.status),
        )

    def _take_task(self, task: Task) -> None:
        self.task_id = task.id
        self.state = task_state(task.status.state)
        if task.artifacts:
            self.answer = [part.text for artifact in task.artifacts for part in artifact.parts]
        if task.status.HasField("message"):
            self.status = [part.text for part in task.status.message.parts]


def _metadata(metadata: Any) -> dict[str, Any]:
    return json_format.MessageToDict(metadata) if metadata else {}
