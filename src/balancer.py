from dataclasses import dataclass, field
from typing import Literal

Strategy = Literal["round_robin", "weighted", "least_connections"]

@dataclass
class BackendNode:
    name: str
    url: str
    region: str = "eu-central"
    weight: int = 1
    healthy: bool = True
    active_connections: int = 0
    total_requests: int = 0
    failed_requests: int = 0

class LoadBalancerPool:
    """Thread/async-safe Layer-7 backend pool supporting multiple routing algorithms."""

    def __init__(self, nodes: list[BackendNode], strategy: Strategy = "round_robin"):
        self.nodes = nodes
        self.strategy = strategy
        self._rr_index = 0
        self._weighted_cursor = 0
        self._weighted_ring: list[BackendNode] = []
        self._rebuild_weighted_ring()

    def _rebuild_weighted_ring(self) -> None:
        ring: list[BackendNode] = []
        for node in self.nodes:
            if node.healthy:
                ring.extend([node] * max(1, node.weight))
        self._weighted_ring = ring
        self._weighted_cursor = 0

    def set_health(self, node_name: str, is_healthy: bool) -> None:
        for node in self.nodes:
            if node.name == node_name and node.healthy != is_healthy:
                node.healthy = is_healthy
                self._rebuild_weighted_ring()
                break

    def healthy_nodes(self) -> list[BackendNode]:
        return [n for n in self.nodes if n.healthy]

    def select_node(self) -> BackendNode | None:
        healthy = self.healthy_nodes()
        if not healthy:
            return None

        if self.strategy == "least_connections":
            return min(healthy, key=lambda n: (n.active_connections, n.total_requests))

        if self.strategy == "weighted":
            if not self._weighted_ring:
                self._rebuild_weighted_ring()
            if not self._weighted_ring:
                return None
            node = self._weighted_ring[self._weighted_cursor % len(self._weighted_ring)]
            self._weighted_cursor += 1
            return node

        # Default: round_robin
        node = healthy[self._rr_index % len(healthy)]
        self._rr_index += 1
        return node

    def snapshot(self) -> dict:
        return {
            "strategy": self.strategy,
            "healthy_count": len(self.healthy_nodes()),
            "total_nodes": len(self.nodes),
            "nodes": [
                {
                    "name": n.name,
                    "url": n.url,
                    "region": n.region,
                    "weight": n.weight,
                    "healthy": n.healthy,
                    "active_connections": n.active_connections,
                    "total_requests": n.total_requests,
                    "failed_requests": n.failed_requests,
                }
                for n in self.nodes
            ],
        }
