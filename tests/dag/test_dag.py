import pytest

from pycraftcore.dag import CycleException, Dag, Edge

DAG = Dag.of(
    ["start", "check", "yes", "no", "end"],
    [
        Edge("start", "check"),
        Edge("check", "yes", "true"),
        Edge("check", "no", "false"),
        Edge("yes", "end"),
        Edge("no", "end"),
    ],
)


def test_a_dag_knows_its_roots_and_neighbours() -> None:
    assert DAG.roots == ("start",)
    assert DAG.upstream("end") == ("yes", "no")
    assert DAG.downstream("check") == ("yes", "no")
    assert DAG.downstream("check", "true") == ("yes",)


def test_a_dag_is_ordered_upstream_first() -> None:
    assert DAG.order() == ("start", "check", "yes", "no", "end")
    assert DAG.acyclic


def test_reachable_nodes_follow_the_edges() -> None:
    assert DAG.reachable(["yes"]) == frozenset({"yes", "end"})


def test_a_cycle_is_named() -> None:
    looped = Dag.of(["a", "b", "c"], [Edge("a", "b"), Edge("b", "c"), Edge("c", "b")])

    with pytest.raises(CycleException) as caught:
        looped.order()
    assert caught.value.nodes == ("b", "c")
    assert not looped.acyclic


def test_an_edge_to_an_unknown_node_is_refused() -> None:
    with pytest.raises(ValueError, match="unknown"):
        Dag.of(["a"], [Edge("a", "b")])


def test_a_node_appears_once() -> None:
    with pytest.raises(ValueError, match="twice"):
        Dag.of(["a", "a"])
