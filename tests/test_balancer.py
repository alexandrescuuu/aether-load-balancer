from src.balancer import BackendNode, LoadBalancerPool

def test_round_robin_and_failover():
    nodes = [
        BackendNode("n1", "http://localhost:9001"),
        BackendNode("n2", "http://localhost:9002"),
        BackendNode("n3", "http://localhost:9003"),
    ]
    pool = LoadBalancerPool(nodes, strategy="round_robin")

    assert [pool.select_node().name for _ in range(4)] == ["n1", "n2", "n3", "n1"]

    pool.set_health("n2", False)
    assert [pool.select_node().name for _ in range(3)] == ["n1", "n3", "n1"]

def test_least_connections_routing():
    n1 = BackendNode("n1", "http://localhost:9001", active_connections=5)
    n2 = BackendNode("n2", "http://localhost:9002", active_connections=1)
    n3 = BackendNode("n3", "http://localhost:9003", active_connections=3)

    pool = LoadBalancerPool([n1, n2, n3], strategy="least_connections")
    assert pool.select_node().name == "n2"
