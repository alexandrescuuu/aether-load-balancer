import asyncio
import contextlib
import aiohttp
from aiohttp import web
from src.balancer import BackendNode, LoadBalancerPool, Strategy

class ReverseProxyServer:
    def __init__(self, pool: LoadBalancerPool, health_interval: float = 3.0):
        self.pool = pool
        self.health_interval = health_interval
        self._session: aiohttp.ClientSession | None = None
        self._health_task: asyncio.Task | None = None

    async def _health_probe_loop(self) -> None:
        assert self._session is not None
        while True:
            for node in self.pool.nodes:
                try:
                    async with self._session.get(f"{node.url}/health", timeout=aiohttp.ClientTimeout(total=1.5)) as resp:
                        self.pool.set_health(node.name, resp.status == 200)
                except Exception:
                    self.pool.set_health(node.name, False)
            await asyncio.sleep(self.health_interval)

    async def handle_stats(self, request: web.Request) -> web.Response:
        return web.json_response(self.pool.snapshot())

    async def handle_proxy(self, request: web.Request) -> web.Response:
        assert self._session is not None
        attempts = len(self.pool.nodes)

        for _ in range(max(1, attempts)):
            node = self.pool.select_node()
            if node is None:
                return web.json_response({"error": "503 Service Unavailable — No healthy backends"}, status=503)

            node.active_connections += 1
            node.total_requests += 1
            target_url = f"{node.url}{request.path_qs}"

            try:
                body = await request.read()
                async with self._session.request(
                    method=request.method,
                    url=target_url,
                    headers={k: v for k, v in request.headers.items() if k.lower() != "host"},
                    data=body,
                    timeout=aiohttp.ClientTimeout(total=5.0),
                ) as upstream_resp:
                    resp_body = await upstream_resp.read()
                    headers = {"X-Served-By": node.name, "X-Backend-Region": node.region}
                    return web.Response(body=resp_body, status=upstream_resp.status, headers=headers)
            except Exception:
                node.failed_requests += 1
                self.pool.set_health(node.name, False)
            finally:
                node.active_connections = max(0, node.active_connections - 1)

        return web.json_response({"error": "502 Bad Gateway — All upstream retries failed"}, status=502)

    def create_app(self) -> web.Application:
        app = web.Application()
        app.router.add_get("/_lb/stats", self.handle_stats)
        app.router.add_route("*", "/{tail:.*}", self.handle_proxy)

        async def on_startup(app: web.Application):
            self._session = aiohttp.ClientSession()
            self._health_task = asyncio.create_task(self._health_probe_loop())

        async def on_cleanup(app: web.Application):
            if self._health_task:
                self._health_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await self._health_task
            if self._session:
                await self._session.close()

        app.on_startup.append(on_startup)
        app.on_cleanup.append(on_cleanup)
        return app

def build_default_proxy(strategy: Strategy = "round_robin") -> ReverseProxyServer:
    nodes = [
        BackendNode(name="eu-node-1", url="http://127.0.0.1:9001", region="eu-central", weight=2),
        BackendNode(name="eu-node-2", url="http://127.0.0.1:9002", region="eu-west", weight=1),
        BackendNode(name="us-node-1", url="http://127.0.0.1:9003", region="us-east", weight=1),
    ]
    return ReverseProxyServer(LoadBalancerPool(nodes, strategy=strategy))

if __name__ == "__main__":
    proxy = build_default_proxy(strategy="weighted")
    web.run_app(proxy.create_app(), host="127.0.0.1", port=8080)
