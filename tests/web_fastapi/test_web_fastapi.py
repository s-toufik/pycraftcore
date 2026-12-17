import warnings

from fastapi import APIRouter, Request
from fastapi.testclient import TestClient

from pycraftcore.web.actuator import Actuator
from pycraftcore.web.schema import ApiSettings
from pycraftcore.web_fastapi import actuator_router, create_app


def orders() -> APIRouter:
    router = APIRouter()

    @router.get("/v1/orders")
    async def listed(request: Request) -> dict[str, str]:
        return {"root_path": request.scope.get("root_path", ""), "url": str(request.url)}

    return router


def actuator() -> Actuator:
    return Actuator("orders-api", "1.0.0", "test", "team@example.com", lambda: True)


def test_behind_a_proxy_routes_answer_with_and_without_the_root_path() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        app = create_app(
            ApiSettings(title="orders-api", root_path="/api/orders"),
            routes=[orders(), actuator_router(actuator())],
        )

    with TestClient(app) as client:
        proxied = client.get("/api/orders/v1/orders")
        direct = client.get("/v1/orders")
        probed = client.get("/actuator/health/liveness")

    assert proxied.json() == {
        "root_path": "/api/orders",
        "url": "http://testserver/api/orders/v1/orders",
    }
    assert direct.json()["root_path"] == ""
    assert probed.status_code == 200


def test_without_a_root_path_routes_answer_as_declared() -> None:
    app = create_app(ApiSettings(title="orders-api"), routes=[orders()])

    with TestClient(app) as client:
        assert client.get("/v1/orders").status_code == 200
        assert client.get("/api/orders/v1/orders").status_code == 404
