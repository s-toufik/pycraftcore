from collections.abc import Mapping

from opentelemetry import context, propagate


def current_trace_context() -> dict[str, str]:
    carrier: dict[str, str] = {}
    propagate.inject(carrier)
    return carrier


def trace_context_of(carrier: Mapping[str, str]) -> context.Context:
    return propagate.extract(dict(carrier))
