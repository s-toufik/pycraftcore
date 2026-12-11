from dataclasses import dataclass

from pycraftcore.a2a.schema.a2a_task_state import A2aTaskState


@dataclass(frozen=True, slots=True)
class A2aReply:
    task_id: str
    state: A2aTaskState
    answer: tuple[str, ...] = ()
    status: tuple[str, ...] = ()

    @property
    def settled(self) -> bool:
        return self.state.settled

    @property
    def text(self) -> str:
        if self.state is A2aTaskState.COMPLETED and self.answer:
            return "\n".join(self.answer)
        return "\n".join(self.status)
