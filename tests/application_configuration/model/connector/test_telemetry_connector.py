from pycraftcore.application_configuration.enum.connector_type import ConnectorType
from pycraftcore.application_configuration.model import TelemetryConnector
from tests.application_configuration.model.connectors import NO_AUTH


def test_telemetry_connector_holds_the_otlp_endpoint():
    connector = TelemetryConnector(
        name="otel",
        type=ConnectorType.telemetry,
        auth=NO_AUTH,
        endpoint="http://collector:4317",
    )

    assert connector.endpoint == "http://collector:4317"


def test_telemetry_connector_without_an_endpoint_exports_nowhere():
    connector = TelemetryConnector(name="otel", type=ConnectorType.telemetry, auth=NO_AUTH)

    assert connector.endpoint is None
