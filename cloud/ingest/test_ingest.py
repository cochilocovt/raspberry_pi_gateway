"""Run with the ingest service's pinned Python dependencies."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from ingest import Ingest


class IngestShutdownTests(unittest.TestCase):
    def test_stores_queued_message_after_stopping_network_loop(self):
        message = SimpleNamespace(topic="factory/pi-lab/pi-sim-01/telemetry", payload=b"{}")
        operations = Mock()
        connection = operations.connection
        connection.closed = False

        with patch("ingest.mqtt.Client", return_value=operations.network):
            ingest = Ingest("unused", 1883, "unused")
        ingest.conn = connection
        ingest.handle = operations.store
        ingest.stop.set()
        operations.network.loop_stop.side_effect = lambda: ingest._on_message(None, None, message)

        ingest.run()

        self.assertEqual(
            [call[0] for call in operations.mock_calls[-4:]],
            ["network.disconnect", "network.loop_stop", "store", "connection.close"],
        )
        operations.store.assert_called_once_with(message.topic, message.payload)
        self.assertTrue(ingest.q.empty())


if __name__ == "__main__":
    unittest.main()
