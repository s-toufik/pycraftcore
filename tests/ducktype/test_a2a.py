from unittest.mock import MagicMock

from pycraftcore.a2a.adapter import SdkA2aClient
from pycraftcore.a2a.port import A2aClient
from tests.a2a.adapter.a2a_agent import connector


def test_sdk_a2a_client_satisfies_a2a_client():
    client: A2aClient = SdkA2aClient(connector(), MagicMock())

    assert isinstance(client, A2aClient)
