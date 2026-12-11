class CycleException(ValueError):
    def __init__(self, nodes: tuple[str, ...]) -> None:
        super().__init__(f"These nodes form a cycle: {', '.join(nodes)}")
        self.nodes = nodes
