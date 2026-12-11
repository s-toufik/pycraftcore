from collections import deque
from collections.abc import Iterable
from dataclasses import dataclass

from pycraftcore.dag.exception.cycle_exception import CycleException
from pycraftcore.dag.schema.edge import Edge


@dataclass(frozen=True, slots=True)
class Dag:
    nodes: tuple[str, ...]
    edges: tuple[Edge, ...] = ()

    def __post_init__(self) -> None:
        if len(set(self.nodes)) != len(self.nodes):
            raise ValueError("A node appears twice")
        known = set(self.nodes)
        for edge in self.edges:
            if edge.source not in known or edge.target not in known:
                raise ValueError(f"The edge {edge.source} → {edge.target} joins unknown nodes")

    @classmethod
    def of(cls, nodes: Iterable[str], edges: Iterable[Edge] = ()) -> Dag:
        return cls(tuple(nodes), tuple(edges))

    @property
    def roots(self) -> tuple[str, ...]:
        fed = {edge.target for edge in self.edges}
        return tuple(node for node in self.nodes if node not in fed)

    def incoming(self, node: str) -> tuple[Edge, ...]:
        return tuple(edge for edge in self.edges if edge.target == node)

    def outgoing(self, node: str, port: str | None = None) -> tuple[Edge, ...]:
        return tuple(
            edge
            for edge in self.edges
            if edge.source == node and (port is None or edge.port == port)
        )

    def upstream(self, node: str) -> tuple[str, ...]:
        return tuple(dict.fromkeys(edge.source for edge in self.incoming(node)))

    def downstream(self, node: str, port: str | None = None) -> tuple[str, ...]:
        return tuple(dict.fromkeys(edge.target for edge in self.outgoing(node, port)))

    def order(self) -> tuple[str, ...]:
        waiting = {node: len(self.upstream(node)) for node in self.nodes}
        ready = deque(node for node in self.nodes if waiting[node] == 0)
        ordered: list[str] = []
        while ready:
            node = ready.popleft()
            ordered.append(node)
            for target in self.downstream(node):
                waiting[target] -= 1
                if waiting[target] == 0:
                    ready.append(target)
        if len(ordered) != len(self.nodes):
            raise CycleException(tuple(node for node in self.nodes if node not in ordered))
        return tuple(ordered)

    @property
    def acyclic(self) -> bool:
        try:
            self.order()
        except CycleException:
            return False
        return True

    def reachable(self, starts: Iterable[str]) -> frozenset[str]:
        seen: set[str] = set()
        queue = deque(node for node in starts if node in self.nodes)
        while queue:
            node = queue.popleft()
            if node in seen:
                continue
            seen.add(node)
            queue.extend(self.downstream(node))
        return frozenset(seen)
