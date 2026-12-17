import pytest

from pycraftcore.web.asgi import route_path


@pytest.mark.parametrize(
    ("path", "root_path", "expected"),
    [
        ("/orders", "", "/orders"),
        ("/orders", "/api/shop", "/orders"),
        ("/api/shop/orders", "/api/shop", "/orders"),
        ("/api/shop", "/api/shop", "/"),
        ("/api/shopping/orders", "/api/shop", "/api/shopping/orders"),
    ],
)
def test_the_route_path_leaves_out_the_root_path(path, root_path, expected) -> None:
    assert route_path({"path": path, "root_path": root_path}) == expected
