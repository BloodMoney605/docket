"""Pruebas del bus de eventos y su limpieza."""

from __future__ import annotations

import unittest

from app.engine.events import EventHub


class EventTests(unittest.TestCase):
    def test_publish_subscribe_and_close(self):
        hub = EventHub()
        channel = hub.channel(1)
        backlog, subscriber = channel.subscribe()
        self.assertEqual(backlog, [])
        hub.publish(1, "module.started", {"module": "dns"})
        event = subscriber.get(timeout=1)
        self.assertEqual(event.type, "module.started")
        self.assertTrue(channel.is_subscribed(subscriber))
        hub.close(1)
        self.assertTrue(channel.closed)
        self.assertIsNone(subscriber.get(timeout=1))
        self.assertFalse(channel.is_subscribed(subscriber))

    def test_prune_closed_channels(self):
        hub = EventHub()
        hub.publish(1, "test", {})
        hub.close(1)
        removed = hub.prune(max_age=-1, max_channels=200)
        self.assertEqual(removed, 1)
        self.assertEqual(hub.channel(1).snapshot(), [])

    def test_prune_keeps_active_channels(self):
        hub = EventHub()
        hub.publish(1, "test", {})
        removed = hub.prune(max_age=0, max_channels=200)
        self.assertEqual(removed, 0)
        self.assertEqual(len(hub.channel(1).snapshot()), 1)


if __name__ == "__main__":
    unittest.main()
