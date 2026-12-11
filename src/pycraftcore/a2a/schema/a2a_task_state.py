from enum import StrEnum


class A2aTaskState(StrEnum):
    UNKNOWN = "unknown"
    SUBMITTED = "submitted"
    WORKING = "working"
    INPUT_REQUIRED = "input_required"
    AUTH_REQUIRED = "auth_required"
    COMPLETED = "completed"
    CANCELED = "canceled"
    FAILED = "failed"
    REJECTED = "rejected"

    @property
    def settled(self) -> bool:
        return self in SETTLED_STATES


SETTLED_STATES: frozenset[A2aTaskState] = frozenset(
    {
        A2aTaskState.COMPLETED,
        A2aTaskState.INPUT_REQUIRED,
        A2aTaskState.REJECTED,
        A2aTaskState.FAILED,
        A2aTaskState.CANCELED,
    }
)
