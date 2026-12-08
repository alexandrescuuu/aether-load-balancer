# Aether Load Balancer

![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)
![AsyncIO](https://img.shields.io/badge/AsyncIO-Concurrent_Processing-009688?style=for-the-badge&logo=python&logoColor=white)
![Architecture](https://img.shields.io/badge/Architecture-Layer--7_Proxy-6C63FF?style=for-the-badge&logo=nginx&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-Pytest-brightgreen?style=for-the-badge&logo=pytest&logoColor=white)

An asynchronous Layer-7 reverse proxy and multi-region load balancer engineered in Python (`aiohttp`). Supports dynamic traffic distribution strategies, active background health probes, automatic upstream failover, and real-time JSON telemetry.

---

## Key Features

- **Multiple Routing Algorithms:**
  - `round_robin`: Distributes incoming HTTP traffic evenly across healthy upstream nodes.
  - `weighted`: Routes traffic proportionally to node capacity weights (`eu-central`, `eu-west`, `us-east`).
  - `least_connections`: Dynamically selects the upstream server with the fewest active in-flight connections.
- **Active Health Checks & Zero-Downtime Failover:** Background async workers probe `/health` endpoints and eject unresponsive nodes automatically, retrying failed requests on healthy peers.
- **Live Observability Endpoint (`/_lb/stats`):** Exposes per-node request counters, active connections, failure metrics, and cluster health status.

---

## Proxy Architecture

                        ┌──────────────────────────────┐
    Incoming HTTP ────► │   Aether Reverse Proxy       │ ──► GET /_lb/stats (JSON Telemetry)
    Traffic (:8080)     │   (Async Routing Engine)     │
                        └──────┬───────┬───────┬───────┘
                               │       │       │
               ┌───────────────┘       │       └───────────────┐
               ▼                       ▼                       ▼
      ┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
      │   eu-node-1     │     │   eu-node-2     │     │   us-node-1     │
      │ (:9001, w=3)    │     │ (:9002, w=2)    │     │ (:9003, w=1)    │
      └─────────────────┘     └─────────────────┘     └─────────────────┘

---

## Project Structure

    aether-load-balancer/
    ├── src/
    │   ├── __init__.py
    │   ├── balancer.py      # Backend pool state & Round-Robin / Weighted / Least-Conn algorithms
    │   ├── proxy.py         # Async aiohttp Layer-7 reverse proxy, retries & health probe worker
    │   └── demo_cluster.py  # End-to-end local multi-node simulation with live crash failover
    ├── tests/
    │   └── test_balancer.py # Pytest unit tests for routing algorithms and node failover
    ├── requirements.txt
    └── README.md

---



