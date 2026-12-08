import asyncio
import random
import aiohttp
from aiohttp import web
from rich.console import Console
from rich.table import Table
from src.balancer import BackendNode, LoadBalancerPool
from src.proxy import ReverseProxyServer

console = Console()

async def start_mock_backend(name: str, region: str, port: int, latency: float) -> web.AppRunner:
    app = web.Application()

    async def health(request: web.Request) -> web.Response:
        return web.json_response({"status": "ok", "node": name})

    async def api_work(request: web.Request) -> web.Response:
        await asyncio.sleep(latency)
        return web.json_response({"node": name, "region": region, "path": request.path})

    app.router.add_get("/health", health)
    app.router.add_route("*", "/{tail:.*}", api_work)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", port)
    await site.start()
    return runner

async def run_simulation():
    console.print("[bold cyan]Aether Layer-7 Multi-Region Load Balancer Simulation[/bold cyan]\n")

    # Spin up 3 local backend servers with varying latencies & weights
    runners = [
        await start_mock_backend("eu-node-1", "eu-central", 9001, latency=0.01),
        await start_mock_backend("eu-node-2", "eu-west", 9002, latency=0.03),
        await start_mock_backend("us-node-1", "us-east", 9003, latency=0.05),
    ]

    nodes = [
        BackendNode("eu-node-1", "http://127.0.0.1:9001", region="eu-central", weight=3),
        BackendNode("eu-node-2", "http://127.0.0.1:9002", region="eu-west", weight=2),
        BackendNode("us-node-1", "http://127.0.0.1:9003", region="us-east", weight=1),
    ]
    pool = LoadBalancerPool(nodes, strategy="weighted")
    proxy = ReverseProxyServer(pool, health_interval=1.0)

    lb_runner = web.AppRunner(proxy.create_app())
    await lb_runner.setup()
    await web.TCPSite(lb_runner, "127.0.0.1", 8080).start()

        async with aiohttp.ClientSession() as client:
        # Phase 1: 18 concurrent requests across all 3 healthy nodes
        tasks = [client.get(f"http://127.0.0{i}") for i in range(18)]
        await asyncio.gather(*tasks)

        # Phase 2: Simulate crash of eu-node-1 and verify automatic failover
        console.print("[yellow]! Simulating crash of eu-node-1 (port 9001)...[/yellow]")
        await runners[0].cleanup()

        tasks_failover = [client.get(f"http://127.0.0{i}") for i in range(10)]
        await asyncio.gather(*tasks_failover)

        async with client.get("http://127.0.0") as stats_resp:
            stats = await stats_resp.json()

    table = Table(title=f"Load Balancer Telemetry (Strategy: {stats['strategy']})")
    table.add_column("Backend Node", style="cyan")
    table.add_column("Region", style="white")
    table.add_column("Weight", justify="right")
    table.add_column("Status")
    table.add_column("Total Requests", justify="right", style="bold")
    table.add_column("Failed", justify="right")

    for n in stats["nodes"]:
        status = "[green]HEALTHY[/green]" if n["healthy"] else "[bold red]DOWN (Failover)[/bold red]"
        table.add_row(
            n["name"], n["region"], str(n["weight"]), status, str(n["total_requests"]), str(n["failed_requests"])
        )

    console.print(table)

    await lb_runner.cleanup()
    for r in runners[1:]:
        await r.cleanup()

if __name__ == "__main__":
    asyncio.run(run_simulation())
